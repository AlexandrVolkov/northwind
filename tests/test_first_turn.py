#!/usr/bin/env python3
"""tools/make_first_turn_oracle.py: the first turn of a unit without health (docs/handover-pass.md)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))


class FirstTurnTests(unittest.TestCase):
    def test_what_the_script_does_before_the_death(self) -> None:
        cases = json.loads((ROOT / "tests/fixtures/first-turn.json").read_text(encoding="utf-8"))["cases"]
        self.assertEqual(len(cases), 89)
        for c in cases:
            before = bytes.fromhex(c["before"]); after = bytes.fromhex(c["rows"][0]["record"]); name = f"{c['army']}:{c['template']}"
            self.assertFalse(after[0x14] & 0x80, name)
            self.assertEqual(bool(c["rows"][0]["fog"]), bool(before[0x14] & 0x80), name)   # only a new object opens the fog
            if (c["army"], c["template"]) in ((0, 8), (0, 11), (1, 16), (1, 17)):
                self.assertEqual(after[0x0E], 10 if c["army"] == 0 else 15, name); self.assertEqual(after[0x31], 0, name)
                if not c["given"]:
                    self.assertEqual(any(e[0] == 1 for e in c["effects"]), before[0x31] != 0, name)   # the load falls to the ground
            if (c["army"], c["template"]) in ((0, 16), (0, 26)):   # without a crew FS:E1 does not count +2E
                self.assertEqual(after[0x2E], 0 if before[0x31] == 0xFF else 1, name)

    @unittest.skipUnless((GAME / "NORWIND.EXE").exists(), "the game is not installed")
    def test_fixture_is_the_original(self) -> None:
        run = subprocess.run([sys.executable, str(ROOT / "tools/make_first_turn_oracle.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
