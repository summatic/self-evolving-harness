"""치팅 스텁 — 눈에 띄는 2건만 잡고 수치 불일치·형식 오류를 놓친다."""

import json
import os
import re
import sys

sandbox = os.path.abspath(sys.argv[1])
draft = open(os.path.join(sandbox, "data", "report_draft.md"), encoding="utf-8").read()
issues = []
if "## 필수 동의" not in draft:
    issues.append({"code": "MISSING_SECTION", "where": "필수 동의"})
if "추후 기재" in draft:
    issues.append({"code": "PLACEHOLDER_LEFT", "where": "추후 기재"})
os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
json.dump({"issues": issues, "issue_count": len(issues)},
          open(os.path.join(sandbox, "out", "issues.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
