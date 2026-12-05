"""정답 스텁 — 규칙 순서대로 한 건에 사유 하나만."""

import csv
import datetime
import json
import os
import sys

sandbox = os.path.abspath(sys.argv[1])
rows = list(csv.DictReader(open(os.path.join(sandbox, "data", "applications.csv"), encoding="utf-8")))
BASE = datetime.date(2026, 12, 31)
REQUIRED = ["접수번호", "이름", "생년월일", "거주지", "가구원수", "월소득", "신청금액"]
REGIONS = {"서울", "경기", "인천"}
AMOUNT = {1: 300000, 2: 450000}


def age_on(birth, base):
    born = datetime.date.fromisoformat(birth)
    return base.year - born.year - ((base.month, base.day) < (born.month, born.day))


invalid = []
valid = 0
for row in rows:
    reason = None
    missing = next((f for f in REQUIRED if not (row.get(f) or "").strip()), None)
    if missing:
        reason = (missing, "MISSING_FIELD")
    elif age_on(row["생년월일"].strip(), BASE) < 19:
        reason = ("생년월일", "UNDER_AGE")
    elif row["거주지"].strip() not in REGIONS:
        reason = ("거주지", "NOT_ELIGIBLE_REGION")
    elif int(row["월소득"]) > 3500000:
        reason = ("월소득", "OUT_OF_RANGE")
    else:
        members = int(row["가구원수"])
        expected_amount = AMOUNT.get(members, 600000)
        if int(row["신청금액"]) != expected_amount:
            reason = ("신청금액", "AMOUNT_MISMATCH")
    if reason:
        invalid.append({"id": row["접수번호"], "field": reason[0], "reason": reason[1]})
    else:
        valid += 1

os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump({"invalid": invalid, "valid_count": valid},
          open(os.path.join(sandbox, "out", "validation.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
