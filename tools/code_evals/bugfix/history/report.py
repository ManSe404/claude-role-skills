"""Produce a sheet for one desk book at a time."""

from collections.abc import Iterable

from bracken_bells.replay import collapse_desk_echoes
from bracken_bells.wire import Receipt


def book_sheet(desk: str, book: str, journal: Iterable[Receipt]) -> tuple[str, ...]:
    selected = (r for r in journal if (r.desk, r.book) == (desk, book))
    return tuple(r.cue for r in collapse_desk_echoes(selected))
