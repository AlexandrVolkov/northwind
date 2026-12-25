#!/usr/bin/env python3
"""tools/make_handover_pass_oracle.py: the old record after D1BA (docs/handover-pass.md)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))


class HandoverPassTests(unittest.TestCase):
    def test_the_old_record_counts_six_turns(self) -> None:
        cases = json.loads((ROOT / "tests/fixtures/handover-pass.json").read_text(encoding="utf-8"))["cases"]
        self.assertEqual(len(cases), 50)
        for c in cases:
            health = [bytes.fromhex(r["old"])[0x19] for r in c["rows"]]
            own = c["kind"] != "given"   # the turn of the object itself: the first step comes at once
            self.assertEqual(health[0], 0 if c["name"].startswith(("given", "crew")) else 0xFF, c["name"])
            gone = next(i for i, r in enumerate(c["rows"]) if not r["in_chain"])
            self.assertEqual(health[gone], 0xFA, c["name"])
            self.assertEqual(gone, 5 if own and c["kind"] == "capture" else 6, c["name"])

    @unittest.skipUnless((GAME / "NORWIND.EXE").exists(), "the game is not installed")
    def test_fixture_is_the_original(self) -> None:
        run = subprocess.run([sys.executable, str(ROOT / "tools/make_handover_pass_oracle.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
