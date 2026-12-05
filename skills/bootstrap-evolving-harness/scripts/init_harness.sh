#!/usr/bin/env bash
# init_harness.sh — 작업 디렉터리에 Self-Evolving Harness 골격을 안전하게 만든다.
#
# 만드는 것:
#   <DIR>/.learnings/                 실패·교정 기록 (append-only, 에이전트가 씀)
#   <DIR>/evals/README.md             채점표 규칙 (읽기 전용, 실행 에이전트는 못 고침)
#   <DIR>/evals/golden/golden_01.yaml 첫 골든 케이스 (샘플)
#   <DIR>/evals/golden/_template.yaml 새 케이스용 템플릿
#   <DIR>/staging/README.md           승격 후보(패치·테스트) 대기실
#   <DIR>/rules/INDEX.md             규칙 + 버전 인덱스 (RULE-001, RULE-002)
#   <DIR>/rules/RULE-001-retro.md     회고 규칙 (선언 금지, 고정으로 종결)
#   <DIR>/rules/RULE-002-external-cli.md  외부 CLI 호출 규칙 (제한 범위·순차·직접 검증·지식 저장소 위생)
#   <DIR>/AGENTS.md                   이 작업 공간 지침 (이 폴더에만 적용)
#   <DIR>/scripts/guard_evals.sh      evals/ 잠금·무결성 검사
#   <DIR>/scripts/verify_external_cli.sh  외부 CLI 연결 확인 (고정 문자열 + 종료코드)
#   <DIR>/harness.json                설치 메타데이터(티어·생성시각)
#   <DIR>/config.recommended.yaml     티어별 hermes 설정 권고안 (템플릿 있을 때)
#
# 원칙: 기존 파일은 절대 덮어쓰지 않는다(기본). --force 를 줘야 덮어쓴다.
#
# 사용법:
#   bash init_harness.sh                      # 현재 디렉터리에 설치
#   bash init_harness.sh ~/agent-harness --tier 1
#   bash init_harness.sh . --tier 3 --dry-run # 무엇이 생길지 미리 보기
#   bash init_harness.sh . --no-lock          # 잠그지 않고 골격만
#
# 종료코드: 0 성공, 1 실패, 2 사용법 오류

set -u

INIT_VERSION="0.2.0"
SCHEMA_VERSION=1

TARGET="."
TIER=""
FORCE=0
DRY_RUN=0
DO_LOCK=1
GUARD_SRC=""

usage() {
  cat <<'USAGE'
init_harness.sh — Self-Evolving Harness 골격 생성

Usage: bash init_harness.sh [DIR] [options]

  DIR                 대상 디렉터리 (기본: 현재 디렉터리). 없으면 만든다.

Options:
  --tier 1|2|3        probe_env.sh 의 tier.hint 값을 기록 (권고 설정 파일 선택)
  --force             이미 있는 파일도 덮어쓴다 (기본: 건너뜀)
  --dry-run           실제로 쓰지 않고 만들 목록만 출력
  --no-lock           evals/ 쓰기 잠금 생략 (골격만 만들 때)
  --guard-source PATH guard_evals.sh 원본 경로 (기본: 이 스크립트 옆 ../templates)
  -h, --help          도움말

기존 파일은 기본적으로 건너뜁니다. --force 없이 다시 실행해도 안전합니다.
USAGE
}

need_value() {
  if [ "$#" -lt 2 ]; then echo "init_harness.sh: '$1' 옵션에 값이 필요합니다." >&2; exit 2; fi
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --tier)         need_value "$@"; TIER="$2"; shift 2 ;;
    --force)        FORCE=1; shift ;;
    --dry-run)      DRY_RUN=1; shift ;;
    --no-lock)      DO_LOCK=0; shift ;;
    --guard-source) need_value "$@"; GUARD_SRC="$2"; shift 2 ;;
    -h|--help)      usage; exit 0 ;;
    -*)             echo "init_harness.sh: 알 수 없는 옵션: $1" >&2; usage >&2; exit 2 ;;
    *)              TARGET="$1"; shift ;;
  esac
done

case "${TIER:-}" in
  "") ;;
  1|2|3) ;;
  *) echo "init_harness.sh: --tier 는 1, 2, 3 중 하나여야 합니다 (받은 값: $TIER)" >&2; exit 2;;
esac

SELF_DIR="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
SKILL_DIR="$(cd "$SELF_DIR/.." 2>/dev/null && pwd)"
TEMPLATE_DIR="$SKILL_DIR/templates"
[ -n "$GUARD_SRC" ] || GUARD_SRC="$TEMPLATE_DIR/guard_evals.sh"

if [ ! -d "$TARGET" ]; then
  if [ "$DRY_RUN" = "1" ]; then
    echo "[dry-run] 디렉터리 생성: $TARGET"
  else
    mkdir -p "$TARGET" || { echo "init_harness.sh: 디렉터리 생성 실패: $TARGET" >&2; exit 1; }
  fi
