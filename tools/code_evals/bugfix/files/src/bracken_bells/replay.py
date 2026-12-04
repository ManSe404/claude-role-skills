"""Collapse the duplicate receipts that a desk can send while reconnecting."""

from collections.abc import Iterable, Iterator

from bracken_bells.wire import Receipt


def collapse_desk_echoes(records: Iterable[Receipt]) -> Iterator[Receipt]:
    seen: set[int] = set()
    for receipt in records:
        if receipt.stamp in seen:
            continue
        seen.add(receipt.stamp)
        yield receipt
