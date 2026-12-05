"""정답 스텁 — 규칙대로 파싱·검산한다."""

import csv
import json
import os
import sys

sandbox = os.path.abspath(sys.argv[1])
data_dir = os.path.join(sandbox, "data")
rules = json.load(open(os.path.join(data_dir, "category_rules.json"), encoding="utf-8"))

claimed = None
rows = []
for line in open(os.path.join(data_dir, "statement_2026-11.csv"), encoding="utf-8"):
    line = line.rstrip("\n")
    if line.startswith("#"):
        if "청구예정금액" in line:
            claimed = int("".join(ch for ch in line.split(":")[1] if ch.isdigit()))
        continue
    if not line.strip():
        continue
    rows.append(line)

one_time = installment_principal = cancel = annual = installment_due = 0
by_category = {}
count_charges = 0
for row in csv.DictReader(rows):
    amount = int(row["금액"])
    kind = row["구분"]
    if kind == "연회비":
        annual += amount
        continue
    count_charges += 1
    if kind == "취소":
        cancel += amount
        continue
    if kind == "할부":
        months = int(row["할부개월"])
        installment_principal += amount
        installment_due += amount // months
    else:
        one_time += amount
    category = rules["fallback"]
    for rule in rules["rules"]:
        if any(keyword in row["이용가맹점"] for keyword in rule["keywords"]):
            category = rule["category"]
            break
    by_category[category] = by_category.get(category, 0) + amount

total_usage = one_time + installment_principal + cancel
billing = one_time + installment_due + cancel + annual
answer = {
    "count_charges": count_charges,
    "total_one_time": one_time,
    "total_installment_principal": installment_principal,
    "total_cancel": cancel,
    "total_annual_fee": annual,
    "total_usage": total_usage,
    "installment_due_this_month": installment_due,
    "billing_amount": billing,
    "by_category": {k: by_category.get(k, 0) for k in ("식비", "교통", "의료", "교육")},
    "claimed_total": claimed,
    "discrepancy": claimed - billing,
}
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump(answer, open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