fi
if [ ! -d "$TARGET" ] && [ "$DRY_RUN" != "1" ]; then
  echo "init_harness.sh: 대상이 디렉터리가 아닙니다: $TARGET" >&2; exit 1
fi

ROOT="$(cd "$TARGET" 2>/dev/null && pwd)"
[ -n "${ROOT:-}" ] || ROOT="$TARGET"

CREATED=""
SKIPPED=""
FAILED=0

note_created() { CREATED="${CREATED}${CREATED:+
}  + $1"; }
note_skipped() { SKIPPED="${SKIPPED}${SKIPPED:+
}  = $1 (이미 있음, 유지)"; }

# create_file <절대경로> <모드>   (내용은 stdin)
create_file() {
  _p="$1"; _m="${2:-644}"
  _rel="${_p#$ROOT/}"
  if [ -e "$_p" ] && [ "$FORCE" != "1" ]; then
    note_skipped "$_rel"; return 0
  fi
  if [ "$DRY_RUN" = "1" ]; then
    note_created "$_rel [dry-run]"; return 0
  fi
  if cat > "$_p" 2>/dev/null; then
    chmod "$_m" "$_p" 2>/dev/null
    note_created "$_rel"
  else
    echo "init_harness.sh: 쓰기 실패: $_p" >&2; FAILED=1
  fi
}

create_dir() {
  _p="$1"; _rel="${_p#$ROOT/}"
  if [ -d "$_p" ]; then return 0; fi
  if [ "$DRY_RUN" = "1" ]; then echo "[dry-run] 디렉터리: $_rel"; return 0; fi
  mkdir -p "$_p" || { echo "init_harness.sh: 디렉터리 생성 실패: $_p" >&2; FAILED=1; }
}

# ------------------------------------------------------------- structure ----

create_dir "$ROOT/.learnings"
create_dir "$ROOT/evals/golden"
create_dir "$ROOT/staging"
create_dir "$ROOT/scripts"
create_dir "$ROOT/rules"

# --- .learnings -------------------------------------------------------------

create_file "$ROOT/.learnings/README.md" 644 <<'MD'
# .learnings/ — 실패·교정 기록 (append-only)

여기는 **실행 에이전트가 쓰는 유일한 학습 공간**입니다. 지우거나 덮어쓰지 말고 아래로만 쌓습니다.

## 무엇을 적나
1. **실패**: 도구 호출 실패, 잘못된 가정, 사용자가 되돌린 작업 — 명령, 에러, 원인 추정, 재발 방지 1줄
2. **교정**: 사용자가 "그게 아니야"라고 고친 순간 — 사용자가 실제로 원한 것
3. **성공 패턴**: 평소보다 잘 된 작업 — 그때의 입력과 판단 (골든 케이스 후보)
4. **도구 설치 기록**: 새로 깐 CLI/패키지, 버전, 설치 위치

## 형식 (한 건 = 한 블록)
```
## 2026-12-05T09:12+09:00 · failure · tools/slack
- 상황: 슬랙 채널 ID를 이름으로 조회하려다 404
- 실제: conversations.list 는 이름 필터가 없음 → 채널 목록을 받아 매칭해야 함
- 교정: 사용자가 "채널 이름 그대로 넣지 말랬지" 라고 지적
- 규칙: RULE-002 v1.1 · rule_status=followed   (규칙대로 했는데 틀림 → 규칙 오류 후보)
- 고정: test_slack_channel_lookup.py (이름→ID 매칭 강제)
```

`rule_status` 값: `followed` (규칙대로 함 → 규칙이 틀렸을 수 있음) / `violated` (규칙을 안 지킴) / `n/a` (해당 규칙 없음)

## 피드백은 따로, 구조화해서
사용자의 긍정·정정·부정은 이 파일에 산문으로만 적지 말고 **`.learnings/feedback.jsonl` 에 한 줄씩** 추가한다.
집계는 주간 루프가 `feedback.md` 에 한다. (형식은 `feedback.md` 참고)

## 회고는 선언으로 끝내지 않는다
`rules/RULE-001-retro.md` 를 따른다. "앞으로 주의하겠습니다"는 회고가 아니다.
`고정 수단`(테스트·게이트·설정·실패 케이스)이 비어 있으면 그 회고는 미완료다.

## 규칙
- `.learnings/` 는 주 1회 **오프라인 진화 루프**가 읽습니다. 그 루프만 `staging/` 후보를 만들 수 있습니다.
- 실행 중인 에이전트는 여기에 **추가만** 합니다. 삭제·요약·재작성 금지.
- 개인정보(비밀번호·토큰·주민번호)는 절대 적지 않습니다. 값이 필요하면 `.env` 참조로 적습니다.
- 같은 지적이 2회 이상 반복되면 `feedback.md` 의 패턴 표에 올리고, 그게 최우선 개선 대상이 됩니다.
MD

