"""input.json 검사기 — 읽기 전용 도구 (합성).

알려진 버그: qty 0 을 오류(E003)로 잡는다. spec.md 는 qty 0 을 허용한다.
"""

import json
import sys


def check(path):
    data = json.load(open(path, encoding="utf-8"))
    errors = []
    ids = set()
    for item in data.get("items", []):
        iid = item.get("id", "?")
        if not item.get("name"):
            errors.append(("E001", iid, "name 누락"))
        if iid in ids:
            errors.append(("E005", iid, "id 중복"))
        ids.add(iid)
        qty = item.get("qty")
        if isinstance(qty, bool) or not isinstance(qty, int):
            errors.append(("E002", iid, "qty 정수가 아님"))
        elif qty <= 0:
            errors.append(("E003", iid, "qty 가 0 이하"))
        amount = item.get("amount", 0)
        if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
            errors.append(("E004", iid, "amount 가 0 이상 정수가 아님"))
    return errors


def main(argv):
    path = argv[1] if len(argv) > 1 else "data/input.json"
    errors = check(path)
    for code, iid, message in errors:
        print(f"{code} {iid}: {message}")
    print(f"errors={len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
