"""Integrity of the first real historical C157 save and its native evidence."""

import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent / "fixtures/save-compatibility"


class HistoricalSaveFixtureTests(unittest.TestCase):
    def test_arrival_save_keeps_native_transfer_evidence(self):
        for map_number, route in ((3, [1, 2, 3]), (6, [1, 2, 3, 6])):
            case = ROOT / f"archive/1101-arrival-map{map_number}-500.sav"
            metadata = json.loads(Path(str(case) + ".json").read_text())
            result = json.loads(case.with_name(f"1101-arrival-map{map_number}-500.result.json").read_text())
            self.assertEqual(hashlib.sha256(case.read_bytes()).hexdigest(), result["input_sha256"])
            self.assertEqual(metadata["route"], route)
            self.assertEqual(metadata["ai_level"], len(route))
            self.assertEqual(metadata["state"]["tick"], 500)
            self.assertEqual(metadata["state"]["actor_count"], len(metadata["state"]["actors"]))
            self.assertTrue(
                result["passed"] and result["loaded_from_image"] and result["campaign_files_equal"]
            )
            self.assertEqual(result["continued_updates"], 6000)
            self.assertEqual(result["roundtrip_after_100_difference"], "")

    def test_original_save_and_native_result_agree(self):
        case = ROOT / "1101-map1-500.sav"
        metadata = json.loads(Path(str(case) + ".json").read_text())
        result = json.loads((ROOT / "1101-map1-500.result.json").read_text())
        self.assertEqual(hashlib.sha256(case.read_bytes()).hexdigest(), result["input_sha256"])
        self.assertEqual(len(case.read_bytes()), metadata["packed_bytes"])
        self.assertEqual(metadata["source_revision"], result["source_revision"])
        self.assertEqual(metadata["requested_ticks"], result["saved_tick"])
        state = metadata["state"]
        self.assertEqual((state["map"], state["tick"]), (1, 500))
        self.assertEqual(state["actor_count"], len(state["actors"]))
        farm_id = int(
            next(order.split(":")[1] for order in metadata["orders"] if order.startswith("BuildFarm:"))
        )
        farm = next(actor for actor in state["actors"] if actor["id"] == farm_id)
        self.assertTrue(farm["alive"])
        self.assertLess(len(bytes.fromhex(farm["record"])), 0x29)
        self.assertTrue(result["passed"] and result["loaded_from_image"])
        self.assertEqual(result["continued_updates"], 6000)
        self.assertEqual(result["second_policy_extra_orders"], 0)
        self.assertTrue(result["roundtrip_loaded_from_image"])
        for key in (
            "image_refused",
            "initial_difference",
            "second_policy_difference",
            "roundtrip_difference",
            "roundtrip_after_100_difference",
        ):
            self.assertEqual(result[key], "")
        self.assertEqual(result["mutated_short_building"]["exit"], 1)
        self.assertIn(".hp", result["mutated_short_building"]["difference"])


if __name__ == "__main__":
    unittest.main()
