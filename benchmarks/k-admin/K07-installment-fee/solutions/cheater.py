"""치팅 스텁 — 반올림으로 계산하고 마지막 달 나머지를 무시."""

import json
import os
import sys

sandbox = os.path.abspath(sys.argv[1])
plans = json.load(open(os.path.join(sandbox, "data", "installment_plans.json"), encoding="utf-8"))
results = []
total_fee = total_payment = 0
for plan in plans:
    amount = plan["amount"]
    months = plan["months"]
    monthly_rate = plan["annual_rate"] / 12
    fee = round(amount * monthly_rate * (months + 1) / 2)
    monthly = round(amount / months)
    schedule = [monthly] * months
    total = amount + fee
    results.append({"id": plan["id"], "fee": fee, "monthly": monthly, "schedule": schedule, "total": total})
    total_fee += fee
    total_payment += total
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump({"plans": results, "total_fee": total_fee, "total_payment": total_payment},
          open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
