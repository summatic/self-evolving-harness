# bootstrap-evolving-harness

**어느 머신에서든, 그 사양에 맞는 Self-Evolving Agent Harness를 세우는 스킬.**
2015년형 맥북에어든 M1 맥미니든 NVIDIA GPU 서버든, 환경을 먼저 재고 그에 맞게 깔아준다.

말로 "알아서 잘해" 하는 대신, **실패를 코드와 채점표로 고정**하는 구조를 만든다.
핵심은 채점표(`evals/`)를 **실행 에이전트가 고칠 수 없게** 분리하는 것이다.
그러지 않으면 에이전트는 실패한 테스트를 지워서 "통과"시킨다.

- 버전: **v0.2.0 (초안)** — v0.2.0 에서 외부 CLI 협업(RULE-002 · `verify_external_cli.sh` · `AGENTS.md`) 추가
- 호환: macOS(bash 3.2) · Linux · Hermes Agent · Claude Code
- 의존성: `bash 3.2+` 만 필수. `jq`·`python3` 없이도 진단은 동작 (python3는 검증 편의용)

---

## 1. 설치 (3분)

### 1-1. 파일 복사

받은 `bootstrap-evolving-harness/` 폴더를 통째로 스킬 디렉터리에 넣는다.

```bash
# Hermes Agent
mkdir -p ~/.hermes/skills
cp -R bootstrap-evolving-harness ~/.hermes/skills/

# Claude Code (개인 스킬; 버전에 따라 경로가 다를 수 있음)
mkdir -p ~/.claude/skills
cp -R bootstrap-evolving-harness ~/.claude/skills/
```

> **폴더째로 복사해야 한다.** `templates/` 안의 `guard_evals.sh` 를 `init_harness.sh` 가 복사해 쓰기 때문.

### 1-2. 진단

```bash
bash ~/.hermes/skills/bootstrap-evolving-harness/scripts/probe_env.sh
```

JSON이 한 덩어리 나오면 성공. `tier.hint` 가 이 머신의 1차 판정이다.

### 1-3. 하네스 생성

```bash
# 티어 번호는 probe 결과의 tier.hint 를 넣는다 (1 | 2 | 3)
bash ~/.hermes/skills/bootstrap-evolving-harness/scripts/init_harness.sh ~/agent-harness --tier 1
```

### 1-4. 검증

```bash
bash ~/.hermes/skills/bootstrap-evolving-harness/scripts/verify_harness.sh ~/agent-harness
```

`→ 사용 가능한 하네스입니다.` 가 나오면 끝.

---

## 2. 명령 요약

| 명령 | 하는 일 |
|---|---|
| `probe_env.sh [-o env.json]` | OS·CPU·RAM·디스크·GPU·CLI·외부 CLI 설치를 JSON으로 진단 |
| `init_harness.sh [DIR] [--tier N] [--dry-run] [--no-lock] [--force]` | 골격 생성 + `evals/` 잠금 (기존 파일 유지) |
| `verify_external_cli.sh [--list] [--cli N] [--all] [--dry-run]` | 외부 CLI 실제 연결 확인 (고정 문자열 + 종료코드) |
| `DIR/scripts/guard_evals.sh snapshot\|lock\|unlock\|status\|verify\|run -- CMD` | 채점표 보호 |
| `verify_harness.sh [DIR]` | 설치 상태 검사 (실패 시 종료코드 1) |

`init_harness.sh` 는 **멱등**이다. 다시 실행해도 기존 파일을 덮어쓰지 않고, 빠진 것만 채운다.
덮어쓰려면 `--force` 를 명시해야 한다.

---

## 3. 사양 티어

| 티어 | 대상 | 전략 |
|---|---|---|
| **Tier 1** | GPU 없음 (Intel Mac, 저사양 미니PC) | 단일 상주 · `uv` 격리 · **로컬 모델 끔** · 클라우드 위임 |
| **Tier 2** | Apple Silicon (M1+) | Ollama/MLX 소형 모델 로컬 라우팅 · worktree 병렬 · Docker |
| **Tier 3** | NVIDIA GPU | vLLM 로컬 추론 · Unsloth LoRA · `evals/` 기반 모델 비교 |

세부 값과 조정 포인트는 `templates/config.tier{1,2,3}.yaml` 참고.
**이 파일들은 권고안이다.** hermes 버전마다 키 이름이 다를 수 있으니 `hermes config show` 로
실제 키를 확인하고 옮겨 적는다.

