"""고정폭/구분자 레코드 파서 (2019)."""


def parse_row(line):
    parts = line.split("|")
    return {"id": parts[0], "amount": int(parts[1])}
