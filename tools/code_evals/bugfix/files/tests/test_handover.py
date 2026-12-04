import unittest

from bracken_bells.report import handover
from bracken_bells.wire import read_journal


def sheet(*lines: str):
    return handover(read_journal(lines))


class HandoverTests(unittest.TestCase):
    def test_empty_sequence(self):
        self.assertEqual(sheet().sequence, ())

    def test_desk_counts(self):
        result = sheet("wing blue 4 lift", "loft blue 9 hold")
        self.assertEqual(result.calls_by_desk, {"wing": 1, "loft": 1})

    def test_reconnect(self):
        result = sheet("loft blue 7 bow", "loft blue 8 dark", "loft blue 7 bow")
        self.assertEqual(result.sequence, ("bow", "dark"))

    def test_render(self):
        self.assertEqual(sheet("arch red 5 rise").render(), "Cues: rise\nDesks: arch=1")
