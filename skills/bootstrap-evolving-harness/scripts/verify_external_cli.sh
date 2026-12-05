#!/usr/bin/env bash
# verify_external_cli.sh — 외부 CLI 의 "실제 모델 연결"을 확인한다.
#
# 원칙
#   1) 설치 확인과 연결 확인은 다르다. 바이너리 존재나 `--version` 성공은 모델·인증 연결이 아니다.
#      그래서 고정 문자열 응답 + 종료코드 0 을 함께 본다.
#   2) 로그인/OAuth 는 사용자가 자기 터미널에서 한다. 이 스크립트는 비밀번호·인증 코드를
#      인자·환경변수·로그 어디로도 받지 않는다.
#   3) 빈 scratch 디렉터리에서, 파일 읽기·도구 호출을 끈 상태로 한 턴만 실행한다.
#
# 사용법
#   bash verify_external_cli.sh --list                     # 후보 CLI 와 경로만 출력
#   bash verify_external_cli.sh --cli claude               # Claude Code 연결 확인
#   bash verify_external_cli.sh --cli agy                  # Antigravity 연결 확인
#   bash verify_external_cli.sh --all                      # 설치된 후보 전부
#   bash verify_external_cli.sh --cli claude --dry-run     # 실행 없이 명령만 보기
#   bash verify_external_cli.sh --cli codex --cmd '<명령>' --expect CODEX_OK
#
# 종료코드: 0 전부 통과, 1 실패/미지원 항목 있음, 2 사용법 오류

set -u

VERIFY_VERSION="0.1.0"

CLI=""
DO_ALL=0
DO_LIST=0
DRY_RUN=0
TIMEOUT=120
SCRATCH=""
SCRATCH_OWNED=0
CUSTOM_CMD=""
EXPECT=""

usage() {
  cat <<'USAGE'
verify_external_cli.sh — 외부 CLI 연결 확인 (고정 문자열 + 종료코드)

Usage: bash verify_external_cli.sh [options]

  --cli NAME        확인할 CLI (claude | agy | codex | gemini | 기타)
  --all             설치된 후보(claude, agy, codex, gemini)를 전부 확인
  --list            후보 CLI 의 설치 여부·경로만 출력하고 끝낸다
  --cmd 'CMD'       내장 프로필이 없는 CLI 용 직접 명령 (--expect 와 함께)
  --expect STR      기대하는 정확한 응답 문자열 (공백만 정리 후 완전 일치)
  --scratch DIR     작업 디렉터리 (기본: 임시 디렉터리를 새로 만들어 쓰고 지운다)
  --timeout SEC     한 CLI 당 제한 시간 (기본 120)
  --dry-run         실제 실행 없이 명령만 출력
  -h, --help        이 도움말

내장 프로필
  claude  → CLAUDE_CONNECTION_OK
  agy     → ANTIGRAVITY_CONNECTION_OK

로그인이 안 되어 있으면 실패한다. 로그인은 사용자가 자기 터미널에서 직접 한다.
이 스크립트에 비밀번호·OAuth 코드를 넘기지 않는다.
USAGE
}

need_value() {
  if [ "$#" -lt 2 ]; then echo "verify_external_cli.sh: '$1' 옵션에 값이 필요합니다." >&2; exit 2; fi
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --cli)      need_value "$@"; CLI="$2"; shift 2 ;;
    --all)      DO_ALL=1; shift ;;
    --list)     DO_LIST=1; shift ;;
    --cmd)      need_value "$@"; CUSTOM_CMD="$2"; shift 2 ;;
    --expect)   need_value "$@"; EXPECT="$2"; shift 2 ;;
    --scratch)  need_value "$@"; SCRATCH="$2"; shift 2 ;;
    --timeout)  need_value "$@"; TIMEOUT="$2"; shift 2 ;;
    --dry-run)  DRY_RUN=1; shift ;;
    -h|--help)  usage; exit 0 ;;
    *) echo "verify_external_cli.sh: 알 수 없는 옵션: $1" >&2; usage >&2; exit 2 ;;
  esac
done

case "${TIMEOUT:-}" in ''|*[!0-9]*) echo "verify_external_cli.sh: --timeout 은 초 단위 숫자여야 합니다." >&2; exit 2;; esac

