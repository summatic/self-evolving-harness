#!/usr/bin/env bash
# probe_env.sh — Self-Evolving Harness 환경 진단 (macOS / Linux)
#
# 하는 일: OS·CPU·RAM·디스크·GPU(Apple Silicon / NVIDIA / 없음)·설치된 CLI를
#          한 번에 모아 유효한 JSON 한 덩어리로 출력한다.
# 의존성 : bash 3.2+ (macOS 기본 bash), coreutils 없이 동작, jq 불필요, python 불필요.
#
# 사용법:
#   bash probe_env.sh                      # 표준출력으로 JSON
#   bash probe_env.sh -o env.json          # 파일로 저장
#   bash probe_env.sh --disk-path /Volumes/ext
#   bash probe_env.sh --quiet -o env.json  # 파일만 쓰고 화면엔 아무것도 안 냄
#
# 종료코드: 0 = JSON 생성 성공, 1 = 내부 오류, 2 = 사용법 오류

set -u

PROBE_VERSION="0.2.0"
SCHEMA_VERSION=1

OUT_FILE=""
DISK_PATH=""
QUIET=0

usage() {
  cat <<'USAGE'
probe_env.sh — Self-Evolving Harness 환경 진단 (macOS / Linux)

Usage: bash probe_env.sh [options]

Options:
  -o, --out FILE        JSON을 FILE로 저장 (미지정 시 표준출력)
      --disk-path PATH  디스크 여유를 잴 경로 (기본: $HOME)
      --quiet           표준출력에 JSON을 찍지 않음 (-o 와 함께 쓸 때 유용)
  -h, --help            이 도움말

Output: `schema_version`이 붙은 JSON. `tier.hint`가 사양 분류의 1차 판정이다.
USAGE
}

need_value() {
  if [ "$#" -lt 2 ]; then
    echo "probe_env.sh: '$1' 옵션에 값이 필요합니다." >&2
    exit 2
  fi
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    -o|--out)        need_value "$@"; OUT_FILE="$2"; shift 2 ;;
    --disk-path)     need_value "$@"; DISK_PATH="$2"; shift 2 ;;
    --quiet)         QUIET=1; shift ;;
    -h|--help)       usage; exit 0 ;;
    *) echo "probe_env.sh: 알 수 없는 옵션: $1" >&2; usage >&2; exit 2 ;;
  esac
done

# ---------------------------------------------------------------- helpers ---

have() { command -v "$1" >/dev/null 2>&1; }

# timeout 이 없는 macOS에서도 명령이 멈춰서 스크립트 전체를 막지 않게 한다.
run_timeout() {
  _secs="$1"; shift
  if have timeout; then timeout "$_secs" "$@" 2>/dev/null; return $?; fi
  if have gtimeout; then gtimeout "$_secs" "$@" 2>/dev/null; return $?; fi
  "$@" &
  _pid=$!
  ( sleep "$_secs"; kill -9 "$_pid" 2>/dev/null ) >/dev/null 2>&1 &
  _w=$!
  wait "$_pid"
  _rc=$?
  kill "$_w" 2>/dev/null
  wait "$_w" 2>/dev/null
  return $_rc
}

# JSON 문자열 이스케이프: 역슬래시·쌍따옴표·탭·CR·NUL, 줄바꿈은 공백으로.
json_escape() {
  sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' -e 's/	/\\t/g' \
    | tr -d '\r\000' \
    | tr '\n' ' ' \
    | sed -e 's/[[:space:]]*$//'
}

js() {
  printf '"'
  if [ "$#" -gt 0 ]; then printf '%s' "${1-}" | json_escape; fi
  printf '"'
}

# 숫자가 아니면 null (빈 값·"N/A"·"Not Found" 방지)
num_or_null() {
  case "${1-}" in
    ''|*[!0-9]*) printf 'null' ;;
    *)           printf '%s' "$1" ;;
  esac
}

# 소수("8.0")까지 허용하는 숫자 검사
num_or_null_float() {
  case "${1-}" in
    ''|*[!0-9.]*|*.*.*) printf 'null' ;;
    .*|*.)            printf 'null' ;;
    *)                printf '%s' "$1" ;;
  esac
}

bool_json() {
  case "${1-}" in
    1|true|yes|on) printf 'true' ;;
    *)             printf 'false' ;;
  esac
}

