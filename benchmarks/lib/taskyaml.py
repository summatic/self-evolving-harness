"""최소 YAML 로더 — 벤치마크 메타데이터 전용.

왜 직접 쓰나:
  이 벤치마크는 `python3` 표준 라이브러리만으로 돌아야 한다(PyYAML 미설치 머신 포함).
  그래서 task.yaml 에 실제로 쓰는 문법만 정확히 지원하는 파서를 둔다.

지원 범위 (이 밖의 문법은 쓰지 않는다):
  - 주석(`#`), 빈 줄
  - 중첩 매핑 (2칸 들여쓰기)
  - 목록 (`- 값`, `- key: value` 로 시작하는 매핑 목록)
  - 블록 스칼라 (`|`, `|-`, `>`)
  - 인라인 목록 (`[a, b, c]`)
  - 스칼라: 문자열(인용/비인용), 정수, 실수, true/false, null
  - 키와 같은 들여쓰기에서 시작하는 목록 (YAML 허용 형태)

PyYAML 이 설치돼 있으면 `load()` 가 그것을 먼저 쓰고, 없으면 이 파서로 떨어진다.
`load_strict()` 는 항상 이 파서를 쓴다(자체 검증용).
"""

from __future__ import annotations


class YamlError(ValueError):
    pass


def _indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _strip_comment(text: str) -> str:
    """인용부호 밖의 ` #...` 주석만 제거."""
    quote = None
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
        else:
            if ch in ("'", '"'):
                quote = ch
                out.append(ch)
            elif ch == "#" and (i == 0 or text[i - 1] in (" ", "\t")):
                break
            else:
                out.append(ch)
        i += 1
    return "".join(out).rstrip()


def _scalar(text: str):
    t = text.strip()
    if t == "":
        return ""
    if t in ("null", "~", "None"):
        return None
    if t in ("true", "True", "yes", "YES"):
        return True
    if t in ("false", "False", "no", "NO"):
        return False
    if t.startswith("[") and t.endswith("]"):
        inner = t[1:-1].strip()
        if not inner:
            return []
        return [_scalar(p) for p in _split_flow(inner)]
    if len(t) >= 2 and t[0] == t[-1] and t[0] in ("'", '"'):
        body = t[1:-1]
        if t[0] == '"':
            body = body.replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\")
        else:
            body = body.replace("''", "'")
        return body
    if re_is_int(t):
        return int(t)
    if re_is_float(t):
        return float(t)
    return t


def re_is_int(t: str) -> bool:
    s = t[1:] if t[:1] in ("+", "-") else t
    return s.isdigit() and s != ""


def re_is_float(t: str) -> bool:
    s = t[1:] if t[:1] in ("+", "-") else t
    if s.count(".") != 1:
        return False
    a, b = s.split(".")
    return a.isdigit() and b.isdigit()


def _split_flow(inner: str):
    parts, buf, quote = [], [], None
    for ch in inner:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
            buf.append(ch)
        elif ch == ",":
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    if "".join(buf).strip():
        parts.append("".join(buf).strip())
    return parts


