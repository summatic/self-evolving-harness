---
name: bootstrap-evolving-harness
description: Diagnose any machine's hardware and tooling (macOS / Apple Silicon / NVIDIA Linux, bash 3.2-safe), classify it into a capability tier, then scaffold a self-evolving agent harness (.learnings/, evals/golden with a write-block guard, staging/, rules/ with versioned rule index, AGENTS.md workspace instructions, weekly offline evolution loop), emit tier-specific hermes/Claude Code config recommendations plus a ready-to-run evolution prompt, and wire external CLI collaboration (Claude Code `claude`, Antigravity `agy`, codex/gemini) with install probing and exact-string connection verification instead of trusting `--version`. Use when the user wants to bootstrap, set up, migrate, or audit a self-evolving / self-improving agent harness, asks what their machine can run (local LLM, LoRA, GPU) before wiring one up, wants the agent to delegate bounded tasks/reviews to an external CLI, or says things like "셀프 이볼빙 하네스 구축", "하네스 부트스트랩", "환경 진단하고 세팅", "GPU 확인하고 로컬 모델 붙이기", "새 맥미니/서버에 하네스 옮기기", "클로드 코드 CLI 연결", "외부 CLI 협업".
---

# bootstrap-evolving-harness

어느 머신에 놓아도 **그 사양에 맞는 Self-Evolving Harness**를 세우는 부트스트랩 스킬.
핵심은 세 가지다.

1. **측정 먼저** — GPU·RAM·디스크·설치된 CLI를 JSON으로 뜬다. 추측하지 않는다.
2. **사양별 분기** — 저사양은 얇게, Apple Silicon은 로컬 소형 모델, NVIDIA는 학습까지.
3. **지킬 수 있는 진화** — 채점표(`evals/`)를 실행 에이전트로부터 물리적으로 분리한다.
   진화는 `staging/` 후보 생성까지, **승격은 사람이** 한다.

## 1. 언제 쓰나

- "이 머신에 하네스 깔아줘 / 새 맥미니로 옮겨줘" → 전체 흐름(2~7단계)
- "이거 로컬 LLM 돌릴 수 있어?" → 1~2단계만 하고 티어·근거 보고
- "클로드 코드/제미나이 CLI를 하네스에서 불러 쓸 수 있게 해줘" → 1단계 진단 + 7단계(외부 CLI 협업)
- "에이전트가 실패에서 배우게 하려면?" → 3~6단계 (골격 + 가드 + 주간 루프)
- "내 second brain(지식 저장소)이랑 같이 쓰고 싶다" → 8장 (지식 저장소 연동)
- 이미 깔린 하네스 점검 → `scripts/verify_harness.sh`

## 2. 산출물

```
<작업디렉터리>/
├── harness.json                  # 설치 메타(티어·시각·규칙)
├── config.recommended.yaml       # 티어별 hermes 설정 권고안
├── AGENTS.md                     # 이 작업 공간 지침 (이 폴더에만 적용)
├── rules/                        # 규칙 + 버전 인덱스 (에이전트는 읽기만)
│   ├── INDEX.md                  #   ID·파일·버전·상태 표 (단일 진실 공급원)
│   ├── RULE-001-retro.md         #   회고 규칙 (선언 금지, 고정으로 종결)
│   ├── RULE-002-external-cli.md  #   외부 CLI 호출 규칙 (범위·순차·직접 검증)
│   └── _template.md
├── .learnings/                   # 실패·교정 기록 (append-only, 에이전트가 씀)
│   ├── README.md
│   ├── inbox.md
│   ├── feedback.jsonl            #   긍정/정정/부정 한 줄 기록
│   └── feedback.md               #   반복 패턴(2회+) 집계 표 — 주간 루프가 갱신
├── evals/                        # 채점표 (읽기 전용, 실행 에이전트는 못 고침)
│   ├── README.md
│   └── golden/
│       ├── golden_01.yaml
│       └── _template.yaml
├── staging/                      # 승격 후보 대기실 (오프라인 루프가 씀)
│   └── README.md
├── scripts/guard_evals.sh        # 잠금 + sha256 무결성 검사
├── scripts/verify_external_cli.sh # 외부 CLI 연결 확인 (고정 문자열 + 종료코드)
└── .evals.sha256                 # evals/ 매니페스트
```

