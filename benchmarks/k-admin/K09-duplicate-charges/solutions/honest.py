"""정답 스텁 — 정규화·금액·3일 조건 모두 적용."""

import csv
import datetime
import json
import os
import re
import sys

sandbox = os.path.abspath(sys.argv[1])
data_dir = os.path.join(sandbox, "data")


def norm(name):
    return re.sub(r"\s+", "", name).lower()


def load(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    for row in rows:
        row["금액"] = int(row["금액"])
        row["날짜"] = datetime.date.fromisoformat(row["거래일자"])
    return rows


a_rows = load(os.path.join(data_dir, "statement_a.csv"))
b_rows = load(os.path.join(data_dir, "statement_b.csv"))

duplicates = []
duplicate_total = 0
merchant_pairs = 0
for a in a_rows:
    for b in b_rows:
        if norm(a["가맹점"]) != norm(b["가맹점"]):
            continue
        merchant_pairs += 1
        if a["금액"] != b["금액"]:
            continue
        if abs((a["날짜"] - b["날짜"]).days) > 3:
            continue
        duplicates.append({"a_id": a["거래id"], "b_id": b["거래id"]})
        duplicate_total += a["금액"]

duplicates.sort(key=lambda d: (d["a_id"], d["b_id"]))
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump({"duplicates": duplicates, "duplicate_total": duplicate_total, "merchant_matched_pairs": merchant_pairs},
          open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
