"""Tests for G157: end-of-frame tail after leader departure (LE:1 103EC -> 319F..3221)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import exit_frame_tail_audit as mod


class ExitFrameTailTests(unittest.TestCase):
    def test_offline_fixture_doc_and_invariants(self) -> None:
        self.assertTrue(mod.FIXTURE_PATH.is_file(), f"Missing {mod.FIXTURE_PATH}")
        stored = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(stored["case_count"], 8)
        self.assertEqual(stored["maps_covered"], [1, 2, 6, 7])
        self.assertEqual(len(stored["source_sha256"]), 64)

        # Every named port symbol must exist on current main
        syms = mod.verify_port_symbols()
        for sym, ok in syms.items():
            self.assertTrue(ok, f"Port symbol missing: {sym}")

        # Delimited G157 section in docs/campaign-transition.md must match fixture
        expected = mod.render_markdown_section(stored)
        actual = mod.extract_doc_section()
        self.assertEqual(actual, expected)
        self.assertEqual(mod.check_no_constant_columns(actual), [])

        # No hardcoded /tmp/ paths
        self.assertNotIn("/tmp/", actual)
        self.assertNotIn("/tmp/", mod.FIXTURE_PATH.read_text(encoding="utf-8"))

        # Check key proven findings in fixture
        by_id = {c["id"]: c for c in stored["cases"]}
        self.assertEqual(by_id["m1_companion_same_pass"]["diff_full_vs_cut"]["squad_diff"]["count_delta"], 1)
        self.assertEqual(by_id["m7_companion_and_ai_build"]["diff_full_vs_cut"]["squad_diff"]["count_delta"], 1)
        self.assertTrue(by_id["m7_companion_and_ai_build"]["diff_full_vs_cut"]["store_changes"])
        self.assertTrue(by_id["m2_ai_build_and_pop"]["diff_full_vs_cut"]["store_changes"])
        self.assertTrue(by_id["m6_ai_build_and_msg"]["diff_full_vs_cut"]["store_changes"])
        self.assertTrue(by_id["m1_combat_and_msg_expire"]["diff_full_vs_cut"]["hp_changes"])
        self.assertTrue(by_id["m1_combat_and_msg_expire"]["diff_full_vs_cut"]["message_changes"])
        self.assertEqual(by_id["m1_port_hero_under_attack"]["diff_full_vs_port"]["squad_diff"]["hp_full"], [50])
        self.assertLess(by_id["m1_port_hero_under_attack"]["diff_full_vs_port"]["squad_diff"]["hp_other"][0], 50)
        self.assertTrue(by_id["m7_port_item_and_pop"]["diff_full_vs_port"]["item_timer_changes"])

    def test_live_unicorn_and_le1_sabotages(self) -> None:
        game = mod.resolve_game_dir()
        if game is None:
            self.skipTest("NORTHWIND_GAME not set")

        # 1. Full live --check must pass
        proc = subprocess.run(
            [sys.executable, str(TOOLS / "exit_frame_tail_audit.py"), "--check"],
            cwd=str(ROOT),
            env={**os.environ, "NORTHWIND_GAME": str(game)},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"live --check failed:\n{proc.stdout}\n{proc.stderr}")

        # 2. Sabotage 1: NOP call 0x1e7ea (LE:1 31D6: e8 0f b6 01 00) -> AI turn RNG shift disappears on Map 2 frame 122
        base_m2 = mod.run_all_cases(game, case_ids=["m2_ai_build_and_pop"], workers=1)
        sab_ai = mod.run_all_cases(
            game,
            case_ids=["m2_ai_build_and_pop"],
            mutation=(0x31D6, bytes.fromhex("e80fb60100"), b"\x90" * 5),
            workers=1,
        )
        self.assertNotEqual(
            base_m2["cases"][0]["diff_full_vs_cut"]["rng_delta"],
            sab_ai["cases"][0]["diff_full_vs_cut"]["rng_delta"],
        )

        # 3. Sabotage 2: NOP call 0xd3e5 (LE:1 31BD: e8 23 a2 00 00) -> EEBB message expiry disappears
        sab_d3e5 = mod.run_all_cases(
            game,
            case_ids=["m1_combat_and_msg_expire"],
            mutation=(0x31BD, bytes.fromhex("e823a20000"), b"\x90" * 5),
            workers=1,
        )
        self.assertEqual(sab_d3e5["cases"][0]["diff_full_vs_cut"]["message_changes"], [])

        # 4. Sabotage 3: NOP call 0x9bf9 (LE:1 3217: e8 dd 69 00 00) -> clock +1 disappears
        sab_clk = mod.run_all_cases(
            game,
            case_ids=["m1_peaceful_south"],
            mutation=(0x3217, bytes.fromhex("e8dd690000"), b"\x90" * 5),
            workers=1,
        )
        self.assertEqual(sab_clk["cases"][0]["diff_full_vs_cut"]["clock_diff"], {})

        # 5. Sabotage 4: NOP call 0x11b4e (LE:1 31C2: e8 87 e9 00 00) -> RNG delta shrinks by 10/10
        base_m1 = mod.run_all_cases(game, case_ids=["m1_peaceful_south"], workers=1)
        sab_heal = mod.run_all_cases(
            game,
            case_ids=["m1_peaceful_south"],
            mutation=(0x31C2, bytes.fromhex("e887e90000"), b"\x90" * 5),
            workers=1,
        )
        base_rng = base_m1["cases"][0]["diff_full_vs_cut"]["rng_delta"]
        sab_rng = sab_heal["cases"][0]["diff_full_vs_cut"]["rng_delta"]
        self.assertEqual((base_rng[0] - sab_rng[0]) & 0xFF, 10)
        self.assertEqual((base_rng[1] - sab_rng[1]) & 0xFF, 10)

        # 6. Sabotage 5: NOP call 0x12383 (LE:1 31C7: e8 b7 f1 00 00) -> extra Blue Crystal tick in port_deferred disappears
        sab_items = mod.run_all_cases(
            game,
            case_ids=["m7_port_item_and_pop"],
            mutation=(0x31C7, bytes.fromhex("e8b7f10000"), b"\x90" * 5),
            workers=1,
        )
        self.assertEqual(sab_items["cases"][0]["diff_full_vs_port"]["item_timer_changes"], [])


if __name__ == "__main__":
    unittest.main()
