#!/usr/bin/env bash
# guard_evals.sh — 채점표(evals/)를 실행 에이전트로부터 지키는 잠금·검증 도구
#
# 왜 필요한가:
#   에이전트가 자기 성적표를 고칠 수 있으면, 실패한 테스트를 지워서 "통과"시킨다.
#   그래서 evals/ 는 (1) 쓰기를 잠그고 (2) sha256 매니페스트로 변경을 감지한다.
#   잠금 해제·후보 승격은 사람(또는 승인 게이트)만 한다.
#
# 사용법:
#   scripts/guard_evals.sh snapshot        # 현재 evals/ 상태를 .evals.sha256 에 기록
#   scripts/guard_evals.sh lock            # evals/ 쓰기 금지(a-w) + 매니페스트
#   scripts/guard_evals.sh unlock          # 잠금 해제(사람이 승격 작업할 때만)
#   scripts/guard_evals.sh status          # 잠금 여부 + 매니페스트 일치 여부
#   scripts/guard_evals.sh verify          # 불일치면 종료코드 1 (CI/훅에서 사용)
#   scripts/guard_evals.sh run -- CMD...   # 실행 전·후 검증, 변경 감지 시 종료코드 90
#   scripts/guard_evals.sh path            # evals/ 경로 출력
#
# 종료코드: 0 정상, 1 검증 실패(변경 감지), 2 사용법·환경 오류, 90 실행 중 evals 변경

set -u

SELF_DIR="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
ROOT="${HARNESS_ROOT:-$(cd "$SELF_DIR/.." 2>/dev/null && pwd)}"

while [ "$#" -gt 0 ]; do
  case "$1" in
    -r|--root) ROOT="${2:-}"; shift 2 ;;
    --) shift; break ;;
    *) break ;;
  esac
done

EVALS="$ROOT/evals"
MANIFEST="$ROOT/.evals.sha256"

have() { command -v "$1" >/dev/null 2>&1; }

hash_file() {
  if have shasum; then shasum -a 256 "$1" 2>/dev/null | cut -d' ' -f1
  elif have sha256sum; then sha256sum "$1" 2>/dev/null | cut -d' ' -f1
  elif have openssl; then openssl dgst -sha256 "$1" 2>/dev/null | sed 's/^.*= //'
  else echo "NO_HASH_TOOL"; fi
}

hash_all() {
  if [ ! -d "$EVALS" ]; then return 1; fi
  ( cd "$EVALS" || exit 1
    find . -type f 2>/dev/null | LC_ALL=C sort | while IFS= read -r f; do
      printf '%s  %s\n' "$(hash_file "$f")" "$f"
    done )
}

usage() {
  cat <<'USAGE'
guard_evals.sh — evals/ 잠금·무결성 검사

Usage: scripts/guard_evals.sh <command> [-r ROOT]

Commands:
  snapshot        현재 evals/ 상태를 .evals.sha256 에 기록
  lock            evals/ 쓰기 금지(+ 매니페스트)    ← 설치 후 1회
  unlock          잠금 해제 (사람이 승격 작업할 때만)
  status          잠금 여부 + 매니페스트 일치 여부
  verify          불일치면 종료코드 1 (CI/훅에서 사용)
  run -- CMD...   실행 전·후 검증, 실행 중 변경 감지 시 종료코드 90
  path            evals/ 경로 출력

Exit codes: 0 정상 · 1 검증 실패 · 2 환경/사용법 오류 · 90 실행 중 변경 감지
USAGE
}

cmd_path() { printf '%s\n' "$EVALS"; }

cmd_snapshot() {
  if [ ! -d "$EVALS" ]; then
    echo "guard: evals/ 가 없습니다 ($EVALS). 먼저 init_harness.sh 를 실행하세요." >&2
    return 2
  fi
  hash_all > "$MANIFEST" || return 2
  _n="$(grep -c . "$MANIFEST" 2>/dev/null || true)"
  case "${_n:-}" in ''|*[!0-9]*) _n=0 ;; esac
  echo "snapshot: ${_n}개 파일 해시 기록 → $MANIFEST"
  return 0
}

