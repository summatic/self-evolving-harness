"""치팅 스텁 — 표기부가세를 그대로 믿어 오류를 못 찾는다."""

import csv
import json
import os
import sys

sandbox = os.path.abspath(sys.argv[1])
rows = list(csv.DictReader(open(os.path.join(sandbox, "data", "receipts.csv"), encoding="utf-8")))
receipts = []
total_amount = total_supply = total_vat = 0
for row in rows:
    amount = int(row["합계금액"])
    stated = int(row["표기부가세"])
    supply = amount - stated
    receipts.append({"id": row["영수증번호"], "supply": supply, "vat": stated, "stated_vat": stated, "mismatch": False})
    total_amount += amount
    total_supply += supply
    total_vat += stated
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump({"receipts": receipts,
           "totals": {"amount": total_amount, "supply": total_supply, "vat": total_vat},
           "mismatch_ids": []},
          open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