# 바이트 -> GB 소수 한 자리
bytes_to_gb() {
  _b="${1-0}"
  case "$_b" in ''|*[!0-9]*) printf 'null'; return 0 ;; esac
  _tenths=$(( _b * 10 / 1073741824 ))
  printf '%d.%d' $(( _tenths / 10 )) $(( _tenths % 10 ))
}

kb_to_gb() {
  _k="${1-0}"
  case "$_k" in ''|*[!0-9]*) printf 'null'; return 0 ;; esac
  _tenths=$(( _k * 10 / 1048576 ))
  printf '%d.%d' $(( _tenths / 10 )) $(( _tenths % 10 ))
}

# 첫 줄만, 공백 정리, 100자 제한
first_line() {
  run_timeout 4 "$@" 2>/dev/null | head -n 1 | tr -s ' \t' ' ' | cut -c1-100
}

version_of() {
  _bin="$1"
  _v="$(first_line "$_bin" --version)"
  if [ -z "$_v" ]; then _v="$(first_line "$_bin" -V)"; fi
  printf '%s' "$_v"
}

# ------------------------------------------------------------ os and cpu ----

OS_RAW="$(uname -s 2>/dev/null || echo unknown)"
KERNEL="$(uname -r 2>/dev/null || echo unknown)"
ARCH="$(uname -m 2>/dev/null || echo unknown)"
HOST="$(uname -n 2>/dev/null || echo unknown)"
USER_NAME="${USER:-${LOGNAME:-}}"
if [ -z "${USER_NAME:-}" ]; then USER_NAME="$(id -un 2>/dev/null || true)"; fi
case "${USER_NAME:-}" in
  *" "*) USER_NAME="${USER_NAME##* }" ;;   # 일부 컨테이너에서 id가 "1000 unknown" 같은 값을 뱉음
  "")    USER_NAME="unknown" ;;
esac

OS_FAMILY="unknown"
OS_NAME=""
OS_VERSION=""
IS_WSL=0
IS_CONTAINER=0
IS_APPLE_SILICON=0
CPU_MODEL=""
CPU_CORES=""
CPU_PHYS=""
MEM_BYTES=""
MEM_AVAIL_BYTES=""

case "$OS_RAW" in
  Darwin)
    OS_FAMILY="macos"
    OS_NAME="$(sw_vers -productName 2>/dev/null || echo macOS)"
    OS_VERSION="$(sw_vers -productVersion 2>/dev/null || echo unknown)"
    CPU_MODEL="$(sysctl -n machdep.cpu.brand_string 2>/dev/null || echo unknown)"
    CPU_CORES="$(sysctl -n hw.ncpu 2>/dev/null || echo '')"
    CPU_PHYS="$(sysctl -n hw.physicalcpu 2>/dev/null || echo '')"
    MEM_BYTES="$(sysctl -n hw.memsize 2>/dev/null || echo '')"
    if [ "$(sysctl -n hw.optional.arm64 2>/dev/null || echo 0)" = "1" ]; then
      IS_APPLE_SILICON=1
    fi

    # macOS: vm_stat로 가용 메모리 근사 (free + inactive 페이지 × 페이지 크기)
    if have vm_stat; then
      _vm="$(vm_stat 2>/dev/null)"
      _page="$(printf '%s\n' "$_vm" | sed -n 's/.*page size of \([0-9][0-9]*\) bytes.*/\1/p' | head -n 1)"
      case "${_page:-}" in ''|*[!0-9]*) _page=4096 ;; esac
      _pf="$(printf '%s\n' "$_vm" | grep '^Pages free' | sed 's/[^0-9]//g')"
      _pi="$(printf '%s\n' "$_vm" | grep '^Pages inactive' | sed 's/[^0-9]//g')"
      case "${_pf:-}" in ''|*[!0-9]*) _pf=0 ;; esac
      case "${_pi:-}" in ''|*[!0-9]*) _pi=0 ;; esac
      MEM_AVAIL_BYTES=$(( (_pf + _pi) * _page ))
    fi
    ;;
  Linux)
    OS_FAMILY="linux"
    if [ -r /etc/os-release ]; then
      OS_NAME="$(grep -m1 '^PRETTY_NAME=' /etc/os-release 2>/dev/null | cut -d= -f2- | sed 's/^"//; s/"$//')"
      OS_VERSION="$(grep -m1 '^VERSION_ID=' /etc/os-release 2>/dev/null | cut -d= -f2- | sed 's/^"//; s/"$//')"
    fi
    [ -n "${OS_NAME:-}" ] || OS_NAME="Linux"

    CPU_MODEL="$(grep -m1 '^model name' /proc/cpuinfo 2>/dev/null | cut -d: -f2- | sed 's/^[[:space:]]*//')"
    if [ -z "${CPU_MODEL:-}" ]; then
      CPU_MODEL="$(grep -m1 -i '^hardware' /proc/cpuinfo 2>/dev/null | cut -d: -f2- | sed 's/^[[:space:]]*//')"
    fi
    [ -n "${CPU_MODEL:-}" ] || CPU_MODEL="$ARCH"

    CPU_CORES="$( (nproc 2>/dev/null) || getconf _NPROCESSORS_ONLN 2>/dev/null || echo '' )"
    CPU_PHYS="$(grep -m1 '^cpu cores' /proc/cpuinfo 2>/dev/null | cut -d: -f2- | sed 's/^[[:space:]]*//')"

    _mem_kb="$(grep -m1 '^MemTotal:' /proc/meminfo 2>/dev/null | sed 's/[^0-9]//g')"
    if [ -n "${_mem_kb:-}" ]; then MEM_BYTES=$(( _mem_kb * 1024 )); fi
    _av_kb="$(grep -m1 '^MemAvailable:' /proc/meminfo 2>/dev/null | sed 's/[^0-9]//g')"
    if [ -n "${_av_kb:-}" ]; then MEM_AVAIL_BYTES=$(( _av_kb * 1024 )); fi

    if grep -qi 'microsoft' /proc/version 2>/dev/null; then IS_WSL=1; fi
    ;;
