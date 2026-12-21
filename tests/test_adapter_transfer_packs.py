"""G60 tests: 5 adapter transfer packs freshness and sabotage detection."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import adapter_transfer_packs as g60  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))


@unittest.skipUnless((GAME_DIR / "NORWIND.EXE").is_file(), "NORTHWIND_GAME is not available")
class AdapterTransferPacksTest(unittest.TestCase):
    def test_fixture_and_doc_are_fresh(self) -> None:
        report = g60.build_report(GAME_DIR)
        self.assertEqual(g60.DEFAULT_FIXTURE.read_text(encoding="utf-8"), json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        self.assertEqual(g60.DEFAULT_DOC.read_text(encoding="utf-8"), g60.render_markdown(report))
        self.assertEqual(report["pack_count"], 5)
        self.assertEqual(report["total_cases"], 500)
        self.assertTrue(all(p["case_count"] >= 100 for p in report["packs"]))
        self.assertIn("## Что сделать Claude", g60.DEFAULT_DOC.read_text(encoding="utf-8"))

    def test_sabotage_pack1_cursor_mutation_changes_sha(self) -> None:
        base = g60.build_report(GAME_DIR)
        sab = g60.build_report(GAME_DIR, sabotage_pack1=True)
        self.assertNotEqual(base["packs"][0]["sha256"], sab["packs"][0]["sha256"])


if __name__ == "__main__":
    unittest.main()
