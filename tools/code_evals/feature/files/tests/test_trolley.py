import unittest

from opal_stacks.manifest import manifest


class TrolleyTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(manifest("high low", "", 3, []), "")

    def test_hold(self):
        self.assertEqual(manifest("elm", "", 2, ["elm A1 held", "elm A2 ready"]), "01  A2")

    def test_capacity(self):
        lines = ["elm B1 ready", "elm B2 ready"]
        self.assertEqual(manifest("elm", "", 1, lines), "01  B1")

    def test_zero(self):
        self.assertEqual(manifest("elm", "elm", 0, ["elm B1 ready"]), "")

    def test_negative(self):
        with self.assertRaisesRegex(ValueError, "negative capacity"):
            manifest("elm", "", -2, [])
