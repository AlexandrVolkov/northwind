"""Tests and real x86/input sabotage checks for G133 (first-map-start audit)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import first_map_start_audit as audit  # noqa: E402


class TestFirstMapStart(unittest.TestCase):
    def test_fixture_and_doc_structure(self):
        fx = json.loads(audit.FIXTURE_PATH.read_text())
        self.assertIn("dump", fx)
        self.assertEqual(fx["dump"]["name"], "v17/map1-1.json")
        self.assertEqual(len(fx["dump"]["sha1"]), 40)
        self.assertEqual(len(fx["rng_by_update_u1_60"]), 60)
        self.assertGreaterEqual(len(fx["divergences"]), 8)
        # All 3 seeds (0, 1, 255) must match start-phantom-scene.json exactly on u=31 with +1 shift
        self.assertEqual([s["seed"] for s in fx["u31_shift_proof"]], [0, 1, 255])
        for s in fx["u31_shift_proof"]:
            self.assertTrue(s["matches_port_exact"], f"u=31 mismatch for seed {s['seed']}")
        # Without the distance of the memory blocks of the harness (the port's VoicePhase = 0) both random streams agree for 58 updates:
        # the differences before that come from this distance alone, not from the order of the steps.
        self.assertEqual([z["seed"] for z in fx["zero_phase_proof"]], [0, 1, 255])
        for z in fx["zero_phase_proof"]:
            self.assertGreaterEqual(z["same_updates"], 58)
        # No hardcoded /tmp paths anywhere in the tool
        tool_src = (ROOT / "tools" / "first_map_start_audit.py").read_text()
        self.assertNotIn("/tmp/", tool_src)
        # Rendered doc matches
        self.assertEqual(audit.DOC_PATH.read_text(), audit.render_doc(fx))

    def test_live_oracle_and_x86_sabotage(self):
        game_env = os.environ.get("NORTHWIND_GAME")
        dumps_env = os.environ.get("NORTHWIND_DUMPS")
        if not game_env or not dumps_env:
            self.skipTest("NORTHWIND_GAME or NORTHWIND_DUMPS not set")
        game = Path(game_env)
        dump_path = Path(dumps_env) / audit.DUMP_REL
        if not (game / "NORWIND.EXE").is_file() or not dump_path.is_file():
            self.skipTest("Game files or v17/map1-1.json not present")

        # 1. Real x86 instruction sabotage: patch DA9C+6 immediate 0x7CF -> 0xFFFF in --ai mode.
        #    With AI[0]+19F1 == 5000 < 0xFFFF, 127 (0x7F) must stop acquiring 6038A at t=17 and
        #    601AC must fall through to 8B4C (+1 extra 9E41 byte at t=24 and t=152).
        fx = json.loads(audit.FIXTURE_PATH.read_text())
        normal_ai = fx["soak_with_ai"]
        self.assertEqual(normal_ai["rng_parted"], [])
        sabotaged_ai = audit.run_soak_mode(game, dump_path, run_ai=True, da7f_threshold_patch=0xFFFF)
        self.assertGreater(len(sabotaged_ai["rng_parted"]), 0, "Sabotaging DA9C threshold must break 601AC RNG")
        sab_ids = {d["id"] for d in sabotaged_ai["unit_diffs"]}
        self.assertIn("127", sab_ids, "Sabotaging DA92 threshold must reintroduce 0x127 diff at t=17")
        self.assertIn("6038A", sab_ids, "Sabotaging DA92 threshold must reintroduce 6038A diff at t=24")

        # 2. Real input sabotage on native 319F u=31: shift=0 vs shift=+1 on [19EB] before 1E7EA
        #    must change u=31 RNG from (197, 139) to (200, 140) for seed 0.
        t0 = audit.trace_native_start_phantom(game, updates=31, seed=0, shift_u31=0)
        t1 = audit.trace_native_start_phantom(game, updates=31, seed=0, shift_u31=1)
        self.assertEqual(t0["by_update"][-1]["orig_rng"], [197, 139])
        self.assertEqual(t1["by_update"][-1]["orig_rng"], [200, 140])
        self.assertNotEqual(t0["u31_ai_events"], t1["u31_ai_events"])


if __name__ == "__main__":
    unittest.main()
