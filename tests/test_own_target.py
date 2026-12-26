import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import own_target_audit as ota  # noqa: E402


class OwnTargetTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fx = json.loads(ota.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fx["cases"]), 16)
        by_name = {c["case"]: c for c in fx["cases"]}
        self.assertEqual(by_name["single_self"]["decision"], "reject")
        self.assertEqual(by_name["single_own_unit"]["decision"], "accept_attack")
        self.assertEqual(by_name["single_own_bldg"]["decision"], "accept_attack")
        self.assertEqual(by_name["squad_same_member"]["decision"], "reject")
        self.assertEqual(by_name["squad_other_own_sq"]["decision"], "accept_attack")
        self.assertEqual(by_name["single_peace_1st"]["decision"], "warn_peace_93")
        self.assertEqual(by_name["single_peace_2nd"]["decision"], "declare_war_05")
        self.assertEqual(ota.render_doc(fx), ota.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_decision_detected(self) -> None:
        fx = json.loads(ota.FIXTURE_PATH.read_text(encoding="utf-8"))
        fx["cases"][1]["decision"] = "reject"
        self.assertNotEqual(ota.render_doc(fx), ota.DOC_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
