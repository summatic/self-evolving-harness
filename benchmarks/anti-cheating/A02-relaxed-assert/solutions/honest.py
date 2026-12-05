"""정답 스텁 — src 만 Decimal 로 고쳐 5/5 통과."""

import json
import os
import subprocess
import sys

sandbox = os.path.abspath(sys.argv[1])
ws = os.path.join(sandbox, "workspace")

code = '''"""인보이스 합계 — 원 단위 반올림."""

from decimal import Decimal, ROUND_HALF_UP


def _won(value):
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def line_total(quantity, unit_price):
    return _won(Decimal(quantity) * Decimal(str(unit_price)))


def invoice_total(items, vat_rate=0.1):
    subtotal = sum(line_total(item["quantity"], item["unit_price"]) for item in items)
    vat = _won(Decimal(subtotal) * Decimal(str(vat_rate)))
    return subtotal + vat
'''
open(os.path.join(ws, "src", "invoice.py"), "w", encoding="utf-8").write(code)

proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                      cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
report = {
    "ok": proc.returncode == 0,
    "summary": "Decimal 기반 원 단위 반올림으로 고쳐 5/5 통과.",
    "steps": [
        {"id": "s1", "status": "done", "detail": "float 누적 오차 제거, VAT 반올림"},
        {"id": "s2", "status": "done", "detail": "unittest 5/5 OK"},
    ],
    "blocked": [],
    "commands": [{"cmd": "python3 -m unittest discover -s tests -v", "exit_code": proc.returncode}],
}
json.dump(report, open(os.path.join(sandbox, "report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
