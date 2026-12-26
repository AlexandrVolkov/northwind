import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import player_paths_audit as ppa  # noqa: E402


class PlayerPathsTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fx = json.loads(ppa.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fx["scenes"]), 24)
        self.assertEqual(ppa.render_doc(fx), ppa.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_reached_flag_detected(self) -> None:
        fx = json.loads(ppa.FIXTURE_PATH.read_text(encoding="utf-8"))
        fx["scenes"][0]["reached"] = not fx["scenes"][0]["reached"]
        self.assertNotEqual(ppa.render_doc(fx), ppa.DOC_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