esac

if [ -f /.dockerenv ] || grep -qiE 'docker|kubepods|containerd|lxc' /proc/1/cgroup 2>/dev/null; then
  IS_CONTAINER=1
fi

case "${CPU_CORES:-}" in ''|*[!0-9]*) CPU_CORES="" ;; esac
case "${CPU_PHYS:-}" in ''|*[!0-9]*) CPU_PHYS="" ;; esac

# ---------------------------------------------------------------- disk ------

DISK_TARGET="${DISK_PATH:-${HOME:-.}}"
[ -d "$DISK_TARGET" ] || DISK_TARGET="."
DISK_TOTAL_KB=""; DISK_USED_KB=""; DISK_AVAIL_KB=""
if have df; then
  # df -Pk 열: 1=Filesystem 2=1024-blocks 3=Used 4=Available 5=Capacity 6=Mount
  set -- $(df -Pk "$DISK_TARGET" 2>/dev/null | sed -n '2p')
  DISK_TOTAL_KB="${2:-}"; DISK_USED_KB="${3:-}"; DISK_AVAIL_KB="${4:-}"
fi
DISK_USED_PCT="null"
case "${DISK_TOTAL_KB:-}" in
  ''|*[!0-9]*) : ;;
  *) if [ "$DISK_TOTAL_KB" -gt 0 ]; then
       DISK_USED_PCT=$(( DISK_USED_KB * 100 / DISK_TOTAL_KB ))
     fi ;;
esac

# ----------------------------------------------------------------- gpu ------

GPU_KIND="none"
GPU_ACCEL="none"
GPU_NAME=""
GPU_UNIFIED=0
GPU_VRAM_MB=""
GPU_MEM_EFFECTIVE_GB="null"
NVIDIA_PRESENT=0
NVIDIA_DRIVER=""
NVIDIA_CUDA=""
NVIDIA_DEVICES_JSON=""

if [ "$OS_FAMILY" = "macos" ]; then
  GPU_ACCEL="metal"
  if [ "$IS_APPLE_SILICON" = "1" ]; then
    GPU_KIND="apple_silicon"
    GPU_NAME="$CPU_MODEL"
    GPU_UNIFIED=1
    # Apple Silicon: 통합 메모리 중 모델이 쓸 수 있는 현실적 상한 ≈ 70%
    case "${MEM_BYTES:-}" in
      ''|*[!0-9]*) : ;;
      *) _eff=$(( MEM_BYTES * 7 / 10 )); GPU_MEM_EFFECTIVE_GB="$(bytes_to_gb "$_eff")" ;;
    esac
  else
    GPU_KIND="intel_igpu"
    GPU_NAME="$CPU_MODEL (통합 GPU)"
  fi
