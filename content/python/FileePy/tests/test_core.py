"""Framework tests (no third-party packages required)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fileepy import RoutePlanner, registry
from fileepy.core.errors import UnsupportedConversion
from fileepy.core.pipeline import _all_converters


class RegistryTests(unittest.TestCase):
    def test_format_count(self):
        self.assertGreaterEqual(len(registry.all()), 80)

    def test_alias_lookup(self):
        self.assertEqual(registry.get("jpeg").id, "jpg")
        self.assertEqual(registry.require(".PNG").name, "PNG")

    def test_unknown_format(self):
        self.assertIsNone(registry.get("definitely_not_a_format"))


class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _all_converters()  # ensure edges registered

    def test_direct(self):
        steps = RoutePlanner().plan("png", "jpg")
        self.assertEqual([str(s) for s in steps], ["png->jpg"])

    def test_multi_hop(self):
        steps = RoutePlanner().plan("epub", "pdf")
        self.assertGreaterEqual(len(steps), 2)

    def test_data_chain(self):
        steps = RoutePlanner().plan("docx", "xlsx")
        self.assertIn("csv", [s.target for s in steps])

    def test_unsupported(self):
        with self.assertRaises(UnsupportedConversion):
            RoutePlanner().plan("stl", "docx")

    def test_same_format(self):
        self.assertEqual(RoutePlanner().plan("png", "png"), [])


class ConverterTests(unittest.TestCase):
    def test_converters_loaded(self):
        self.assertGreaterEqual(len(_all_converters()), 20)

    def test_status_honest(self):
        for conv in _all_converters():
            ok, reason = conv.status()
            self.assertIsInstance(ok, bool)
            if not ok:
                self.assertTrue(reason)


if __name__ == "__main__":
    unittest.main()