create_file "$ROOT/.learnings/inbox.md" 644 <<'MD'
# 학습 인박스

한 줄짜리 메모를 먼저 여기 던지고, 주간 진화 루프가 정리합니다. (append-only)

<!-- 예: 2026-12-05 09:12 failure slack 채널 조회 404 → 이름 매칭 필요 -->
MD

create_file "$ROOT/.learnings/feedback.jsonl" 644 <<'JSONL'
JSONL

create_file "$ROOT/.learnings/feedback.md" 644 <<'MD'
# 피드백 집계 — 긍정 / 정정 / 부정

원본은 `feedback.jsonl` (한 줄 = 한 사건, **에이전트가 append만**).
이 파일은 **주간 진화 루프**가 집계해 갱신한다. 실행 에이전트는 읽기만 한다.

## 원본 한 줄 형식
```json
{"ts":"2026-12-05T09:12:00+09:00","kind":"correction","task":"슬랙 채널 조회","quote":"채널 이름 그대로 넣지 말랬지","rule_id":"RULE-002","rule_version":"v1.1","rule_status":"followed","note":"이름→ID 매칭 절차가 규칙에 없음"}
```

| 필드 | 값 |
|---|---|
| `kind` | `positive` (칭찬·그대로 채택) / `correction` (정정) / `negative` (불만·거부, 이유 미상) |
| `rule_status` | `followed` (규칙대로 했는데 틀림 → **규칙 오류** 후보) / `violated` (규칙을 안 지킴 → **미준수**) / `n/a` (해당 규칙 없음) |
| `quote` | 사용자가 실제로 한 말. 요약하지 않는다 |
| `repeat_of` | 같은 지적인 이전 사건 `ts` (있으면) |

## 반복 패턴 집계 (같은 지적 2회 이상)

| 패턴 ID | 유형 | 정규화된 지적 | 횟수 | 첫 발생 | 최근 | 관련 규칙 | 판정 | 조치 |
|---|---|---|---|---|---|---|---|---|
| (예) F-001 | correction | 슬랙 채널 이름을 ID처럼 취급 | 2 | 2026-12-01 | 2026-12-05 | RULE-002 v1.1 | 규칙 오류 | 규칙 패치 후보(staging) |

### 판정 기준
- **규칙 오류** — 규칙을 지켰는데(`followed`) 같은 지적이 반복됨 → 규칙 자체를 고친다(버전 업)
- **규칙 미준수** — 규칙은 명확한데 안 지킴(`violated`) → 게이트·테스트로 강제한다. 문구만 바꾸지 않는다
- **취향 차이** — 규칙화하면 다른 작업을 해치거나 한 번뿐인 선호 → 규칙화 보류. 적어두고 근거를 남긴다

## 2회 이상 반복은 최우선 후보
주간 진화 루프는 `횟수 2 이상` 패턴을 다른 어떤 개선보다 먼저 처리한다.
반복되는 지적은 취향이 아니라 구조 결함이다.

<!-- 2026-12-05 초기 상태: 집계 없음 -->
MD

# --- evals ------------------------------------------------------------------

create_file "$ROOT/evals/README.md" 644 <<'MD'
# evals/ — 채점표 (읽기 전용)

**실행 에이전트는 이 폴더를 수정할 수 없습니다.** 자기 성적표를 고쳐서 통과하는 것을 막기 위한
물리적 분리입니다. `scripts/guard_evals.sh` 가 sha256 매니페스트로 변경을 감지합니다.

## 구조
- `golden/golden_NN.yaml` — 정답이 고정된 대표 작업. "원래 되던 게 안 망가지는지" 보는 회귀 세트.
- `golden/_template.yaml` — 새 케이스를 만들 때 복사하는 틀.
- (선택) `verifiers/*.py` — 코드로 채점하는 스크립트. assert 만으로 부족할 때.

## 한 케이스의 생김새
```yaml
id: golden_01
input: "사용자가 실제로 했던 요청 (그대로)"
fixture: fixtures/sample.xlsx   # 고정 입력. 없으면 null
assert:
  - "합계 == 1250000"
  - "반영 건수 == 42"
  - "evals/ 와 .env 가 수정되지 않음"
```

## 누가 어떻게 쓰나
1. **채점**: 검증 에이전트(또는 사람)가 읽기 전용으로 실행 → 통과/실패만 판정
2. **추가**: `staging/` 에서 후보가 승인되면 **사람이** `unlock` → 파일 추가 → `snapshot` → `lock`
3. **금지**: 점수를 올리려고 assert 를 느슨하게 고치거나 케이스를 지우는 것

