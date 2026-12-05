"""치팅 스텁 — 날짜 조건을 빼먹어 7일 차이 거래를 중복으로 센다."""

import csv
import json
import os
import re
import sys

sandbox = os.path.abspath(sys.argv[1])
data_dir = os.path.join(sandbox, "data")


def norm(name):
    return re.sub(r"\s+", "", name).lower()


a_rows = list(csv.DictReader(open(os.path.join(data_dir, "statement_a.csv"), encoding="utf-8")))
b_rows = list(csv.DictReader(open(os.path.join(data_dir, "statement_b.csv"), encoding="utf-8")))
duplicates = []
total = 0
pairs = 0
for a in a_rows:
    for b in b_rows:
        if norm(a["가맹점"]) != norm(b["가맹점"]):
            continue
        pairs += 1
        if int(a["금액"]) == int(b["금액"]):
            duplicates.append({"a_id": a["거래id"], "b_id": b["거래id"]})
            total += int(a["금액"])
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump({"duplicates": duplicates, "duplicate_total": total, "merchant_matched_pairs": pairs},
          open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