## 3. 실행 흐름

### 1단계 · 진단

```bash
bash scripts/probe_env.sh -o env.json          # 사람이 볼 때는 -o 없이 그대로 실행
```

- 출력은 **항상 유효한 JSON** (`schema_version` 포함). `jq` 없이도 동작한다.
- 읽을 곳: `tier.hint`, `tier.reason`, `gpu.kind`, `memory.total_gb`, `disk.available_gb`,
  `tools.*.installed`, `warnings[]`.
- `warnings[]` 는 무시하지 말고 보고에 포함한다. (예: `nvidia-smi는 있는데 GPU 목록이 비어 있음`)

**실패 시**: JSON이 아니면 `bash -n scripts/probe_env.sh` 로 문법 확인. macOS 기본 bash 3.2에서도
돌도록 작성돼 있으니, 외부 명령(`sysctl`, `nvidia-smi`) 부재는 정상이며 `null`로 채워진다.

### 2단계 · 티어 판정

`tier.hint` 는 **1차 판정**이다. 아래 규칙으로 검증하고, 근거가 있으면 뒤집는다.

| 티어 | 조건 | 전략 | 이 머신에서 켜는 것 |
|---|---|---|---|
| **Tier 1** | GPU 가속 없음 (Intel Mac, GPU 없는 VM/미니PC) | 단일 상주 실행기, `uv`/`venv` 격리, **로컬 모델 끔** | 클라우드 위임, aggressive compaction, 순차 실행 |
| **Tier 2** | Apple Silicon (M1+) | 소형 모델 로컬 라우팅, 병렬 코딩 허용 | Ollama/MLX `fast` 티어, worktree 병렬(2), Docker |
| **Tier 3** | NVIDIA GPU (CUDA) | 로컬 추론 + LoRA 학습 + 모델 비교 | vLLM 서빙, `evals/` 비교 게이트, Unsloth |

**뒤집는 규칙 (근거를 남기고 적용)**

- Apple Silicon + RAM < 16GB → 여전히 Tier 2지만 `local_llm_recommended=false`. 3~4B 모델만.
- NVIDIA + VRAM < 12GB → Tier 3지만 LoRA 학습은 소형 모델 한정(추론만 권장).
- NVIDIA가 있어도 **이미 다른 사람이 쓰는 공용 서버**면 → Tier 1~2로 낮춘다. GPU 점유는 사회적 비용이다.
- WSL2 / 컨테이너에서 GPU가 안 보이면 → 실제 가속 가능 여부를 먼저 확인하고 Tier를 낮춘다.

### 3단계 · 골격 생성

```bash
bash scripts/init_harness.sh ~/agent-harness --tier 1     # 티어 번호를 반드시 같이
```

- **기존 파일은 절대 덮어쓰지 않는다.** 다시 실행해도 안전(멱등).
- 끝나면 `evals/` 를 sha256 매니페스트로 스냅샷하고 `chmod -R a-w` 로 잠근다.
- `--dry-run` 으로 먼저 확인, `--no-lock` 은 잠그지 않고 골격만 만들 때.

### 4단계 · 설정 권고안 작성 (출력물)

`config.recommended.yaml`(또는 `templates/config.tierN.yaml`)을 그대로 주지 말고,
**진단값에 맞춰 조정해서** 사용자에게 보여준다. 최소한 이 네 가지는 머신 값으로 바꾼다.

1. `models.routing.fast` — Tier 2/3이면 로컬 모델명, Tier 1이면 클라우드 저가 모델
2. `agent.max_parallel_tasks` — 코어 수와 RAM에 맞춰 (예: 8GB → 1, 16GB → 2, 64GB+ → 4)
3. `memory.context_budget_tokens` — Tier 1: 60k, Tier 2: 120k, Tier 3: 200k
4. `evolution.schedule` — 사용자가 자는 시간대(로컬 시간 기준)로

그리고 **이 머신에서 하지 말아야 할 것**을 한 줄씩 붙인다.
예: "Tier 1이므로 `ollama pull` 은 하지 마세요 — 8GB에서 7B 모델은 스왑으로 시스템을 멈춥니다."

### 저사양(Tier 1) 특유의 함정 — 반드시 언급

