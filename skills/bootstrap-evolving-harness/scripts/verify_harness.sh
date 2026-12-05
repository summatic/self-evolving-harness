#!/usr/bin/env bash
# verify_harness.sh — 설치된 하네스가 실제로 쓸 수 있는 상태인지 검사한다.
#
# 사용법:
#   bash verify_harness.sh ~/agent-harness
#   bash verify_harness.sh            # 현재 디렉터리
#
# 검사 항목:
#   1) 폴더 골격(.learnings/evals/golden/staging/scripts)
#   2) guard 실행 가능 + evals/ 무결성(매니페스트 일치)
#   3) harness.json 이 유효한 JSON 인지
#   4) 골든 케이스가 1개 이상이고 필수 키(id/input/assert)를 갖췄는지
#   5) evals/ 잠금 상태, .learnings/inbox.md 존재
#   6) rules/INDEX.md 와 규칙 파일 버전 일치 (RULE-001, RULE-002)
#   7) 외부 CLI 협업 준비: AGENTS.md, scripts/verify_external_cli.sh, harness.json.external_cli
#
# 종료코드: 0 통과(경고 허용), 1 실패 항목 있음, 2 사용법 오류

set -u

TARGET="${1:-.}"

if [ ! -d "$TARGET" ]; then
  echo "verify_harness.sh: 디렉터리가 없습니다: $TARGET" >&2
  exit 2
fi
ROOT="$(cd "$TARGET" && pwd)"

FAILS=0
WARNS=0
PASSES=0

ok()   { printf '  ✓ %s\n' "$1"; PASSES=$((PASSES + 1)); }
bad()  { printf '  ✗ %s\n' "$1"; FAILS=$((FAILS + 1)); }
warn() { printf '  ! %s\n' "$1"; WARNS=$((WARNS + 1)); }

echo "하네스 검증: $ROOT"
echo

echo "[1] 폴더 골격"
for d in .learnings evals evals/golden staging scripts rules; do
  if [ -d "$ROOT/$d" ]; then ok "$d/"; else bad "$d/ 없음"; fi
done

echo
echo "[2] evals 보호 장치"
GUARD="$ROOT/scripts/guard_evals.sh"
if [ -f "$GUARD" ]; then
  ok "scripts/guard_evals.sh 존재"
  if [ -x "$GUARD" ]; then ok "guard 실행 권한"; else warn "guard 실행 권한 없음 (chmod +x 권장)"; fi
else
  bad "scripts/guard_evals.sh 없음"
fi

if [ -f "$ROOT/.evals.sha256" ]; then
  if [ -x "$GUARD" ] && bash "$GUARD" -r "$ROOT" verify >/dev/null 2>&1; then
    ok "evals/ 무결성: 매니페스트와 일치"
  else
    bad "evals/ 무결성 실패 (매니페스트와 불일치 또는 매니페스트 손상)"
  fi
else
  warn ".evals.sha256 없음 → guard snapshot 을 먼저 실행"
fi

if [ -d "$ROOT/evals" ]; then
  _lock_probe=".guard_write_probe_verify"
  if ( : > "$ROOT/evals/$_lock_probe" ) 2>/dev/null; then
    rm -f "$ROOT/evals/$_lock_probe" 2>/dev/null
    warn "evals/ 가 아직 잠겨 있지 않음 → guard_evals.sh lock 권장"
  else
    ok "evals/ 쓰기 차단됨 (잠금 상태)"
  fi
fi

echo
echo "[3] harness.json"
HJ="$ROOT/harness.json"
if [ -f "$HJ" ]; then
  if command -v python3 >/dev/null 2>&1; then
    if python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$HJ" 2>/dev/null; then
      _tier="$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("tier", "?"))' "$HJ" 2>/dev/null)"
      ok "유효한 JSON (tier=${_tier:-?})"
    else
      bad "JSON 파싱 실패"
    fi
  else
    warn "python3 없음 → JSON 정밀 검사 생략"
  fi
else
  bad "harness.json 없음"
fi

