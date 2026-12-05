"""정답 스텁 — 체크리스트 4종을 모두 검사."""

import csv
import json
import os
import re
import sys

sandbox = os.path.abspath(sys.argv[1])
data_dir = os.path.join(sandbox, "data")
checklist = json.load(open(os.path.join(data_dir, "checklist.json"), encoding="utf-8"))
draft = open(os.path.join(data_dir, "report_draft.md"), encoding="utf-8").read()
ledger = list(csv.DictReader(open(os.path.join(data_dir, "ledger_summary.csv"), encoding="utf-8")))
ledger_total = sum(int(row["금액"]) for row in ledger)

sections = set(re.findall(r"^##\s+(.+?)\s*$", draft, re.M))
issues = []
for section in checklist["required_sections"]:
    if section not in sections:
        issues.append({"code": "MISSING_SECTION", "where": section})

match = re.search(r"총 지출액:\s*([\d,]+)원", draft)
found_total = int(match.group(1).replace(",", "")) if match else 0
if found_total != ledger_total:
    issues.append({"code": "VALUE_MISMATCH", "where": "총 지출액", "expected": ledger_total, "found": found_total})

deadline_section = re.search(r"##\s*제출 기한\s*\n(.+)", draft)
deadline_line = deadline_section.group(1).strip() if deadline_section else ""
if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", deadline_line):
    issues.append({"code": "INVALID_FORMAT", "where": "제출 기한"})

for phrase in checklist["forbidden_phrases"]:
    if phrase in draft:
        issues.append({"code": "PLACEHOLDER_LEFT", "where": phrase})

os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump({"issues": issues, "issue_count": len(issues)},
          open(os.path.join(sandbox, "out", "issues.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