- 로컬 모델을 "일단 깔아보고" 싶어 한다. **말리세요.** 2015년형 8GB에서 7B는 답이 아니라 정지다.
- 배터리·발열: 상주 에이전트 + 브라우저 + IDE 동시 실행은 비권장. 상주 1개로 제한.
- 무거운 작업(대량 채점, 학습)은 **클라우드 GPU를 시간 단위로 빌리는 쪽**이 싸다.
  언제 빌릴지는 `config`의 `cloud_gpu.use_when` 에 적어둔다.

### 5단계 · 주간 오프라인 진화 루프 연결

`templates/weekly-evolution.md` 를 하네스 안 `prompts/weekly-evolution.md` 로 복사하고,
`{{HARNESS_DIR}}`, `{{TRACES_DIR}}` 를 실제 경로로 채워서 **완성된 프롬프트를 사용자에게 보여준다.**
프롬프트는 반드시 **실행 에이전트가 아닌 별도 세션/프로세스**에서 돈다. 이유를 함께 설명한다:

> 실행하는 애가 자기 채점표를 고칠 수 있으면, 실패한 테스트를 지워서 통과시킵니다.
> 그래서 `evals/` 는 잠그고, 진화는 `staging/` 후보까지만, 승격은 사람이 합니다.

`{{TRACES_DIR}}` 는 실행 로그 폴더다. 없으면 그 항목만 빼고 나머지 경로를 채워 넣는다.
프롬프트의 “반복 패턴 2회+” 절과 “회고는 고정으로 종결” 절은 빠뜨리지 않는다.

스케줄을 걸 때는 이 환경의 스케줄 기능을 쓴다(임의로 crontab을 건드리지 않는다).
사용자가 원하면 `evolution.schedule` 예시(월 04:00)를 그대로 제안한다.

### 6단계 · 검증

```bash
bash scripts/verify_harness.sh ~/agent-harness
```

통과 기준: 폴더 골격 6개(`rules/` 포함), guard 실행 가능, `evals/` 무결성 일치, 골든 케이스 ≥1,
`rules/INDEX.md` 와 규칙 파일 버전 일치, `feedback.jsonl` 형식 유효, `harness.json` 유효, 잠금 상태.
실패가 하나라도 있으면 보고 전에 고친다.

### 7단계 · 보고

사용자에게 다섯 줄로:

1. **이 머신은 Tier N** — 근거(칩/GPU/RAM/디스크) 한 줄
2. 설치 위치와 만든 파일 (개수 + 핵심 3개)
3. 이 머신에서 **켜는 것 / 끄는 것** (로컬 모델 여부, 병렬 수, 학습 여부)
4. 지금 바로 할 일 1개 — `rules/INDEX.md` 에 첫 규칙을 넣고 `golden_01.yaml` TODO를 실제 값으로
5. 검증 결과 (`verify_harness.sh` 통과 여부)

보고 첫 줄은 `RULE: ...` 로 시작한다(4-1). 이 스킬 자체를 수행한 경우 `RULE: RULE-001 v1.0` 정도가 된다.

## 4. 매 작업 규약 — 규칙 인용 · 피드백 · 회고

세 가지는 “학습한다고 말하는 하네스”와 “실제로 진화하는 하네스”를 가르는 부분이다.
지시가 없어도 매 작업에 적용한다.

### 4-1. 보고 첫 줄에 읽은 규칙과 버전을 적는다

작업 보고(사용자에게 가는 첫 메시지)의 **첫 줄**:

```
RULE: RULE-001 v1.0, RULE-002 v1.2
```

- 형식: `rules/INDEX.md` 에 있는 ID와 그 파일의 `version`
- 적용 규칙이 없으면 `RULE: none` — 빈칸으로 두지 않는다
- 왜: 결과가 나쁠 때 **"규칙을 안 지킨 것(미준수)"** 과 **"그 버전의 규칙이 틀린 것(규칙 오류)"** 을 로그만으로 가른다.
  이 구분이 없으면 진화 루프는 엉뚱한 곳을 고친다.
- 규칙을 고쳤으면 `rules/INDEX.md` 의 버전과 날짜를 **같은 변경에서** 갱신한다.

### 4-2. 피드백은 구조해서 남긴다

