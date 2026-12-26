import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import minimap_dots_audit as mda  # noqa: E402


class MinimapDotsTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync_and_semantics(self) -> None:
        fixture = json.loads(mda.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fixture["cases"]), 30)
        self.assertTrue(fixture["disabled_1c4e_unchanged"])
        self.assertTrue(fixture["disabled_1c60_unchanged"])
        self.assertTrue(fixture["view_frame_14x14_color_01"])
        by_name = {c["name"]: c for c in fixture["cases"]}
        # Fog hides enemy/player units -> 0x00
        self.assertEqual(by_name["fog_plane1_enemy"]["after_byte"], 0)
        self.assertEqual(by_name["fog_both_planes"]["after_byte"], 0)
        # Last slot falls back to terrain (0x10 + tile)
        self.assertEqual(by_name["owner_7_plane1"]["after_byte"], 0x10 + by_name["owner_7_plane1"]["tile"])
        # Plane 2 lastSlot masks plane 1 to terrain
        self.assertEqual(
            by_name["plane2_last_slot_masks_plane1_to_terrain"]["after_byte"],
            0x10 + by_name["plane2_last_slot_masks_plane1_to_terrain"]["tile"],
        )
        # +20 hidden mask is ignored by A1D1: owner 3 always gets palette[3] = 0xC0
        self.assertEqual(by_name["mask20_00"]["after_byte"], 0xC0)
        self.assertEqual(by_name["mask20_ff"]["after_byte"], 0xC0)
        # High nibble of owner is masked (& 0x0F)
        self.assertEqual(by_name["owner_high_nibble_13"]["after_byte"], 0xC0)
        self.assertEqual(mda.render_doc(fixture), mda.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_detects_changed_pixel(self) -> None:
        fixture = json.loads(mda.FIXTURE_PATH.read_text(encoding="utf-8"))
        orig = mda.render_doc(fixture)
        fixture["cases"][0]["after_byte"] ^= 0x01
        self.assertNotEqual(mda.render_doc(fixture), orig)


if __name__ == "__main__":
    unittest.main()
