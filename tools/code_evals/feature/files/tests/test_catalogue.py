import unittest

from opal_stacks.catalogue import Circuit, Slip, read_slips


class CatalogueTests(unittest.TestCase):
    def test_annotations(self):
        self.assertEqual(read_slips(["# shift change", "", "jade X1 held"]), [Slip("jade", "X1", False)])

    def test_unique_accession(self):
        with self.assertRaisesRegex(ValueError, "already queued"):
            read_slips(["kelp RR ready", "kelp RR held"])

    def test_unknown_status(self):
        with self.assertRaisesRegex(ValueError, "unknown status"):
            read_slips(["bay F2 gone"])

    def test_repeated_shelf(self):
        with self.assertRaisesRegex(ValueError, "twice"):
            Circuit(("fern", "fern"))