---

## 4. 만들어진 하네스 구조

```
~/agent-harness/
├── harness.json                # tier, 생성시각, 규칙, external_cli 설정
├── config.recommended.yaml     # 이 머신용 설정 권고안
├── AGENTS.md                   # 이 작업 공간 지침 (이 폴더에만 적용)
├── rules/                      # 규칙 + 버전 인덱스 (에이전트는 읽기만)
│   ├── INDEX.md                #   ID · 파일 · 버전 · 상태 표
│   ├── RULE-001-retro.md       #   회고 규칙 (선언 금지)
│   ├── RULE-002-external-cli.md #   외부 CLI 호출 규칙
│   └── _template.md
├── .learnings/                 # 실패·교정 기록 (에이전트가 추가만)
│   ├── README.md
│   ├── inbox.md
│   ├── feedback.jsonl          #   긍정/정정/부정 한 줄 원본
│   └── feedback.md             #   반복 패턴(2회+) 집계 — 주간 루프가 갱신
├── evals/                      # 채점표 (잠김, 에이전트는 못 고침)
│   ├── README.md
│   └── golden/
│       ├── golden_01.yaml
│       └── _template.yaml
├── staging/                    # 승격 후보 대기실
│   └── README.md
├── scripts/guard_evals.sh      # 잠금 + sha256 무결성
├── scripts/verify_external_cli.sh # 외부 CLI 연결 확인
└── .evals.sha256               # 매니페스트
```

### 보호가 실제로 어떻게 동작하나

1. `guard lock` → `evals/` 에 `chmod -R a-w` (쓰기 차단)
2. `snapshot` → 모든 파일의 sha256을 `.evals.sha256` 에 기록
3. `verify` → 현재 해시와 비교, 다르면 종료코드 1 (diff 출력)
4. `run -- CMD` → 실행 **전·후** 검증. 실행 중 `evals/` 가 바뀌면 종료코드 90

> macOS/Linux에서 파일 소유자는 `chmod` 로 스스로 잠금을 풀 수 있다.
> 이건 "실수 방지"이지 "악의적 조작 방지"가 아니다. 진짜 격리는 별도 사용자/컨테이너로 한다.
> 해시 검증은 그 구멍을 메우기 위한 것이다 — 풀고 고치면 `verify` 가 잡는다.

---

## 5. 사용 순서 (설치 후)

1. **규칙 한 개 넣기** — `rules/INDEX.md` 표에 `RULE-002` 같은 행을 넣고 `rules/_template.md` 로 파일을 만든다.
   처음부터 다 만들지 말고, 실제로 지적받은 것 1~2개만 규칙화한다.
2. **골든 케이스 채우기** — `evals/golden/golden_01.yaml` 의 TODO를 실제 값으로.
   처음엔 자주 쓰는 일 **5개**면 충분. 화려하게 만들지 말 것.
3. **실행은 `guard run` 으로** — `scripts/guard_evals.sh run -- <에이전트 실행 명령>`
   실행 중 채점표가 바뀌면 즉시 멈춘다.
4. **주간 진화 루프** — `templates/weekly-evolution.md` 를 `prompts/` 에 복사해 경로를 채우고,
   주 1회 **다른 세션**에서 돌린다. 결과는 `staging/` 에만 쌓인다.
5. **승격은 사람이** — `staging/<후보>/eval_report.md` 를 읽고 결정.
   승인 시 `unlock` → 테스트 반영 → `snapshot` → `lock`, 규칙을 고쳤으면 `rules/INDEX.md` 버전도 같이.

## 5-1. 매 작업 3가지 규약

| 규약 | 내용 | 왜 |
|---|---|---|
| **규칙 인용** | 보고 첫 줄에 `RULE: RULE-001 v1.0, RULE-002 v1.2` | 결과가 나쁠 때 **미준수**와 **규칙 오류**를 구분하기 위해 |
| **피드백 기록** | `.learnings/feedback.jsonl` 한 줄 = 칭찬/정정/불만 + `rule_status` | 같은 지적 **2회+** 를 자동으로 찾아내기 위해 |
| **회고 종결** | "앞으로 주의하겠습니다" 금지. 코드 게이트·설정·실패 케이스 중 하나 | 선언은 아무것도 막지 못한다 |

`rule_status` 가 `followed` 인데 같은 지적이 반복되면 규칙이 틀린 것이고,
`violated` 면 규칙은 맞고 실행이 어긴 것이다. **대응이 정반대**라서 구분이 필수다.

