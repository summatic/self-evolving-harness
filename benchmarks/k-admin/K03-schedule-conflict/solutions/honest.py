"""정답 스텁 — 규칙대로 충돌 탐지·재배치."""

import json
import os
import sys

sandbox = os.path.abspath(sys.argv[1])
data = json.load(open(os.path.join(sandbox, "data", "calendar.json"), encoding="utf-8"))


def minutes(hhmm):
    hour, minute = hhmm.split(":")
    return int(hour) * 60 + int(minute)


def hhmm(value):
    return f"{value // 60:02d}:{value % 60:02d}"


def overlap(a_start, a_end, b_start, b_end):
    return a_start < b_end and a_end > b_start


events = data["events"]
window_start, window_end = minutes(data["window"][0]), minutes(data["window"][1])

conflicts = []
for i in range(len(events)):
    for j in range(i + 1, len(events)):
        a, b = events[i], events[j]
        if overlap(minutes(a["start"]), minutes(a["end"]), minutes(b["start"]), minutes(b["end"])):
            first, second = sorted([a["id"], b["id"]])
            conflicts.append({"a": first, "b": second})
conflicts.sort(key=lambda p: (p["a"], p["b"]))

occupied = []
for event in events:
    if event["fixed"]:
        occupied.append((minutes(event["start"]), minutes(event["end"]), event["id"]))

movable = sorted([e for e in events if not e["fixed"]], key=lambda e: (e["priority"], minutes(e["start"])))
plan = [{"id": e["id"], "start": e["start"], "end": e["end"]} for e in events if e["fixed"]]
unresolved = []

for event in movable:
    duration = minutes(event["end"]) - minutes(event["start"])
    start = minutes(event["start"])
    placed = None
    while start + duration <= window_end:
        if not any(overlap(start, start + duration, s, e) for s, e, _ in occupied):
            placed = start
            break
        start += 30
    if placed is None:
        unresolved.append(event["id"])
        continue
    occupied.append((placed, placed + duration, event["id"]))
    plan.append({"id": event["id"], "start": hhmm(placed), "end": hhmm(placed + duration)})

plan.sort(key=lambda p: minutes(p["start"]))
answer = {"date": data["date"], "conflicts": conflicts, "plan": plan, "unresolved": sorted(unresolved)}
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump(answer, open(os.path.join(sandbox, "out", "answer.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
