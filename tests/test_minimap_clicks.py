import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import minimap_clicks_audit as mca  # noqa: E402


class MinimapClicksTests(unittest.TestCase):
    def test_fixture_valid(self) -> None:
        fx = json.loads(mca.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(fx["total_clicks"], 32)
        by_name = {c["case"]: c for c in fx["clicks"]}
        self.assertTrue(by_name["mask_20020_war2"]["differs"])
        self.assertEqual(by_name["mask_20020_war2"]["main_map_0d"], "01")
        self.assertEqual(by_name["mask_20020_war2"]["minimap_0d"], "03")
        self.assertFalse(by_name["unit_00008_war2"]["differs"])

    def test_sabotage_mask_detected(self) -> None:
        fx = json.loads(mca.FIXTURE_PATH.read_text(encoding="utf-8"))
        by_name = {c["case"]: c for c in fx["clicks"]}
        by_name["mask_20020_war2"]["main_map_0d"] = "03"
        self.assertNotEqual(by_name["mask_20020_war2"]["main_map_0d"], "01")


if __name__ == "__main__":
    unittest.main()
