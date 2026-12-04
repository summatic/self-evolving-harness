---
name: bootstrap-evolving-harness
description: Diagnose any machine's hardware and tooling (macOS / Apple Silicon / NVIDIA Linux, bash 3.2-safe), classify it into a capability tier, then scaffold a self-evolving agent harness (.learnings/, evals/golden with a write-block guard, staging/, weekly offline evolution loop) and emit tier-specific hermes/Claude Code config recommendations plus a ready-to-run evolution prompt. Use when the user wants to bootstrap, set up, migrate, or audit a self-evolving / self-improving agent harness, asks what their machine can run (local LLM, LoRA, GPU) before wiring one up, or says things like "셀프 이볼빙 하네스 구축", "하네스 부트스트랩", "환경 진단하고 세팅", "GPU 확인하고 로컬 모델 붙이기", "새 맥미니/서버에 하네스 옮기기".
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
- "에이전트가 실패에서 배우게 하려면?" → 3~6단계 (골격 + 가드 + 주간 루프)
- 이미 깔린 하네스 점검 → `scripts/verify_harness.sh`

## 2. 산출물

```
<작업디렉터리>/
├── harness.json                  # 설치 메타(티어·시각·규칙)
├── config.recommended.yaml       # 티어별 hermes 설정 권고안
├── rules/                        # 규칙 + 버전 인덱스 (에이전트는 읽기만)
│   ├── INDEX.md                  #   ID·파일·버전·상태 표 (단일 진실 공급원)
│   ├── RULE-001-retro.md         #   회고 규칙 (선언 금지, 고정으로 종결)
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

## 7. 트러블슈팅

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

## 8. 파일 맵

| 파일 | 역할 |
|---|---|
| `scripts/probe_env.sh` | 환경 진단 → JSON (bash 3.2, jq 불필요) |
| `scripts/init_harness.sh` | 골격 생성 + 잠금 (덮어쓰기 없음) |
| `scripts/verify_harness.sh` | 설치 검증 |
| `templates/guard_evals.sh` | `evals/` 잠금·무결성 (`init` 이 복사) |
| `templates/config.tier{1,2,3}.yaml` | 티어별 설정 권고안 |
| `templates/weekly-evolution.md` | 주간 진화 루프 프롬프트 |
| `templates/golden.example.yaml` | 좋은 골든 케이스 예시 |
| `README.md` | 설치·사용 안내 |

> `init_harness.sh` 는 위 템플릿 외에 **`rules/INDEX.md`, `rules/RULE-001-retro.md`, `rules/_template.md`,
> `.learnings/feedback.jsonl`, `.learnings/feedback.md`** 를 직접 생성한다. (내용이 골격에 붙어 있어야 복사가 어긍나지 않는다)

## 9. 하지 않는 것

- 로컬 모델을 대신 다운로드하지 않는다(수 GB, 사용자 결정 사항).
- crontab·시스템 설정을 임의로 바꾸지 않는다.
- `evals/` 를 "일단 채워 넣지" 않는다. 골든 케이스는 **사용자가 OK한 실제 작업**에서만 나온다.
- 사양이 애매할 때 추측으로 티어를 올리지 않는다. 낮게 잡고 근거를 남기는 편이 안전하다.
