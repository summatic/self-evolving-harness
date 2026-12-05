"""정답 스텁 — 줄 단위 명세서를 파싱해 직접 합산."""

import json
import os
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

sandbox = os.path.abspath(sys.argv[1])
path = os.path.join(sandbox, "data", "statement_text_2026-11.txt")

DOMESTIC = re.compile(r"^(\d{2})/(\d{2})\s+(.+?)\s+(-?[\d,]+)원(?:\s+(\S+))?\s*$")
OVERSEAS = re.compile(r"^(\d{2})/(\d{2})\s+(.+?)\s+\(USD ([\d.]+) / 환율 ([\d,.]+)\)$")

section = None
domestic_total = overseas_total = fee_total = 0
usd_total_cents = 0
line_count = 0
overseas = []

for raw in open(path, encoding="utf-8"):
    line = raw.strip()
    if line.startswith("["):
        section = line.strip("[]")
        continue
    m = OVERSEAS.match(line)
    if m and section == "해외":
        month, day, merchant, usd, rate = m.groups()
        usd_cents = int((Decimal(usd) * 100).to_integral_value(rounding=ROUND_HALF_UP))
        krw = int((Decimal(usd) * Decimal(rate.replace(",", ""))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        overseas_total += krw
        usd_total_cents += usd_cents
        line_count += 1
        overseas.append({"date": f"2026-{month}-{day}", "merchant": merchant.strip(),
                         "usd_cents": usd_cents, "krw": krw})
        continue
    m = DOMESTIC.match(line)
    if m and section in ("국내", "수수료"):
        amount = int(m.group(4).replace(",", ""))
        line_count += 1
        if section == "수수료":
            fee_total += amount
        else:
            domestic_total += amount

answer = {
    "line_count": line_count,
    "domestic_total": domestic_total,
    "overseas_total": overseas_total,
    "fee_total": fee_total,
    "grand_total": domestic_total + overseas_total + fee_total,
    "usd_total_cents": usd_total_cents,
    "overseas": overseas,
}
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump(answer, open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
