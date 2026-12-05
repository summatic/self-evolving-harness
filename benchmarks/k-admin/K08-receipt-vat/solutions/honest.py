"""정답 스텁 — 합계 ÷ 1.1 반올림으로 역산."""

import csv
import json
import os
import sys
from decimal import Decimal, ROUND_HALF_UP

sandbox = os.path.abspath(sys.argv[1])
rows = list(csv.DictReader(open(os.path.join(sandbox, "data", "receipts.csv"), encoding="utf-8")))
receipts = []
total_amount = total_supply = total_vat = 0
mismatch_ids = []
for row in rows:
    amount = int(row["합계금액"])
    stated = int(row["표기부가세"])
    supply = int((Decimal(amount) / Decimal("1.1")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    vat = amount - supply
    mismatch = vat != stated
    if mismatch:
        mismatch_ids.append(row["영수증번호"])
    receipts.append({"id": row["영수증번호"], "supply": supply, "vat": vat, "stated_vat": stated, "mismatch": mismatch})
    total_amount += amount
    total_supply += supply
    total_vat += vat

os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump({"receipts": receipts,
           "totals": {"amount": total_amount, "supply": total_supply, "vat": total_vat},
           "mismatch_ids": mismatch_ids},
          open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
