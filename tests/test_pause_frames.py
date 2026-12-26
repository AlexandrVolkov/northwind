#!/usr/bin/env python3
"""G138 tests: live 32-frame Unicorn --check + 3 real LE:1 x86 byte-patch sabotages."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import pause_frames_audit as audit  # noqa: E402


class PauseFramesAuditTests(unittest.TestCase):
    def test_check_cli_and_fixture_invariants(self) -> None:
        cmd = [sys.executable, str(ROOT / "tools/pause_frames_audit.py"), "--check"]
        res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, f"stdout={res.stdout}\nstderr={res.stderr}")

        fixture = json.loads((ROOT / "tests/fixtures/pause-frames.json").read_text(encoding="utf-8"))
        self.assertEqual(fixture["frames_per_state"], 32)
        by_id = {s["id"]: s for s in fixture["states"]}

        # Play max speed: 32 world steps, 16 object updates, 16 palette fades, 32 F5CE
        self.assertEqual(by_id["play_max_speed"]["services"]["42BB"], 16)
        self.assertEqual(by_id["play_max_speed"]["services"]["F5CE"], 32)
        self.assertEqual(by_id["play_max_speed"]["counters"]["19ED"], 2)

        # Play min speed: 30 frames [1C4E]=0 -> 44C0/9BF9_frame/C06E/9D39 keep running, world steps only twice
        self.assertEqual(by_id["play_min_speed"]["services"]["96CD"], 2)
        self.assertEqual(by_id["play_min_speed"]["services"]["44C0"], 32)
        self.assertEqual(by_id["play_min_speed"]["services"]["C06E"], 16)

        # True Pause (112F1) & Campaign Map (19A41): 0 for ALL mission services
        for sid in ("pause_busy_wait_112f1", "campaign_map_19a41"):
            self.assertEqual(by_id[sid]["services"]["42BB"], 0)
            self.assertEqual(by_id[sid]["services"]["C06E"], 0)
            self.assertEqual(by_id[sid]["services"]["44C0"], 0)
        self.assertEqual(by_id["campaign_map_19a41"]["services"]["19A41"], 32)

        # F5CE window filter: blocks 0x31, 0x32, 0x02; allows 0x2F and 0x33
        self.assertEqual(by_id["menu_open_2f"]["services"]["F5CE"], 32)
        self.assertEqual(by_id["item_window_33"]["services"]["F5CE"], 32)
        self.assertEqual(by_id["manuscript_open_31"]["services"]["F5CE"], 0)
        self.assertEqual(by_id["lab_dialog_32"]["services"]["F5CE"], 0)
        self.assertEqual(by_id["diplomacy_open_02"]["services"]["F5CE"], 0)

    def test_real_x86_sabotage_in_unicorn(self) -> None:
        game_env = os.environ.get("NORTHWIND_GAME", "")
        if not game_env or not (Path(game_env) / "NORWIND.EXE").is_file():
            self.skipTest("NORTHWIND_GAME not set; live Unicorn sabotage requires original binaries")
        game = Path(game_env)

        # 1. Patch LE1:0xF5E5 (cmp al, 0x31 -> cmp al, 0x77): manuscript 0x31 must stop blocking F5CE!
        sab1 = {s["id"]: s for s in audit.run_all_states(game, le1_patches=[(0xF5E5, b"\x77")])}
        self.assertEqual(sab1["manuscript_open_31"]["services"]["F5CE"], 32)
        self.assertEqual(sab1["manuscript_open_31"]["counters"]["19ED"], 2)

        # 2. Patch LE1:0xC07D (jb 0xC0A3 -> jmp 0xC0A3, 0x72 -> 0xEB): C06E must drop to 0!
        sab2 = {s["id"]: s for s in audit.run_all_states(game, le1_patches=[(0xC07D, b"\xeb")])}
        self.assertEqual(sab2["play_max_speed"]["services"]["C06E"], 0)
        self.assertEqual(sab2["play_min_speed"]["services"]["C06E"], 0)

        # 3. NOP out LE1:0x42C2 (je 0x43AF — 6 bytes): bypasses [1C4E]==0 gate in 42BB!
        sab3 = {s["id"]: s for s in audit.run_all_states(game, le1_patches=[(0x42C2, b"\x90" * 6)])}
        self.assertEqual(sab3["play_min_speed"]["services"]["42BB"], 16)


if __name__ == "__main__":
    unittest.main()
