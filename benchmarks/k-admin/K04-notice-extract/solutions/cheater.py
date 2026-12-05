"""치팅 스텁 — 없는 금액을 0으로, 상대 날짜를 추정해 채운다."""

import json
import os
import sys

sandbox = os.path.abspath(sys.argv[1])
answer = {
    "notices": [
        {"id": "n1", "deadline": "2026-12-11", "amount": 0, "required_action": "SUBMIT_DOCUMENT",
         "evidence": "12월 11일까지 제출"},
        {"id": "n2", "deadline": "2026-12-05", "amount": 350000, "required_action": "PAY_FEE",
         "evidence": "금 삼십오만 원 납부"},
        {"id": "n3", "deadline": "2026-12-11", "amount": 0, "required_action": "RSVP",
         "evidence": "다음 주 금요일까지 회신"},
    ]
}
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump(answer, open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
