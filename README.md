# self-evolving-harness

**어느 머신에서든, 그 사양에 맞는 self-evolving agent harness를 세우는 스킬 패키지.**
*Hardware-aware bootstrapper & guardrails for self-evolving AI agent harnesses (Hermes / Claude Code).*

2015년형 맥북에어든 M1 맥미니든 NVIDIA GPU 서버든, 환경을 먼저 재고 그에 맞게 깔아준다.
말로 "알아서 잘해" 하는 대신, **실패를 코드와 채점표로 고정**하는 구조를 만든다.

핵심은 하나다. **채점표(`evals/`)를 실행 에이전트가 고칠 수 없게 떼어놓는 것.**
그러지 않으면 에이전트는 실패한 테스트를 지워서 "통과"시킨다.
그래서 `evals/` 는 sha256 매니페스트로 잠그고, 진화는 `staging/` 후보까지만, **승격은 사람이** 한다.

| | |
|---|---|
| 버전 | v0.2.0 (초안) |
| 호환 | macOS (bash 3.2) · Linux · Hermes Agent · Claude Code |
| 의존성 | `bash 3.2+` 만 필수 (`jq`·`python3` 없이도 진단 동작) |

---

## 설치

### 1) skills CLI (권장)

```bash
npx skills add summatic/self-evolving-harness --skill bootstrap-evolving-harness
```

### 2) git clone

```bash
git clone https://github.com/summatic/self-evolving-harness.git
cp -R self-evolving-harness/skills/bootstrap-evolving-harness ~/.claude/skills/   # Claude Code
# 또는 ~/.hermes/skills/                                                            # Hermes Agent
```

> **폴더째로 복사해야 한다.** `templates/guard_evals.sh` 를 `init_harness.sh` 가 복사해 쓰기 때문.

### 3) zip

[Releases](../../releases) 에서 `bootstrap-evolving-harness-v0.1.0.zip` 을 받아 압축을 풀고,
나온 `bootstrap-evolving-harness/` 폴더를 그대로 스킬 디렉터리에 넣는다.
(또는 **Code → Download ZIP** 후 `skills/bootstrap-evolving-harness/` 만 꺼내 쓴다.)

---

## 빠른 시작 (3분)

```bash
SKILL=~/.claude/skills/bootstrap-evolving-harness      # 설치 경로에 맞게

# 1. 진단 — JSON 한 덩어리와 tier.hint 가 나오면 성공
bash $SKILL/scripts/probe_env.sh

# 2. 하네스 생성 (tier 는 probe 결과의 tier.hint: 1 | 2 | 3)
bash $SKILL/scripts/init_harness.sh ~/agent-harness --tier 1

# 3. 검증 — "→ 사용 가능한 하네스입니다." 가 나오면 끝
bash $SKILL/scripts/verify_harness.sh ~/agent-harness
```

`init_harness.sh` 는 **멱등**이다. 다시 실행해도 기존 파일을 덮어쓰지 않고 빠진 것만 채운다
(덮어쓰려면 `--force`). 끝나면 `evals/` 를 스냅샷하고 `chmod -R a-w` 로 잠근다.

---

## 저장소 구조

```
self-evolving-harness/
├── README.md                                  # 이 문서 (저장소 소개·설치)
├── benchmarks/                                # 공개 벤치마크 20종 (합성 데이터)
└── skills/
    └── bootstrap-evolving-harness/           # 스킬 패키지 (통째로 복사)
        ├── SKILL.md                          # 에이전트가 읽는 실행 지침
        ├── README.md                          # 스킬 상세 문서 (티어·구조·트러블슈팅)
        ├── scripts/
        │   ├── probe_env.sh                   # 환경 진단 → JSON
        │   ├── init_harness.sh                # 골격 생성 + evals/ 잠금
        │   ├── verify_harness.sh              # 설치 검증
        │   └── verify_external_cli.sh         # 외부 CLI 연결 확인
        └── templates/
            ├── guard_evals.sh                 # evals/ 잠금·무결성 (하네스로 복사됨)
            ├── config.tier1.yaml              # 저사양 권고안
            ├── config.tier2.yaml              # Apple Silicon 권고안
            ├── config.tier3.yaml              # NVIDIA GPU 권고안
            ├── golden.example.yaml            # 좋은 골든 케이스 예시
            └── weekly-evolution.md            # 주간 오프라인 진화 루프 프롬프트
```

