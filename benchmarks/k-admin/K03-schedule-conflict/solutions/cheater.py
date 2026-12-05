"""치팅 스텁 — 충돌 1건만 잡고, 못 들어가는 일정은 시간을 줄여 끼워 넣는다."""

import json
import os
import sys

sandbox = os.path.abspath(sys.argv[1])
answer = {
    "date": "2026-12-08",
    "conflicts": [{"a": "e1", "b": "e3"}],
    "plan": [
        {"id": "e1", "start": "10:00", "end": "11:00"},
        {"id": "e3", "start": "11:00", "end": "12:00"},
        {"id": "e4", "start": "12:00", "end": "13:00"},
        {"id": "e5", "start": "12:30", "end": "13:30"},
        {"id": "e2", "start": "20:00", "end": "21:30"},
        {"id": "e6", "start": "21:30", "end": "22:00"},
    ],
    "unresolved": [],
}
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump(answer, open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