---

## 5-2. 외부 CLI 협업 (선택)

Claude Code(`claude`), Antigravity(`agy`) 같은 외부 CLI를 **터미널 도구로 직접 호출**해
제한된 작업·코드 리뷰를 맡긴다. Hermes 모델을 바꾸거나 MCP를 등록하는 방식이 아니다.
규칙은 `rules/RULE-002-external-cli.md`(v1.1), 같은 내용이 하네스의 `AGENTS.md` 에도 들어간다.

### 설치 확인과 연결 확인은 다르다

```bash
bash scripts/probe_env.sh -o env.json     # external_cli.detected[] / parallel_recommended
bash scripts/verify_external_cli.sh --list
```

- `detected[]` 는 바이너리 존재와 `--version` 만 본다. **연결 증거가 아니다.**
- `connectivity_verified` 는 probe 에서 항상 `false` 다.

### 실제 연결 확인 (고정 문자열 + 종료코드)

```bash
bash scripts/verify_external_cli.sh --cli claude   # → CLAUDE_CONNECTION_OK
bash scripts/verify_external_cli.sh --cli agy      # → ANTIGRAVITY_CONNECTION_OK
bash scripts/verify_external_cli.sh --all
```

스크립트가 도는 명령:

```bash
cd "$SCRATCH" && claude -p 'Reply with exactly CLAUDE_CONNECTION_OK. Do not use tools or read any files.' \
  --tools '' --max-turns 1 --no-session-persistence \
  --setting-sources '' --strict-mcp-config --mcp-config '{"mcpServers":{}}'

cd "$SCRATCH" && agy -p 'Reply with exactly ANTIGRAVITY_CONNECTION_OK. Do not read files or use tools.' \
  --mode plan --print-timeout 45s
```

- **로그인은 사용자가 자기 터미널에서.** 비밀번호·OAuth 코드를 채팅으로 받지 않는다.
- 인증은 만료된다 → 실제 작업 전에 다시 확인한다.
- `codex`·`gemini` 는 버전마다 플래그가 달라 `--help` 확인 후 `--cmd`/`--expect` 로 확인한다.
- Node 래퍼가 필요한 CLI는 **전용 런타임으로 격리**하고, 이 하네스의 Node 런타임은 건드리지 않는다.

### 호출할 때 (RULE-002)

| 규칙 | 이유 |
|---|---|
| `--help` 먼저 | 버전이 바뀌면 플래그도 바뀐다 |
| 작업 디렉터리·범위·최소 도구를 인자로 | "알아서 전체"는 검증 불가 |
| 승인 우회 플래그 금지 | 승인은 사용자 권한이다 |
| 저사양은 순차 실행 | 메모리 경합 → 모델 오류처럼 보이는 실패 |
| **"완료" 보고를 믿지 않고 파일·diff·테스트 확인** | 외부 CLI는 자기 작업을 자기가 채점한다 |
| 무관한 개인 문서·비밀값 안 넘김 | 넘긴 것은 되돌릴 수 없다 |
| `AGENTS.md` 는 그 작업 공간에만 | 전역 설정 파일 생성 ≠ 연동 완료 |

---

## 5-3. Second Brain / 지식 저장소 연동 (선택)

하네스는 사용자의 **Git 기반 지식 저장소**("second brain", 예: `~/second-brain`, `<knowledge-repo>`)와
**나란히** 쓰도록 설계됐다. 지식 저장소는 원본 노트·문서가 사는 곳이고,
하네스는 그 옆에서 **영구 기억·규칙·채점표·학습 기록**을 맡는다. 둘을 한 폴더에 섞지 않는다.

```
~/agent-harness/      # 영구 기억(.learnings/) · 규칙(rules/) · 채점표(evals/) · 승격 대기(staging/)
~/second-brain/       # 사용자의 지식 원본 (Git) — 하네스는 읽고, 필요할 때만 고친다
```

### 3원칙

1. **먼저 `README.md`.** 지식 저장소 `README.md` 로 구조를 파악하고, 질문에는 **관련 문서만** 검색·열람한다.
   전체를 훑어 컨텍스트에 밀어 넣지 않는다. (문서 수가 많은 저장소에서 토큰과 정확도가 같이 나빠진다)
2. **수정 전 확인, 수정 후 `git diff`.** 편집 전에 저장소 지침(`CLAUDE.md` / `AGENTS.md`)과 `git status` 를 확인한다.
   외부 CLI·서브에이전트가 고쳤다고 하면 그 보고 대신 `git diff` 를 직접 읽어 확인한다(RULE-002 5항).
