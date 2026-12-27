#!/usr/bin/env python3
"""Tests and real input/instruction sabotages for G152 (campaign deadlocks audit)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import campaign_deadlocks_audit as audit


class CampaignDeadlocksTests(unittest.TestCase):
    def test_fixture_doc_and_port_invariants(self) -> None:
        fixture = json.loads(audit.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = audit.DOC_PATH.read_text(encoding="utf-8")

        # No hardcoded /tmp paths anywhere
        self.assertNotIn("/tmp/", doc)
        self.assertNotIn("/tmp/", audit.FIXTURE_PATH.read_text(encoding="utf-8"))

        # All 3 heroes have trap-free routes to map 10 exit
        hr = fixture["connectivity"]["hero_routes"]
        self.assertEqual(hr["Олег"]["shortest_trap_free_maps"], [1, 4, 7, 8, 9, 10])
        self.assertEqual(hr["Игорь"]["shortest_trap_free_maps"], [7, 8, 9, 10])
        self.assertEqual(hr["Эйрик"]["shortest_trap_free_maps"], [9, 10])
        self.assertFalse(fixture["connectivity"]["map6_has_east_exit_to_map10"])

        # Port audit verified symbols & doc stays synced with fixture
        self.assertEqual(audit.audit_port(), fixture["port_audit"])
        self.assertEqual(audit.render_markdown(fixture), doc)
        # Dedicated top section for port-only deadlocks exists before the main table
        self.assertLess(
            doc.index("## Где порт застревает, а оригинал — нет"),
            doc.index("## События по дороге к карте 10 и её выходу"),
        )

    def test_map_input_sabotage_blocking_map9_exit_breaks_free_route(self) -> None:
        templates = json.loads((ROOT / "assets/imported/templates.json").read_text(encoding="utf-8"))["armies"]
        baseline = audit.compute_campaign_routes(templates, block_traps=True)
        self.assertEqual(baseline["hero_routes"]["Эйрик"]["shortest_trap_free_maps"], [9, 10])

        # Sabotage A: block the single walkable eastern exit cell (127, 60) on Map 9 -> breaks [9, 10]
        sabotaged_m9 = audit.compute_campaign_routes(
            templates, block_traps=True, override_blocks={9: {(127, 60)}}
        )
        self.assertNotEqual(
            sabotaged_m9["hero_routes"]["Эйрик"]["shortest_trap_free_maps"],
            baseline["hero_routes"]["Эйрик"]["shortest_trap_free_maps"],
        )

        # Sabotage B: block both Map 9 (127, 60) and Map 3 (127, 35..39) -> Map 10 completely unreachable
        sabotaged_both = audit.compute_campaign_routes(
            templates,
            block_traps=True,
            override_blocks={9: {(127, 60)}, 3: {(127, y) for y in range(35, 40)}},
        )
        self.assertFalse(sabotaged_both["hero_routes"]["Эйрик"]["trap_free_reachable"])
        self.assertFalse(sabotaged_both["hero_routes"]["Олег"]["trap_free_reachable"])

    def test_cli_check_and_real_instruction_sabotages(self) -> None:
        # Offline --check always runs
        env_off = {k: v for k, v in os.environ.items() if k != "NORTHWIND_GAME"}
        res_off = subprocess.run(
            [sys.executable, str(ROOT / "tools/campaign_deadlocks_audit.py"), "--check"],
            cwd=ROOT, env=env_off, capture_output=True, text=True, check=False,
        )
        self.assertEqual(res_off.returncode, 0, msg=res_off.stdout + res_off.stderr)

        game_env = os.environ.get("NORTHWIND_GAME", "")
        if not game_env or not (Path(game_env) / "NORWIND.EXE").is_file():
            self.skipTest("NORTHWIND_GAME not set for live Unicorn check & instruction sabotages")

        game_dir = Path(game_env)
        # Live --check
        res_live = subprocess.run(
            [sys.executable, str(ROOT / "tools/campaign_deadlocks_audit.py"), "--check"],
            cwd=ROOT, env=os.environ.copy(), capture_output=True, text=True, check=False,
        )
        self.assertEqual(res_live.returncode, 0, msg=res_live.stdout + res_live.stderr)
        self.assertIn("live Unicorn", res_live.stdout)

        base = audit.run_unicorn_proofs(game_dir)

        # Sabotage 1: ARMY__03.WRK 0x273B (jbe 0x2747 -> nop; nop) breaks dead-hermit manuscript unlock
        s1 = audit.run_unicorn_proofs(game_dir, wrk3_patches={0x273B: b"\x90\x90"})
        self.assertTrue(base["manuscripts_ah8"][2]["taken"])
        self.assertFalse(s1["manuscripts_ah8"][2]["taken"])

        # Sabotage 2: LE:1 0x12557 (je 0x12587 -> jmp 0x12587) breaks hermit death item drops (12588 -> 12546)
        s2 = audit.run_unicorn_proofs(game_dir, le1_patches={0x12557: b"\xEB\x2E"})
        self.assertEqual(base["death_drops_12588"][0]["dropped_ground_templates"], [11, 9])
        self.assertEqual(s2["death_drops_12588"][0]["dropped_ground_templates"], [])

        # Sabotage 3: ARMY__00.WRK 0x3E7 (mov al, 3 -> mov al, 2) breaks Map 10 exit victory
        s3 = audit.run_unicorn_proofs(game_dir, wrk0_patches={0x3E7: b"\xB0\x02"})
        self.assertTrue(base["map10_exit_3a9"][0]["victory"])
        self.assertFalse(s3["map10_exit_3a9"][0]["victory"])
        self.assertEqual(s3["map10_exit_3a9"][0]["loop_state_written"], 2)


if __name__ == "__main__":
    unittest.main()
