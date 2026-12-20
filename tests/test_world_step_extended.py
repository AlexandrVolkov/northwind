"""Tests for G17 (C93) extended world-step Unicorn scenarios."""

from __future__ import annotations

import json
import os
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import make_world_step_extended_oracle as ext  # noqa: E402
from analyze_executable import analyze  # noqa: E402
from fs_initialization_audit import load_verified_exe  # noqa: E402


GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class WorldStepExtendedOfflineTests(unittest.TestCase):
    def test_fixtures_and_doc_in_sync(self) -> None:
        results = {
            name: json.loads(path.read_text(encoding="utf-8"))
            for name, path in ext.SCENARIO_FILES.items()
        }
        doc = ext.DEFAULT_DOC.read_text(encoding="utf-8")
        self.assertEqual(doc, ext.render_markdown(results))

    def test_scenario_events_present_in_fixtures(self) -> None:
        s1 = json.loads(ext.SCENARIO_FILES["route-replan"].read_text(encoding="utf-8"))
        self.assertGreaterEqual(s1["watched_le1_calls"]["0x073F5"], 2)
        self.assertGreater(s1["watched_le1_calls"]["0x070B0"], 0)
        self.assertGreater(s1["watched_le1_calls"]["0x0802C"], 0)
        self.assertGreater(s1["watched_le1_calls"]["0x08120"], 0)
        self.assertIn("0x09727", s1["replaced_stubs_from_base"])

        s2 = json.loads(ext.SCENARIO_FILES["squad-combat"].read_text(encoding="utf-8"))
        self.assertGreater(s2["watched_le1_calls"]["0x09727"], 0)
        self.assertGreater(s2["watched_le1_calls"]["0x0982B"], 0)
        self.assertGreater(s2["watched_le1_calls"]["0x0BFC9"], 0)
        self.assertGreater(s2["watched_le1_calls"]["0x095D3"], 0)
        hps = [u["hp"] for u in s2["final_summary"]["units"]]
        self.assertTrue(any(hp <= 0 for hp in hps))

        s3 = json.loads(ext.SCENARIO_FILES["mine-workers"].read_text(encoding="utf-8"))
        self.assertGreater(s3["watched_le1_calls"]["0x086B6"], 0)
        self.assertGreater(s3["watched_le1_calls"]["0x0B47F"], 0)
        self.assertGreater(s3["watched_le1_calls"]["0x0CC7B"], 0)
        self.assertGreaterEqual(s3["watched_le1_calls"]["0x123D3"], 1)
        self.assertGreaterEqual(s3["watched_le1_calls"]["0x0C439"], 1)
        self.assertEqual(s3["final_summary"]["w2"]["template"], 8)
        self.assertEqual(s3["final_summary"]["w2"]["cargo"], 1)
        self.assertLess(s3["final_summary"]["mine_stock_remaining"], 5000)


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class WorldStepExtendedLiveTests(unittest.TestCase):
    def test_live_route_replan_matches_fixture(self) -> None:
        expected = json.loads(ext.SCENARIO_FILES["route-replan"].read_text(encoding="utf-8"))
        actual = ext.generate_all(GAME_DIR, ["route-replan"])["route-replan"]
        self.assertEqual(actual["states_sha256"], expected["states_sha256"])
        self.assertEqual(actual["frames_sha256"], expected["frames_sha256"])
        self.assertEqual(actual["watched_le1_calls"], expected["watched_le1_calls"])

    def test_sabotage_stubbing_9727_disables_combat_damage(self) -> None:
        """Restoring the old --forest RET stub at 0x9727 must prevent melee damage (0xBFC9 = 0)."""
        raw, le, objs = load_verified_exe(GAME_DIR)
        report, _ = analyze(GAME_DIR)
        o, trace, mem = ext._make_base_env(GAME_DIR, objs[1]["payload"], objs[2]["payload"], report["fs_assignments"])
        cpu = o.cpu
        # Sabotage: stub out 0x9727 with RET just like base --forest did
        cpu.mem_write(ext.BASE + 0x9727, b"\xC3")
        cpu.mem_write(mem["seg"], b"\x00" * 8)
        for owner in range(2):
            p = 0x97A + owner * 245
            o.put32(p + 36, 2, 3, 98, 40)
            cpu.mem_write(p + 0xB9, bytes([1 if j == owner else 0 for j in range(16)]))
        a0 = ext._make_unit(0, 0, 49, 6, 6, 10, state=2, target_off=114)
        b0 = ext._make_unit(0, 1, 49, 7, 6, 4, state=2, target_off=16)
        o.put32(0x97A + 14, 16)
        o.put32(0x97A + 9, 65)
        o.put32(0x97A + 245 + 14, 114)
        o.put32(0x97A + 245 + 9, 163)
        cpu.mem_write(0x60000 + 16, bytes(a0))
        cpu.mem_write(0x60000 + 114, bytes(b0))
        ext._place_occ(o, mem, 1, 6, 6, 1, 1, 16)
        ext._place_occ(o, mem, 1, 7, 6, 1, 1, 114)
        res = ext._run_loop(o, trace, pool_size=192, frame_count=128, watch_addrs=(0x982B, 0xBFC9), extra_fields=[])
        self.assertEqual(res["watched_le1_calls"]["0x0982B"], 0)
        self.assertEqual(res["watched_le1_calls"]["0x0BFC9"], 0)
        self.assertGreaterEqual(struct.unpack("b", bytes(cpu.mem_read(0x60000 + 114 + 0x19, 1)))[0], 4)


if __name__ == "__main__":
    unittest.main()