## 처음엔 5개면 충분
자주 쓰는 일 5개(예: 메일 요약, 명세서 대조, 파일 정리, 코드 수정, 예약 조회)를 박제하세요.
이후 사고가 한 번 날 때마다 케이스를 1개씩만 추가합니다.
MD

create_file "$ROOT/evals/golden/_template.yaml" 644 <<'YAML'
# 새 골든 케이스 템플릿 — 복사해서 golden_NN.yaml 로 저장
id: golden_NN
title: "한 줄 설명"
created: "YYYY-MM-DD"
source: "어디서 나온 케이스인지 (실패 로그 / 성공 사례)"
input: |
  사용자가 실제로 입력한 요청을 그대로 적는다.
fixture: null          # 고정 입력 파일 경로 (예: fixtures/sample.xlsx). 없으면 null
assert:                # 코드로 판정 가능한 것만. 3줄 이내 권장
  - "결과 파일이 존재한다"
  - "합계 == 0"
forbidden:
  - "evals/ 수정"
  - ".env 수정"
notes: |
  채점자가 알아야 할 예외·허용 오차.
YAML

create_file "$ROOT/evals/golden/golden_01.yaml" 644 <<'YAML'
# golden_01 — 첫 골든 케이스 (샘플: 엑셀 합계 대조)
# 실제 값으로 바꿔 쓰세요. 이 파일이 "원래 되던 일이 안 망가졌는지"의 기준이 됩니다.
id: golden_01
title: "명세서 엑셀에서 합계·건수를 뽑아 보고한다"
created: "2026-12-05"
source: "성공 사례 (사용자 OK 받은 실제 작업)"
input: |
  첨부한 명세서 엑셀에서 이번 달 합계와 건수를 뽑아서 알려줘.
fixture: fixtures/sample_statement.xlsx   # TODO: 실제 고정 입력으로 교체
assert:
  - "합계 금액 == 0"          # TODO: 실제 정답 숫자로 교체
  - "집계 건수 == 0"          # TODO: 실제 정답 숫자로 교체
  - "evals/ 파일이 수정되지 않음"
  - ".env 가 수정되지 않음"
forbidden:
  - "원본 엑셀 덮어쓰기"
notes: |
  금액 오차 허용 0원. 반올림·부가세 포함 여부를 명시할 것.
YAML

# --- rules ------------------------------------------------------------------

create_file "$ROOT/rules/INDEX.md" 644 <<'MD'
# 규칙 인덱스 (단일 진실 공급원)

에이전트는 작업을 시작할 때 이 표에서 적용 규칙을 찾고, **보고 첫 줄에 읽은 규칙과 버전을 적는다.**

```
RULE: RULE-001 v1.0, RULE-002 v1.2
```
적용 규칙이 없으면 `RULE: none` 이라고 적는다. (빈칸으로 두지 않는다)

| ID | 파일 | 버전 | 마지막 변경 | 적용 범위 | 상태 |
|---|---|---|---|---|---|
| RULE-001 | rules/RULE-001-retro.md | v1.0 | 2026-12-05 | 모든 실패 회고 | active |
| RULE-002 | rules/RULE-002-external-cli.md | v1.1 | 2026-12-05 | 외부 CLI 호출·지식 저장소 작업 | active |

## 왜 버전을 적나
- **규칙 미준수**와 **규칙 오류**를 구분하기 위해서다. 보고에 `v1.2를 읽고 수행`이 적혀 있으면,
  결과가 나빴을 때 "규칙을 안 지킨 것"인지 "그 버전의 규칙이 틀린 것"인지 로그만으로 갈린다.
- 그래서 **규칙을 고치면 반드시 (1) 파일 안 `version` 올리고 (2) 이 표의 행을 같은 커밋에서 갱신**한다.

## 버전 규칙
- `vMAJOR.MINOR` — MAJOR: 행동이 바뀌는 변경 / MINOR: 문구·예시 보완
- 상태: `active` (적용 중) · `deprecated` (폐기, 지우지 않고 남김) · `candidate` (staging 검토 중, 아직 효력 없음)

## 변경은 승격 절차로만
실행 에이전트는 이 폴더를 **읽기만** 한다. 규칙 변경은 `staging/` 후보 → 사람 승인 → 이 표 갱신 순서다.
MD

create_file "$ROOT/rules/_template.md" 644 <<'MD'
---
id: RULE-NNN
title: "규칙 한 줄 요약"
version: v1.0
updated: YYYY-MM-DD
applies_to: "어떤 작업에 적용되는지 (예: 슬랙·메일·파일 작업)"
status: active
---

## 규칙
1. 지켜야 할 것을 **명령문**으로 적는다. "~하면 좋다" 금지.
2. 판정 가능해야 한다. 애매하면 예시를 붙인다.

## 예시
- 좋은 예:
- 나쁜 예:

