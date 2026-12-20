"""Tests for G19 (C98) extended pointer-command branches (item target effects and panel interactions)."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import pointer_commands_extended_oracle as ext  # noqa: E402
from analyze_executable import analyze  # noqa: E402
from fs_initialization_audit import load_verified_exe  # noqa: E402


GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class PointerCommandsExtendedOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fixture = json.loads(ext.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        doc = ext.DEFAULT_DOC.read_text(encoding="utf-8")
        self.assertEqual(doc, ext.render_markdown(fixture))

    def test_item_effects_and_panel_invariants(self) -> None:
        fixture = json.loads(ext.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        fx = fixture["item_target_effects"]
        self.assertEqual(fx["code4_scroll_11eff"]["dee4_templates"], ["0x475b"])
        self.assertEqual(fx["code16_foresight_1205c"]["revealed_cells_owner0"], 225)
        self.assertEqual(fx["code16_foresight_1205c"]["final_slot"], 0)
        self.assertEqual(fx["code19_target_effect_120ad"]["slot_after"], 0)
        self.assertEqual(fx["code19_target_effect_120ad"]["effect_bl_hex"], "0x9a")
        self.assertEqual(fx["code35_phantom_jug_12316"]["final_slot"], 0)

        spells = fx["codes31_33_spells_12256_122d6"]["cases"]
        matched = {(c["code"], c["effects_bl"][0]) for c in spells if c["effects_bl"]}
        self.assertEqual(matched, {(31, "0x9e"), (32, "0x9f"), (33, "0xa0")})

        pn = fixture["panel_interactions"]
        self.assertEqual(pn["mode9_5572_after"], [9, 3, 0x11])
        self.assertEqual(pn["enter_mode11_5593"]["mode_after"], 11)
        self.assertEqual(pn["exit_mode10_5580_to_538d"]["mode_after"], 7)
        by_case = {c["case"]: c for c in pn["panel_init_5716"]}
        self.assertEqual(by_case["militia_tmpl0"]["army_field_50"], 2)
        self.assertEqual(by_case["leader_tmpl20"]["army_field_50"], 0xFF)
        self.assertEqual(by_case["leader_tmpl20"]["leader_wh_4e_4f"], [0x40, 0x46])


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class PointerCommandsExtendedLiveTests(unittest.TestCase):
    def test_live_regeneration_matches_fixture(self) -> None:
        expected = json.loads(ext.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        actual = ext.generate(GAME_DIR)
        self.assertEqual(actual, expected)

    def test_sabotage_stubbing_code16_handler_disables_fog_reveal(self) -> None:
        """Replacing code 16 handler (0x1205C) in LE:3 0x4191 with plain RET (0xE65A) must reveal 0 cells and keep slot."""
        raw, le, objs = load_verified_exe(GAME_DIR)
        report, _ = analyze(GAME_DIR)
        bad_le3 = bytearray(objs[2]["payload"])
        import struct
        struct.pack_into("<I", bad_le3, 0x4191 + 25 * 16 + 4, 0xE65A)
        res = ext.verify_item_target_effects(GAME_DIR, bytes(bad_le3), report["fs_assignments"])
        self.assertEqual(res["code16_foresight_1205c"]["revealed_cells_owner0"], 0)
        self.assertEqual(res["code16_foresight_1205c"]["final_slot"], 16)


if __name__ == "__main__":
    unittest.main()
