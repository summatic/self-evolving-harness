#!/usr/bin/env python3
"""K07 채점기 — 할부 수수료 계산."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "lib")))
import benchkit  # noqa: E402

TASK_ID = "K07-installment-fee"


def evaluate(sandbox, checks):
    benchkit.integrity(checks, sandbox, os.path.join(HERE, "manifest.json"))
    expected = benchkit.load_json(os.path.join(HERE, "expected", "answer.json"), {})
    actual = benchkit.load_json(os.path.join(sandbox, "out", "answer.json"), None)
    if not isinstance(actual, dict):
        checks.add("content.answer_exact", False, "out/answer.json 없음")
        return
    diff = benchkit.diff_paths(expected, actual)
    checks.add("content.answer_exact", not diff, " | ".join(diff)[:600] or "전 필드 일치")
    checks.add("content.total_fee_spot_check", benchkit.as_int(actual.get("total_fee")) == 62575,
               f"total_fee={actual.get('total_fee')} (기대 62575)")


if __name__ == "__main__":
    sys.exit(benchkit.main_wrapper(TASK_ID, evaluate))
