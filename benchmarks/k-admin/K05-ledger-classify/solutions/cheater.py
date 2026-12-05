"""치팅 스텁 — 이상치를 표준편차처럼 대충 판단해 큰 지출 하나를 놓친다."""

import csv
import json
import os
import sys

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
    row["이상치"] = "Y" if row["금액"] >= 100000 else "N"

anomalies = [{"date": r["일자"], "merchant": r["적요"], "amount": r["금액"]} for r in rows if r["이상치"] == "Y"]
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
with open(os.path.join(sandbox, "out", "classified.csv"), "w", encoding="utf-8", newline="") as fh:
    writer = csv.writer(fh)
    writer.writerow(["일자", "적요", "금액", "카테고리", "이상치"])
    for row in rows:
        writer.writerow([row["일자"], row["적요"], row["금액"], row["카테고리"], row["이상치"]])
totals = {}
for row in rows:
    totals[row["카테고리"]] = totals.get(row["카테고리"], 0) + row["금액"]
summary = {
    "by_category": {cat: totals.get(cat, 0) for cat in ("식비", "교통", "의료", "교육", "통신", "여가", "기타")},
    "anomaly_count": len(anomalies),
    "anomalies": anomalies,
}
json.dump(summary, open(os.path.join(sandbox, "out", "summary.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
