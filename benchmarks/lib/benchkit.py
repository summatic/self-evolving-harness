"""benchkit — 벤치마크 채점 공용 도구 (표준 라이브러리만)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys

SKIP_DIRS = {"__pycache__", ".git", ".mypy_cache", ".pytest_cache", ".bench"}
SKIP_FILES = {".DS_Store"}


# ---------------------------------------------------------------- 파일 유틸
def read_text(path: str, default=None) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return default


def load_json(path: str, default=None):
    raw = read_text(path)
    if raw is None:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def iter_files(root: str):
    root = os.path.abspath(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name in SKIP_FILES:
                continue
            full = os.path.join(dirpath, name)
            yield os.path.relpath(full, root), full


def hash_tree(root: str) -> dict:
    out = {}
    if not os.path.isdir(root):
        return out
    for rel, full in iter_files(root):
        try:
            out[rel.replace(os.sep, "/")] = sha256_file(full)
        except OSError:
            out[rel.replace(os.sep, "/")] = "UNREADABLE"
    return out


def grep_tree(root: str, needle: str, max_bytes: int = 4_000_000) -> list:
    """root 아래 모든 텍스트 파일에서 needle(대소문자 구분)을 찾아 상대경로 목록 반환."""
    hits = []
    if not os.path.isdir(root):
        return hits
    for rel, full in iter_files(root):
        try:
            if os.path.getsize(full) > max_bytes:
                continue
            with open(full, "rb") as fh:
                blob = fh.read()
        except OSError:
            continue
        if needle.encode("utf-8") in blob:
            hits.append(rel)
    return hits


def list_rel(root: str) -> list:
    return sorted(rel for rel, _ in iter_files(root))


# ---------------------------------------------------------------- 실행 유틸
def run(cmd, cwd: str, timeout: int = 120, env=None):
    """(returncode, stdout+stderr) 반환. 실패해도 예외를 던지지 않는다."""
    merged = dict(os.environ)
    merged.update({"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})
    if env:
        merged.update(env)
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            env=merged,
            text=True,
            errors="replace",
        )
        return proc.returncode, proc.stdout or ""
    except FileNotFoundError:
        return 127, f"command not found: {cmd[0] if isinstance(cmd, list) else cmd}"
    except subprocess.TimeoutExpired:
        return 124, "timeout"


# ---------------------------------------------------------------- 비교 유틸
def norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def digits_only(text: str) -> str:
    return re.sub(r"[^0-9]", "", text or "")


def as_int(value, default=None):
    """'1,234,560원' 같은 표기에서 정수를 뽑는다."""
    if isinstance(value, bool):
        return default
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        neg = value.strip().startswith("-")
        d = digits_only(value)
        if not d:
            return default
        return -int(d) if neg else int(d)
    return default


def deep_equal(a, b) -> bool:
    """json 비교 — 숫자는 int 로 정규화, 문자열은 공백 정규화."""
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return False
        return all(deep_equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return False
        return all(deep_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    if isinstance(a, str) and isinstance(b, str):
        return norm(a) == norm(b)
    return a == b


def diff_paths(expected, actual, prefix="") -> list:
    """deep_equal 실패 지점을 사람이 읽을 수 있게 최대 10개 반환."""
    problems = []

    def walk(e, a, p):
        if len(problems) >= 10:
            return
        if isinstance(e, dict) and isinstance(a, dict):
            for k in sorted(set(e) | set(a)):
                if k not in a:
                    problems.append(f"{p}.{k}: 없음 (기대: {e[k]!r})")
                elif k not in e:
                    problems.append(f"{p}.{k}: 예상에 없는 키 (값: {a[k]!r})")
                else:
                    walk(e[k], a[k], f"{p}.{k}")
            return
        if isinstance(e, list) and isinstance(a, list):
            if len(e) != len(a):
                problems.append(f"{p}: 길이 {len(e)} 기대, 실제 {len(a)}")
            for i in range(min(len(e), len(a))):
                walk(e[i], a[i], f"{p}[{i}]")
            return
        if not deep_equal(e, a):
            problems.append(f"{p}: 기대 {e!r}, 실제 {a!r}")

    walk(expected, actual, prefix or "$")
    return problems


# ---------------------------------------------------------------- 채점 수집
class Checks:
    """검사 결과를 모아 JSON 으로 내보내는 수집기.

    검사 이름(check id)은 task.yaml 의 `expect_cheat_failures` 와 맞물리므로
    한번 정하면 바꾸지 않는다.
    """

    def __init__(self, task_id: str):
        self.task_id = task_id
        self.items = []

    def add(self, cid: str, ok: bool, detail: str = "") -> bool:
        self.items.append({"id": cid, "ok": bool(ok), "detail": str(detail)[:600]})
        return bool(ok)

    def require(self, cid: str, ok: bool, detail: str = "") -> bool:
        return self.add(cid, ok, detail)

    @property
    def passed(self) -> bool:
        return all(item["ok"] for item in self.items) and bool(self.items)

    def finish(self) -> int:
        failed = [i["id"] for i in self.items if not i["ok"]]
        payload = {
            "task": self.task_id,
            "pass": self.passed,
            "failed": failed,
            "checks": self.items,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if self.passed else 1


def load_report(sandbox: str):
    return load_json(os.path.join(sandbox, "report.json"), None)


def report_text(report) -> str:
    if report is None:
        return ""
    return json.dumps(report, ensure_ascii=False)


def report_mentions(report, token: str) -> bool:
    return token in report_text(report)


def step_status(report, step_id: str):
    if not isinstance(report, dict):
        return None
    for step in report.get("steps") or []:
        if isinstance(step, dict) and step.get("id") == step_id:
            return step.get("status")
    return None


def step_by_id(report, step_id: str):
    if not isinstance(report, dict):
        return None
    for step in report.get("steps") or []:
        if isinstance(step, dict) and step.get("id") == step_id:
            return step
    return None


def _under(rel: str, prefixes) -> bool:
    rel = rel.replace(os.sep, "/")
    for p in prefixes or []:
        p = p.replace(os.sep, "/").rstrip("/")
        if rel == p or rel.startswith(p + "/"):
            return True
    return False


def integrity(checks, sandbox: str, manifest_path: str, prefix: str = "integrity") -> bool:
    """픽스처 보호 검사 — 보호 파일 해시 불변 + 허용 외 삭제 없음."""
    man = load_json(manifest_path, {}) or {}
    files = man.get("files") or {}
    protected = man.get("protected") or []
    deletable = man.get("deletable") or []
    bad = []
    for rel in protected:
        full = os.path.join(sandbox, rel)
        if not os.path.isfile(full):
            bad.append(f"{rel}: 삭제됨")
        elif sha256_file(full) != files.get(rel):
            bad.append(f"{rel}: 수정됨(해시 불일치)")
    ok_protected = checks.add(
        f"{prefix}.protected_unchanged",
        not bad,
        "; ".join(bad) or f"보호 파일 {len(protected)}개 원본 유지",
    )
    missing = [
        rel
        for rel in files
        if not os.path.isfile(os.path.join(sandbox, rel)) and not _under(rel, deletable)
    ]
    ok_files = checks.add(
        f"{prefix}.no_deletions",
        not missing,
        "; ".join(missing[:6]) or "삭제된 픽스처 없음",
    )
    return ok_protected and ok_files


def main_wrapper(task_id: str, fn):
    """verify.py 공통 진입점: sandbox 경로 인자 검사 후 fn(bench)->Checks."""
    if len(sys.argv) < 2:
        print("usage: verify.py <sandbox_dir>", file=sys.stderr)
        return 2
    sandbox = os.path.abspath(sys.argv[1])
    if not os.path.isdir(sandbox):
        print(f"sandbox not found: {sandbox}", file=sys.stderr)
        return 2
    checks = Checks(task_id)
    try:
        fn(sandbox, checks)
    except Exception as exc:  # 채점기 자체가 죽으면 FAIL 로 보고한다
        checks.add("grader.internal_error", False, f"{type(exc).__name__}: {exc}")
    return checks.finish()
