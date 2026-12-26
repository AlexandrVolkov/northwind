import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import absent_settlement_audit as asa  # noqa: E402


class AbsentSettlementTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fx = json.loads(asa.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual([m["map"] for m in fx["maps"]], [1, 7, 9])
        for m in fx["maps"]:
            self.assertEqual(m["enter_char1"]["participant_byte_16_plus_990"], 1)
            self.assertEqual(m["restore_char0"]["participant_byte_16_plus_990"], 0)
            self.assertGreater(m["enter_char1"]["ai_diff_count"], 10)
        self.assertEqual(asa.render_doc(fx), asa.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_char_id_detected(self) -> None:
        fx = json.loads(asa.FIXTURE_PATH.read_text(encoding="utf-8"))
        fx["maps"][0]["enter_char1"]["participant_byte_16_plus_990"] = 0
        self.assertNotEqual(asa.render_doc(fx), asa.DOC_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