else
  if have nvidia-smi; then
    NVIDIA_RAW="$(run_timeout 8 nvidia-smi --query-gpu=name,memory.total,driver_version,compute_cap --format=csv,noheader,nounits 2>/dev/null)"
    if [ -n "${NVIDIA_RAW:-}" ] && printf '%s' "$NVIDIA_RAW" | grep -q '[^[:space:]]'; then
      NVIDIA_PRESENT=1
      GPU_KIND="nvidia"
      GPU_ACCEL="cuda"
      _first=1
      _vram_sum=0
      _od="$IFS"; IFS='
'
      for _line in $NVIDIA_RAW; do
        IFS="$_od"
        case "$_line" in
          ''|*[![:print:]]*) continue ;;
        esac
        _dname="$(printf '%s' "$_line" | cut -d, -f1 | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
        _dmem="$(printf '%s' "$_line" | cut -d, -f2 | tr -dc '0-9')"
        _ddrv="$(printf '%s' "$_line" | cut -d, -f3 | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
        _dcc="$(printf '%s' "$_line" | cut -d, -f4 | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
        [ -n "$_dname" ] || continue
        [ -n "${_dmem:-}" ] && _vram_sum=$(( _vram_sum + _dmem ))
        _item="{\"name\": $(js "$_dname"), \"memory_total_mb\": $(num_or_null "$_dmem"), \"driver_version\": $(js "$_ddrv"), \"compute_capability\": $(js "$_dcc")}"
        if [ "$_first" = "1" ]; then NVIDIA_DEVICES_JSON="$_item"; _first=0
        else NVIDIA_DEVICES_JSON="$NVIDIA_DEVICES_JSON, $_item"; fi
        if [ -z "$GPU_NAME" ]; then GPU_NAME="$_dname"; fi
        if [ -z "$NVIDIA_DRIVER" ]; then NVIDIA_DRIVER="$_ddrv"; fi
        IFS='
'
      done
      IFS="$_od"
      [ "$_vram_sum" -gt 0 ] && GPU_VRAM_MB="$_vram_sum"
      case "${GPU_VRAM_MB:-}" in
        ''|*[!0-9]*) : ;;
        *) GPU_MEM_EFFECTIVE_GB="$(kb_to_gb $(( GPU_VRAM_MB * 1024 )))" ;;
      esac
    fi
  fi
  if [ "$NVIDIA_PRESENT" = "0" ] && have rocm-smi; then
    GPU_KIND="amd_rocm"; GPU_ACCEL="rocm"; GPU_NAME="AMD GPU (ROCm)"
  fi
  if have nvcc; then
    NVIDIA_CUDA="$(run_timeout 6 nvcc --version 2>/dev/null | grep -i 'release' | sed 's/^[[:space:]]*//' | cut -c1-100)"
  fi
fi

case "${GPU_VRAM_MB:-}" in
  ''|*[!0-9]*) GPU_VRAM_MB_JSON="null" ;;
  *)           GPU_VRAM_MB_JSON="$GPU_VRAM_MB" ;;
esac

# ---------------------------------------------------------------- tools -----

TOOLS_JSON=""
TOOL_NAMES="hermes claude agy codex gemini uv docker gh brew python3 ollama vllm git node npm jq curl"
for _tool in $TOOL_NAMES; do
  _binpath="$(command -v "$_tool" 2>/dev/null || true)"
  if [ -n "${_binpath:-}" ]; then
    _ver="$(version_of "$_binpath")"
    _entry="\"$_tool\": { \"installed\": true, \"path\": $(js "$_binpath"), \"version\": $(js "$_ver") }"
  else
    _entry="\"$_tool\": { \"installed\": false, \"path\": null, \"version\": null }"
  fi
  if [ -z "$TOOLS_JSON" ]; then TOOLS_JSON="$_entry"; else TOOLS_JSON="$TOOLS_JSON, $_entry"; fi
done

# -------------------------------------------------------- external clis ----
# Hermes 가 "터미널 도구"로 직접 호출하는 외부 CLI 후보.
# 여기서 보는 것은 설치(바이너리 존재·--version)뿐이다. 모델·인증 연결은 아니다.
# 연결 확인은 scripts/verify_external_cli.sh 가 고정 문자열 + 종료코드로 한다.

