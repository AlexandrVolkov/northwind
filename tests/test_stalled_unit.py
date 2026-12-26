import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import stalled_unit_audit as sua  # noqa: E402


class StalledUnitTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fx = json.loads(sua.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fx["scenes"]), 20)
        self.assertEqual(sua.render_doc(fx), sua.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_moved_flag_detected(self) -> None:
        fx = json.loads(sua.FIXTURE_PATH.read_text(encoding="utf-8"))
        fx["scenes"][0]["moved"] = not fx["scenes"][0]["moved"]
        self.assertNotEqual(sua.render_doc(fx), sua.DOC_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