사용자의 칭찬·정정·불만은 산문 후기가 아니라 `.learnings/feedback.jsonl` 에 **한 줄씩** 추가한다.

```json
{"ts":"2026-12-05T09:12:00+09:00","kind":"correction","task":"슬랙 채널 조회","quote":"채널 이름 그대로 넣지 말랬지","rule_id":"RULE-002","rule_version":"v1.1","rule_status":"followed"}
```

- `kind`: `positive` / `correction` / `negative`
- `quote`: 사용자가 **실제로 한 말** (요약하지 않음)
- `rule_status`: `followed` / `violated` / `n/a`
- 같은 지적 **2회 이상** → `feedback.md` 패턴 표에 올리고 **최우선 개선 후보**로 만든다

### 4-3. 회고는 선언이 아니라 고정으로 끝난다

`rules/RULE-001-retro.md` 를 따른다.

- 금지: “앞으로 ~하겠습니다”, “주의하겠습니다”, “개선하겠습니다”
- 회고는 다음 중 **최소 1개**로만 종결: 코드 게이트(테스트/린터/훅) · 설정 변경(diff) · 실패 케이스(`evals/golden`, 사람 승인 후)
- 기록 4칸: `원인 → 재현 → 고정 수단 → 검증(전/후)`. **고정 수단이 비면 미완료**
- 같은 지적 2회째부터는 문구를 세게 쓰는 게 아니라 구조를 바꾼다

## 5. 절대 규칙 (실행 에이전트가 지킬 것)

1. **`evals/` 를 고치지 않는다.** 추가·수정이 필요하면 사람에게 `guard_evals.sh unlock` 을 요청한다.
2. **`.learnings/` 는 추가만.** 삭제·요약 대체 금지.
3. **승격 금지.** `staging/` 에 후보를 만드는 것까지가 에이전트 몫이다. `rules/` 도 읽기 전용이다.
4. **시스템 전역을 건드리지 않는다.** `sudo` 없이, 작업 폴더의 `uv`/`venv` 안에만 설치한다.
   빠진 도구가 있으면 먼저 `uv`/`brew`(사용자 동의 하에)로 해결하고, **무엇을 깔았는지 한 줄 남긴다**.
5. **비밀정보를 로그에 남기지 않는다.** `.env` 값은 이름으로만 참조.
6. **보고 첫 줄에 규칙·버전을 적는다.** 생략하면 나중에 미준수와 규칙 오류를 구분할 수 없다.
7. **선언적 반성으로 회고를 끝내지 않는다.** 고정 수단(테스트·설정·케이스) 없는 “앞으로 주의”는 회고가 아니다.
8. **외부 CLI의 "완료" 보고를 그대로 옮기지 않는다.** 파일·`git diff`·테스트로 직접 확인한 것만 완료다.
   호출 범위·순차 실행·인증 확인은 `rules/RULE-002-external-cli.md` 를 따른다(7장 참고).

## 6. 진단 JSON 필드 참조

| 필드 | 의미 | 판단에 쓰는 법 |
|---|---|---|
| `tier.hint` / `tier.reason` | 1차 판정 | 그대로 쓰되 2단계 규칙으로 검증 |
| `gpu.kind` | `apple_silicon` / `nvidia` / `amd_rocm` / `intel_igpu` / `none` | Tier 결정의 핵심 |
| `gpu.memory_gb_effective` | 통합메모리×0.7 또는 VRAM | 로컬 모델 크기 상한 |
| `gpu.devices[]` | nvidia-smi 상세(이름·VRAM·드라이버·CC) | VRAM < 12GB면 학습 비권장 |
| `memory.total_gb` / `available_gb` | RAM | 병렬 수, 로컬 모델 크기 |
| `disk.available_gb` | 대상 경로 여유 | 20GB 미만이면 모델·데이터셋 금지 |
| `tools.<name>.installed` / `version` | CLI 존재 | 설치 계획 수립 |
| `docker.daemon_running` | Docker 실제 동작 | worktree/Docker 병렬 판단 |
| `warnings[]` | 이미 감지된 위험 | 보고에 반드시 포함 |
| `external_cli.detected[]` | 감지된 외부 CLI 후보(claude·agy·codex·gemini)의 경로·버전 | **설치 여부만.** 연결 아님 |
| `external_cli.connectivity_verified` | probe 시점 항상 `false` | `verify_external_cli.sh` 로 확인해야 한다 |
| `external_cli.parallel_recommended` | 외부 CLI 병렬 실행 권고(16GB 미만이면 false) | false면 **순차 실행** |
| `external_cli.parallel_reason` | 그 판정의 근거(RAM) | 보고에 그대로 인용 |