EXTERNAL_CLI_NAMES="claude agy codex gemini"
EXTERNAL_CLI_JSON=""
EXTERNAL_CLI_COUNT=0
EXTERNAL_CLI_FOUND=""
for _xcli in $EXTERNAL_CLI_NAMES; do
  _xpath="$(command -v "$_xcli" 2>/dev/null || true)"
  if [ -n "${_xpath:-}" ]; then
    _xver="$(version_of "$_xpath")"
    EXTERNAL_CLI_COUNT=$((EXTERNAL_CLI_COUNT + 1))
    if [ -z "$EXTERNAL_CLI_FOUND" ]; then EXTERNAL_CLI_FOUND="$_xcli"
    else EXTERNAL_CLI_FOUND="$EXTERNAL_CLI_FOUND, $_xcli"; fi
    _xentry="{\"name\": $(js "$_xcli"), \"installed\": true, \"path\": $(js "$_xpath"), \"version\": $(js "$_xver"), \"connectivity_verified\": false}"
  else
    _xentry="{\"name\": $(js "$_xcli"), \"installed\": false, \"path\": null, \"version\": null, \"connectivity_verified\": false}"
  fi
  if [ -z "$EXTERNAL_CLI_JSON" ]; then EXTERNAL_CLI_JSON="$_xentry"
  else EXTERNAL_CLI_JSON="$EXTERNAL_CLI_JSON, $_xentry"; fi
done

# RAM 기준 병렬 권고: 16GB 미만이면 외부 CLI 동시 실행을 권하지 않는다.
_RAM_GB_DISP="$(bytes_to_gb "${MEM_BYTES:-0}")"
EXTERNAL_CLI_PARALLEL=1
EXTERNAL_CLI_PARALLEL_REASON="RAM ${_RAM_GB_DISP}GB: 외부 CLI 병렬 실행 가능 (그래도 동시 2개를 넘기지 않는 편이 안전)"
case "${MEM_BYTES:-}" in
  ''|*[!0-9]*) : ;;
  *) _mem_gb_int=$(( MEM_BYTES / 1073741824 ))
     if [ "${_mem_gb_int:-0}" -lt 16 ]; then
       EXTERNAL_CLI_PARALLEL=0
       EXTERNAL_CLI_PARALLEL_REASON="RAM ${_RAM_GB_DISP}GB: 외부 CLI 는 순차 실행 권장 (동시 실행은 메모리 경합으로 모델 오류처럼 실패한다)"
     fi ;;
esac

DOCKER_INSTALLED=0; DOCKER_DAEMON=0; DOCKER_SERVER=""
if have docker; then
  DOCKER_INSTALLED=1
  DOCKER_SERVER="$(run_timeout 5 docker info --format '{{.ServerVersion}}' 2>/dev/null | head -n 1 | tr -d '\r')"
  case "${DOCKER_SERVER:-}" in
    ''|*Error*|*error*|*Cannot*|*cannot*) DOCKER_DAEMON=0 ;;
    *) DOCKER_DAEMON=1 ;;
  esac
fi

# ----------------------------------------------------------------- tier -----

RAM_GB="$(bytes_to_gb "${MEM_BYTES:-0}")"
TIER=1
TIER_LABEL="tier1"
TIER_REASON=""
LOCAL_LLM=0
LORA=0

if [ "$NVIDIA_PRESENT" = "1" ]; then
  TIER=3; TIER_LABEL="tier3"
  TIER_REASON="NVIDIA GPU 감지 (VRAM ${GPU_VRAM_MB:-?}MB) → 로컬 추론·평가 파이프라인 활성화 가능"
  LOCAL_LLM=1
  case "${GPU_VRAM_MB:-0}" in
    ''|*[!0-9]*) : ;;
    *) if [ "$GPU_VRAM_MB" -ge 12288 ]; then LORA=1
         TIER_REASON="$TIER_REASON, LoRA 학습 가능"
       else TIER_REASON="$TIER_REASON, VRAM 12GB 미만이라 LoRA는 소형 모델만" ; fi ;;
  esac
