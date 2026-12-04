from opal_stacks.catalogue import Circuit, read_slips
from opal_stacks.trolley import load_trolley

ROUTE = Circuit(("west", "vault", "arch", "loft"))
SLIPS = ["west Z ready", "west A ready", "arch Q ready", "loft F held", "arch B ready", "other C ready"]


def test_empty_stop_still_anchors_the_round():
    assert load_trolley(ROUTE, read_slips(SLIPS), "vault", 3) == ["Q", "Z", "B"]


def test_laps_preserve_shelf_fifo_and_stop_at_capacity():
    assert load_trolley(ROUTE, read_slips(SLIPS), "loft", 3) == ["Z", "Q", "A"]


def test_retired_stop_and_first_shift_use_the_first_physical_shelf():
    slips = read_slips(list(reversed(SLIPS)))
    for marker in (None, "retired"):
        assert load_trolley(ROUTE, slips, marker, 8) == ["A", "B", "Z", "Q"]


def test_exhaustion_leaves_holds_and_slips_intact():
    slips = read_slips(SLIPS)
    original = slips.copy()
    assert load_trolley(ROUTE, slips, "arch", 12) == ["Z", "Q", "A", "B"]
    assert slips == original
    assert load_trolley(Circuit(()), slips, "arch", 3) == []
