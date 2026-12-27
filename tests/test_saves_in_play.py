"""Tests for G153: ordinary-game saves audit (LE:1 9D39, 9D04, 32DB->FEC6, 10005, 10032, C7AB vs port)."""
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

import saves_in_play_audit as mod


class SavesInPlayAuditTests(unittest.TestCase):
    def test_offline_fixture_doc_and_invariants(self) -> None:
        self.assertTrue(mod.FIXTURE_PATH.is_file(), f"Missing {mod.FIXTURE_PATH}")
        stored = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(stored["case_count"], 12)
        self.assertEqual(len(stored["source_sha256"]), 64)

        # All named port symbols must exist on current main
        for sym, ok in mod.verify_port_symbols().items():
            self.assertTrue(ok, f"Missing port symbol: {sym}")

        # Delimited G153 section in docs/mission-outcomes.md must match fixture
        expected = mod.render_markdown_section(stored)
        actual = mod.extract_doc_section()
        self.assertEqual(actual, expected)
        self.assertEqual(mod.check_no_constant_columns(actual), [])

        # No hardcoded /tmp/ paths
        self.assertNotIn("/tmp/", actual)
        self.assertNotIn("/tmp/", mod.FIXTURE_PATH.read_text(encoding="utf-8"))

        # Check key Unicorn outcomes in fixture
        by_id = {c["id"]: c for c in stored["cases"]}
        self.assertIn("0x66", by_id["C08_victory_map10"]["unicorn"]["files_after"]["save\\game_00 .sav"]["keys"])
        self.assertEqual(by_id["C10_f3_load_backup_ok"]["unicorn"]["load_call"]["state_1ec6_after"], 5)
        self.assertEqual(by_id["C10_f3_load_backup_ok"]["unicorn"]["dispatch"]["outcome"], "30E7_reload_save")
        self.assertEqual(by_id["C11_f3_load_backup_missing"]["unicorn"]["files_after"], {})
        self.assertIn("save\\game_00 .bak", by_id["C09_f2_save_backup"]["unicorn"]["files_after"])
        self.assertIn("save\\game_00 .bak", by_id["C12_f10_save_slot"]["unicorn"]["files_after"])

        # Check ReturnPoint math proofs
        rp = stored["return_point_proofs"]
        self.assertEqual(rp["right_after_autosave"]["file"], "auto3_00.sav")
        self.assertEqual(rp["right_after_transition"]["map"], 1)

        # Offline --check CLI exits 0
        env = {k: v for k, v in os.environ.items() if k != "NORTHWIND_GAME"}
        proc = subprocess.run(
            [sys.executable, str(TOOLS / "saves_in_play_audit.py"), "--check"],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"offline --check failed:\n{proc.stdout}\n{proc.stderr}")

    def test_live_unicorn_and_le1_sabotages(self) -> None:
        game = mod.resolve_game_dir()
        if game is None:
            self.skipTest("NORTHWIND_GAME not set")

        # 1. Full live --check must pass
        proc = subprocess.run(
            [sys.executable, str(TOOLS / "saves_in_play_audit.py"), "--check"],
            cwd=str(ROOT),
            env={**os.environ, "NORTHWIND_GAME": str(game)},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"live --check failed:\n{proc.stdout}\n{proc.stderr}")

        # 2. Sabotage 1: NOP call 0xfec6 at LE:1 9D45 (e8 7c 61 00 00) -> 9D39 stops autosaving
        sab1 = mod.run_all_cases(game, mutation=(0x9D45, bytes.fromhex("e87c610000"), b"\x90" * 5))
        c1 = next(c for c in sab1["cases"] if c["id"] == "C01_autosave_4096")
        self.assertEqual(c1["unicorn"]["dos_ops"], [])
        self.assertEqual(c1["unicorn"]["stubs"], [])

        # 3. Sabotage 2: NOP call 0xfa79 at LE:1 32AF (e8 c5 c7 00 00) -> victory no longer writes 0x66
        sab2 = mod.run_all_cases(game, mutation=(0x32AF, bytes.fromhex("e8c5c70000"), b"\x90" * 5))
        c8 = next(c for c in sab2["cases"] if c["id"] == "C08_victory_map10")
        self.assertNotIn("0x66", c8["unicorn"]["files_after"]["save\\game_00 .sav"]["keys"])

        # 4. Sabotage 3: NOP call 0xc7ab at LE:1 10068 (e8 3e c7 ff ff) -> F3 fails to keep .bak copy
        sab3 = mod.run_all_cases(game, mutation=(0x10068, bytes.fromhex("e83ec7ffff"), b"\x90" * 5))
        c10 = next(c for c in sab3["cases"] if c["id"] == "C10_f3_load_backup_ok")
        self.assertNotIn("save\\game_00 .bak", c10["unicorn"]["load_call"]["files_after"])

        # 5. Sabotage 4: mutate 1006D (mov byte [1EC6], 5 -> 0) -> F3 no longer sets [1EC6]=5
        sab4 = mod.run_all_cases(
            game,
            mutation=(0x1006D, bytes.fromhex("c605c61e000005"), bytes.fromhex("c605c61e000000")),
        )
        c10_4 = next(c for c in sab4["cases"] if c["id"] == "C10_f3_load_backup_ok")
        self.assertEqual(c10_4["unicorn"]["load_call"]["state_1ec6_after"], 0)


if __name__ == "__main__":
    unittest.main()