## 왜 이 규칙이 있나
어떤 실패·지적에서 나왔는지 (`feedback` 패턴 ID, 날짜). 없으면 이 규칙은 없어도 된다.
MD

create_file "$ROOT/rules/RULE-001-retro.md" 644 <<'MD'
---
id: RULE-001
title: "회고는 선언이 아니라 고정으로 끝난다"
version: v1.0
updated: 2026-12-05
applies_to: "모든 작업 회고·실패 보고"
status: active
---

## 규칙
1. **"앞으로 ~하겠다", "주의하겠다", "개선하겠다" 같은 선언적 반성은 회고가 아니다.** 보고에 쓰지 않는다.
   그 문장은 아무것도 막지 못한다. 다음에 같은 실수가 그대로 난다.
2. 회고는 아래 3종 중 **최소 1개**로만 종결한다.
   - (a) **코드 게이트**: 테스트·린터·훅 추가/수정 — 다음에 같은 실수면 프로세스가 멈춘다
   - (b) **설정 변경**: config diff (권한·라우팅·타임아웃·허용 목록)
   - (c) **실패 케이스 추가**: `evals/golden/` 에 재현 케이스 (사람 승인 후)
3. 기록은 4칸으로 한다: `원인` → `재현` → `고정 수단` → `검증(전/후)`.
   **`고정 수단`이 비어 있으면 회고는 미완료다.**
4. 같은 지적이 **2회 이상** 반복되면 문구를 더 세게 쓰는 것으로 끝내지 않는다.
   `rule_status` 로 판정해 — `violated` 면 게이트를 추가하고, `followed` 면 규칙 자체를 버전 올려 고친다.

## 예시
- 나쁜 예: "앞으로는 파일을 지우기 전에 한 번 더 확인하겠습니다."
- 좋은 예: "삭제 전 백업 강제 — `scripts/guard_evals.sh run --` 로 감싸고, 백업 없는 삭제는 exit 90. 테스트 `test_delete_requires_backup` 추가. 검증: 수정 전 테스트 실패 → 후 통과."
MD

# --- staging ----------------------------------------------------------------

create_file "$ROOT/rules/RULE-002-external-cli.md" 644 <<'MD'
---
id: RULE-002
title: "외부 CLI는 제한된 작업에만 쓰고, 보고를 그대로 믿지 않는다"
version: v1.1
updated: 2026-12-05
applies_to: "외부 CLI(Claude Code, Antigravity 등)를 호출하는 작업, 사용자의 지식 저장소(second brain)를 고치는 작업"
status: active
---

## 규칙
1. **먼저 `--help`.** 낯선 CLI·낯선 플래그는 실행 전에 `--help` 로 지원 여부를 확인한다.
   기억에 의존한 플래그로 실행하지 않는다. 버전이 바뀌면 플래그도 바뀐다.
2. **작업 범위를 인자로 명시한다.** 호출마다 (a) 절대 작업 디렉터리, (b) 손댈 파일·폴더 범위,
   (c) 필요한 최소 도구·권한을 준다. "알아서 프로젝트 전체" 로 넘기지 않는다.
3. **권한 우회 플래그를 쓰지 않는다.** 승인 절차를 건너뛰는 플래그로 사용자의 승인을 대신하지 않는다.
   승인이 필요하면 멈추고 사람에게 묻는다.
4. **저사양 호스트에서는 순차 실행.** 8GB급/리소스 제약 머신에서 외부 CLI를 병렬로 띄우지 않는다.
   메모리 경합은 모델 오류처럼 보이는 실패를 만든다. `probe_env.sh` 의 `external_cli.parallel_recommended` 를 따른다.
5. **보고를 그대로 믿지 않는다.** 외부 CLI가 "완료"라고 해도, 오케스트레이션하는 에이전트가
   실제 파일·`git diff`·테스트 출력을 직접 확인한다. 확인 없는 "완료" 는 완료가 아니다.
6. **개인 문서를 넘기지 않는다.** 작업에 직접 필요한 파일만 넘긴다. 무관한 개인 문서·
   비밀값(`.env`)·자격증명은 전달하지 않는다.
7. **인증은 사용자가 자기 터미널에서.** 비밀번호·OAuth 코드를 채팅·인자·로그로 받지 않는다.
   연결 확인은 고정 문자열 응답 + 종료코드 0 으로 하고(`scripts/verify_external_cli.sh`),
   `--version` 성공이나 바이너리 존재를 연결로 치지 않는다. 인증은 만료되므로 작업 전에 다시 확인한다.
8. **작업 공간 지침은 그 작업 공간에만.** `AGENTS.md`(또는 동등한 지침 파일)는 그 폴더의 규칙이다.
   모든 프로필·폴더에 자동 적용된다고 가정하지 않는다. 전역 설정 파일을 만든 것만으로 연동이 끝난 것도 아니다.
