#!/usr/bin/env python3
"""Tests and real LE:1 instruction sabotages for G149 (neutral walks & branch 20D45)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import neutral_walks_audit as audit


class NeutralWalksTests(unittest.TestCase):
    def test_fixture_doc_and_requirements(self) -> None:
        fixture = json.loads(audit.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = audit.DOC_PATH.read_text(encoding="utf-8")

        self.assertNotIn("/tmp/", doc)
        self.assertNotIn("/tmp/", audit.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(audit.render_markdown(fixture), doc)

        by_map = {m["map"]: m for m in fixture["maps"]}
        self.assertEqual(sorted(by_map.keys()), [1, 3, 5, 7, 9])
        for m in (1, 5, 7):
            self.assertGreaterEqual(by_map[m]["updates"], 3000)
        for m in (3, 9):
            self.assertGreaterEqual(by_map[m]["updates"], 1100)
        for m in (1, 3, 5, 7, 9):
            self.assertGreater(by_map[m]["order_count"], 0)
            self.assertGreater(by_map[m]["moved_orders"], 0)

        # 20D45 proof table checks
        p20 = {c["case"]: c for c in fixture["branch_20d45_proofs"]}
        self.assertEqual(p20["peace_inside_land"]["attack_orders_issued"], 0)
        self.assertEqual(p20["war_outside_land"]["attack_orders_issued"], 0)
        self.assertEqual(p20["war_inside_wrong_turn"]["attack_orders_issued"], 0)
        self.assertEqual(p20["war_inside_target_cloaked"]["attack_orders_issued"], 0)
        self.assertGreater(p20["war_inside_idle_fires"]["attack_orders_issued"], 0)
        self.assertTrue(p20["war_inside_idle_fires"]["rufin_got_attack"])
        self.assertFalse(p20["war_inside_rufin_busy_st2"]["rufin_got_attack"])
        self.assertEqual(
            p20["war_inside_rufin_busy_st2"]["attack_orders_issued"],
            p20["war_inside_idle_fires"]["attack_orders_issued"] - 1,
        )

        # Port symbol check (non-fragile)
        ai_cs = (ROOT / "scripts/SkirmishAi.cs").read_text(encoding="utf-8")
        self.assertIn("LesserTurn(", ai_cs)

    def test_offline_check_and_real_le1_sabotages(self) -> None:
        env_off = {k: v for k, v in os.environ.items() if k != "NORTHWIND_GAME"}
        res_off = subprocess.run(
            [sys.executable, str(ROOT / "tools/neutral_walks_audit.py"), "--check"],
            cwd=ROOT, env=env_off, capture_output=True, text=True, check=False,
        )
        self.assertEqual(res_off.returncode, 0, msg=res_off.stdout + res_off.stderr)

        game = audit.resolve_game_dir()
        if game is None:
            self.skipTest("NORTHWIND_GAME not set for live Unicorn sabotages")

        # 1. Live re-run of 20D45 proofs matches fixture exactly
        fixture = json.loads(audit.FIXTURE_PATH.read_text(encoding="utf-8"))
        live_20d45 = audit.run_20d45_proofs(game)
        self.assertEqual(live_20d45, fixture["branch_20d45_proofs"])

        # 2. Sabotage LE:1 20D45 (or byte [esi+14], 50h -> NOPx4): breaks slot-6 attack branch
        sab_20d45 = {
            c["case"]: c
            for c in audit.run_20d45_proofs(game, mutation=(0x20D45, bytes.fromhex("804e1450"), b"\x90" * 4))
        }
        self.assertEqual(sab_20d45["war_inside_idle_fires"]["attack_orders_issued"], 0)
        self.assertFalse(sab_20d45["war_inside_idle_fires"]["rufin_got_attack"])

        # 3. Sabotage LE:1 20CC7 (test [esi+1], 0xFF -> mask 0x00): breaks 256-turn gating on 20D45
        sab_20cc7 = {
            c["case"]: c
            for c in audit.run_20d45_proofs(
                game,
                mutation=(0x20CC7, bytes.fromhex("f74601ff000000"), bytes.fromhex("f7460100000000")),
            )
        }
        self.assertGreater(sab_20cc7["war_inside_wrong_turn"]["attack_orders_issued"], 0)
        self.assertTrue(sab_20cc7["war_inside_wrong_turn"]["rufin_got_attack"])

        # 4. Sabotage LE:1 20C1D (jne 20CC1 -> jmp 20CC1) on Map 1 (600 updates): eliminates hermit 20CB4 orders
        base_m1 = audit.run_map_walks(game, 1, 600, 0)
        sab_m1 = audit.run_map_walks(
            game, 1, 600, 0,
            mutation=(0x20C1D, bytes.fromhex("0f859e000000"), bytes.fromhex("e99f00000090")),
        )
        self.assertGreater(base_m1["branch_counts"].get("LE1:20CB4", 0), 0)
        self.assertEqual(sab_m1["branch_counts"].get("LE1:20CB4", 0), 0)

        # 5. Sabotage LE:1 20D5B (jne 20DC9 -> jmp 20DC9) on Map 3 (1100 updates): eliminates beast 20DBE orders
        base_m3 = audit.run_map_walks(game, 3, 1100, 0)
        sab_m3 = audit.run_map_walks(
            game, 3, 1100, 0,
            mutation=(0x20D5B, bytes.fromhex("756c"), bytes.fromhex("eb6c")),
        )
        self.assertGreater(base_m3["branch_counts"].get("LE1:20DBE", 0), 0)
        self.assertEqual(sab_m3["branch_counts"].get("LE1:20DBE", 0), 0)


if __name__ == "__main__":
    unittest.main()
