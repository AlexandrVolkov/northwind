import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import building_0f_audit as b0f  # noqa: E402


class Building0fTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fx = json.loads(b0f.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fx["cases"]), 16)
        by_name = {c["case"]: c for c in fx["cases"]}
        self.assertTrue(by_name["a1_1ef_busy"]["bit10"])
        self.assertFalse(by_name["a1_1ef_idle"]["bit10"])
        self.assertFalse(by_name["le1_d68f_wait"]["bit10"])
        self.assertFalse(by_name["le1_aa48_empty"]["bit10"])
        self.assertEqual(b0f.render_doc(fx), b0f.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_bit10_flip_detected(self) -> None:
        fx = json.loads(b0f.FIXTURE_PATH.read_text(encoding="utf-8"))
        fx["cases"][0]["bit10"] = False
        self.assertNotEqual(b0f.render_doc(fx), b0f.DOC_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
