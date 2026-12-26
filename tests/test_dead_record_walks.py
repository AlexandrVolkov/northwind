import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import dead_record_walks_audit as drw  # noqa: E402


class DeadRecordWalksTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        data = json.loads(drw.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreater(data["total_walks"], 40)
        self.assertGreater(data["without_hp_guard"], 15)
        self.assertEqual(len(data["unicorn_probes"]), 4)
        by_name = {p["name"]: p for p in data["unicorn_probes"]}
        self.assertTrue(by_name["B9EB_count_chain"]["differs"])
        self.assertTrue(by_name["BA2E_exists_chain"]["differs"])
        self.assertTrue(by_name["B5D8_free_id_1b"]["differs"])
        self.assertFalse(by_name["BA60_nearest_living_ctrl"]["differs"])
        self.assertEqual(drw.render_doc(data), drw.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_synthetic_walk_without_guard(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "FAKE.asm"
            p.write_text("; ==== 1234: Demo walk\n  1234  037610  add esi, dword ptr [esi + 0x10]\n", encoding="utf-8")
            walks = drw.scan_walks(p)
            self.assertEqual(len(walks), 1)
            self.assertFalse(walks[0]["has_19"])


if __name__ == "__main__":
    unittest.main()
