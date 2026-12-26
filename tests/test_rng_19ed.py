#!/usr/bin/env python3
"""Tests for G147: tools/rng_19ed_audit.py, docs/rng-audit.md G147 section, tests/fixtures/rng-19ed.json.

Verifies:
  1. Offline and live Unicorn --check match fixture and G147 section of docs/rng-audit.md.
  2. Zero constant columns in G147 tables and zero /tmp/ paths.
  3. Three real LE:1 x86 byte-patch sabotages (14188 sound 9E69 call, 11FA4 curse mask,
     20D83 AI garrison mask) visibly alter Unicorn outputs.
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

import rng_19ed_audit as r19  # noqa: E402


class TestRng19edAudit(unittest.TestCase):
    def test_offline_check_and_table_hygiene(self) -> None:
        env = dict(os.environ)
        env.pop("NORTHWIND_GAME", None)
        env.pop("NORTHWIND_DUMPS", None)
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "rng_19ed_audit.py"), "--check"],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}")

        doc_text = (REPO_ROOT / "docs" / "rng-audit.md").read_text(encoding="utf-8")
        self.assertIn(r19.SECTION_HEADER, doc_text)
        g147_part = doc_text.split(r19.SECTION_HEADER, 1)[1]
        self.assertNotIn("/tmp/", g147_part)

        fx = json.loads((REPO_ROOT / "tests" / "fixtures" / "rng-19ed.json").read_text(encoding="utf-8"))
        self.assertEqual(len(fx["dumps"]), 3)
        self.assertTrue(all(fx["port_symbols"].values()))

        # Check zero constant columns in G147 tables
        tables: list[list[str]] = []
        cur: list[str] = []
        for line in g147_part.splitlines():
            if line.strip().startswith("|") and line.strip().endswith("|"):
                cur.append(line)
            elif cur:
                tables.append(cur)
                cur = []
        if cur:
            tables.append(cur)
        self.assertGreaterEqual(len(tables), 2)
        for ti, tbl in enumerate(tables):
            if len(tbl) < 4:
                continue
            headers = [c.strip() for c in tbl[0].strip().strip("|").split("|")]
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in tbl[2:]]
            for ci, h in enumerate(headers):
                vals = {r[ci] for r in rows if ci < len(r)}
                self.assertGreater(len(vals), 1, msg=f"G147 table #{ti + 1} constant column {h!r}: {vals}")

    def test_live_unicorn_and_three_x86_sabotages(self) -> None:
        game_env = os.environ.get("NORTHWIND_GAME")
        dumps_env = os.environ.get("NORTHWIND_DUMPS")
        if not game_env or not dumps_env or not (Path(game_env) / "NORWIND.EXE").exists():
            self.skipTest("NORTHWIND_GAME / NORTHWIND_DUMPS not set")
        game_dir = Path(game_env)
        dumps_dir = Path(dumps_env)

        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "rng_19ed_audit.py"), "--check"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}")

        # Sabotage 1: NOP out LE1:0x14188 (call 0x9e69 -> 5 bytes) on war1 sound_on
        war1_path = dumps_dir / "v16/war1-300.json"
        base_war1 = r19._measure_dump(game_dir, war1_path, sound_on=True)
        self.assertGreater(base_war1["total_19ed_draws"], 0)
        sab_war1 = r19._measure_dump(game_dir, war1_path, sound_on=True, le1_patches=[(0x14188, b"\x90" * 5)])
        self.assertLess(sab_war1["total_19ed_draws"], base_war1["total_19ed_draws"])

        # Sabotage 2: Patch LE1:0x11FA4 (test al, 3 -> test al, 0) in 11F9F
        base_shift = r19._run_shift_experiment(game_dir)
        sab_flee = r19._run_shift_experiment(game_dir, le1_patches=[(0x11FA4, b"\xa8\x00")])
        self.assertEqual(sab_flee["flee_11f9f"][0]["fled_s"], 16)
        self.assertNotEqual(sab_flee["flee_11f9f"][0]["fled_s"], base_shift["flee_11f9f"][0]["fled_s"])

        # Sabotage 3: Patch LE1:0x20D83 (test eax, 7 -> test eax, 0) in 20D7E
        sab_gar = r19._run_shift_experiment(game_dir, le1_patches=[(0x20D83, b"\xa9\x00\x00\x00\x00")])
        self.assertEqual(sab_gar["garrison_20d7e"][0]["moved_s"], 16)
        self.assertNotEqual(sab_gar["garrison_20d7e"][0]["moved_s"], base_shift["garrison_20d7e"][0]["moved_s"])


if __name__ == "__main__":
    unittest.main()