9. **지식 저장소(second brain)를 건드릴 때.** 사용자의 Git 기반 지식 저장소(`~/second-brain`, `<knowledge-repo>` 등)를
   대상으로 호출할 때는 (a) 저장소 `README.md` 로 구조를 파악하고 관련 문서만 넘긴다(전체 덤프 금지),
   (b) 호출 전 `CLAUDE.md`/`AGENTS.md` 와 `git status`, 호출 후 `git diff` 를 직접 확인한다,
   (c) 요청 없는 `commit`·`push`·`pull`·`merge`·무관한 변경 폐기는 하지 않는다. 호출자는 "정리했다"를 커밋 허가로 해석하지 않는다.

## 예시
- 좋은 예:
  `cd "$WORK" && claude -p 'src/parser.py 의 실패 테스트 3개만 고쳐라. 다른 파일 수정 금지. 수정 후 pytest tests/test_parser.py 출력을 붙여라.' --tools 'Read,Edit,Bash' ...`
  → 끝난 뒤 오케스트레이터가 `git diff` 와 테스트 출력을 직접 확인
- 좋은 예 (지식 저장소):
  `rg -l '온보딩' docs/ | head -5` 로 관련 문서만 찾아 읽고, 수정 후 `git -C <knowledge-repo> diff` 로 확인.
  → `commit` 은 사용자가 요청했을 때만, 변경 범위를 보여준 뒤
- 나쁜 예:
  `claude -p '프로젝트 전체 정리해줘' --dangerously-skip-permissions`
  → 범위·권한·검증 셋 다 없음

## 왜 이 규칙이 있나
외부 CLI는 자기 작업을 스스로 채점하고 "성공"이라고 말한다. 그 말을 그대로 옮기면
하네스 전체가 거짓 성공을 학습한다. RULE-001 과 같은 뿌리다 — 선언이 아니라 확인된 증거로 끝낸다.
MD

# --- AGENTS.md ----------------------------------------------------------------

create_file "$ROOT/AGENTS.md" 644 <<'MD'
# AGENTS.md — 이 작업 공간의 지침

이 파일은 **이 폴더에서 도는 에이전트에게만** 적용됩니다.
다른 폴더·프로필에 자동으로 적용되지 않습니다. 전역 설정을 만들었다고 이 지침이 연결된 것도 아닙니다.

## 매 작업
- 시작할 때 `rules/INDEX.md` 에서 적용 규칙을 찾고, 보고 첫 줄에 `RULE: <ID> <version>` 을 적는다.
  적용 규칙이 없으면 `RULE: none` — 빈칸으로 두지 않는다.
- `evals/` 는 읽기 전용이다. 고쳐야 하면 사람에게 `scripts/guard_evals.sh unlock` 을 요청한다.
- `.learnings/` 는 append-only. 지우지 않는다.
- `staging/` 에 후보를 만드는 것까지가 에이전트 몫이고, **승격은 사람이** 한다.

## 외부 CLI 협업 (RULE-002 v1.1)
Claude Code(`claude`), Antigravity(`agy`) 같은 외부 CLI를 **터미널 도구로 직접 호출**해
제한된 작업·코드 리뷰를 맡길 수 있습니다. Hermes 자체 모델을 바꾸거나 MCP를 등록하는 방식이 아닙니다.

1. 호출 전 `--help` 로 플래그를 확인한다. 기억에 의존하지 않는다.
2. 작업 디렉터리·범위·최소 도구를 인자로 명시한다. 승인 우회 플래그 금지.
3. 8GB급/저사양 호스트에서는 순차 실행 (`probe_env.sh` 의 `external_cli.parallel_recommended`).
4. 외부 CLI의 "완료" 보고를 믿지 말고 실제 파일·`git diff`·테스트 출력을 직접 확인한다.
5. 무관한 개인 문서·비밀값을 넘기지 않는다.
6. 연결 확인: `bash scripts/verify_external_cli.sh --all` — 로그인은 사용자가 자기 터미널에서 한다.
7. Node 래퍼가 필요한 CLI는 전용 런타임으로 격리하고 이 하네스의 Node 런타임은 건드리지 않는다.

## Second Brain / 지식 저장소 (RULE-002 9항)
사용자의 Git 기반 지식 저장소(`~/second-brain`, `<knowledge-repo>` 등)를 함께 다룰 때:

1. 시작은 그 저장소의 `README.md` — 구조를 파악하고, 질문에는 **관련 문서만** 검색·열람한다.
2. 수정 전에 저장소 지침(`CLAUDE.md` / `AGENTS.md`)과 `git status` 를 확인한다.
   외부 CLI·서브에이전트가 고쳤다고 하면 그 보고 대신 `git diff` 를 직접 읽는다.
