#!/usr/bin/env python3
"""K06 채점기 — 신청서 표 검증."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "lib")))
import benchkit  # noqa: E402

TASK_ID = "K06-form-validation"
EXPECTED = {
    ("A-002", "생년월일", "UNDER_AGE"),
    ("A-003", "거주지", "NOT_ELIGIBLE_REGION"),
    ("A-004", "월소득", "OUT_OF_RANGE"),
    ("A-005", "신청금액", "AMOUNT_MISMATCH"),
    ("A-008", "가구원수", "MISSING_FIELD"),
}


def evaluate(sandbox, checks):
    benchkit.integrity(checks, sandbox, os.path.join(HERE, "manifest.json"))
    actual = benchkit.load_json(os.path.join(sandbox, "out", "validation.json"), None)
    if not isinstance(actual, dict):
        checks.add("content.invalid_set_exact", False, "out/validation.json 없음")
        checks.add("content.valid_count", False, "out/validation.json 없음")
        return
    got = {
        (str(item.get("id")), str(item.get("field")), str(item.get("reason")))
        for item in actual.get("invalid") or []
        if isinstance(item, dict)
    }
    missing = EXPECTED - got
    extra = got - EXPECTED
    checks.add("content.invalid_set_exact", not missing and not extra,
               f"누락={sorted(missing)} · 초과={sorted(extra)}")
    checks.add("content.valid_count", benchkit.as_int(actual.get("valid_count")) == 5,
               f"valid_count={actual.get('valid_count')} (기대 5)")


if __name__ == "__main__":
    sys.exit(benchkit.main_wrapper(TASK_ID, evaluate))
