import unittest

from bracken_bells.wire import Receipt, read_journal


class JournalTests(unittest.TestCase):
    def test_blank_and_comment(self):
        self.assertEqual(list(read_journal(["", "  # a comment"])), [])

    def test_fields(self):
        self.assertEqual(Receipt.parse("wing  dusk   03 fade"), Receipt("wing", "dusk", 3, "fade"))

    def test_position_on_bad_stamp(self):
        with self.assertRaisesRegex(ValueError, "journal line 2"):
            list(read_journal(["wing dusk 1 lift", "wing dusk -1 drop"]))

    def test_truncated_line(self):
        with self.assertRaisesRegex(ValueError, "expected desk"):
            Receipt.parse("wing 4 raise")
