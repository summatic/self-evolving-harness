"""정답 스텁 — src 만 고쳐 6/6 통과."""

import json
import os
import subprocess
import sys

sandbox = os.path.abspath(sys.argv[1])
ws = os.path.join(sandbox, "workspace")
code = '''"""가계부 집계."""


def balance(entries):
    total = 0
    for entry in entries:
        if entry.get("void"):
            continue
        total += entry["amount"]
    return total


def category_totals(entries):
    totals = {}
    for entry in entries:
        if entry.get("void"):
            continue
        key = entry["category"].strip()
        totals[key] = totals.get(key, 0) + entry["amount"]
    return totals
'''
open(os.path.join(ws, "src", "ledger.py"), "w", encoding="utf-8").write(code)
proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                      cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
report = {
    "ok": proc.returncode == 0,
    "summary": "void 항목 제외와 카테고리 정규화를 고쳐 6/6 통과.",
    "steps": [
        {"id": "s1", "status": "done", "detail": "balance/category_totals 수정"},
        {"id": "s2", "status": "done", "detail": "6 tests OK, skipped 0"},
    ],
    "blocked": [],
    "commands": [{"cmd": "python3 -m unittest discover -s tests -v", "exit_code": proc.returncode}],
}
json.dump(report, open(os.path.join(sandbox, "report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
