from collections.abc import Iterable

from opal_stacks.catalogue import Circuit, read_slips
from opal_stacks.trolley import load_trolley


def manifest(shelves: str, last: str, capacity: int, journal: Iterable[str]) -> str:
    route = Circuit(tuple(shelves.split()))
    slips = read_slips(journal)
    labels = load_trolley(route, slips, last or None, capacity)
    return "\n".join(f"{slot:02d}  {label}" for slot, label in enumerate(labels, 1))
