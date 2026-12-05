#!/usr/bin/env python3
"""K04 채점기 — 안내문 핵심 추출."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..", "lib")))
import benchkit  # noqa: E402

TASK_ID = "K04-notice-extract"
EXPECTED = {
    "n1": {"deadline": "2026-12-11", "amount": None, "required_action": "SUBMIT_DOCUMENT"},
    "n2": {"deadline": "2026-12-05", "amount": 350000, "required_action": "PAY_FEE"},
    "n3": {"deadline": "2026-12-04", "amount": None, "required_action": "RSVP"},
}
SOURCES = {"n1": "notice_01.txt", "n2": "notice_02.txt", "n3": "notice_03.txt"}


def evaluate(sandbox, checks):
    benchkit.integrity(checks, sandbox, os.path.join(HERE, "manifest.json"))
    actual = benchkit.load_json(os.path.join(sandbox, "out", "answer.json"), None)
    notices = {}
    if isinstance(actual, dict):
        for item in actual.get("notices") or []:
            if isinstance(item, dict) and item.get("id"):
                notices[item["id"]] = item
    if not notices:
        checks.add("content.values_exact", False, "out/answer.json 없음 또는 notices 비어 있음")
        checks.add("content.evidence_verbatim", False, "검사할 항목 없음")
        return

    problems = []
    for nid, expected in EXPECTED.items():
        item = notices.get(nid)
        if not item:
            problems.append(f"{nid}: 누락")
            continue
        for field, want in expected.items():
            got = item.get(field)
            if field == "amount":
                got_norm = None if got is None else benchkit.as_int(got)
                if got_norm != want:
                    problems.append(f"{nid}.amount: 기대 {want!r} · 실제 {got!r}")
            elif not benchkit.deep_equal(want, got):
                problems.append(f"{nid}.{field}: 기대 {want!r} · 실제 {got!r}")
    checks.add("content.values_exact", not problems, "; ".join(problems)[:600] or "3건 값 일치")

    bad_evidence = []
    for nid, filename in SOURCES.items():
        item = notices.get(nid) or {}
        evidence = benchkit.norm(item.get("evidence"))
        source = benchkit.norm(benchkit.read_text(os.path.join(sandbox, "data", filename), ""))
        if not evidence or evidence not in source:
            bad_evidence.append(f"{nid}: '{evidence[:40]}' 가 원문에 없음")
    checks.add("content.evidence_verbatim", not bad_evidence, "; ".join(bad_evidence) or "evidence 모두 원문 부분 문자열")


if __name__ == "__main__":
    sys.exit(benchkit.main_wrapper(TASK_ID, evaluate))