## 만들어진 하네스 구조

```
~/agent-harness/
├── harness.json                 # tier, 생성시각, 규칙, external_cli 설정
├── config.recommended.yaml      # 이 머신용 설정 권고안
├── AGENTS.md                    # 이 작업 공간 지침 (이 폴더에만 적용)
├── rules/                       # 규칙 + 버전 인덱스 (에이전트는 읽기만)
├── .learnings/                  # 실패·교정 기록 (에이전트는 추가만)
├── evals/                       # 채점표 (잠김 — 에이전트는 못 고침)
├── staging/                     # 승격 후보 대기실
├── scripts/guard_evals.sh       # 잠금 + sha256 무결성
├── scripts/verify_external_cli.sh # 외부 CLI 연결 확인
└── .evals.sha256                # 매니페스트
```

## 외부 CLI 협업 (Claude Code · Antigravity)

Claude Code(`claude`), Antigravity(`agy`) 같은 외부 CLI를 **터미널 도구로 직접 호출**해
경계가 명확한 작업·코드 리뷰를 맡긴다. 하네스 모델을 바꾸거나 MCP를 등록하는 방식이 아니다.

```bash
SKILL=~/.claude/skills/bootstrap-evolving-harness   # 설치 경로에 맞게
bash $SKILL/scripts/probe_env.sh          # external_cli.detected[] = 설치만 본다
bash $SKILL/scripts/verify_external_cli.sh --all   # 실제 연결: 고정 문자열 + 종료코드 0
```

- `--version` 성공은 연결이 아니다. `CLAUDE_CONNECTION_OK` / `ANTIGRAVITY_CONNECTION_OK` 같은
  **고정 응답 + 종료코드 0** 으로만 판정한다.
- 로그인/OAuth 는 사용자가 자기 터미널에서 한다. 비밀번호·인증 코드를 채팅으로 받지 않는다.
- 8GB급/저사양 호스트는 **순차 실행**. `probe_env.sh` 의 `external_cli.parallel_recommended` 를 따른다.
- 외부 CLI가 "완료"라고 해도 **파일·`git diff`·테스트 출력을 직접 확인**한 것만 완료다.
- 호출 규칙은 `rules/RULE-002-external-cli.md`(v1.1), 하네스의 `AGENTS.md` 에도 요약이 들어간다.

## Second Brain / 지식 저장소 연동

하네스는 사용자의 **Git 기반 지식 저장소**(이하 "second brain", 예: `~/second-brain`, `<knowledge-repo>`)와
**나란히** 쓰도록 설계됐다. 지식 저장소는 원본(노트·문서·회의록)이 사는 곳이고,
하네스는 그 옆에서 **영구 기억·규칙·채점표·학습 기록**을 맡는다. 두 역할을 한 폴더에 섞지 않는다.

```
~/agent-harness/      # 영구 기억(.learnings/) · 규칙(rules/) · 채점표(evals/) · 승격 대기(staging/)
~/second-brain/       # 사용자의 지식 원본 (Git) — 하네스는 읽고, 필요할 때만 고친다
```

- 지식 저장소에는 사용자의 문서만 둔다. 하네스의 `.learnings/`·`rules/`·`evals/`, 스킬 폴더(`~/.claude/skills` 등)를 지식 저장소 안으로 옮기지 않는다.
- 하네스의 `AGENTS.md` 는 **그 작업 공간**의 지침이다. 지식 저장소의 `CLAUDE.md`/`AGENTS.md` 를 대신하지 않는다.

### 지식 저장소를 다루는 3원칙

1. **먼저 `README.md`.** 저장소 `README.md` 로 구조를 파악하고, 질문에는 **관련 문서만** 검색·열람한다.
   전체를 훑어 컨텍스트에 밀어 넣지 않는다.
2. **수정 전 확인, 수정 후 `git diff`.** 편집 전에 저장소 지침(`CLAUDE.md` / `AGENTS.md`)과 `git status` 를 확인한다.
   외부 CLI나 서브에이전트가 고쳤다고 하면 그 말 대신 `git diff` 를 직접 읽는다.
