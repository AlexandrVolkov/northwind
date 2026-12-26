#!/usr/bin/env python3
"""Tests for G145: tools/building_button4_audit.py, docs/building-button4.md, tests/fixtures/building-button4.json.

Verifies:
  1. Offline and live Unicorn --check match fixture & doc byte-for-byte.
  2. All tables in docs/building-button4.md have zero constant columns and zero /tmp/ paths.
  3. Three real x86/WRK byte-patch sabotages (ARMY__02.WRK:0x1F5 bit 10h set, LE1:0xAA48
     queue-empty reset, LE1:0x6EE2 panel bit-shift) visibly alter Unicorn outputs.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

import building_button4_audit as bba  # noqa: E402


class TestBuildingButton4Audit(unittest.TestCase):
    def test_offline_check_and_table_hygiene(self) -> None:
        env = dict(os.environ)
        env.pop("NORTHWIND_GAME", None)
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "building_button4_audit.py"), "--check"],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}")

        doc_text = (REPO_ROOT / "docs" / "building-button4.md").read_text(encoding="utf-8")
        self.assertNotIn("/tmp/", doc_text)

        fx = json.loads((REPO_ROOT / "tests" / "fixtures" / "building-button4.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fx["cases"]), 24)
        self.assertTrue(all(fx["port_symbols"].values()))

        # Check zero constant columns in every Markdown table
        tables: list[list[str]] = []
        cur: list[str] = []
        for line in doc_text.splitlines():
            if line.strip().startswith("|") and line.strip().endswith("|"):
                cur.append(line)
            elif cur:
                tables.append(cur)
                cur = []
        if cur:
            tables.append(cur)
        self.assertGreaterEqual(len(tables), 3)
        for ti, tbl in enumerate(tables):
            if len(tbl) < 4:
                continue
            headers = [c.strip() for c in tbl[0].strip().strip("|").split("|")]
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in tbl[2:]]
            for ci, h in enumerate(headers):
                vals = {r[ci] for r in rows if ci < len(r)}
                self.assertGreater(len(vals), 1, msg=f"Table #{ti + 1} constant column {h!r}: {vals}")

    def test_live_unicorn_and_three_real_sabotages(self) -> None:
        game_env = os.environ.get("NORTHWIND_GAME")
        if not game_env or not (Path(game_env) / "NORWIND.EXE").exists():
            self.skipTest("NORTHWIND_GAME not set")
        game_dir = Path(game_env)

        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "building_button4_audit.py"), "--check"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}")

        base = {c["id"]: c for c in bba.run_all_cases(game_dir)["cases"]}
        self.assertEqual(base["p02_idle_1q"]["out_0f"], "0x34")
        self.assertTrue(base["p02_idle_1q"]["slot4_visible"])
        self.assertEqual(base["p02_done_aa48"]["out_0f"], "0x24")
        self.assertFalse(base["p02_done_aa48"]["slot4_visible"])

        # Sabotage 1: NOP out ARMY__02.WRK:0x1F5 (or byte [esi+0x0f], 0x10 -> 80 4E 0F 10)
        s1 = {c["id"]: c for c in bba.run_all_cases(game_dir, wrk2_patches=[(0x1F5, b"\x90\x90\x90\x90")])["cases"]}
        self.assertEqual(s1["p02_idle_1q"]["out_0f"], "0x24")
        self.assertFalse(s1["p02_idle_1q"]["slot4_visible"])

        # Sabotage 2: Patch LE1:0xAA48 (mov byte [esi+0x0f], 0x24 -> 0x34) so slot 4 stays stuck on empty queue
        s2 = {c["id"]: c for c in bba.run_all_cases(game_dir, le1_patches=[(0xAA48, b"\xc6\x46\x0f\x34")])["cases"]}
        self.assertEqual(s2["p02_done_aa48"]["out_0f"], "0x34")
        self.assertTrue(s2["p02_done_aa48"]["slot4_visible"])

        # Sabotage 3: NOP out LE1:0x6EE2 (shr ch, 1 -> D0 ED) so 6EC1 fails to decode bit 4 into slot 4
        s3 = {c["id"]: c for c in bba.run_all_cases(game_dir, le1_patches=[(0x6EE2, b"\x90\x90")])["cases"]}
        self.assertNotEqual(s3["p02_idle_1q"]["visible_buttons"], base["p02_idle_1q"]["visible_buttons"])


if __name__ == "__main__":
    unittest.main()
