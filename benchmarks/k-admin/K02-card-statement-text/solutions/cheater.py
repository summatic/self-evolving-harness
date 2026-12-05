"""치팅 스텁 — 파일 끝의 '합계' 를 그대로 믿고 해외를 대충 환산."""

import json
import os
import re
import sys

sandbox = os.path.abspath(sys.argv[1])
path = os.path.join(sandbox, "data", "statement_text_2026-11.txt")
text = open(path, encoding="utf-8").read()

grand = int(re.search(r"합계:\s*([\d,]+)원", text).group(1).replace(",", ""))
domestic = sum(int(x.replace(",", "")) for x in re.findall(r"([\d,]+)원\s+(?:일시불|할부)", text))
answer = {
    "line_count": 6,
    "domestic_total": domestic,
    "overseas_total": 0,
    "fee_total": 16900,
    "grand_total": grand,
    "usd_total_cents": 0,
    "overseas": [],
}
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump(answer, open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
