import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pool_without_actors_audit as pwa  # noqa: E402


class PoolWithoutActorsTests(unittest.TestCase):
    def test_no_new_unactored_pool_records_and_doc_in_sync(self) -> None:
        saved = json.loads(pwa.FIXTURE_PATH.read_text(encoding="utf-8"))
        live = pwa.audit_maps()
        self.assertEqual(live, saved, "Pool records without SkirmishActor changed!")
        self.assertEqual(pwa.render_doc(live), pwa.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_new_non_actor_template_detected(self) -> None:
        saved = json.loads(pwa.FIXTURE_PATH.read_text(encoding="utf-8"))
        orig = pwa.render_doc(saved)
        saved["maps"][0]["without_actor"] += 1
        self.assertNotEqual(pwa.render_doc(saved), orig)


if __name__ == "__main__":
    unittest.main()
