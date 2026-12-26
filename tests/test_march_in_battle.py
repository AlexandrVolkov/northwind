import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import march_in_battle_audit as mba  # noqa: E402


class MarchInBattleTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fixture = json.loads(mba.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(fixture["total_cases"], 40)
        self.assertEqual(len(fixture["cases"]), 48)
        self.assertTrue(all(c["after_8266_state"] == 1 for c in fixture["cases"]))
        self.assertTrue(all(c["target_1c_preserved"] for c in fixture["cases"]))
        self.assertEqual(mba.render_doc(fixture), mba.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_detects_dropped_target(self) -> None:
        fixture = json.loads(mba.FIXTURE_PATH.read_text(encoding="utf-8"))
        orig = mba.render_doc(fixture)
        fixture["cases"][0]["target_1c_preserved"] = False
        self.assertNotEqual(mba.render_doc(fixture), orig)


if __name__ == "__main__":
    unittest.main()
