import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import effect_stale_bytes_audit as esb  # noqa: E402


class EffectStaleBytesTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fx = json.loads(esb.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(fx["checked_types"], 20)
        self.assertEqual(esb.render_doc(fx), esb.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_stale_flag_detected(self) -> None:
        fx = json.loads(esb.FIXTURE_PATH.read_text(encoding="utf-8"))
        fx["results"][0]["differs_on_fill"] = not fx["results"][0]["differs_on_fill"]
        self.assertNotEqual(esb.render_doc(fx), esb.DOC_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
