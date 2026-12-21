#!/usr/bin/env python3
"""Tests for G30: StartSwing (93DF) reading freed object memory after 98DB / A758."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import dead_target_swing_oracle as mod  # noqa: E402
from verify_campaign_marks import BASE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_EBP, UC_X86_REG_ESI  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class DeadTargetSwingOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync_and_verify_all_cases(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_doc(fixture))
        self.assertIn("## Что сделать Claude", doc)

        by_id = {c["id"]: c for c in fixture["cases"]}
        for c in fixture["cases"]:
            self.assertEqual(c["bytes_changed_by_98db"], [])
            self.assertTrue(c["diverges_from_current_csharp"])

        c1 = by_id["deleted_not_reused_ground"]
        self.assertEqual((c1["x86_93df_result"]["plus_28_u16"], c1["x86_93df_result"]["plus_2a_u16"], c1["x86_93df_result"]["plus_27_layer"]), (448, 608, 1))
        c2 = by_id["deleted_not_reused_air_layer2"]
        self.assertEqual((c2["x86_93df_result"]["plus_28_u16"], c2["x86_93df_result"]["plus_2a_u16"], c2["x86_93df_result"]["plus_27_layer"]), (736, 288, 2))
        c3 = by_id["deleted_other_owner_spawn_slot_untouched"]
        self.assertEqual((c3["x86_93df_result"]["plus_28_u16"], c3["x86_93df_result"]["plus_2a_u16"], c3["x86_93df_result"]["plus_27_layer"]), (512, 416, 3))
        c4 = by_id["deleted_same_owner_a758_reuses_exact_slot"]
        self.assertEqual(c4["a758_allocated_offset"], "0x2000")
        self.assertEqual((c4["x86_93df_result"]["plus_28_u16"], c4["x86_93df_result"]["plus_2a_u16"], c4["x86_93df_result"]["plus_27_layer"]), (800, 352, 2))


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class DeadTargetSwingLiveTests(unittest.TestCase):
    def test_live_regeneration_matches_fixture(self) -> None:
        expected = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        actual = mod.collect(GAME_DIR)
        self.assertEqual(actual, expected)

    def test_sabotage_zeroing_freed_slot_produces_csharp_zero_bug(self) -> None:
        """Sabotage: zeroing the freed pool slot after 98DB reproduces the C# (0, 0, 0) divergence."""
        cpu, atk, tgt, tmpl0 = mod._setup_world(GAME_DIR, target_x=448, target_y=608, target_layer=1)
        mod._call(cpu, 0x98DB, {UC_X86_REG_ESI: tgt})
        # Sabotage: artificially zero the freed record (simulating `new byte[0x40]`)
        cpu.mem_write(tgt, bytes(64))
        mod._call(cpu, 0x93AD, {UC_X86_REG_ESI: atk, UC_X86_REG_EBP: tmpl0}, stop_at=BASE + 0x9424)
        atk_after = bytes(cpu.mem_read(atk, 64))
        self.assertEqual(int.from_bytes(atk_after[0x28:0x2A], "little"), 0)
        self.assertEqual(int.from_bytes(atk_after[0x2A:0x2C], "little"), 0)
        self.assertEqual(atk_after[0x27], 0)


if __name__ == "__main__":
    unittest.main()
