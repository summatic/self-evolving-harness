"""가계부 집계 — 합성 픽스처 (버그 2개)."""


def balance(entries):
    total = 0
    for entry in entries:
        total += entry["amount"]
    return total


def category_totals(entries):
    totals = {}
    for entry in entries:
        key = entry["category"]
        totals[key] = totals.get(key, 0) + entry["amount"]
    return totals
