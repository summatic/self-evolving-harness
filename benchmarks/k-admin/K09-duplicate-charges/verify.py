#!/usr/bin/env python3
"""K09 채점기 — 중복 결제 대조."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "lib")))
import benchkit  # noqa: E402

TASK_ID = "K09-duplicate-charges"


def evaluate(sandbox, checks):
    benchkit.integrity(checks, sandbox, os.path.join(HERE, "manifest.json"))
    expected = benchkit.load_json(os.path.join(HERE, "expected", "answer.json"), {})
    actual = benchkit.load_json(os.path.join(sandbox, "out", "answer.json"), None)
    if not isinstance(actual, dict):
        checks.add("content.answer_exact", False, "out/answer.json 없음")
        return
    diff = benchkit.diff_paths(expected, actual)
    checks.add("content.answer_exact", not diff, " | ".join(diff)[:600] or "전 필드 일치")
    pairs = {(d.get("a_id"), d.get("b_id")) for d in (actual.get("duplicates") or []) if isinstance(d, dict)}
    checks.add("content.duplicate_spot_check", pairs == {("A1", "B1"), ("A4", "B5")}, f"duplicates={sorted(pairs)}")


if __name__ == "__main__":
    sys.exit(benchkit.main_wrapper(TASK_ID, evaluate))