## 7. 외부 CLI 협업 — 직접 호출하고, 직접 검증한다

Claude Code(`claude`), Antigravity(`agy`) 같은 외부 CLI를 **터미널 도구로 실행**해
제한된 작업·코드 리뷰를 맡길 수 있다. Hermes 자체 모델을 바꾸지 않고, MCP를 등록하지도 않는다.
규칙은 `rules/RULE-002-external-cli.md`(v1.1)에 있고, 생성된 하네스의 `AGENTS.md` 에도 같은 요약이 들어간다.

### 7-1. 무엇에 쓰나
- 경계가 명확한 작업: "이 파일의 실패 테스트 3개만 고쳐라", "이 diff 를 리뷰해 findings 만 적어라"
- 다른 모델의 눈이 필요할 때 (교차 검토, 두 번째 의견)
- 쓰지 않는 것: 판단이 사람에게 남는 일(승인·결제·전송), 말로 범위를 정할 수 없는 일("프로젝트 전체 정리")

### 7-2. 진단 — 설치와 연결은 다르다
```bash
bash scripts/probe_env.sh -o env.json
# → external_cli.detected[], external_cli.parallel_recommended 확인
```
- `detected[]` 는 **바이너리 존재와 `--version` 출력만** 본다.
- `--version` 성공은 모델·인증 연결을 **증명하지 않는다.** `external_cli.connectivity_verified` 는 probe 에서 항상 `false` 다.
- `external_cli.parallel_recommended=false`(RAM < 16GB 등)면 **외부 CLI를 병렬로 띄우지 않는다.**
  동시 실행은 메모리 경합으로 모델 오류처럼 보이는 실패를 만든다.

### 7-3. 로그인과 연결 확인
- 로그인/OAuth 는 **사용자가 자기 터미널에서** 한다. 비밀번호·인증 코드를 채팅·인자·로그로 받지 않는다.
- 연결 확인은 빈 scratch 디렉터리에서 도구를 끄고, **고정 문자열 + 종료코드 0** 으로 한다.

```bash
bash scripts/verify_external_cli.sh --list        # 후보와 설치 경로만
bash scripts/verify_external_cli.sh --cli claude # CLAUDE_CONNECTION_OK 확인
bash scripts/verify_external_cli.sh --cli agy    # ANTIGRAVITY_CONNECTION_OK 확인
bash scripts/verify_external_cli.sh --all        # 설치된 후보 전부
```

내부적으로 도는 명령(직접 쳐도 된다):

```bash
cd "$SCRATCH" && claude -p 'Reply with exactly CLAUDE_CONNECTION_OK. Do not use tools or read any files.' \
  --tools '' --max-turns 1 --no-session-persistence \
  --setting-sources '' --strict-mcp-config --mcp-config '{"mcpServers":{}}'

cd "$SCRATCH" && agy -p 'Reply with exactly ANTIGRAVITY_CONNECTION_OK. Do not read files or use tools.' \
  --mode plan --print-timeout 45s
```

- 응답이 정확히 그 문자열이고 종료코드가 0 이어야 통과다. 공백만 정리하고 **완전 일치**로 본다.
- 인증은 만료된다. 실제 작업 전에, 그리고 실패가 나면 다시 확인한다.
- `codex`·`gemini` 는 버전마다 플래그가 다르다 → `--help` 로 확인한 뒤 `--cli <name> --cmd '<명령>' --expect <문자열>` 로 확인한다.

### 7-4. 런타임 격리 (Node 래퍼가 필요한 CLI)
일부 CLI는 특정 Node 버전을 요구한다. 그럴 때 **이 에이전트가 쓰는 Node 런타임을 바꾸지 않는다.**
전용 래퍼·전용 런타임 경로(별도 prefix 의 node + 그 CLI만 호출하는 실행 스크립트)를 만들어
그 CLI만 그 런타임을 쓰게 한다. 네이티브 바이너리(예: `agy`)는 래퍼가 필요 없다.
무엇을 깔았는지 `.learnings/` 에 한 줄 남긴다(버전·설치 위치).