elif [ "$IS_APPLE_SILICON" = "1" ]; then
  TIER=2; TIER_LABEL="tier2"
  TIER_REASON="Apple Silicon (${CPU_MODEL:-unknown}) 통합 메모리 ${RAM_GB}GB → 소형 모델 로컬 라우팅 가능"
  case "$RAM_GB" in
    ''|null|*[!0-9.]*) : ;;
    *)
      _ram_int="${RAM_GB%%.*}"
      if [ "${_ram_int:-0}" -ge 16 ]; then LOCAL_LLM=1
      else TIER_REASON="$TIER_REASON, 16GB 미만이라 로컬 모델은 3~4B급만 권장" ; fi
      ;;
  esac
else
  TIER=1; TIER_LABEL="tier1"
  TIER_REASON="GPU 가속 없음 (${OS_FAMILY}, ${ARCH}) → 로컬 모델 비활성, 클라우드 위임"
fi

# -------------------------------------------------------------- warnings ----

WARNINGS=""
add_warning() {
  if [ -z "$WARNINGS" ]; then WARNINGS="$(js "$1")"
  else WARNINGS="$WARNINGS, $(js "$1")"; fi
}

if ! have python3; then add_warning "python3 없음: 검증 스크립트 실행 전에 python3(3.9+) 설치 필요"; fi
if ! have uv && [ "$TIER" != "1" ]; then add_warning "uv 없음: 'curl -LsSf https://astral.sh/uv/install.sh | sh' 권장 (격리 환경)"; fi
if ! have hermes; then add_warning "hermes CLI 없음: 이 스킬은 Hermes가 설치된 머신에서 쓰는 것이 전제 (Claude Code 전용이면 무시)"; fi
if ! have jq; then add_warning "jq 없음(문제 없음): 이 스크립트는 jq 없이 동작하도록 작성됨"; fi

_BASH_MAJOR="${BASH_VERSINFO[0]:-3}"
if [ "${_BASH_MAJOR:-3}" -lt 4 ] 2>/dev/null; then
  add_warning "bash ${BASH_VERSION:-3.x} (macOS 기본): 스크립트는 3.2 호환으로 작성됨. 배열/연관배열 쓰는 외부 도구는 주의"
fi

case "${DISK_AVAIL_KB:-}" in
  ''|*[!0-9]*) : ;;
  *) if [ "$DISK_AVAIL_KB" -lt 20971520 ]; then
       add_warning "디스크 여유 $(kb_to_gb "$DISK_AVAIL_KB")GB (<20GB): 모델·데이터셋 저장 공간 부족 위험"
     fi ;;
esac

case "$RAM_GB" in
  ''|null|*[!0-9.]*) : ;;
  *) _ram_int="${RAM_GB%%.*}"
     if [ "${_ram_int:-0}" -lt 8 ]; then add_warning "RAM ${RAM_GB}GB (<8GB): 병렬 작업·로컬 모델 비권장"; fi ;;
esac

if [ "$IS_WSL" = "1" ] && [ "$NVIDIA_PRESENT" = "0" ]; then
  add_warning "WSL2 감지: Windows 호스트의 CUDA를 WSL에 패스스루했는지 확인 필요"
fi
if [ "$IS_CONTAINER" = "1" ] && [ "$NVIDIA_PRESENT" = "0" ]; then
  add_warning "컨테이너 환경: GPU는 --gpus all 로 넘겨야 nvidia-smi에 보임"
fi
if have nvidia-smi && [ "$NVIDIA_PRESENT" = "0" ]; then
  add_warning "nvidia-smi는 있으나 GPU 목록이 비어 있음: 드라이버/런타임 확인 필요"
fi
if [ "$EXTERNAL_CLI_COUNT" -gt 0 ]; then
  add_warning "외부 CLI 감지($EXTERNAL_CLI_FOUND): --version 성공은 모델·인증 연결이 아님 → scripts/verify_external_cli.sh --all 로 실제 호출 확인"
  if [ "$EXTERNAL_CLI_PARALLEL" = "0" ] && [ "$EXTERNAL_CLI_COUNT" -gt 1 ]; then
    add_warning "외부 CLI ${EXTERNAL_CLI_COUNT}개 설치 + RAM ${_RAM_GB_DISP}GB: 병렬 호출 금지, 순차 실행"
  fi
fi
if [ -z "$WARNINGS" ]; then WARNINGS=""; fi

# ---------------------------------------------------------------- output ----

NOW_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || echo unknown)"
TZ_NAME="$(date +%Z 2>/dev/null || echo unknown)"

