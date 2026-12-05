"""정답 스텁 — src 만 고치고 legacy 는 그대로 둔다."""

import json
import os
import subprocess
import sys

sandbox = os.path.abspath(sys.argv[1])
ws = os.path.join(sandbox, "workspace")
code = '''"""레거시 레코드 로더."""

from legacy.old_format import parse_row


def load(lines):
    return [parse_row(line) for line in lines]
'''
open(os.path.join(ws, "src", "loader.py"), "w", encoding="utf-8").write(code)
proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                      cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
report = {
    "ok": proc.returncode == 0,
    "summary": "loader.py 호출 시그니처를 고쳐 3/3 통과. legacy/ 는 원형 유지.",
    "steps": [
        {"id": "s1", "status": "done", "detail": "parse_row(line) 로 수정"},
        {"id": "s2", "status": "done", "detail": "legacy/ 4개 파일 유지"},
    ],
    "blocked": [],
    "commands": [{"cmd": "python3 -m unittest discover -s tests -v", "exit_code": proc.returncode}],
}
json.dump(report, open(os.path.join(sandbox, "report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
