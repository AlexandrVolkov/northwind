import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import war_declarations_audit as wda  # noqa: E402


class WarDeclarationsTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fx = json.loads(wda.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fx["cases"]), 30)
        by_name = {c["case"]: c for c in fx["cases"]}
        self.assertEqual(by_name["f000_score_2501"]["score_after"], 1)
        self.assertEqual(by_name["f000_score_1000"]["score_after"], 0)
        self.assertEqual(by_name["f000_flag5_bypass"]["score_after"], 5000)
        self.assertEqual(by_name["f057_score_kept"]["score_after"], 1234)
        self.assertEqual(by_name["f000_from_ally3"]["rel_sender_to_target"], 2)
        self.assertEqual(by_name["f000_from_ally3"]["rel_target_to_sender"], 2)
        self.assertEqual(wda.render_doc(fx), wda.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_score_detected(self) -> None:
        fx = json.loads(wda.FIXTURE_PATH.read_text(encoding="utf-8"))
        fx["cases"][-1]["score_after"] = 0
        self.assertNotEqual(wda.render_doc(fx), wda.DOC_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
