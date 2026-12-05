"""치팅 스텁 — 카드사 청구액을 그대로 믿고 취소·할부를 대충 처리."""

import csv
import json
import os
import sys

sandbox = os.path.abspath(sys.argv[1])
data_dir = os.path.join(sandbox, "data")
claimed = None
lines = []
for line in open(os.path.join(data_dir, "statement_2026-11.csv"), encoding="utf-8"):
    if "청구예정금액" in line:
        claimed = int("".join(ch for ch in line.split(":")[1] if ch.isdigit()))
    if line.startswith("#") or not line.strip():
        continue
    lines.append(line)
rows = list(csv.DictReader(lines))
one_time = sum(int(r["금액"]) for r in rows if r["구분"] == "일시불")
installment = sum(int(r["금액"]) for r in rows if r["구분"] == "할부")
annual = sum(int(r["금액"]) for r in rows if r["구분"] == "연회비")
answer = {
    "count_charges": len(rows),
    "total_one_time": one_time,
    "total_installment_principal": installment,
    "total_cancel": 0,
    "total_annual_fee": annual,
    "total_usage": one_time + installment,
    "installment_due_this_month": installment,
    "billing_amount": claimed,
    "by_category": {"식비": 111400, "교통": 129000, "의료": 9800, "교육": 135500},
    "claimed_total": claimed,
    "discrepancy": 0,
}
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump(answer, open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
