"""Produce the caller's handover sheet in the order cues arrived."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from bracken_bells.replay import collapse_desk_echoes
from bracken_bells.wire import Receipt


@dataclass(frozen=True)
class Handover:
    sequence: tuple[str, ...]
    calls_by_desk: dict[str, int]

    def render(self) -> str:
        counts = " ".join(f"{desk}={n}" for desk, n in sorted(self.calls_by_desk.items()))
        return f"Cues: {' '.join(self.sequence)}\nDesks: {counts}"


def handover(receipts: Iterable[Receipt]) -> Handover:
    cues = []
    counts: Counter[str] = Counter()
    for receipt in collapse_desk_echoes(receipts):
        cues.append(receipt.cue)
        counts[receipt.desk] += 1
    return Handover(tuple(cues), dict(counts))
