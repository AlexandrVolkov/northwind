import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import mage_offers_audit as moa  # noqa: E402


class MageOffersTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fixture = json.loads(moa.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(fixture["hermits"]), 6)
        self.assertEqual(fixture["clamped_overflow_deadline"], 0xFFFFFFFF)
        by_id = {h["id"]: h for h in fixture["hermits"]}
        self.assertEqual(by_id["rufin"]["edd5_sample"]["type"], 0x38)
        self.assertEqual(by_id["onis"]["edd5_sample"]["type"], 0x4F)
        self.assertEqual(by_id["miron"]["edd5_sample"]["type"], 0x4F)
        self.assertEqual(by_id["efil"]["edd5_sample"]["type"], 0x4F)
        self.assertEqual(by_id["magus"]["edd5_sample"]["type"], 0x80)
        self.assertEqual(by_id["kochet"]["edd5_sample"]["type"], 0x80)
        self.assertEqual(by_id["magus"]["edd5_sample"]["deadline"], 0xFFFFFFFF)
        self.assertEqual(by_id["rufin"]["edd5_sample"]["deadline"], 1000 + 2048)
        self.assertEqual(moa.render_doc(fixture), moa.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_detects_modified_offer(self) -> None:
        fixture = json.loads(moa.FIXTURE_PATH.read_text(encoding="utf-8"))
        orig = moa.render_doc(fixture)
        fixture["hermits"][0]["offer_hex"] = "0x39"
        self.assertNotEqual(moa.render_doc(fixture), orig)


if __name__ == "__main__":
    unittest.main()
