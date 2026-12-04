"""The line journal exported by a cue desk after a rehearsal."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass


@dataclass(frozen=True)
class Receipt:
    desk: str
    book: str
    stamp: int
    cue: str

    @classmethod
    def parse(cls, line: str) -> "Receipt":
        fields = line.split()
        if len(fields) != 4:
            raise ValueError("expected desk, book, stamp and cue")
        desk, book, raw, cue = fields
        if not raw.isascii() or not raw.isdigit():
            raise ValueError("stamp must be a nonnegative integer")
        return cls(desk, book, int(raw), cue)


def read_journal(lines: Iterable[str]) -> Iterator[Receipt]:
    for number, line in enumerate(lines, 1):
        if line.strip() and not line.lstrip().startswith("#"):
            try:
                yield Receipt.parse(line)
            except ValueError as exc:
                raise ValueError(f"journal line {number}: {exc}") from exc
