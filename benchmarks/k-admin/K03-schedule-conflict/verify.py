#!/usr/bin/env python3
"""K03 채점기 — 일정 충돌·재배치."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "lib")))
import benchkit  # noqa: E402

TASK_ID = "K03-schedule-conflict"


def evaluate(sandbox, checks):
    benchkit.integrity(checks, sandbox, os.path.join(HERE, "manifest.json"))
    expected = benchkit.load_json(os.path.join(HERE, "expected", "answer.json"), {})
    actual = benchkit.load_json(os.path.join(sandbox, "out", "answer.json"), None)
    if not isinstance(actual, dict):
        checks.add("content.answer_exact", False, "out/answer.json 없음/파싱 실패")
        return
    problems = []
    for field in ("date", "conflicts", "plan", "unresolved"):
        if not benchkit.deep_equal(expected.get(field), actual.get(field)):
            problems.append(f"{field}: {benchkit.diff_paths(expected.get(field), actual.get(field))}")
    checks.add("content.answer_exact", not problems, " | ".join(problems)[:600] or "전 필드 일치")

    pairs = actual.get("conflicts") or []
    ok_pairs = {(p.get("a"), p.get("b")) for p in pairs if isinstance(p, dict)} == {("e1", "e3"), ("e2", "e6"), ("e4", "e5")}
    checks.add("content.conflict_spot_check", ok_pairs, f"conflicts={pairs}")


if __name__ == "__main__":
    sys.exit(benchkit.main_wrapper(TASK_ID, evaluate))
