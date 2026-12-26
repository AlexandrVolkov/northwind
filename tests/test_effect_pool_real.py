#!/usr/bin/env python3
"""G140 tests: live Unicorn --check + real LE:1 / WRK byte-patch sabotages."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import effect_pool_real_audit as audit  # noqa: E402


class EffectPoolRealAuditTests(unittest.TestCase):
    def test_check_cli_and_fixture_invariants(self) -> None:
        cmd = [sys.executable, str(ROOT / "tools/effect_pool_real_audit.py"), "--check"]
        res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, f"stdout={res.stdout}\nstderr={res.stderr}")

        fx = json.loads((ROOT / "tests/fixtures/effect-pool-real.json").read_text(encoding="utf-8"))
        self.assertEqual(len(fx["dumps"]), 3)
        self.assertEqual(len(fx["types_23"]), 23)
        self.assertEqual(fx["types_needing_real_bytes_for_gameplay"], [])

        lc = fx["pool_lifecycle"]
        self.assertEqual(lc["init_2480_slot_count"], 963)
        self.assertEqual(lc["init_2480_slot0_head"], "0xFF")
        self.assertEqual(lc["init_2480_tail_bytes_untouched"], 963 * 0x21)
        self.assertEqual(lc["reuse_9727_order"], [0, 1, 0])
        self.assertEqual(lc["reuse_9727_retained_1a_1d"], "deadbeef")

        # All 3 dumps: 0 HP diffs and identical RNG between real reused pool, 00, and FF
        for d in fx["dumps"]:
            self.assertTrue(d["real_vs_00_rng_eq"])
            self.assertEqual(d["real_vs_00_hp_diff"], 0)
            self.assertTrue(d["real_vs_ff_rng_eq"])
            self.assertEqual(d["real_vs_ff_hp_diff"], 0)

        by_key = {r["key"]: r for r in fx["types_23"]}
        self.assertEqual(by_key["ARMY__02:28"]["real_stale_after_ah0"], ["+17"])
        self.assertEqual(by_key["ARMY__00:2"]["real_stale_after_ah0"], [])

    def test_real_binary_sabotage_in_unicorn(self) -> None:
        game_env = os.environ.get("NORTHWIND_GAME", "")
        dumps_env = os.environ.get("NORTHWIND_DUMPS", "")
        if not game_env or not dumps_env:
            self.skipTest("NORTHWIND_GAME and NORTHWIND_DUMPS required for live Unicorn sabotage")
        game = Path(game_env)
        war3 = json.loads((Path(dumps_env) / "v16/war3-300.json").read_text(encoding="utf-8"))

        # 1. Patch LE1:0x24B8 (mov al, 0xFF -> mov al, 0xEE in 2480 pool init):
        #    probe_pool_lifecycle MUST detect slot0_head == 0xEE instead of 0xFF!
        sab_lc = audit.probe_pool_lifecycle(game, war3, le1_patches=[(0x24B8, b"\xee")])
        self.assertEqual(sab_lc["init_2480_slot0_head"], "0xEE")

        # 2. NOP out +17 reads in ARMY__02.WRK: 0x1917..191D (7B) and 0x19A6 (3B) + 0x19AF (4B):
        #    ARMY__02:28 MUST stop reporting +17 as an unwritten stale byte!
        fx = json.loads((ROOT / "tests/fixtures/effect-pool-real.json").read_text(encoding="utf-8"))
        reused = bytes.fromhex(fx["reused_sample_hex"])
        sab_rows = audit.run_23_sensitive_types(
            game,
            war3,
            reused,
            {},
            wrk_patches={2: [(0x1917, b"\x90" * 7), (0x19A6, b"\x90" * 3), (0x19AF, b"\x90" * 4)]},
        )
        row_28 = next(r for r in sab_rows if r["key"] == "ARMY__02:28")
        self.assertEqual(
            row_28["real_stale_after_ah0"],
            [],
            "NOPing ARMY__02.WRK +17 reads (1917, 19A6, 19AF) must eliminate stale +17 on ARMY__02:28",
        )


if __name__ == "__main__":
    unittest.main()
