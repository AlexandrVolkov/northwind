import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
FIXTURES = ROOT / "tests/fixtures"
ROWS = json.loads((FIXTURES / "absent-return.json").read_text())


class ReturnChecks(unittest.TestCase):
    def test_in_progress(self):
        self.assertEqual([(r["map"], r["step"]) for r in ROWS], [(1, 664), (9, 1174), (9, 1268)])
        for row, template, state in zip(ROWS, [9, 4, 2], [1, 1, 4], strict=True):
            self.assertEqual(row["character"], [1, 0])
            block = bytes.fromhex(row["squads"])
            self.assertEqual(len(block), 1 + 82 * block[0])
            self.assertGreater(block[0], 0)
            record = bytes.fromhex(next(o["raw"] for o in row["buildings"] if o["template"] == template))
            self.assertEqual(record[20], state)
            if state == 4:
                self.assertEqual(record[0x22], 10)

    def test_end_of_catchup(self):
        rows = json.loads((FIXTURES / "absent-player-world.json").read_text())["rows"]
        self.assertEqual(len(rows), 14)
        for r in rows:
            for key in ("objects", "squads", "resources", "rng", "time"):
                self.assertEqual(r["after"][key], r["restored"][key], (r["case"], key))

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "requires game")
    def test_native(self):
        from absent_return import probe

        self.assertEqual(probe(Path(os.environ["NORTHWIND_GAME"])), ROWS)