have() { command -v "$1" >/dev/null 2>&1; }

# timeout 이 없는 macOS(bash 3.2)에서도 한 CLI 가 전체를 막지 않게 한다.
# 셸 함수(run_claude 등)에도 쓸 수 있도록 coreutils timeout 대신 백그라운드+워치독을 쓴다.
run_timeout() {
  _secs="$1"; shift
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

# 응답 비교용 정리: CR 제거, 앞뒤 공백 제거. (내용은 바꾸지 않는다 — "완전 일치" 유지)
clean_out() {
  printf '%s' "${1-}" | tr -d '\r' | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//'
}

# --- 내장 프로필: 인자 순서가 곧 계약이다. 바꾸기 전에 `--help` 로 지원 여부를 확인할 것. ---
run_claude() {
  "$1" -p 'Reply with exactly CLAUDE_CONNECTION_OK. Do not use tools or read any files.' \
    --tools '' --max-turns 1 --no-session-persistence \
    --setting-sources '' --strict-mcp-config --mcp-config '{"mcpServers":{}}'
}

run_agy() {
  "$1" -p 'Reply with exactly ANTIGRAVITY_CONNECTION_OK. Do not read files or use tools.' \
    --mode plan --print-timeout 45s
}

print_candidate() {
  _n="$1"
  _p="$(command -v "$_n" 2>/dev/null || true)"
  if [ -n "${_p:-}" ]; then
    _v="$("$_p" --version 2>/dev/null | head -n 1 | tr -d '\r')"
    printf '  %-8s %s  (%s)\n' "$_n" "$_p" "${_v:-version unknown}"
  else
    printf '  %-8s (미설치)\n' "$_n"
  fi
}

if [ "$DO_LIST" = "1" ]; then
  echo "외부 CLI 후보 (설치 여부만 — 연결 여부 아님)"
  for _c in claude agy codex gemini; do print_candidate "$_c"; done
  echo
  echo "연결 확인: bash verify_external_cli.sh --cli <name>"
  exit 0
fi

if [ -z "$CLI" ] && [ "$DO_ALL" != "1" ]; then
  echo "verify_external_cli.sh: --cli NAME 또는 --all 이 필요합니다." >&2
  usage >&2
  exit 2
fi

# --- scratch 준비 -----------------------------------------------------------
if [ -n "$SCRATCH" ]; then
  mkdir -p "$SCRATCH" || { echo "verify_external_cli.sh: scratch 생성 실패: $SCRATCH" >&2; exit 2; }
else
  SCRATCH="$(mktemp -d "${TMPDIR:-/tmp}/external-cli-verify.XXXXXX" 2>/dev/null)" || SCRATCH=""
  if [ -z "$SCRATCH" ]; then
    echo "verify_external_cli.sh: 임시 디렉터리를 만들지 못했습니다. --scratch DIR 로 지정하세요." >&2
    exit 2
  fi
  SCRATCH_OWNED=1
fi
cleanup() {
  if [ "$SCRATCH_OWNED" = "1" ]; then rm -rf "$SCRATCH" 2>/dev/null; fi
}
trap cleanup EXIT

FAILS=0
PASSES=0
SKIPS=0

# verify_one <cli>
verify_one() {
  _cli="$1"
  _bin="$(command -v "$_cli" 2>/dev/null || true)"
  echo "[$_cli]"
  if [ -z "${_bin:-}" ]; then
    echo "  → SKIP  $_cli 미설치 (연결 확인 불가)"
    SKIPS=$((SKIPS + 1))
    return 0
  fi
  echo "  bin: $_bin"
  echo "  cwd: $SCRATCH"

  _expected="$EXPECT"
  _mode="builtin"
  case "$_cli" in
    claude) [ -n "$_expected" ] || _expected="CLAUDE_CONNECTION_OK" ;;
    agy)    [ -n "$_expected" ] || _expected="ANTIGRAVITY_CONNECTION_OK" ;;
    codex|gemini)
      if [ -z "$CUSTOM_CMD" ]; then
        echo "  → SKIP  $_cli 는 버전마다 플래그가 달라 내장 프로필이 없습니다."
        echo "         '$_cli --help' 로 확인한 뒤: --cli $_cli --cmd '<비대화형 명령>' --expect <문자열>"
        SKIPS=$((SKIPS + 1))
        return 0
      fi
      _mode="custom" ;;
    *)
      if [ -z "$CUSTOM_CMD" ]; then
        echo "  → SKIP  알 수 없는 CLI: $_cli (--cmd/--expect 로 직접 지정)"
        SKIPS=$((SKIPS + 1))
        return 0
      fi
      _mode="custom" ;;
  esac

  if [ "$_mode" = "custom" ]; then
    if [ -z "$_expected" ]; then
      echo "  ✗ FAIL  --cmd 를 쓰면 --expect 도 필요합니다."
      FAILS=$((FAILS + 1)); return 0
    fi
    echo "  cmd: $_CUSTOM_CMD_PREVIEW"
  else
    case "$_cli" in
      claude) echo "  cmd: claude -p 'Reply with exactly CLAUDE_CONNECTION_OK. ...' --tools '' --max-turns 1 --no-session-persistence --setting-sources '' --strict-mcp-config --mcp-config '{\"mcpServers\":{}}'" ;;
      agy)    echo "  cmd: agy -p 'Reply with exactly ANTIGRAVITY_CONNECTION_OK. ...' --mode plan --print-timeout 45s" ;;
    esac
  fi
  echo "  expect: $_expected (완전 일치)"
  echo "  timeout: ${TIMEOUT}s"

  if [ "$DRY_RUN" = "1" ]; then
    echo "  → DRY-RUN (실행하지 않음)"
    return 0
  fi

  if [ "$_mode" = "custom" ]; then
    _out="$( cd "$SCRATCH" && eval "$CUSTOM_CMD" 2>&1 )"
    _rc=$?
  else
    case "$_cli" in
      claude) _out="$( cd "$SCRATCH" && run_timeout "$TIMEOUT" run_claude "$_bin" )"; _rc=$? ;;
      agy)    _out="$( cd "$SCRATCH" && run_timeout "$TIMEOUT" run_agy "$_bin" )"; _rc=$? ;;
      *)      _out=""; _rc=1 ;;
    esac
  fi

  _got="$(clean_out "$_out")"
  if [ "$_rc" = "0" ] && [ "$_got" = "$_expected" ]; then
    echo "  out: $_got"
    echo "  → PASS (종료코드 0 + 문자열 일치)"
    PASSES=$((PASSES + 1))
  else
    echo "  rc: $_rc"
    if [ -n "$_got" ]; then echo "  out: $_got"; else echo "  out: (비어 있음)"; fi
    if [ "$_rc" != "0" ]; then
      echo "  → FAIL (종료코드 $_rc). 인증 만료·네트워크·CLI 버전 변경을 확인하세요."
      echo "         로그인이 필요하면 사용자가 자기 터미널에서 다시 로그인한 뒤 재실행합니다."
    else
      echo "  → FAIL (문자열 불일치: 기대 '$_expected')"
    fi
    FAILS=$((FAILS + 1))
  fi
}

