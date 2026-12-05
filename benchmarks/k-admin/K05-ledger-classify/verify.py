#!/usr/bin/env python3
"""K05 채점기 — 가계부 분류·이상치."""

import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "lib")))
import benchkit  # noqa: E402

TASK_ID = "K05-ledger-classify"


def evaluate(sandbox, checks):
    benchkit.integrity(checks, sandbox, os.path.join(HERE, "manifest.json"))

    expected_rows = list(csv.reader(open(os.path.join(HERE, "expected", "classified.csv"), encoding="utf-8")))
    path = os.path.join(sandbox, "out", "classified.csv")
    actual_rows = list(csv.reader(open(path, encoding="utf-8"))) if os.path.isfile(path) else []
    problems = []
    if len(actual_rows) != len(expected_rows):
        problems.append(f"행 수 {len(expected_rows)} 기대, 실제 {len(actual_rows)}")
    for i, (exp, act) in enumerate(zip(expected_rows, actual_rows)):
        if [c.strip() for c in exp] != [c.strip() for c in act]:
            problems.append(f"{i + 1}행: 기대 {exp} · 실제 {act}")
        if len(problems) >= 6:
            break
    checks.add("content.csv_rows_exact", not problems, "; ".join(problems)[:600] or "22행 일치")

    expected_summary = benchkit.load_json(os.path.join(HERE, "expected", "summary.json"), {})
    actual_summary = benchkit.load_json(os.path.join(sandbox, "out", "summary.json"), None)
    if not isinstance(actual_summary, dict):
        checks.add("content.summary_exact", False, "out/summary.json 없음")
        return
    diff = benchkit.diff_paths(expected_summary, actual_summary)
    checks.add("content.summary_exact", not diff, " | ".join(diff)[:600] or "요약 일치")


if __name__ == "__main__":
    sys.exit(benchkit.main_wrapper(TASK_ID, evaluate))
