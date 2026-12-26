import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import revisit_scripts_audit as rsa  # noqa: E402


class RevisitScriptsTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fx = json.loads(rsa.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fx["templates"]), 20)
        for t in fx["templates"]:
            self.assertFalse(t["called_on_11h"])
            self.assertFalse(t["called_on_10e19"])
        self.assertEqual(rsa.render_doc(fx), rsa.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_revisit_flag_detected(self) -> None:
        fx = json.loads(rsa.FIXTURE_PATH.read_text(encoding="utf-8"))
        fx["templates"][0]["changed_bytes"] = ["+0F=ff"]
        self.assertNotEqual(rsa.render_doc(fx), rsa.DOC_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
