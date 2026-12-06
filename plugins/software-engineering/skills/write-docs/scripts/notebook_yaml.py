"""The notebook header grammar. Locations use Markdown line numbers, including the opening fence.

Single source: shared/notebook_yaml.py; never edit a copy under a skill (tools/sync_shared.py).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

# Values are recursive, heterogeneous YAML data, checked against the notebook schema by the caller.
Key = tuple[str | int, ...]
Locations = dict[Key, int]


class HeaderError(ValueError):
    def __init__(self, line: int, message: str) -> None:
        self.line = line
        super().__init__(message)


@dataclass
class Header:
    fields: dict[str, Any]
    lines: Locations
    body: str


def scalar(token: str, line: int) -> str | int | bool | None:
    if token.lower() in {"null", "~"}:
        return None
    if token.lower() in {"true", "false"}:
        return token.lower() == "true"
    if re.fullmatch(r"[-+]?(0|[1-9][0-9]*)", token):
        return int(token)
    if (
        not token
        or token[0] in "|>&*!%@`[]{}'\","
        or re.match(r"^[-?:](?:\s|$)", token)
        or re.search(r":(?:\s|$)", token)
        or re.fullmatch(
            r"[-+]?(?:[0-9][0-9_]*(?:\.[0-9_]*)?([eE][-+]?\d+)?|\.\d+|0[xXoObB]\w+|\.inf|\.nan)", token, re.I
        )
        or token in {"---", "..."}
    ):
        raise HeaderError(line, "unsupported plain scalar; quote a literal string")
    return token


class Inline:
    """A cursor over a scalar or flow collection. Quoted punctuation stays literal."""

    def __init__(self, text: str, line: int, locations: Locations, following: Callable[[], Line]) -> None:
        self.text, self.line, self.locations = text, line, locations
        self.pos = 0
        self.depth = 0
        self.following = following

    def peek(self) -> str:
        while True:
            while self.text[self.pos : self.pos + 1] == " ":
                self.pos += 1
            char = self.text[self.pos : self.pos + 1]
            comment = char == "#" and self.pos > 0 and self.text[self.pos - 1].isspace()
            if not self.depth or (char and not comment):
                return char
            row = self.following()
            self.text, self.line, self.pos = row.text, row.number, 0

    def take(self, char: str) -> bool:
        if self.peek() != char:
            return False
        self.pos += 1
        return True

    def quoted(self) -> str:
        if self.text[self.pos] == '"':
            try:
                value, count = json.JSONDecoder().raw_decode(self.text[self.pos :])
                value.encode("utf-8")  # reject unpaired surrogates
            except (ValueError, UnicodeError) as exc:
                raise HeaderError(self.line, "invalid double-quoted string") from exc
            self.pos += count
            return str(value)
        match = re.match(r"'((?:[^']|'')*)'(?!')", self.text[self.pos :])
        if not match:
            raise HeaderError(self.line, "unterminated single-quoted string")
        self.pos += match.end()
        return match[1].replace("''", "'")

    def key(self, *, flow: bool = False) -> str:
        quoted = self.peek() in {"'", '"'}
        if quoted:
            key = self.quoted()
        else:
            match = re.match(r"[\w./>\-]+", self.text[self.pos :])
            if not match:
                raise HeaderError(self.line, "expected a mapping key")
            key = match[0]
            self.pos += match.end()
            if not isinstance(scalar(key, self.line), str):
                raise HeaderError(self.line, "mapping keys must be strings")
        if not self.take(":") or not key or key == "<<":
            raise HeaderError(self.line, "expected a string key and colon")
        if flow and not quoted and self.text[self.pos : self.pos + 1] not in {"", " ", ",", "}", "]"}:
            raise HeaderError(self.line, "expected space after an unquoted flow key")
        return key

    def value(self, path: Key, *, flow: bool = False) -> Any:
        if len(path) > 64:
            raise HeaderError(self.line, "header nesting exceeds 64")
        char = self.peek()
        self.locations[path] = self.line
        if char in {"'", '"'}:
            return self.quoted()
        if char in {"[", "{"}:
            self.pos += 1
            self.depth += 1
            mapping: dict[str, Any] = {}
            seq: list[Any] = []
            closing = "]" if char == "[" else "}"
            while not self.take(closing):
                if char == "[":
                    seq.append(self.value((*path, len(seq)), flow=True))
                else:
                    key = self.key(flow=True)
                    if key in mapping:
                        raise HeaderError(self.line, f"duplicate key {key}")
                    child = (*path, key)
                    if self.peek() in {",", "}"}:
                        self.locations[child] = self.line
                        mapping[key] = None
                    else:
                        mapping[key] = self.value(child, flow=True)
                if self.peek() != closing and not self.take(","):
                    raise HeaderError(self.line, f"expected comma or {closing}")
            self.depth -= 1
            return seq if char == "[" else mapping
        start = self.pos
        while self.pos < len(self.text):
            c = self.text[self.pos]
            if (flow and c in ",[]{}") or (c == "#" and (self.pos == start or self.text[self.pos - 1].isspace())):
                break
            self.pos += 1
        return scalar(self.text[start : self.pos].strip(), self.line)

    def ended(self) -> bool:
        char = self.peek()
        return not char or (char == "#" and self.pos > 0 and self.text[self.pos - 1].isspace())


@dataclass
class Line:
    number: int
    indent: int
    text: str


class Blocks:
    def __init__(self, lines: list[Line]) -> None:
        self.lines = lines
        self.pos = 0
        self.locations: Locations = {(): 1}

    def following(self) -> Line:
        if self.pos == len(self.lines):
            raise HeaderError(self.lines[-1].number, "unclosed flow collection")
        row = self.lines[self.pos]
        self.pos += 1
        return row

    def block(self, path: Key, indent: int) -> Any:
        if len(path) > 64:
            raise HeaderError(self.lines[self.pos].number, "header nesting exceeds 64")
        seq: list[Any] = []
        mapping: dict[str, Any] = {}
        sequence = bool(re.match(r"^-(?: |$)", self.lines[self.pos].text))
        while self.pos < len(self.lines) and self.lines[self.pos].indent == indent:
            row = self.lines[self.pos]
            self.pos += 1
            item = re.match(r"^-( +|$)", row.text)
            if sequence != bool(item):
                raise HeaderError(row.number, "mixed mapping and sequence")
            cursor = Inline(row.text, row.number, self.locations, self.following)
            if item:
                cursor.pos = item.end()
                key: str | int = len(seq)
            elif not mapping and not seq and row.text.startswith(("{", "[")):
                obj = cursor.value(path)
                if not cursor.ended():
                    raise HeaderError(row.number, "unexpected content after flow mapping")
                return obj
            else:
                key = cursor.key()
                if cursor.pos < len(row.text) and row.text[cursor.pos] != " ":
                    raise HeaderError(row.number, "expected space after mapping colon")
                if key in mapping:
                    raise HeaderError(row.number, f"duplicate key {key}")
            child = (*path, key)
            self.locations[child] = row.number
            rest = row.text[cursor.pos :]
            if item and (
                re.match(r"^-(?: |$)", rest)
                or re.match(r"""(?:[\w./>\-]+|'(?:[^']|'')*'|"(?:[^"\\]|\\.)*") *(?=: +|:$)""", rest)
            ):
                self.lines.insert(self.pos, Line(row.number, indent + cursor.pos, rest))
                value = self.block(child, indent + cursor.pos)
            elif cursor.ended():
                value = None
                if self.pos < len(self.lines):
                    nxt = self.lines[self.pos]
                    if nxt.indent > indent or (not item and nxt.indent == indent and re.match(r"^-(?: |$)", nxt.text)):
                        value = self.block(child, nxt.indent)
            else:
                value = cursor.value(child)
                if not cursor.ended():
                    raise HeaderError(row.number, "unexpected content after value")
            if isinstance(key, str):
                mapping[key] = value
            else:
                seq.append(value)
            if self.pos < len(self.lines) and self.lines[self.pos].indent > indent:
                raise HeaderError(self.lines[self.pos].number, "unexpected indentation or multiline scalar")
            if sequence and self.pos < len(self.lines) and not re.match(r"^-(?: |$)", self.lines[self.pos].text):
                break
        return seq if sequence else mapping


def header(text: str) -> Header | None:
    """Read the optional leading fence; a present but malformed header is never treated as prose."""
    raw = text.splitlines(keepends=True)
    if not raw or raw[0].rstrip("\r\n") != "---":
        return None
    lines = []
    for i, raw_line in enumerate(raw[1:], 2):
        line = raw_line.rstrip("\r\n")
        if line == "---":
            break
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if re.search(r"[\x00-\x1f\x7f]", line):
            raise HeaderError(i, "control characters and tabs are not supported")
        lines.append(Line(i, len(line) - len(line.lstrip(" ")), line.lstrip(" ")))
    else:
        raise HeaderError(1, "unclosed header")
    parser = Blocks(lines)
    fields = parser.block((), lines[0].indent) if lines else {}
    if parser.pos != len(lines):
        raise HeaderError(lines[parser.pos].number, "unexpected indentation or second root")
    if not isinstance(fields, dict):
        raise HeaderError(2, "header must be a mapping")
    return Header(fields, parser.locations, "".join(raw[i:]))
