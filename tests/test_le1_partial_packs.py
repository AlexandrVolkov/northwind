import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import le1_partial_packs_audit as lpp  # noqa: E402


class Le1PartialPacksTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fx = json.loads(lpp.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fx["total_bytes"], 3934)
        self.assertEqual(len(fx["top5"]), 5)
        self.assertEqual(lpp.render_doc(fx), lpp.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_bytes_detected(self) -> None:
        fx = json.loads(lpp.FIXTURE_PATH.read_text(encoding="utf-8"))
        fx["total_bytes"] += 1
        self.assertNotEqual(lpp.render_doc(fx), lpp.DOC_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