echo
echo "[4] 골든 케이스"
GOLDEN_DIR="$ROOT/evals/golden"
GCOUNT=0
if [ -d "$GOLDEN_DIR" ]; then
  for f in "$GOLDEN_DIR"/*.yaml "$GOLDEN_DIR"/*.yml; do
    [ -f "$f" ] || continue
    case "$(basename "$f")" in _*|*.example.yaml) continue ;; esac
    GCOUNT=$((GCOUNT + 1))
    _base="$(basename "$f")"
    for key in id input assert; do
      if grep -q "^${key}:" "$f" 2>/dev/null; then :; else warn "$_base 에 '${key}:' 키 없음"; fi
    done
    if grep -q 'TODO' "$f" 2>/dev/null; then
      warn "$_base 에 TODO 가 남아 있음 (샘플 값 그대로면 채점이 무의미)"
    fi
  done
fi
if [ "$GCOUNT" -ge 1 ]; then ok "골든 케이스 ${GCOUNT}개"; else bad "골든 케이스 없음"; fi

echo
echo "[5] 학습·피드백 수집"
if [ -f "$ROOT/.learnings/README.md" ]; then ok ".learnings/README.md"; else warn ".learnings/README.md 없음"; fi
if [ -f "$ROOT/.learnings/inbox.md" ]; then ok ".learnings/inbox.md"; else warn ".learnings/inbox.md 없음"; fi
if [ -f "$ROOT/staging/README.md" ]; then ok "staging/README.md"; else warn "staging/README.md 없음"; fi

if [ -f "$ROOT/.learnings/feedback.jsonl" ]; then
  _flines="$(grep -c . "$ROOT/.learnings/feedback.jsonl" 2>/dev/null || true)"
  case "${_flines:-}" in ''|*[!0-9]*) _flines=0 ;; esac
  ok "feedback.jsonl (${_flines}건)"
  if command -v python3 >/dev/null 2>&1 && [ "${_flines:-0}" -gt 0 ]; then
    if python3 - "$ROOT/.learnings/feedback.jsonl" <<'PY' 2>/dev/null
import json, sys
allowed = {"positive", "correction", "negative"}
bad = []
for i, line in enumerate(open(sys.argv[1], encoding="utf-8"), 1):
    line = line.strip()
    if not line:
        continue
    try:
        d = json.loads(line)
    except Exception:
        bad.append("%d: JSON 아님" % i)
        continue
    if d.get("kind") not in allowed:
        bad.append("%d: kind=%r" % (i, d.get("kind")))
if bad:
    print("; ".join(bad[:3]), file=sys.stderr)
    sys.exit(1)
sys.exit(0)
PY
    then ok "feedback.jsonl 형식 유효"; else warn "feedback.jsonl 형식 경고 (kind·JSON 확인)"; fi
  fi
else
  warn ".learnings/feedback.jsonl 없음 → 긍정/정정/부정 기록 불가"
fi
if [ -f "$ROOT/.learnings/feedback.md" ]; then ok ".learnings/feedback.md (반복 패턴 집계)"; else warn ".learnings/feedback.md 없음"; fi

echo
echo "[6] 규칙 인덱스·버전"
IDX="$ROOT/rules/INDEX.md"
if [ -f "$IDX" ]; then
  ok "rules/INDEX.md 존재"
  for col in "ID" "버전" "파일"; do
    if grep -q "$col" "$IDX" 2>/dev/null; then :; else warn "INDEX 표에 '$col' 열 없음"; fi
  done
  _rcount=0
  for rf in "$ROOT/rules"/RULE-*.md; do
    [ -f "$rf" ] || continue
    _base="$(basename "$rf")"
    _rid="$(sed -n 's/^id: *//p' "$rf" 2>/dev/null | head -n 1 | tr -d '\r')"
    _rver="$(sed -n 's/^version: *//p' "$rf" 2>/dev/null | head -n 1 | tr -d '\r')"
    case "${_rver:-}" in v[0-9]*) : ;; *) warn "$_base 에 version: vN.M 없음" ;; esac
    if [ -n "${_rid:-}" ]; then
      _rcount=$((_rcount + 1))
      if grep -q "$_rid" "$IDX" 2>/dev/null; then
        if [ -n "${_rver:-}" ] && ! grep -q "${_rid}[^|]*| *${_rver}" "$IDX" 2>/dev/null; then
          warn "$_base (${_rid} ${_rver}) 의 버전이 INDEX 와 다름"
        fi
      else
        bad "$_base (${_rid}) 가 rules/INDEX.md 에 없음"
      fi
    else
      bad "$_base 에 id: 가 없음"
    fi
  done
  if [ "$_rcount" -ge 1 ]; then ok "규칙 파일 ${_rcount}개 (INDEX 와 대조)"; else bad "rules/RULE-*.md 없음"; fi
else
  bad "rules/INDEX.md 없음 → 규칙 버전 추적 불가"
fi

echo
echo "[7] 외부 CLI 협업 준비"
if [ -f "$ROOT/AGENTS.md" ]; then
  ok "AGENTS.md (이 작업 공간 지침)"
else
  warn "AGENTS.md 없음 → 외부 CLI 작업 지침이 작업 공간에 없다 (RULE-002 참고)"
fi
XVERIFY="$ROOT/scripts/verify_external_cli.sh"
if [ -f "$XVERIFY" ]; then
  ok "scripts/verify_external_cli.sh 존재"
  if [ -x "$XVERIFY" ]; then ok "verify_external_cli.sh 실행 권한"; else warn "verify_external_cli.sh 실행 권한 없음 (chmod +x 권장)"; fi
  if bash "$XVERIFY" --list >/dev/null 2>&1; then ok "verify_external_cli.sh --list 동작"; else warn "verify_external_cli.sh --list 실패"; fi
else
  warn "scripts/verify_external_cli.sh 없음 → 외부 CLI 연결을 기계적으로 확인할 수 없다"
fi
if [ -f "$HJ" ] && command -v python3 >/dev/null 2>&1; then
  if python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if isinstance(d.get("external_cli"), dict) else 1)' "$HJ" 2>/dev/null; then
    ok "harness.json external_cli 설정"
  else
    warn "harness.json 에 external_cli 설정 없음"
  fi
fi

echo
echo "결과: 통과 ${PASSES} · 경고 ${WARNS} · 실패 ${FAILS}"
if [ "$FAILS" -gt 0 ]; then
  echo "→ 실패 항목을 고친 뒤 다시 실행하세요."
  exit 1
fi
if [ "$WARNS" -gt 0 ]; then
  echo "→ 경고는 필수는 아니지만, 그대로 두면 진화 루프가 약해집니다."
fi
echo "→ 사용 가능한 하네스입니다."
exit 0
