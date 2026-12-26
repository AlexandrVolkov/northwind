import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
ROWS = json.loads((ROOT / "tests/fixtures/save-ui-fields.json").read_text())


class SaveUiTests(unittest.TestCase):
    def test_excluded_fields_and_positive_controls(self):
        base = ROWS["base"]
        for mode in ("single", "group", "window", "widget"):
            row = ROWS[mode]
            self.assertNotEqual(row["ui"], base["ui"])
            self.assertEqual(row["bytes"], base["bytes"])
            self.assertEqual(row["sha256"], base["sha256"])
        for mode in ("object", "clock", "rng"):
            self.assertEqual(ROWS[mode]["ui"], base["ui"])
            self.assertNotEqual(ROWS[mode]["sha256"], base["sha256"])

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "requires original game")
    def test_unicorn(self):
        from save_ui_fields import capture

        self.assertEqual(capture(Path(os.environ["NORTHWIND_GAME"])), ROWS)
