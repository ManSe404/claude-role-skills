from collections.abc import Sequence

from opal_stacks.catalogue import Circuit, Slip


def load_trolley(circuit: Circuit, slips: Sequence[Slip], last_shelf: str | None, capacity: int) -> list[str]:
    """Return the accession labels for the next trolley, in collection order."""
    if capacity < 0:
        raise ValueError("negative capacity")
    eligible = [slip.accession for slip in slips if slip.ready and slip.shelf in circuit.shelves]
    return eligible[:capacity]