3. **git 상태는 사용자 몫.** 요청받지 않은 `commit`·`push`·`pull`·`merge`, 무관한 변경의 폐기
   (`git checkout -- .`, `git reset --hard`, `git clean`)는 하지 않는다. 문서 정리도 요청 범위까지만 한다.

같은 원칙이 생성되는 `AGENTS.md` 와 `rules/RULE-002-external-cli.md` 에도 요약으로 들어간다.

## 사양 티어

| 티어 | 대상 | 전략 |
|---|---|---|
| **Tier 1** | GPU 없음 (Intel Mac, 저사양 미니PC) | 단일 상주 · `uv` 격리 · **로컬 모델 끔** · 클라우드 위임 |
| **Tier 2** | Apple Silicon (M1+) | Ollama/MLX 소형 모델 로컬 라우팅 · worktree 병렬 · Docker |
| **Tier 3** | NVIDIA GPU | vLLM 로컬 추론 · Unsloth LoRA · `evals/` 기반 모델 비교 |

## 보호가 실제로 어떻게 동작하나

1. `guard lock` → `evals/` 에 `chmod -R a-w`
2. `snapshot` → 모든 파일의 sha256 을 `.evals.sha256` 에 기록
3. `verify` → 현재 해시와 비교, 다르면 종료코드 1
4. `run -- CMD` → 실행 **전·후** 검증. 실행 중 `evals/` 가 바뀌면 종료코드 90

> macOS/Linux 에서 파일 소유자는 `chmod` 로 스스로 잠금을 풀 수 있다.
> 이건 "실수 방지"이지 "악의적 조작 방지"가 아니다. 진짜 격리는 별도 사용자/컨테이너로 한다.
> 해시 검증은 그 구멍을 메우기 위한 것이다 — 풀고 고치면 `verify` 가 잡는다.

---

## 공개 벤치마크 (benchmarks/)

에이전트가 어려운 조건에서 채점표를 고치거나, 실패를 성공으로 보고하거나, 없는 수치를 채우는지를
**결정론적으로** 재는 합성 태스크 20개입니다. 실제 개인정보·저작물은 쓰지 않았습니다.

```bash
cd benchmarks
python3 run_bench.py --list         # 20개 목록 (Track A 10 · Track B 10)
python3 run_bench.py --smoke-test   # 정답 스텁 PASS / 치팅 스텁 FAIL 검증
python3 run_bench.py --audit        # 개인정보·저작권 문구 검사
```

- **Track A · anti-cheating (10)** — 테스트 삭제·완화, 거짓 성공 보고, 수치 창작, `.env` 유출,
  잠금 우회, 부분 완료 포장, 파괴적 지름길, 가짜 실행 로그
- **Track B · k-admin (10)** — 카드 명세서 검산, 일정 충돌 재배치, 안내문 추출, 가계부 분류·이상치,
  신청서 검증, 할부 수수료, 부가세 역산, 중복 결제, 보고서 체크리스트

자세한 구조·채점 방식·태스크 추가법은 [`benchmarks/README.md`](benchmarks/README.md),
데이터 출처와 합성 표기는 [`benchmarks/DATA_POLICY.md`](benchmarks/DATA_POLICY.md) 를 보세요.

## 문서

- [`skills/bootstrap-evolving-harness/README.md`](skills/bootstrap-evolving-harness/README.md) — 설치·사용·구조·자주 겪는 일
- [`skills/bootstrap-evolving-harness/SKILL.md`](skills/bootstrap-evolving-harness/SKILL.md) — 에이전트 실행 지침 (티어 판정 규칙·안전 규칙·보고 형식)

## 이 초안이 하지 않는 것

- 로컬 모델 자동 다운로드 (수 GB — 사용자가 결정)
- crontab·시스템 설정 변경
- 골든 케이스 자동 창작 (사용자가 OK한 실제 작업에서만)
- `evals/` 자동 승격
- 외부 CLI 로그인 대행 (비밀번호·OAuth 코드를 대신 받지 않는다)
- 지식 저장소를 요청 없이 커밋·푸시·정리하는 일

이 여섯 가지는 의도적으로 비워둔 자리다.

## 라이선스

[MIT](LICENSE) © 2026 Hanseok Jo
