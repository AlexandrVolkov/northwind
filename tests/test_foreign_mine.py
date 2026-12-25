import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import foreign_mine_audit as fma  # noqa: E402


class ForeignMineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync_and_86e0_rule(self) -> None:
        fixture = json.loads(fma.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fixture["scenes"]), 3)
        by_name = {s["name"]: s for s in fixture["scenes"]}
        self.assertFalse(by_name["own_mine"]["cleared_saved_mine_32"])
        self.assertTrue(by_name["neutral_mine"]["cleared_saved_mine_32"])
        self.assertTrue(by_name["peaceful_neighbor_mine"]["cleared_saved_mine_32"])
        self.assertTrue(by_name["enemy_mine"]["cleared_saved_mine_32"])
        self.assertTrue(by_name["war_starts_mid_job"]["cleared_saved_mine_32"])
        self.assertEqual(fma.render_doc(fixture), fma.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_detects_changed_clear_flag(self) -> None:
        fixture = json.loads(fma.FIXTURE_PATH.read_text(encoding="utf-8"))
        orig = fma.render_doc(fixture)
        fixture["scenes"][1]["hits"]["86e0_clear32"] = 0
        self.assertNotEqual(fma.render_doc(fixture), orig)


if __name__ == "__main__":
    unittest.main()