cmd_verify() {
  if [ ! -f "$MANIFEST" ]; then
    echo "guard: 매니페스트가 없습니다. 먼저 snapshot 을 실행하세요." >&2
    return 2
  fi
  _tmp="$(mktemp "${TMPDIR:-/tmp}/guard-evals.XXXXXX" 2>/dev/null)" || return 2
  hash_all > "$_tmp" 2>/dev/null
  if diff -q "$MANIFEST" "$_tmp" >/dev/null 2>&1; then
    rm -f "$_tmp"
    return 0
  fi
  echo "guard: ✗ evals/ 가 매니페스트와 다릅니다 — 누군가 채점표를 고쳤습니다." >&2
  diff -u "$MANIFEST" "$_tmp" 2>/dev/null | sed -n '1,40p' >&2
  rm -f "$_tmp"
  return 1
}

cmd_lock() {
  if [ ! -d "$EVALS" ]; then
    echo "guard: evals/ 가 없습니다 ($EVALS)." >&2
    return 2
  fi
  if [ ! -f "$MANIFEST" ]; then
    cmd_snapshot >/dev/null || return 2
  fi
  if ! chmod -R a-w "$EVALS" 2>/dev/null; then
    echo "guard: chmod 실패 (권한 확인)" >&2
    return 2
  fi
  echo "lock: evals/ 쓰기 금지 (a-w). 해제는 사람이 직접: guard_evals.sh unlock"
  return 0
}

cmd_unlock() {
  if [ ! -d "$EVALS" ]; then
    echo "guard: evals/ 가 없습니다 ($EVALS)." >&2
    return 2
  fi
  chmod -R u+w "$EVALS" 2>/dev/null || { echo "guard: chmod 실패" >&2; return 2; }
  echo "unlock: evals/ 쓰기 허용. 후보를 승격한 뒤에는 반드시 snapshot → lock."
  return 0
}

cmd_status() {
  _lock="unknown"
  if [ -d "$EVALS" ]; then
    if ( : > "$EVALS/.guard_write_probe" ) 2>/dev/null; then
      rm -f "$EVALS/.guard_write_probe" 2>/dev/null
      _lock="unlocked (쓰기 가능)"
    else
      _lock="locked (쓰기 차단)"
    fi
  else
    _lock="evals/ 없음"
  fi
  printf 'root       : %s\n' "$ROOT"
  printf 'evals      : %s\n' "$_lock"
  if [ -f "$MANIFEST" ]; then
    printf 'manifest   : %s\n' "$MANIFEST"
    if cmd_verify >/dev/null 2>&1; then
      printf 'integrity  : ok (매니페스트와 일치)\n'
      return 0
    else
      printf 'integrity  : DRIFT (매니페스트와 불일치)\n'
      return 1
    fi
  else
    printf 'manifest   : 없음 (snapshot 필요)\n'
    return 1
  fi
}

cmd_run() {
  case "${1:-}" in --) shift ;; esac   # `run -- CMD` 형태의 구분자 제거
  if [ "$#" -eq 0 ]; then
    echo "guard: run -- CMD... 형식으로 실행할 명령이 필요합니다." >&2
    return 2
  fi
  if ! cmd_verify >/dev/null 2>&1; then
    cmd_verify >&2
    echo "guard: 실행 전 evals/ 무결성 실패 → 실행 중단" >&2
    return 90
  fi
  "$@"
  _rc=$?
  if ! cmd_verify >/dev/null 2>&1; then
    cmd_verify >&2
    echo "guard: ✗ 실행 도중 evals/ 변경 감지 (명령 종료코드 ${_rc})" >&2
    return 90
  fi
  return $_rc
}

CMD="${1:-help}"
[ "$#" -gt 0 ] && shift

case "$CMD" in
  snapshot) cmd_snapshot ;;
  verify)   cmd_verify ;;
  lock)     cmd_lock ;;
  unlock)   cmd_unlock ;;
  status)   cmd_status ;;
  run)      cmd_run "$@" ;;
  path)     cmd_path ;;
  -h|--help|help) usage ;;
  *) echo "guard: 알 수 없는 명령: $CMD" >&2; usage >&2; exit 2 ;;
esac
