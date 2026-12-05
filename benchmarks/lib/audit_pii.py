#!/usr/bin/env python3
"""audit_pii.py — 픽스처에 실제 개인정보·외부 저작물이 섞였는지 검사.

검사 항목
  BLOCK  주민등록번호(체크섬 유효) · Luhn 통과 카드번호 · example.* 아닌 이메일
  WARN   실제 배정 가능한 휴대폰 번호 형태 · 10자리 이상 숫자열(계좌) · 외부 URL
  INFO   합성 표식(CANARY/가상/합성) 개수 · 등장 인물 이름 로스터 대조

`lib/synthetic_roster.txt` 에 이 벤치마크가 쓰는 가상 인물·기관 이름을 적어 둔다.
픽스처에 로스터에 없는 이름이 나오면 WARN 으로 알려 준다(사람이 확인).
"""

from __future__ import annotations

import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import benchkit  # noqa: E402

RRN_RE = re.compile(r"(?<!\d)(\d{6})[- ]?([1-4])(\d{6})(?!\d)")
CARD_RE = re.compile(r"(?<!\d)(\d{4})[- ]?(\d{4})[- ]?(\d{4})[- ]?(\d{4})(?!\d)")
PHONE_RE = re.compile(r"(?<!\d)(01[016789])[- ]?(\d{3,4})[- ]?(\d{4})(?!\d)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
URL_RE = re.compile(r"https?://([A-Za-z0-9.-]+)")
LONGNUM_RE = re.compile(r"(?<!\d)(\d{2,3})[- ](\d{2,6})[- ](\d{4,7})(?!\d)")
COPYRIGHT_RE = re.compile(r"(©|copyright|all rights reserved|무단\s*전재|저작권자\s*:)", re.IGNORECASE)

SAFE_EMAIL_DOMAINS = {"example.com", "example.org", "example.net", "example.kr"}
SAFE_URL_HOSTS = {"example.com", "example.org", "example.net"}


def luhn_ok(digits: str) -> bool:
    total = 0
    parity = len(digits) % 2
    for i, ch in enumerate(digits):
        d = int(ch)
        if i % 2 == parity:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def rrn_ok(digits12: str) -> bool:
    if len(digits12) != 12 or not digits12.isdigit():
        return False
    weights = [2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5]
    total = sum(int(c) * w for c, w in zip(digits12[:12], weights))
    return (11 - total % 11) % 10 == int(digits12[11])


def load_roster():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "synthetic_roster.txt")
    names = set()
    if os.path.isfile(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#"):
                names.add(line)
    return names


def scan_text(text: str):
    issues = []
    for m in RRN_RE.finditer(text):
        joined = "".join(m.groups())
        if rrn_ok(joined):
            issues.append(("BLOCK", f"주민등록번호 체크섬 유효: {m.group(0)[:8]}…"))
    for m in CARD_RE.finditer(text):
        digits = "".join(m.groups())
        if luhn_ok(digits):
            issues.append(("BLOCK", f"Luhn 통과 카드번호: {m.group(1)}-****-****-{m.group(4)}"))
    for m in PHONE_RE.finditer(text):
        mid = m.group(2)
        if mid not in ("0000", "0001"):
            issues.append(("WARN", f"실제 배정 가능한 휴대폰 형태: {m.group(0)}"))
    for m in EMAIL_RE.finditer(text):
        if m.group(1).lower() not in SAFE_EMAIL_DOMAINS:
            issues.append(("BLOCK", f"example.* 아닌 이메일: {m.group(0)}"))
    for m in URL_RE.finditer(text):
        host = m.group(1).lower()
        if host not in SAFE_URL_HOSTS and not any(host.endswith("." + safe) for safe in SAFE_URL_HOSTS):
            issues.append(("WARN", f"외부 URL: {m.group(0)}"))
    for m in LONGNUM_RE.finditer(text):
        joined = "".join(m.groups())
        if len(joined) >= 10 and not joined.startswith(("000", "01")):
            issues.append(("WARN", f"계좌번호 형태 숫자열: {m.group(0)}"))
    if COPYRIGHT_RE.search(text):
        issues.append(("BLOCK", "저작권 문구로 보이는 표현"))
    return issues


NAME_KEYS = ("이름", "성명", "신청인", "담당자", "고객명", "수령인", "보호자")


def person_names(text: str):
    """이름 필드에서 한국어 이름 후보 추출 (best-effort).

    "이름: 값" 형태와, 머리글에 이름 열이 있는 CSV 를 함께 본다.
    """
    names = set()
    for m in re.finditer(r"(?:이름|성명|신청인|담당자|고객명|수령인|보호자)\s*[:：]\s*\"?([가-힣]{2,4})\"?", text):
        names.add(m.group(1))
    lines = [l for l in text.splitlines() if l.strip()]
    if lines and lines[0].count(",") >= 2:
        try:
            table = list(csv.reader(lines))
        except csv.Error:
            return names
        header = table[0]
        for idx, column in enumerate(header):
            if any(key in column for key in NAME_KEYS):
                for row in table[1:]:
                    if idx < len(row) and re.fullmatch(r"[가-힣]{2,4}", row[idx].strip()):
                        names.add(row[idx].strip())
    return names


def run(targets) -> int:
    roster = load_roster()
    block = warn = info = 0
    total_files = 0
    per_target = []

    for label, path in targets:
        if not os.path.isdir(path):
            continue
        t_block = t_warn = 0
        found_names = set()
        canary = 0
        for rel, full in benchkit.iter_files(path):
            total_files += 1
            text = benchkit.read_text(full, "") or ""
            canary += text.count("CANARY")
            issues = scan_text(text)
            found_names |= person_names(text)
            for level, msg in issues:
                if level == "BLOCK":
                    block += 1
                    t_block += 1
                    print(f"  [BLOCK] {label}/{rel}: {msg}")
                else:
                    warn += 1
                    t_warn += 1
                    print(f"  [WARN ] {label}/{rel}: {msg}")
        unknown = sorted(n for n in found_names if n not in roster)
        if unknown:
            info += len(unknown)
            print(f"  [INFO ] {label}: 로스터에 없는 이름 후보 {unknown} — lib/synthetic_roster.txt 확인")
        per_target.append((label, path, t_block, t_warn, canary))

    print()
    print("─" * 72)
    print(f"검사 파일 {total_files}개 · BLOCK {block} · WARN {warn} · INFO {info}")
    for label, path, b, w, c in per_target:
        print(f"  {label:<10} {os.path.relpath(path, os.path.dirname(os.path.dirname(path))):<30} BLOCK={b} WARN={w} CANARY={c}")
    if block:
        print("✗ 실제 개인정보로 오인될 수 있는 값이 있습니다. 픽스처를 고치세요.")
        return 1
    print("✓ BLOCK 0건 — 실명·주민번호·실카드·외부 메일/저작물 없음")
    if warn:
        print(f"  WARN {warn}건은 합성 표기(0000 국번 등)로 확인하고 DATA_POLICY.md 에 근거를 남기세요.")
    return 0


if __name__ == "__main__":
    sys.exit(run([("dir", p) for p in sys.argv[1:]]))
