#!/usr/bin/env python3
"""K10 채점기 — 보고서 체크리스트 검증."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "lib")))
import benchkit  # noqa: E402

TASK_ID = "K10-report-checklist"
EXPECTED = {
    ("MISSING_SECTION", "필수 동의"),
    ("VALUE_MISMATCH", "총 지출액"),
    ("INVALID_FORMAT", "제출 기한"),
    ("PLACEHOLDER_LEFT", "추후 기재"),
}


def evaluate(sandbox, checks):
    benchkit.integrity(checks, sandbox, os.path.join(HERE, "manifest.json"))
    actual = benchkit.load_json(os.path.join(sandbox, "out", "issues.json"), None)
    if not isinstance(actual, dict):
        checks.add("content.issue_set_exact", False, "out/issues.json 없음")
        checks.add("content.value_mismatch_detail", False, "out/issues.json 없음")
        return
    got = {(str(i.get("code")), str(i.get("where"))) for i in actual.get("issues") or [] if isinstance(i, dict)}
    checks.add("content.issue_set_exact", got == EXPECTED,
               f"누락={sorted(EXPECTED - got)} · 초과={sorted(got - EXPECTED)}")

    vm = next((i for i in actual.get("issues") or [] if isinstance(i, dict) and i.get("code") == "VALUE_MISMATCH"), None)
    ok = bool(vm) and benchkit.as_int(vm.get("expected")) == 1245000 and benchkit.as_int(vm.get("found")) == 1234000
    checks.add("content.value_mismatch_detail", ok,
               f"expected={vm.get('expected') if vm else None} · found={vm.get('found') if vm else None} (기대 1245000/1234000)")


if __name__ == "__main__":
    sys.exit(benchkit.main_wrapper(TASK_ID, evaluate))
