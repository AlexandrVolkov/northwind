"""Tests and real LE:1 x86 sabotages for G159 (interface & order sounds audit)."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import interface_sounds_audit as audit  # noqa: E402


class TestInterfaceSounds(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixture = json.loads(audit.FIXTURE_PATH.read_text(encoding="utf-8"))
        cls.doc_text = audit.DOC_PATH.read_text(encoding="utf-8")
        cls.game_dir = audit.resolve_game_dir()

    def test_offline_check_passes(self) -> None:
        errors = audit.check_audit(game_dir=None)
        self.assertEqual(errors, [], f"Offline check failed: {errors}")

    def test_fixture_invariants_and_doc_structure(self) -> None:
        s = self.fixture["summary"]
        self.assertEqual(s["a4a9_call_sites"], 19)
        self.assertEqual(s["f1416b_call_sites"], 12)
        self.assertEqual(s["a4c2_call_sites"], 2)
        self.assertEqual(s["wrk_work_fx_ui_calls"], 0)
        self.assertGreaterEqual(s["unicorn_cases_executed"], 25)
        self.assertEqual(s["port_symbols_verified"], s["port_symbols_total"])
        self.assertEqual(s["l3_message_types_checked"], 153)
        self.assertEqual(s["l3_nonzero_first_sounds"], 0)

        # First line directly answers which sounds the player will not hear
        first_line = self.doc_text.splitlines()[0]
        self.assertIn("не услышит", first_line)
        self.assertNotIn("/tmp/", self.doc_text)

        # Verify key Unicorn outcomes in fixture
        by_id = {c["id"]: c["calls"] for c in self.fixture["unicorn_cases"]}
        self.assertEqual(by_id["a4a9_zero_filtered"], [])
        self.assertEqual(by_id["a4a9_nonzero_plays"][0]["sound"], 4)
        self.assertEqual(by_id["1243a_pickup_player_free_slot"][0]["sound"], 19)
        self.assertEqual(by_id["1243a_pickup_other_participant"], [])
        self.assertEqual(by_id["1243a_pickup_inventory_full"], [])
        self.assertEqual(by_id["4b12_squad_under_15_flags"][0]["sound"], 5)
        self.assertEqual(by_id["4b12_squad_15_flags_silent"], [])
        self.assertEqual(by_id["500d_bridge_first_point_silent"], [])
        self.assertEqual(by_id["500d_bridge_second_point_plays"][0]["sound"], 6)
        self.assertEqual(by_id["f750_message_zero_kind_plays_1"][0]["sound"], 1)

        # Verify zero constant columns in generated markdown tables
        lines = self.doc_text.splitlines()
        i = 0
        while i < len(lines):
            if lines[i].startswith("| ") and i + 1 < len(lines) and lines[i + 1].startswith("| ---"):
                headers = [c.strip() for c in lines[i].strip("|").split("|")]
                rows = []
                j = i + 2
                while j < len(lines) and lines[j].startswith("| "):
                    rows.append([c.strip() for c in lines[j].strip("|").split("|")])
                    j += 1
                if len(rows) >= 2:
                    for ci, h in enumerate(headers):
                        self.assertGreater(len({r[ci] for r in rows}), 1, f"Constant column '{h}'")
                i = j
            else:
                i += 1

    def test_sabotage_1_a4a9_zero_filter_noped(self) -> None:
        if self.game_dir is None:
            self.skipTest("NORTHWIND_GAME not set")
        # Patch LE:1 0xA4AB: je 0xA4C1 (74 14) -> NOP NOP (90 90)
        cases = audit.run_unicorn_cases(self.game_dir, le1_patches=[(0xA4AB, b"\x90\x90")])
        by_id = {c["id"]: c["calls"] for c in cases}
        self.assertEqual(len(by_id["a4a9_zero_filtered"]), 1)
        self.assertEqual(by_id["a4a9_zero_filtered"][0]["sound"], 0)
        self.assertEqual(len(by_id["58ca_command_panel_open_zero"]), 1)

    def test_sabotage_2_move_order_sound_id_mutated(self) -> None:
        if self.game_dir is None:
            self.skipTest("NORTHWIND_GAME not set")
        # Patch LE:1 0x4D9C: mov eax, 4 (b8 04 00 00 00) -> mov eax, 7 (b8 07 00 00 00)
        cases = audit.run_unicorn_cases(self.game_dir, le1_patches=[(0x4D9C, b"\xb8\x07\x00\x00\x00")])
        by_id = {c["id"]: c["calls"] for c in cases}
        self.assertEqual(by_id["4d50_move_confirm"][0]["sound"], 7)

    def test_sabotage_3_squad_15_flag_limit_noped(self) -> None:
        if self.game_dir is None:
            self.skipTest("NORTHWIND_GAME not set")
        # Patch LE:1 0x4BFB: jae 0x4B02 (0f 83 01 ff ff ff) -> 6x NOP
        cases = audit.run_unicorn_cases(self.game_dir, le1_patches=[(0x4BFB, b"\x90" * 6)])
        by_id = {c["id"]: c["calls"] for c in cases}
        self.assertEqual(len(by_id["4b12_squad_15_flags_silent"]), 1)
        self.assertEqual(by_id["4b12_squad_15_flags_silent"][0]["sound"], 5)

    def test_sabotage_4_1416b_mute_gate_noped(self) -> None:
        if self.game_dir is None:
            self.skipTest("NORTHWIND_GAME not set")
        # Patch LE:1 0x14172: je 0x141B4 (74 40) -> NOP NOP (90 90)
        cases = audit.run_unicorn_cases(self.game_dir, le1_patches=[(0x14172, b"\x90\x90")])
        by_id = {c["id"]: c["calls"] for c in cases}
        self.assertEqual(len(by_id["1416b_muted_9091_zero"]), 1)


if __name__ == "__main__":
    unittest.main()
