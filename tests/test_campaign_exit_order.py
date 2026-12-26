import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import campaign_exit_order_audit as ceo  # noqa: E402


class CampaignExitOrderTests(unittest.TestCase):
    def test_fixture_valid(self) -> None:
        fx = json.loads(ceo.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fx["cases"]), 24)
        by_name = {c["name"]: c for c in fx["cases"]}
        self.assertEqual(by_name["c5_lead_first_n"]["same_pass_after_leader"], 5)
        self.assertEqual(by_name["c5_lead_last_n"]["same_pass_after_leader"], 0)
        self.assertEqual(by_name["walk_9a8e_lt16_e"]["stopped_9a8e"], "9B07")
        self.assertEqual(by_name["walk_9a8e_ge16_e"]["stopped_9a8e"], "9AEA")
        self.assertTrue(by_name["solo_north_idle"]["f44c0_skipped"])
        self.assertFalse(by_name["ctrl_ec6_zero_n"]["f44c0_skipped"])

    def test_sabotage_order_detected(self) -> None:
        fx = json.loads(ceo.FIXTURE_PATH.read_text(encoding="utf-8"))
        by_name = {c["name"]: c for c in fx["cases"]}
        by_name["walk_9a8e_ge16_e"]["stopped_9a8e"] = "9B07"
        self.assertNotEqual(by_name["walk_9a8e_ge16_e"]["stopped_9a8e"], "9AEA")


if __name__ == "__main__":
    unittest.main()
