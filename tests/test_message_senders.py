#!/usr/bin/env python3
"""G135 tests: live Unicorn re-execution check + real x86/WRK/LE3 machine-code sabotage."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import message_senders_audit as audit  # noqa: E402


class MessageSendersAuditTests(unittest.TestCase):
    def test_check_cli_and_fixture_invariants(self) -> None:
        cmd = [sys.executable, str(ROOT / "tools/message_senders_audit.py"), "--check"]
        res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, f"stdout={res.stdout}\nstderr={res.stderr}")

        fixture = json.loads((ROOT / "tests/fixtures/message-senders.json").read_text(encoding="utf-8"))
        self.assertEqual(len(fixture["le1_senders"]), 31)
        self.assertEqual(len(fixture["wrk_senders"]), 79)
        self.assertEqual(len(fixture["ef3f_reactions"]), 52)

        # Verify G109 correction: 0x0A and 0x0B are never emitted to EDD5 anywhere.
        all_types: set[int] = set()
        for row in fixture["le1_senders"]:
            all_types.update(row["types"])
        for row in fixture["wrk_senders"]:
            all_types.add(row["type"])
        for row in fixture["ef3f_reactions"]:
            all_types.add(row["type"])
        self.assertNotIn(0x0A, all_types)
        self.assertNotIn(0x0B, all_types)
        # Verify 0x0F mutiny/betrayal is captured at LE1:0x11886.
        row_11886 = next(r for r in fixture["le1_senders"] if r["addr"] == "0x11886")
        self.assertEqual(row_11886["types"], [0x0F])

    def test_real_binary_sabotage_in_unicorn(self) -> None:
        game_env = os.environ.get("NORTHWIND_GAME", "")
        if not game_env or not (Path(game_env) / "NORWIND.EXE").is_file():
            self.skipTest("NORTHWIND_GAME not set; live Unicorn sabotage requires original binaries")
        game_dir = Path(game_env)

        # 1. Patch LE:1 0x2376B (mov al, 0x05 -> mov al, 0x04) and re-run Unicorn.
        le1_sab = audit.execute_all_le1_senders(game_dir, le1_patches=[(0x2376B, bytes([0x04]))])
        row_2376e = next(r for r in le1_sab if r["addr"] == "0x2376E")
        self.assertEqual(row_2376e["types"], [0x04], "LE1 byte patch must change 0x2376E AL from 0x05 to 0x04")

        # 2. Patch LE:3 0xDDB + 36 (0x14 -> 0x00) and re-run EF3F in Unicorn.
        ef3f_sab = audit.execute_ef3f_tables(game_dir, le3_patches=[(0xDDB + 36, bytes([0x00]))])
        self.assertEqual(len(ef3f_sab), 51, "Zeroing LE:3 DDB+36 must remove exactly 1 EF3F reaction")
        self.assertFalse(
            any(r["table"] == "0xDDB" and r["rel_to_bh"] == 3 and r["rel_to_bl"] == 0 for r in ef3f_sab),
            "Patched EF3F cell (0xDDB, rel_to_bh=3, rel_to_bl=0) must no longer fire",
        )

        # 3. Patch ARMY__03.WRK 0x1FCB (Garik mov al, 0x79 -> mov al, 0x59) and re-run WRK in Unicorn.
        wrk_sab = audit.execute_all_wrk_senders(game_dir, wrk_patches=[(0x1FCB, bytes([0x59]))])
        row_1fcc = next(r for r in wrk_sab if r["offset"] == "0x1FCC")
        self.assertEqual(row_1fcc["type"], 0x59, "WRK byte patch must change Garik 0x1FCC AL from 0x79 to 0x59")


if __name__ == "__main__":
    unittest.main()
