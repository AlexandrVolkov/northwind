#!/usr/bin/env python3
"""G139 tests: live Unicorn --check + 3 real LE:1 x86 byte-patch sabotages."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import stale_references_audit as audit  # noqa: E402


class StaleReferencesAuditTests(unittest.TestCase):
    def test_check_cli_and_fixture_invariants(self) -> None:
        cmd = [sys.executable, str(ROOT / "tools/stale_references_audit.py"), "--check"]
        res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, f"stdout={res.stdout}\nstderr={res.stderr}")

        fixture = json.loads((ROOT / "tests/fixtures/stale-references.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fixture["cases"]), 16)
        self.assertEqual(len(fixture["row_verdicts"]), 9)

        by_id = {c["id"]: c for c in fixture["cases"]}
        # Key Unicorn proofs
        self.assertEqual(by_id["A2_leader_timer_expired_defeat"]["snapshots"]["t2"]["1EC6"], 2)
        self.assertEqual(by_id["B1_mine_worker_walking"]["snapshots"]["t1"]["watch_32"], "0x0")
        self.assertEqual(by_id["B2_mine_worker_inside"]["snapshots"]["t2"]["watch_17"], "0x0")
        self.assertEqual(by_id["C1_selected_unit_42bb_only"]["snapshots"]["t10"]["1969"], "0x410000")
        self.assertEqual(by_id["C2_selected_building_ui_5bc0"]["ui_close_5c12"], 1)
        self.assertEqual(by_id["D3_siege_crewed_damaged_dismount"]["a758_spawns"][0]["owner"], 1)
        self.assertEqual(by_id["E1_attacker_target_1c"]["snapshots"]["t1"]["watch_1C"], "0x0")
        self.assertEqual(by_id["E2_ai_squad_0f_1f09c"]["snapshots"]["squad_0f_after_1f09c"], "0x0")
        self.assertEqual(by_id["E3_d453_1e87a_skip_old"]["snapshots"]["d453_p0_28"], 0)
        self.assertEqual(by_id["E3_d453_1e87a_skip_old"]["snapshots"]["d453_p1_28"], 4)

    def test_real_x86_sabotage_in_unicorn(self) -> None:
        game_env = os.environ.get("NORTHWIND_GAME", "")
        if not game_env or not (Path(game_env) / "NORWIND.EXE").is_file():
            self.skipTest("NORTHWIND_GAME not set; live Unicorn sabotage requires original binaries")
        game = Path(game_env)

        # 1. NOP out LE1:0x86E0 (mov dword ptr [esi+0x32], 0 — 7 bytes) -> worker +32 must NOT clear!
        sab1 = {c["id"]: c for c in audit.run_all_cases(game, le1_patches=[(0x86E0, b"\x90" * 7)])}
        self.assertEqual(
            sab1["B1_mine_worker_walking"]["snapshots"]["t1"]["watch_32"],
            "0x10000",
            "NOPing 86E0 must leave worker +32 pointing at old mine",
        )

        # 2. Patch LE1:0x4542 (imm8 of mov byte ptr [0x1ec6], 2 -> 0) -> leader defeat must NOT set [1EC6]=2!
        sab2 = {c["id"]: c for c in audit.run_all_cases(game, le1_patches=[(0x4542, b"\x00")])}
        self.assertEqual(
            sab2["A2_leader_timer_expired_defeat"]["snapshots"]["t2"]["1EC6"],
            0,
            "Patching 4542 imm8 2->0 must prevent [1EC6]=2 defeat",
        )

        # 3. NOP out LE1:0x436E (mov dword ptr [esi+0x1c], 0 — 7 bytes) -> attacker +1C must NOT clear!
        sab3 = {c["id"]: c for c in audit.run_all_cases(game, le1_patches=[(0x436E, b"\x90" * 7)])}
        self.assertEqual(
            sab3["E1_attacker_target_1c"]["snapshots"]["t1"]["watch_1C"],
            "0x10000",
            "NOPing 436E must leave attacker +1C pointing at old building",
        )


if __name__ == "__main__":
    unittest.main()