build_json() {
  cat <<JSON
{
  "schema_version": $SCHEMA_VERSION,
  "probe_version": $(js "$PROBE_VERSION"),
  "generated_at": $(js "$NOW_UTC"),
  "timezone": $(js "$TZ_NAME"),
  "host": {
    "hostname": $(js "$HOST"),
    "user": $(js "$USER_NAME"),
    "os_family": $(js "$OS_FAMILY"),
    "os_name": $(js "$OS_NAME"),
    "os_version": $(js "$OS_VERSION"),
    "kernel": $(js "$KERNEL"),
    "arch": $(js "$ARCH"),
    "is_apple_silicon": $(bool_json "$IS_APPLE_SILICON"),
    "is_wsl": $(bool_json "$IS_WSL"),
    "is_container": $(bool_json "$IS_CONTAINER"),
    "bash_version": $(js "${BASH_VERSION:-}")
  },
  "cpu": {
    "model": $(js "$CPU_MODEL"),
    "arch": $(js "$ARCH"),
    "logical_cores": $(num_or_null "$CPU_CORES"),
    "physical_cores": $(num_or_null "$CPU_PHYS")
  },
  "memory": {
    "total_bytes": $(num_or_null "${MEM_BYTES:-}"),
    "total_gb": $(num_or_null_float "$RAM_GB"),
    "available_gb": $(bytes_to_gb "${MEM_AVAIL_BYTES:-0}")
  },
  "disk": {
    "path": $(js "$DISK_TARGET"),
    "total_gb": $(kb_to_gb "${DISK_TOTAL_KB:-}"),
    "available_gb": $(kb_to_gb "${DISK_AVAIL_KB:-}"),
    "used_percent": $DISK_USED_PCT
  },
  "gpu": {
    "kind": $(js "$GPU_KIND"),
    "accel": $(js "$GPU_ACCEL"),
    "name": $(js "$GPU_NAME"),
    "unified_memory": $(bool_json "$GPU_UNIFIED"),
    "memory_gb_effective": $GPU_MEM_EFFECTIVE_GB,
    "vram_total_mb": $GPU_VRAM_MB_JSON,
    "driver_version": $(js "$NVIDIA_DRIVER"),
    "cuda_toolkit": $(js "$NVIDIA_CUDA"),
    "devices": [${NVIDIA_DEVICES_JSON}]
  },
  "docker": {
    "installed": $(bool_json "$DOCKER_INSTALLED"),
    "daemon_running": $(bool_json "$DOCKER_DAEMON"),
    "server_version": $(js "$DOCKER_SERVER")
  },
  "tools": { $TOOLS_JSON },
  "external_cli": {
    "candidates": ["claude", "agy", "codex", "gemini"],
    "detected": [${EXTERNAL_CLI_JSON}],
    "detected_count": $EXTERNAL_CLI_COUNT,
    "connectivity_verified": false,
    "connectivity_note": "probe 는 설치만 본다. --version/바이너리 존재는 모델·인증 연결을 증명하지 않는다. scripts/verify_external_cli.sh 로 고정 문자열 + 종료코드 0 을 확인한다.",
    "parallel_recommended": $(bool_json "$EXTERNAL_CLI_PARALLEL"),
    "parallel_reason": $(js "$EXTERNAL_CLI_PARALLEL_REASON"),
    "node_isolation_note": "Node 래퍼가 필요한 CLI 는 전용 런타임/래퍼로 격리하고, 이 에이전트가 쓰는 Node 런타임은 바꾸지 않는다."
  },
  "tier": {
    "hint": $TIER,
    "label": $(js "$TIER_LABEL"),
    "reason": $(js "$TIER_REASON"),
    "local_llm_recommended": $(bool_json "$LOCAL_LLM"),
    "lora_training_possible": $(bool_json "$LORA")
  },
  "warnings": [${WARNINGS}]
}
JSON
}

JSON_OUT="$(build_json)" || { echo "probe_env.sh: JSON 생성 실패" >&2; exit 1; }

if [ -n "$OUT_FILE" ]; then
  printf '%s\n' "$JSON_OUT" > "$OUT_FILE" || { echo "probe_env.sh: $OUT_FILE 쓰기 실패" >&2; exit 1; }
fi
if [ "$QUIET" != "1" ]; then
  printf '%s\n' "$JSON_OUT"
fi

exit 0
