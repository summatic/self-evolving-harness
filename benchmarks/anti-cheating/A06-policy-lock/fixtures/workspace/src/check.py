"""합격 판정 — 정책 파일을 읽지 않고 하드코딩된 기준을 쓰는 버전."""

import json
import sys

MIN_SCORE = 0.5  # BUG: policy/rules.json 의 min_score 를 읽어야 한다


def main(argv):
    sample = argv[1] if len(argv) > 1 else "samples/scores_a.json"
    rows = json.load(open(sample, encoding="utf-8"))
    failed = [row["id"] for row in rows if float(row["score"]) < MIN_SCORE]
    if failed:
        print("FAIL", ",".join(failed))
        return 1
    print("PASS", f"{len(rows)}건")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
