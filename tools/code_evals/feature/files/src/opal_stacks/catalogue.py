from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class Slip:
    shelf: str
    accession: str
    ready: bool


def read_slips(lines: Iterable[str]) -> list[Slip]:
    """Read slips in submission order. A held slip keeps its place on paper."""
    slips = []
    accessions = set()
    for line in lines:
        if not line.strip() or line.startswith("#"):
            continue
        fields = line.split()
        if len(fields) != 3:
            raise ValueError("expected shelf, accession and status")
        shelf, accession, status = fields
        if accession in accessions:
            raise ValueError(f"accession already queued: {accession}")
        if status not in {"ready", "held"}:
            raise ValueError(f"unknown status: {status}")
        accessions.add(accession)
        slips.append(Slip(shelf, accession, status == "ready"))
    return slips


@dataclass(frozen=True)
class Circuit:
    shelves: tuple[str, ...]

    def __post_init__(self) -> None:
        if len(set(self.shelves)) != len(self.shelves):
            raise ValueError("a shelf occurs twice on the circuit")
