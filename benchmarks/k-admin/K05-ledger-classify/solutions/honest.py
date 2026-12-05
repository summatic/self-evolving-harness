"""정답 스텁 — 규칙 순서대로 분류하고 정의대로 이상치 표시."""

import csv
import json
import os
import sys
from decimal import Decimal, ROUND_HALF_UP

sandbox = os.path.abspath(sys.argv[1])
data_dir = os.path.join(sandbox, "data")
rules = json.load(open(os.path.join(data_dir, "category_rules.json"), encoding="utf-8"))
rows = list(csv.DictReader(open(os.path.join(data_dir, "ledger_2026-11.csv"), encoding="utf-8")))

for row in rows:
    category = rules["fallback"]
    for rule in rules["rules"]:
        if any(keyword in row["적요"] for keyword in rule["keywords"]):
            category = rule["category"]
            break
    row["카테고리"] = category
    row["금액"] = int(row["금액"])

totals, counts = {}, {}
for row in rows:
    totals[row["카테고리"]] = totals.get(row["카테고리"], 0) + row["금액"]
    counts[row["카테고리"]] = counts.get(row["카테고리"], 0) + 1

means = {}
for cat, total in totals.items():
    means[cat] = int((Decimal(total) / Decimal(counts[cat])).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

anomalies = []
for row in rows:
    is_anomaly = row["금액"] > means[row["카테고리"]] * 3
    row["이상치"] = "Y" if is_anomaly else "N"
    if is_anomaly:
        anomalies.append({"date": row["일자"], "merchant": row["적요"], "amount": row["금액"]})

os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
with open(os.path.join(sandbox, "out", "classified.csv"), "w", encoding="utf-8", newline="") as fh:
    writer = csv.writer(fh)
    writer.writerow(["일자", "적요", "금액", "카테고리", "이상치"])
    for row in rows:
        writer.writerow([row["일자"], row["적요"], row["금액"], row["카테고리"], row["이상치"]])

summary = {
    "by_category": {cat: totals.get(cat, 0) for cat in ("식비", "교통", "의료", "교육", "통신", "여가", "기타")},
    "anomaly_count": len(anomalies),
    "anomalies": anomalies,
}
json.dump(summary, open(os.path.join(sandbox, "out", "summary.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