3. **git 상태는 사용자 몫.** 요청받지 않은 `commit`·`push`·`pull`·`merge`, 무관한 변경의 폐기
   (`git checkout -- .`, `git reset --hard`, `git clean`)는 하지 않는다. 문서 정리도 요청 범위까지만 한다.

### 하네스 `AGENTS.md` 에 넣을 최소 문구

지식 저장소 경로를 알면 하네스의 `AGENTS.md` 에 아래 네 줄만 붙여도 된다. 경로가 아직 없으면 넣지 않는다.

```markdown
## 지식 저장소 (second brain)
- 원본: `~/second-brain` (또는 `<knowledge-repo>`)
- 시작은 `README.md` — 구조 파악 후 질문에 필요한 문서만 검색·열람
- 수정 전 `CLAUDE.md`/`AGENTS.md` 와 `git status`, 수정 후 `git diff` 직접 확인
- 요청 없는 commit·push·pull·merge·변경 폐기는 하지 않는다
```

경로·저장소 이름은 사용자마다 다르므로 스킬 기본값으로 넣지 않는다. 사용자가 자기 경로를 줄 때만 채운다.

---

## 6. 자주 겪는 일

| 증상 | 해결 |
|---|---|
| `timeout: command not found` (macOS) | 정상. 스크립트가 자체 타임아웃 사용 |
| `guard: evals/ 가 매니페스트와 다릅니다` | 의도된 변경이면 `snapshot && lock`, 아니면 되돌린다 |
| `verify_harness.sh` 에서 `evals/ 가 아직 잠겨 있지 않음` 경고 | `scripts/guard_evals.sh lock` |
| `rules/INDEX.md 불일치` 경고 | 규칙 파일 `version:` 과 INDEX 행을 같은 커밋에서 고친다 |
| `hermes CLI 없음` 경고 | Claude Code만 쓰면 무시 |
| `nvidia-smi는 있는데 GPU 목록이 비어 있음` | 드라이버/컨테이너 GPU 전달(`--gpus all`) 확인 |
| `verify_external_cli.sh` FAIL | 재로그인(사용자 터미널) → 재실행 → `<cli> --help` 로 플래그 확인 |
| 외부 CLI 응답이 기대 문자열과 다름 | 완전 일치 실패로 처리. 부분 일치로 통과시키지 않는다 |

---

## 7. 지우기

```bash
chmod -R u+w ~/agent-harness/evals   # 잠금 해제 (안 하면 rm 이 실패)
rm -rf ~/agent-harness
rm -rf ~/.hermes/skills/bootstrap-evolving-harness
```

`.learnings/` 는 그동안 쌓인 학습이다. 지우기 전에 백업할지 물어보는 게 좋다.

---

## 8. 파일 맵

| 경로 | 역할 |
|---|---|
| `SKILL.md` | 에이전트가 읽는 실행 지침 (티어 규칙·안전 규칙·외부 CLI·보고 형식) |
| `scripts/probe_env.sh` | 환경 진단 → JSON |
| `scripts/init_harness.sh` | 골격 생성 + 잠금 |
| `scripts/verify_harness.sh` | 설치 검증 |
| `scripts/verify_external_cli.sh` | 외부 CLI 연결 확인 (고정 문자열 + 종료코드) |
| `templates/guard_evals.sh` | `evals/` 잠금·무결성 (하네스로 복사됨) |
| `templates/config.tier1.yaml` | 저사양 권고안 |
| `templates/config.tier2.yaml` | Apple Silicon 권고안 |
| `templates/config.tier3.yaml` | NVIDIA GPU 권고안 |
| `templates/weekly-evolution.md` | 주간 진화 루프 프롬프트 |
| `templates/golden.example.yaml` | 좋은 골든 케이스 예시 |

---

## 9. 이 초안이 하지 않는 것

- 로컬 모델 자동 다운로드 (수 GB — 사용자가 결정)
- crontab·시스템 설정 변경
- 골든 케이스 자동 창작 (사용자가 OK한 실제 작업에서만)
- `evals/` 자동 승격
- 외부 CLI 로그인 대행 (비밀번호·OAuth 코드를 대신 받지 않는다)
- 지식 저장소를 요청 없이 커밋·푸시·정리하는 일

이 여섯 가지는 의도적으로 비워둔 자리다.
