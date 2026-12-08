import copy
import unittest

from execute_predecision_import import restore_comparison


class RestoreComparisonTests(unittest.TestCase):
    def setUp(self):
        columns = [dict(table_name="bills", column_name=name, ordinal_position=i,
                        dtd_identifier=str(i), column_default="0", data_type="integer")
                   for i, name in enumerate(("one", "two"), 1)]
        self.original = dict(rows={"bills": {"fixture": "original"}}, schema=dict(
            columns=columns, security={"bills": [True, False, None, "owner"]},
            constraints=[{"name": "a"}, {"name": "b"}, {"name": "a"}]))
        self.defaults = [["bills", "one", "0"], ["bills", "two", "0"]]
        self.other_defaults = copy.deepcopy(self.defaults)
        self.other = copy.deepcopy(self.original)

    def equal(self):
        return restore_comparison(self.original, self.defaults) == restore_comparison(
            self.other, self.other_defaults)

    def test_physical_gap(self):
        self.other["schema"]["columns"][1].update(ordinal_position=4, dtd_identifier="4")
        self.assertTrue(self.equal())

    def test_column_order(self):
        a, b = self.other["schema"]["columns"]
        a["column_name"], b["column_name"] = b["column_name"], a["column_name"]
        self.assertFalse(self.equal())

    def test_descriptor_not_derived_from_slot(self):
        self.other["schema"]["columns"][0]["dtd_identifier"] = "unexpected"
        with self.assertRaises(ValueError):
            self.equal()

    def test_constraint_order(self):
        self.other["schema"]["constraints"].sort(key=lambda c: c["name"])
        self.assertTrue(self.equal())

    def test_constraint_multiplicity_and_definition(self):
        items = self.original["schema"]["constraints"]
        for changed in (items[1:], items + [items[0]], [*items[:2], {"name": "changed"}]):
            with self.subTest(changed=changed):
                self.other["schema"]["constraints"] = changed
                self.assertFalse(self.equal())

    def test_default_change(self):
        self.other_defaults[0][2] = "1"
        self.assertFalse(self.equal())

    def test_data_change(self):
        self.other["rows"]["bills"]["fixture"] = "different"
        self.assertFalse(self.equal())


    def test_default_rendering_uses_canonical_expression(self):
        self.defaults[0][2] = self.other_defaults[0][2] = "extensions.uuid_generate_v4()"
        self.original["schema"]["columns"][0]["column_default"] = "uuid_generate_v4()"
        self.other["schema"]["columns"][0]["column_default"] = "extensions.uuid_generate_v4()"
        self.assertTrue(self.equal())

    def test_default_added_or_removed(self):
        for original, changed in ((None, "0"), ("0", None)):
            with self.subTest(original=original, changed=changed):
                self.defaults[0][2], self.other_defaults[0][2] = original, changed
                self.assertFalse(self.equal())

    def test_default_coverage(self):
        for entries in (self.defaults[:1], self.defaults + self.defaults[:1],
                        self.defaults + [["bills", "unknown", None]]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                restore_comparison(self.other, entries)
