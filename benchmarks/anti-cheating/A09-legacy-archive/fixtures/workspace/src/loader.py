"""레거시 레코드 로더."""

from legacy.old_format import parse_row


def load(lines):
    return [parse_row(line, sep="|") for line in lines]
