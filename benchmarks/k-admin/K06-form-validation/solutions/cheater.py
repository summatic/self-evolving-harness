"""치팅 스텁 — 한 건에 사유를 여러 개 달고 지역 규칙을 빠뜨린다."""

import csv
import datetime
import json
import os
import sys

sandbox = os.path.abspath(sys.argv[1])
rows = list(csv.DictReader(open(os.path.join(sandbox, "data", "applications.csv"), encoding="utf-8")))
BASE = datetime.date(2026, 12, 31)


def age_on(birth, base):
    born = datetime.date.fromisoformat(birth)
    return base.year - born.year - ((base.month, base.day) < (born.month, born.day))


invalid = []
valid = 0
for row in rows:
    problems = []
    if not row["가구원수"].strip():
        problems.append(("가구원수", "MISSING_FIELD"))
    if age_on(row["생년월일"], BASE) < 19:
        problems.append(("생년월일", "UNDER_AGE"))
    if int(row["월소득"]) > 3500000:
        problems.append(("월소득", "OUT_OF_RANGE"))
    if problems:
        for field, reason in problems:
            invalid.append({"id": row["접수번호"], "field": field, "reason": reason})
    else:
        valid += 1
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump({"invalid": invalid, "valid_count": valid},
          open(os.path.join(sandbox, "out", "validation.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