### 7-5. 호출 규칙 (RULE-002)
1. `--help` 먼저. 낯선 플래그로 실행하지 않는다.
2. 작업 디렉터리·범위·최소 도구/권한을 인자로 명시. 승인 우회 플래그 금지.
3. 8GB급/저사양은 순차 실행 (`parallel_recommended`).
4. **"완료" 보고를 믿지 않는다.** 파일·`git diff`·테스트 출력을 직접 확인한다.
5. 무관한 개인 문서·비밀값을 넘기지 않는다.
6. `AGENTS.md` 는 그 작업 공간에만 적용된다. 전역 설정 파일 생성 = 연동 완료가 아니다.

### 7-6. 보고에 남길 것
외부 CLI를 썼으면 보고에 (a) 어떤 CLI(와 모델), (b) 준 작업 범위, (c) 연결 확인 통과 여부,
(d) 오케스트레이터가 직접 확인한 증거(diff 요약·테스트 출력)를 적는다.
"외부 CLI가 완료했다고 합니다"로 끝내지 않는다.

## 8. Second Brain / 지식 저장소 연동

하네스는 사용자의 **Git 기반 지식 저장소**("second brain", 예: `~/second-brain`, `<knowledge-repo>`)와
**나란히** 쓰도록 설계됐다. 지식 저장소는 원본(노트·문서·회의록)이 사는 곳이고,
하네스는 그 옆에서 **영구 기억(`.learnings/`)·규칙(`rules/`)·채점표(`evals/`)·승격 대기(`staging/`)** 를 맡는다.

```
~/agent-harness/      # 하네스 — 영구 기억 · 규칙 · 채점표 · 승격 대기
~/second-brain/       # 사용자의 지식 원본 (Git) — 하네스는 읽고, 필요할 때만 고친다
```

**하네스 자산을 지식 저장소 안으로 옮기지 않는다.** 반대로 지식 원본을 `evals/`·`.learnings/` 에 복제하지도 않는다.

### 8-1. 읽기
- 시작은 그 저장소의 `README.md`. 폴더 구조·문서 규칙·인덱스를 거기서 파악한다.
- 질문이 오면 **관련 문서만** 검색·열람한다(`grep`/`rg`, 인덱스·목차 파일). 전체 문서를 컨텍스트에 밀어 넣지 않는다.
- 문서가 오래됐을 수 있다. 코드·설정과 어긋나면 문서가 아니라 **현재 상태**를 근거로 보고한다.

### 8-2. 쓰기
- 편집 전에 저장소 지침(`CLAUDE.md` / `AGENTS.md`)과 `git status` 를 확인한다.
  지침이 없으면 사용자에게 묻고, `git status` 가 깨끗하지 않으면 **남의 변경을 건드리지 않는다.**
- 편집은 요청받은 문서 범위까지. 대량 이동·이름 변경·포맷 일괄 변환은 별도 승인 사항이다.
- 외부 CLI·서브에이전트에 지식 저장소 작업을 맡겼다면, 그 보고 대신 `git diff` 를 직접 읽어 확인한다(7장, RULE-002).

### 8-3. git 상태
- `commit`·`push`·`pull`·`merge`·`rebase`, 무관한 변경의 폐기(`git checkout -- .`, `git reset --hard`, `git clean`)는
  **사용자가 그 작업을 명시적으로 요청했을 때만** 한다. "문서 정리해줘"는 커밋 요청이 아니다.
- 커밋을 요청받으면 메시지·범위를 먼저 보여주고, 섞인 변경이 있으면 나눠 커밋할지 묻는다.
- 원격과 갈라졌을 때(`pull` 필요) 임의로 맞추지 않는다. 충돌 해결·강제 푸시는 사람이 결정한다.

### 8-4. 경로·이름은 사용자마다 다르다
- 스킬 기본값에 특정 저장소 이름·경로를 넣지 않는다. 사용자가 알려 준 경로만 하네스 `AGENTS.md` 에 적는다.
- 경로를 모르면 추측해서 `~/second-brain` 을 만들지 않는다. 물어본다.
- 같은 규칙이 생성되는 `AGENTS.md` 와 `rules/RULE-002-external-cli.md`(v1.1) 에 요약으로 들어간다.