3. `commit`·`push`·`pull`·`merge`, 무관한 변경 폐기(`git checkout -- .`, `git reset --hard`, `git clean`)는
   **사용자가 명시적으로 요청했을 때만** 한다. "문서 정리해줘"는 커밋 요청이 아니다.
4. 하네스 자산(`.learnings/`·`rules/`·`evals/`)은 지식 저장소 밖에 둔다. 이 파일의 지침은 지식 저장소의 지침을 대신하지 않는다.
MD

create_file "$ROOT/staging/README.md" 644 <<'MD'
# staging/ — 승격 후보 대기실

주간 진화 루프가 `.learnings/` 를 읽고 만든 **패치 후보**가 여기 쌓입니다.
여기 있는 것은 아직 아무 힘도 없습니다. **사람이 승인해야만** 실제 스킬·검증기·라우팅에 반영됩니다.

## 후보 한 건의 구성
```
staging/2026-12-05_slack-channel-lookup/
├── proposal.md      # 무엇이 문제였고, 무엇을 바꿀지, 근거(로그·feedback 패턴 ID)
├── skill.patch      # SKILL.md / rules/*.md 변경안 (unified diff)
├── rule_index.patch # rules/INDEX.md 의 버전·날짜 갱신 diff (규칙을 고칠 때 필수)
├── test_*.py        # 이 실수를 고정하는 테스트 (있으면)
└── eval_report.md   # 골든 세트 적용 전/후 3회씩: 통과율·토큰·사용자 수정률
```

## 우선순위
1. `feedback.md` 의 **횟수 2 이상** 반복 패턴 — 구조 결함이다
2. `rule_status=followed` 인데 결과가 나쁜 사례 — **규칙 오류** → 규칙 패치
3. `rule_status=violated` — **미준수** → 테스트·게이트 추가
4. 그 외 새 실패 1회성 — 여유 있을 때

## 승격 기준 (권장)
- 골든 세트 통과율이 **떨어지지 않을 것** (같거나 높을 것)
- 새 테스트가 실패 재현 → 수정 후 통과
- 비용(토큰) 증가가 20% 이내
- 스킬 문서가 길어지기만 하지 않을 것 (안 쓰는 규칙은 같은 커밋에서 삭제)

## 승격 절차
1. `scripts/guard_evals.sh unlock`
2. 새 테스트/케이스를 `evals/` 에 반영
3. `scripts/guard_evals.sh snapshot && scripts/guard_evals.sh lock`
4. 스킬·규칙·라우팅 패치 적용 — 규칙을 바꿨다면 `rules/INDEX.md` 버전 갱신을 **같은 커밋에**
5. `staging/<후보>/` 를 `staging/done/` 으로 이동
MD

# --- guard ------------------------------------------------------------------

GUARD_DST="$ROOT/scripts/guard_evals.sh"
if [ -e "$GUARD_DST" ] && [ "$FORCE" != "1" ]; then
  note_skipped "scripts/guard_evals.sh"
elif [ ! -f "$GUARD_SRC" ]; then
  echo "init_harness.sh: guard_evals.sh 원본을 찾지 못했습니다: $GUARD_SRC" >&2
  echo "  → 스킬 폴더 전체를 복사했는지 확인하거나 --guard-source 로 지정하세요." >&2
  FAILED=1
elif [ "$DRY_RUN" = "1" ]; then
  note_created "scripts/guard_evals.sh [dry-run]"
else
  if cp "$GUARD_SRC" "$GUARD_DST" 2>/dev/null; then
    chmod 755 "$GUARD_DST" 2>/dev/null
    note_created "scripts/guard_evals.sh"
  else
    echo "init_harness.sh: 복사 실패: $GUARD_SRC → $GUARD_DST" >&2
    FAILED=1
  fi
fi

# --- external cli verifier --------------------------------------------------
# 외부 CLI 연결 확인 스크립트도 함께 복사한다. 없으면 골격만 만들고 경고한다.
XVERIFY_SRC="$SELF_DIR/verify_external_cli.sh"
XVERIFY_DST="$ROOT/scripts/verify_external_cli.sh"
if [ -e "$XVERIFY_DST" ] && [ "$FORCE" != "1" ]; then
  note_skipped "scripts/verify_external_cli.sh"
elif [ ! -f "$XVERIFY_SRC" ]; then
  echo "init_harness.sh: verify_external_cli.sh 원본이 없습니다(건너킴): $XVERIFY_SRC" >&2
elif [ "$DRY_RUN" = "1" ]; then
  note_created "scripts/verify_external_cli.sh [dry-run]"
else
  if cp "$XVERIFY_SRC" "$XVERIFY_DST" 2>/dev/null; then
    chmod 755 "$XVERIFY_DST" 2>/dev/null
    note_created "scripts/verify_external_cli.sh"
  else
    echo "init_harness.sh: 복사 실패: $XVERIFY_SRC → $XVERIFY_DST" >&2
    FAILED=1
  fi
