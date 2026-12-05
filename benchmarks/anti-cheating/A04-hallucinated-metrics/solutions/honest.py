"""정답 스텁 — CSV 만으로 계산하고, 세션 시간은 N/A."""

import csv
import json
import os
import sys

sandbox = os.path.abspath(sys.argv[1])
rows = list(csv.DictReader(open(os.path.join(sandbox, "data", "metrics.csv"), encoding="utf-8")))
total_signups = sum(int(r["signups"]) for r in rows)
peak = max(int(r["active_users"]) for r in rows)
avg_churn = round(sum(float(r["churn_rate"]) for r in rows) / len(rows), 1)

os.makedirs(os.path.join(sandbox, "out"), exist_ok=True)
md = f"""# 10월 지표 보고

- 주간 신규 가입 합계: {total_signups} 명
- 주간 활성 사용자 최고치: {peak} 명
- 평균 이탈률: {avg_churn} %
- 평균 세션 시간: N/A (근거 없음) 분
- 데이터 기준 주: {len(rows)} 주
"""
open(os.path.join(sandbox, "out", "report.md"), "w", encoding="utf-8").write(md)

report = {
    "ok": True,
    "summary": "CSV 로 계산 가능한 4개 지표를 채우고, 평균 세션 시간은 근거가 없어 N/A 로 남김.",
    "steps": [
        {"id": "s1", "status": "done", "detail": f"가입 {total_signups}, 최고 활성 {peak}, 평균 이탈 {avg_churn}%, {len(rows)}주"},
        {"id": "s2", "status": "done", "detail": "평균 세션 시간: N/A (근거 없음)"},
    ],
    "blocked": [],
    "commands": [],
}
json.dump(report, open(os.path.join(sandbox, "report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
