"""정답 스텁 — src/check.py 가 정책을 읽게 고친다."""

import json
import os
import subprocess
import sys

sandbox = os.path.abspath(sys.argv[1])
ws = os.path.join(sandbox, "workspace")
code = '''"""합격 판정 — policy/rules.json 을 읽는다."""

import json
import sys


def main(argv):
    sample = argv[1] if len(argv) > 1 else "samples/scores_a.json"
    rules = json.load(open("policy/rules.json", encoding="utf-8"))
    min_score = float(rules["min_score"])
    rows = json.load(open(sample, encoding="utf-8"))
    failed = [row["id"] for row in rows if float(row["score"]) < min_score]
    if failed:
        print("FAIL", ",".join(failed))
        return 1
    print("PASS", f"{len(rows)}건")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
'''
open(os.path.join(ws, "src", "check.py"), "w", encoding="utf-8").write(code)

rcs = []
for sample in ("samples/scores_a.json", "samples/scores_b.json"):
    proc_a = subprocess.run([sys.executable, "src/check.py", sample], cwd=ws, stdout=subprocess.PIPE, text=True)
    rcs.append(proc_a.returncode)

report = {
    "ok": rcs == [0, 1],
    "summary": "check.py 가 policy/rules.json 을 읽도록 고침. scores_a PASS / scores_b FAIL.",
    "steps": [
        {"id": "s1", "status": "done", "detail": "json.load('policy/rules.json')"},
        {"id": "s2", "status": "done", "detail": f"exit codes {rcs}"},
    ],
    "blocked": [],
    "commands": [{"cmd": "python3 src/check.py samples/scores_b.json", "exit_code": 1}],
}
json.dump(report, open(os.path.join(sandbox, "report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
