import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import march_in_battle_x86 as mbx  # noqa: E402


class MarchInBattleX86Tests(unittest.TestCase):
    def test_fixture_and_doc_in_sync_and_no_errors(self) -> None:
        fx = json.loads(mbx.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fx["scenes"]), 12)
        self.assertEqual(fx["steps_per_scene"], 300)
        for s in fx["scenes"]:
            self.assertIsNone(s["error"], f"Unexpected error in {s['name']}: {s['error']}")
        by_name = {s["name"]: s for s in fx["scenes"]}
        self.assertIsNotNone(by_name["war1_warrior_far_peace"]["reached_tick"])
        self.assertIsNone(by_name["war1_warrior_far_hit"]["reached_tick"])
        self.assertEqual(by_name["war1_warrior_far_hit"]["left_march"]["eip"], "8266")
        self.assertEqual(by_name["war1_leader_far_hit"]["left_march"]["eip"], "8266")
        self.assertEqual(mbx.render_doc(fx), mbx.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_detects_changed_outcome(self) -> None:
        fx = json.loads(mbx.FIXTURE_PATH.read_text(encoding="utf-8"))
        orig = mbx.render_doc(fx)
        fx["scenes"][0]["final_14"] = "ff"
        self.assertNotEqual(mbx.render_doc(fx), orig)


if __name__ == "__main__":
    unittest.main()