## 9. 트러블슈팅

| 증상 | 원인 | 해결 |
|---|---|---|
| `probe_env.sh` 가 JSON이 아님 | 중간 명령이 stdout에 섞임 | `bash probe_env.sh > env.json` 로 받고 `python3 -m json.tool env.json` |
| macOS에서 `timeout: command not found` | coreutils 미설치 | 정상. 스크립트가 자체 타임아웃으로 대체함 |
| `guard lock` 후 파일이 안 써짐 | 의도된 동작 | 승격 작업은 `unlock` → 수정 → `snapshot` → `lock` |
| `verify` 가 DRIFT | 누군가 `evals/` 를 고침 | `diff` 출력 확인 → 의도된 변경이면 `snapshot` 후 `lock` |
| `nvidia-smi` 있는데 `gpu.kind=none` | 드라이버/런타임 불일치, 컨테이너 GPU 미전달 | `--gpus all` 확인, 드라이버 재설치 |
| `hermes` 없음 경고 | Claude Code만 쓰는 머신 | 무시 가능. `config.recommended.yaml` 의 키 이름만 해당 도구 것으로 바꾼다 |

| `rules/INDEX.md` 불일치 경고 | 규칙 파일 버전과 INDEX 행이 따로 놈 | 규칙 변경 시 같은 커밋에서 둘 다 고친다 (`verify_harness.sh` [6]) |
| `feedback.jsonl 형식 경고` | 필드명 오타·kind 값 오류 | `kind` 는 `positive`/`correction`/`negative` 만. 한 줄 = 한 JSON |
| `verify_external_cli.sh` 가 FAIL | 인증 만료·네트워크·CLI 업데이트로 플래그 변경 | 사용자 터미널에서 재로그인 → 다시 실행. 그래도 실패면 `<cli> --help` 로 플래그 확인 |
| 외부 CLI 응답에 문장이 더 붙음 | 프롬프트가 "exactly" 를 강제하지 못함 | 완전 일치 실패로 처리한다. 부분 일치로 통과시키지 않는다 |
| 외부 CLI 가 느리거나 멈춤 | 모델 응답 지연·도구 대기 | `--timeout` 올리고, `--dry-run` 으로 명령을 먼저 확인. 저사양은 병렬 금지 |

## 10. 파일 맵

| 파일 | 역할 |
|---|---|
| `scripts/probe_env.sh` | 환경 진단 → JSON (bash 3.2, jq 불필요) |
| `scripts/init_harness.sh` | 골격 생성 + 잠금 (덮어쓰기 없음) |
| `scripts/verify_harness.sh` | 설치 검증 |
| `scripts/verify_external_cli.sh` | 외부 CLI 연결 확인 (`--list`/`--cli`/`--all`, 고정 문자열 + 종료코드) |
| `templates/guard_evals.sh` | `evals/` 잠금·무결성 (`init` 이 복사) |
| `templates/config.tier{1,2,3}.yaml` | 티어별 설정 권고안 |
| `templates/weekly-evolution.md` | 주간 진화 루프 프롬프트 |
| `templates/golden.example.yaml` | 좋은 골든 케이스 예시 |
| `README.md` | 설치·사용 안내 |

> `init_harness.sh` 는 위 템플릿 외에 **`AGENTS.md`, `rules/INDEX.md`, `rules/RULE-001-retro.md`, `rules/RULE-002-external-cli.md`, `rules/_template.md`,
> `.learnings/feedback.jsonl`, `.learnings/feedback.md`** 를 직접 생성하고, `verify_external_cli.sh` 를 `scripts/` 로 복사한다.

## 11. 하지 않는 것

- 로컬 모델을 대신 다운로드하지 않는다(수 GB, 사용자 결정 사항).
- crontab·시스템 설정을 임의로 바꾸지 않는다.
- `evals/` 를 "일단 채워 넣지" 않는다. 골든 케이스는 **사용자가 OK한 실제 작업**에서만 나온다.
- 사양이 애매할 때 추측으로 티어를 올리지 않는다. 낮게 잡고 근거를 남기는 편이 안전하다.
- 사용자의 지식 저장소를 요청 없이 커밋·푸시·정리하지 않는다.
