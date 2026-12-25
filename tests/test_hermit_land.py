#!/usr/bin/env python3
"""tools/make_hermit_land_oracle.py: the land of the hermits (docs/hermit-land.md)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))


class HermitLandTests(unittest.TestCase):
    def test_the_units_count_for_some_of_them_only(self) -> None:
        cases = json.loads((ROOT / "tests/fixtures/hermit-land.json").read_text(encoding="utf-8"))["cases"]
        self.assertEqual(len(cases), 40)
        for c in cases:
            self.assertEqual(c["buildings"] & ~c["everything"], 0)
            owners = {c["objects"][k]["owner"] for k in c["listed"] if c["objects"][k]["health"] > 0}
            self.assertLessEqual({o for o in (0, 1) if c["everything"] >> o & 1}, owners)
        self.assertGreater(sum(c["buildings"] != c["everything"] for c in cases), 8)

    @unittest.skipUnless((GAME / "NORWIND.EXE").exists(), "the game is not installed")
    def test_fixture_is_the_original(self) -> None:
        run = subprocess.run([sys.executable, str(ROOT / "tools/make_hermit_land_oracle.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