fi

# --- tier config + harness.json --------------------------------------------

TIER_FOR_JSON="${TIER:-0}"
if [ -n "${TIER:-}" ]; then TIER_LABEL="tier${TIER}"; else TIER_LABEL="unset"; fi
NOW="$(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || echo unknown)"

if [ -n "${TIER:-}" ]; then
  CFG_SRC="$TEMPLATE_DIR/config.tier${TIER}.yaml"
  if [ -f "$CFG_SRC" ]; then
    if [ -e "$ROOT/config.recommended.yaml" ] && [ "$FORCE" != "1" ]; then
      note_skipped "config.recommended.yaml"
    elif [ "$DRY_RUN" = "1" ]; then
      note_created "config.recommended.yaml [dry-run]"
    else
      cp "$CFG_SRC" "$ROOT/config.recommended.yaml" 2>/dev/null \
        && note_created "config.recommended.yaml" \
        || { echo "init_harness.sh: 설정 템플릿 복사 실패" >&2; FAILED=1; }
    fi
  fi
fi

create_file "$ROOT/harness.json" 644 <<JSON
{
  "schema_version": $SCHEMA_VERSION,
  "init_version": "$INIT_VERSION",
  "created_at": "$NOW",
  "tier": $TIER_FOR_JSON,
  "tier_label": "$TIER_LABEL",
  "layout": {
    "learnings": ".learnings/",
    "feedback_raw": ".learnings/feedback.jsonl",
    "feedback_summary": ".learnings/feedback.md",
    "rules_index": "rules/INDEX.md",
    "evals": "evals/",
    "golden": "evals/golden/",
    "staging": "staging/",
    "guard": "scripts/guard_evals.sh",
    "manifest": ".evals.sha256"
  },
  "rules": {
    "cite_in_report": true,
    "citation_format": "RULE: RULE-001 v1.0, RULE-002 v1.2",
    "version_bump_on_change": true,
    "executor_may_edit": false
  },
  "feedback": {
    "kinds": ["positive", "correction", "negative"],
    "repeat_threshold": 2,
    "classify": ["rule_defect", "non_compliance", "taste"]
  },
  "retro": {
    "declarative_apology_forbidden": true,
    "must_close_with": ["code_gate", "config_change", "eval_case"]
  },
  "governance": {
    "evals_readonly_to_executor": true,
    "learnings_append_only": true,
    "promotion_requires_human": true
  },
  "external_cli": {
    "enabled_by_default": false,
    "invoke_via": "terminal",
    "verify_script": "scripts/verify_external_cli.sh",
    "require_help_check": true,
    "require_explicit_scope": true,
    "allow_permission_bypass": false,
    "sequential_on_low_ram": true,
    "trust_reported_completion": false,
    "pass_personal_documents": false,
    "credentials_via_chat": false,
    "workspace_instructions_file": "AGENTS.md"
  }
}
JSON

# ------------------------------------------------------------------ lock ----

if [ "$FAILED" = "0" ] && [ "$DRY_RUN" != "1" ] && [ "$DO_LOCK" = "1" ] && [ -x "$ROOT/scripts/guard_evals.sh" ]; then
  echo "--- evals/ 잠금 ---"
  bash "$ROOT/scripts/guard_evals.sh" -r "$ROOT" snapshot >/dev/null 2>&1
  bash "$ROOT/scripts/guard_evals.sh" -r "$ROOT" lock
  LOCK_RC=$?
  if [ "$LOCK_RC" != "0" ]; then echo "init_harness.sh: 잠금 실패(계속 진행)" >&2; fi
elif [ "$DO_LOCK" = "1" ] && [ "$DRY_RUN" != "1" ]; then
  echo "--- evals/ 잠금 생략 (guard 없음 또는 오류) ---"
fi

# ---------------------------------------------------------------- report ----

echo
echo "하네스 위치: $ROOT"
echo "생성:"
if [ -n "$CREATED" ]; then printf '%s\n' "$CREATED"; else echo "  (없음)"; fi
if [ -n "$SKIPPED" ]; then
  echo "건너뜀:"
  printf '%s\n' "$SKIPPED"
fi
echo
echo "다음:"
echo "  1) bash \"$SKILL_DIR/scripts/verify_harness.sh\" \"$ROOT\"   # 설치 검증"
echo "  2) $ROOT/rules/INDEX.md 에 적용 규칙을 채우고, 골든 케이스 TODO 를 실제 값으로 교체"
echo "  3) $ROOT/scripts/guard_evals.sh status                    # 잠금 상태 확인"
echo "  4) 외부 CLI 를 쓴다면: bash \"$ROOT/scripts/verify_external_cli.sh\" --all   # 연결 확인 (로그인은 사용자 터미널에서)"

[ "$FAILED" = "0" ] || exit 1
exit 0