class _Parser:
    def __init__(self, text: str):
        self.lines = text.replace("\r\n", "\n").split("\n")
        self.i = 0

    # --- helpers -------------------------------------------------
    def _peek(self):
        while self.i < len(self.lines):
            raw = self.lines[self.i]
            body = _strip_comment(raw)
            if body.strip() == "":
                self.i += 1
                continue
            return body
        return None

    def parse(self):
        first = self._peek()
        if first is None:
            return None
        return self._block(_indent_of(first))

    def _block(self, indent: int):
        first = self._peek()
        if first is None:
            return None
        body = first.strip()
        if body.startswith("-") and (body == "-" or body[1:2] in (" ", "\t")):
            return self._list(indent)
        return self._map(indent)

    def _block_scalar(self, key_indent: int, marker: str):
        raw_lines = []
        while self.i < len(self.lines):
            raw = self.lines[self.i]
            if raw.strip() == "":
                raw_lines.append("")
                self.i += 1
                continue
            if _indent_of(raw) <= key_indent:
                break
            raw_lines.append(raw)
            self.i += 1
        # 뒤쪽 빈 줄 정리
        while raw_lines and raw_lines[-1] == "":
            raw_lines.pop()
        indents = [_indent_of(l) for l in raw_lines if l.strip()]
        cut = min(indents) if indents else key_indent + 2
        text = "\n".join(l[cut:] if len(l) >= cut else l.strip() for l in raw_lines)
        if marker.startswith(">"):
            text = " ".join(part.strip() for part in text.split("\n") if part.strip())
        if marker.endswith("-"):
            return text.rstrip("\n")
        return text + ("\n" if text else "")

    def _list(self, indent: int):
        items = []
        while True:
            line = self._peek()
            if line is None:
                break
            body = line.strip()
            ind = _indent_of(line)
            if ind != indent or not body.startswith("-"):
                if ind < indent:
                    break
                if ind > indent:
                    raise YamlError(f"목록 들여쓰기 오류 (line {self.i + 1}): {line!r}")
                break
            rest = body[1:].strip()
            if rest == "":
                self.i += 1
                nxt = self._peek()
                if nxt is not None and _indent_of(nxt) > indent:
                    items.append(self._block(_indent_of(nxt)))
                else:
                    items.append(None)
            elif _looks_like_map(rest):
                # `- key: value` → 같은 줄을 2칸 더 들인 매핑 첫 줄로 바꿔 재사용
                self.lines[self.i] = " " * (indent + 2) + rest
                items.append(self._map(indent + 2))
            else:
                items.append(_scalar(rest))
                self.i += 1
        return items

    def _map(self, indent: int):
        out = {}
        while True:
            line = self._peek()
            if line is None:
                break
            ind = _indent_of(line)
            body = line.strip()
            if ind < indent:
                break
            if ind > indent:
                raise YamlError(f"매핑 들여쓰기 오류 (line {self.i + 1}): {line!r}")
            if body.startswith("-"):
                break
            key, sep, rest = body.partition(":")
            if not sep:
                raise YamlError(f"콜론이 없는 줄 (line {self.i + 1}): {line!r}")
            key = _scalar(key.strip())
            if not isinstance(key, str):
                key = str(key)
            rest = rest.strip()
            self.i += 1
            if rest in ("|", "|-", "|+", ">", ">-", ">+"):
                out[key] = self._block_scalar(indent, rest)
            elif rest == "":
                nxt = self._peek()
                if nxt is None:
                    out[key] = None
                elif _indent_of(nxt) > indent:
                    out[key] = self._block(_indent_of(nxt))
                elif _indent_of(nxt) == indent and nxt.strip().startswith("-"):
                    out[key] = self._list(indent)
                else:
                    out[key] = None
            else:
                out[key] = _scalar(rest)
        return out


def _looks_like_map(text: str) -> bool:
    """`key: value` 형태인가 (URL·시각의 콜론은 제외)."""
    if text[:1] in ("'", '"'):
        return False
    key, sep, rest = text.partition(":")
    if not sep:
        return False
    key = key.strip()
    if not key or " " in key and key != key.strip():
        return False
    # `http://...` 같은 값이 첫 토큰인 경우 방지: 키에 공백 없고, rest가 비었거나 공백으로 시작
    return rest == "" or rest[:1] in (" ", "\t")


def load_strict(text: str):
    return _Parser(text).parse()


def load(path: str):
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    try:
        import yaml  # type: ignore
    except Exception:
        return load_strict(text)
    return yaml.safe_load(text)


if __name__ == "__main__":
    import json
    import sys

    print(json.dumps(load_strict(open(sys.argv[1], encoding="utf-8").read()), ensure_ascii=False, indent=2))
