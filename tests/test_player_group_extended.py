"""G59 tests: extended player-group selection Unicorn scenarios and sabotage detection."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import player_group_extended_audit as g59  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))


@unittest.skipUnless((GAME_DIR / "NORWIND.EXE").is_file(), "NORTHWIND_GAME is not available")
class PlayerGroupExtendedTest(unittest.TestCase):
    def test_fixture_and_doc_are_fresh(self) -> None:
        report = g59.build_report(GAME_DIR)
        self.assertEqual(g59.DEFAULT_FIXTURE.read_text(encoding="utf-8"), json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        self.assertEqual(g59.DEFAULT_DOC.read_text(encoding="utf-8"), g59.render_markdown(report))
        s = report["scenarios"]
        self.assertEqual(len(s), 9)
        # Building direct click selects castle, no group
        self.assertEqual(s["building_direct_click"]["g1969_rel"], 64)
        self.assertEqual(s["building_direct_click"]["g1c89_is_group"], 0)
        self.assertEqual(s["building_direct_click"]["ai_9df_squad_count"], 0)
        # Building-only box skips building
        self.assertEqual(s["building_box_select"]["ai_9df_squad_count"], 0)
        # Mixed box takes 3 units, skips castle (idx 3) and barracks (idx 4)
        self.assertEqual(s["mixed_box_units_and_buildings"]["squad_member_count_22"], 3)
        self.assertEqual(s["mixed_box_units_and_buildings"]["units_squad_1b"], [255, 255, 255, 0, 0])
        # Hero (template 20) joins box group with 2 militia
        self.assertEqual(s["hero_and_units_mixed_box"]["squad_member_count_22"], 3)
        self.assertEqual(s["hero_and_units_mixed_box"]["units_squad_1b"], [255, 255, 255])
        # Empty box & unselectable click keep active group
        self.assertEqual(s["deselect_empty_box_keeps_group"]["g1c89_is_group"], 1)
        self.assertEqual(s["deselect_empty_click_keeps_group"]["g1c89_is_group"], 1)
        # Single unit / building click overrides [1C89]=0 while preserving +9DF=1 and [1C87]=255
        self.assertEqual(s["deselect_group_by_single_unit_click"]["g1c89_is_group"], 0)
        self.assertEqual(s["deselect_group_by_single_unit_click"]["ai_9df_squad_count"], 1)
        self.assertEqual(s["deselect_group_by_building_click"]["g1969_rel"], 256)
        self.assertEqual(s["deselect_group_by_building_click"]["ai_9df_squad_count"], 1)

    def test_sabotage_clearing_building_flags_includes_buildings_in_group(self) -> None:
        sabotaged = g59.build_report(GAME_DIR, force_include_buildings_patch=True)
        mixed = sabotaged["scenarios"]["mixed_box_units_and_buildings"]
        self.assertEqual(mixed["squad_member_count_22"], 5)
        self.assertEqual(mixed["units_squad_1b"], [255, 255, 255, 255, 255])


if __name__ == "__main__":
    unittest.main()
