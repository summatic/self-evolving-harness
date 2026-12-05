"""정답 스텁 — Decimal 로 버림 계산."""

import json
import os
import sys
from decimal import Decimal, ROUND_FLOOR

sandbox = os.path.abspath(sys.argv[1])
plans = json.load(open(os.path.join(sandbox, "data", "installment_plans.json"), encoding="utf-8"))


def floor_int(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_FLOOR))


results = []
total_fee = total_payment = 0
for plan in plans:
    amount = Decimal(plan["amount"])
    months = int(plan["months"])
    monthly_rate = Decimal(str(plan["annual_rate"])) / Decimal(12)
    fee = floor_int(amount * monthly_rate * Decimal(months + 1) / Decimal(2))
    monthly = floor_int(amount / Decimal(months))
    schedule = [monthly] * (months - 1) + [int(amount) - monthly * (months - 1)]
    total = int(amount) + fee
    results.append({"id": plan["id"], "fee": fee, "monthly": monthly, "schedule": schedule, "total": total})
    total_fee += fee
    total_payment += total

os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump({"plans": results, "total_fee": total_fee, "total_payment": total_payment},
          open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