# --cmd 는 셸 명령 문자열이다. 미리 보여 주고(로그), 그대로 eval 한다.
# 개인 문서·비밀값을 명령에 넣지 않는다 — 이 문자열은 화면과 로그에 남는다.
if [ -n "$CUSTOM_CMD" ]; then
  _CUSTOM_CMD_PREVIEW="$(clean_out "$CUSTOM_CMD")"
else
  _CUSTOM_CMD_PREVIEW=""
fi

if [ "$DO_ALL" = "1" ]; then
  for _c in claude agy codex gemini; do
    verify_one "$_c"
    echo
  done
else
  verify_one "$CLI"
  echo
fi

echo "결과: 통과 ${PASSES} · 건너뜀 ${SKIPS} · 실패 ${FAILS}"
if [ "$FAILS" -gt 0 ]; then
  echo "→ 실패한 CLI 는 이번 작업에 쓰지 말고, 원인을 보고한 뒤 사용자 확인을 받으세요."
  exit 1
fi
if [ "$PASSES" -eq 0 ]; then
  echo "→ 확인된 CLI 가 없습니다. 설치·로그인 후 다시 실행하세요."
  exit 1
fi
echo "→ 연결 확인 통과. 실제 작업에는 작업 폴더·범위·최소 도구를 따로 지정하세요."
exit 0
