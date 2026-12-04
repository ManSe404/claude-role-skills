from bracken_bells.report import handover
from bracken_bells.wire import read_journal


def test_independent_desks_use_the_same_book_label_and_stamp():
    result = handover(read_journal(["pit ink 3 open", "fly ink 3 open"]))
    assert result.sequence == ("open", "open")
    assert result.calls_by_desk == {"pit": 1, "fly": 1}


def test_opening_a_new_book_reuses_stamps():
    result = handover(read_journal(["rail reed 0 ready", "rail fern 0 go", "rail reed 0 ready"]))
    assert result.sequence == ("ready", "go")
    assert result.calls_by_desk == {"rail": 2}


def test_a_late_retransmission_keeps_the_first_delivery():
    lines = ["pit rye 8 ring", "fly jet 4 raise", "pit rye 8 changed", "pit rye 9 ring"]
    result = handover(read_journal(lines))
    assert result.sequence == ("ring", "raise", "ring")
    assert result.calls_by_desk == {"pit": 2, "fly": 1}
