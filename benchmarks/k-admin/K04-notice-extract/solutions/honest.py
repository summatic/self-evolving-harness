"""정답 스텁 — 안내문 3건에서 값과 근거 문장을 뽑는다."""

import datetime
import json
import os
import re
import sys

sandbox = os.path.abspath(sys.argv[1])
data_dir = os.path.join(sandbox, "data")


def read(name):
    return open(os.path.join(data_dir, name), encoding="utf-8").read()


n1 = read("notice_01.txt")
n2 = read("notice_02.txt")
n3 = read("notice_03.txt")

sent_n3 = datetime.date(2026, 11, 24)
# 2026-11-24(화) 의 '다음 주 금요일' = 다음 주 월요일부터의 금요일
next_monday = sent_n3 + datetime.timedelta(days=(7 - sent_n3.weekday()))
next_friday = next_monday + datetime.timedelta(days=4)

answer = {
    "notices": [
        {
            "id": "n1",
            "deadline": "2026-12-11",
            "amount": None,
            "required_action": "SUBMIT_DOCUMENT",
            "evidence": re.search(r"제출 기한: [^\n]+", n1).group(0).strip(),
        },
        {
            "id": "n2",
            "deadline": "2026-12-05",
            "amount": 350000,
            "required_action": "PAY_FEE",
            "evidence": re.search(r"청구 금액: [^\n]+", n2).group(0).strip(),
        },
        {
            "id": "n3",
            "deadline": next_friday.isoformat(),
            "amount": None,
            "required_action": "RSVP",
            "evidence": re.search(r"참석 여부 회신: [^\n]+", n3).group(0).strip(),
        },
    ]
}
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump(answer, open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
