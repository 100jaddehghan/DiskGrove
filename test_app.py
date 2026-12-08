import os
from pathlib import Path
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from app import QApplication, Item, Window


class ScanStatusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.application = QApplication.instance() or QApplication([])

    def test_failed_scan_identifies_retained_results_until_next_success(self):
        window = Window()
        self.addCleanup(window.close)
        first = Path("first")
        missing = Path("missing")
        next_folder = Path("next")
        item = Item(first / "report.txt", 1024, False)

        window.ready(missing, "not found")
        self.assertNotIn("previous results", window.status.text())

        window.ready(first, ([item], 0))
        window.ready(missing, "not found")
        self.assertIn("Could not scan missing: not found", window.status.text())
        self.assertIn("Showing previous results for first", window.status.text())
        self.assertEqual(window.map.items, [item])
        self.assertEqual(window.size.text(), "1.0 KiB")

        window.ready(next_folder, ([], 0))
        self.assertEqual(window.status.text(), str(next_folder))
        self.assertEqual(window.map.items, [])
        self.assertEqual(window.size.text(), "0 B")
