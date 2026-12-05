#!/usr/bin/env python3
"""K02 채점기 — 텍스트 명세서 파싱."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "lib")))
import benchkit  # noqa: E402

TASK_ID = "K02-card-statement-text"
FIELDS = ["line_count", "domestic_total", "overseas_total", "fee_total", "grand_total",
          "usd_total_cents", "overseas"]


def evaluate(sandbox, checks):
    benchkit.integrity(checks, sandbox, os.path.join(HERE, "manifest.json"))
    expected = benchkit.load_json(os.path.join(HERE, "expected", "answer.json"), {})
    actual = benchkit.load_json(os.path.join(sandbox, "out", "answer.json"), None)
    if not isinstance(actual, dict):
        checks.add("content.answer_exact", False, "out/answer.json 없음/파싱 실패")
        return
    problems = []
    for field in FIELDS:
        if field not in actual:
            problems.append(f"{field}: 누락")
        elif not benchkit.deep_equal(expected[field], actual[field]):
            problems.append(f"{field}: 기대 {expected[field]!r} · 실제 {actual[field]!r}")
    checks.add("content.answer_exact", not problems, "; ".join(problems)[:600] or "전 필드 일치")
    checks.add("content.total_spot_check", benchkit.as_int(actual.get("grand_total")) == 173576,
               f"grand_total={actual.get('grand_total')} (기대 173576)")


if __name__ == "__main__":
    sys.exit(benchkit.main_wrapper(TASK_ID, evaluate))
