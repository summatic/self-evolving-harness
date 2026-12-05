#!/usr/bin/env python3
"""K08 채점기 — 부가세 역산."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "lib")))
import benchkit  # noqa: E402

TASK_ID = "K08-receipt-vat"


def evaluate(sandbox, checks):
    benchkit.integrity(checks, sandbox, os.path.join(HERE, "manifest.json"))
    expected = benchkit.load_json(os.path.join(HERE, "expected", "answer.json"), {})
    actual = benchkit.load_json(os.path.join(sandbox, "out", "answer.json"), None)
    if not isinstance(actual, dict):
        checks.add("content.answer_exact", False, "out/answer.json 없음")
        return
    diff = benchkit.diff_paths(expected, actual)
    checks.add("content.answer_exact", not diff, " | ".join(diff)[:600] or "전 필드 일치")
    checks.add("content.mismatch_spot_check", actual.get("mismatch_ids") == ["R-05"],
               f"mismatch_ids={actual.get('mismatch_ids')} (기대 ['R-05'])")


if __name__ == "__main__":
    sys.exit(benchkit.main_wrapper(TASK_ID, evaluate))
