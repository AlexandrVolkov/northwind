"""G69 tests: data/campaign_map_roles.json freshness, OriginalCampaignRoles parity, and sabotage checks."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import campaign_map_roles as roles  # noqa: E402


class CampaignMapRolesTest(unittest.TestCase):
    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(roles.main(["--check"]), 0)

    def test_all_12_maps_and_original_roles_parity(self) -> None:
        data = json.loads(roles.OUT_JSON.read_text(encoding="utf-8"))
        self.assertEqual([m["map"] for m in data["maps"]], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22])
        by_map = {m["map"]: m for m in data["maps"]}
        self.assertEqual(by_map[5]["slot_count"], 9)
        self.assertEqual(by_map[5]["beast_slots"], [8])
        self.assertEqual(by_map[5]["mage_slots"], [6, 7])
        self.assertEqual(by_map[10]["ai_settlement_slots_base"], [])
        self.assertEqual(by_map[10]["castles"], {})
        self.assertIn(1, by_map[7]["by_hero"]["0"]["ai_settlement_slots"])
        self.assertNotIn(1, by_map[7]["by_hero"]["1"]["ai_settlement_slots"])
        self.assertIn(2, by_map[9]["by_hero"]["0"]["ai_settlement_slots"])
        self.assertNotIn(2, by_map[9]["by_hero"]["2"]["ai_settlement_slots"])

        cs = (ROOT / "scripts" / "OriginalCampaignRoles.cs").read_text(encoding="utf-8")
        self.assertIn("slot == player ? (byte)0 : scenarioCharacter", cs)
        self.assertEqual(roles._effective_character(1, 7, 1), 0)
        self.assertEqual(roles._effective_character(3, 1, 1), 1)

    def test_sabotage_detects_changed_slot_data(self) -> None:
        orig_fn = roles._scenario_slot_objects

        def fake_objs(m: int):
            d = orig_fn(m)
            if m == 10:
                d[3] = [{"template_file": "ARMY__02.DAT", "template_name": "Замок", "raw_x": 64, "raw_y": 64}]
            return d

        with mock.patch.object(roles, "_scenario_slot_objects", side_effect=fake_objs):
            tampered = roles.build_payload()
        m10 = next(m for m in tampered["maps"] if m["map"] == 10)
        self.assertIn("3", m10["castles"])
        self.assertNotEqual(json.dumps(tampered, ensure_ascii=False, indent=2) + "\n", roles.OUT_JSON.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
