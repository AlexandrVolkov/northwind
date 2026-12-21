"""G56 tests: LE:2 remaining bytes classification freshness and sabotage detection."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import le2_remaining_audit as g56  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))


@unittest.skipUnless((GAME_DIR / "NORWIND.EXE").is_file(), "NORTHWIND_GAME is not available")
class Le2RemainingTest(unittest.TestCase):
    def test_fixture_and_doc_are_fresh(self) -> None:
        report = g56.build_report(GAME_DIR)
        self.assertEqual(g56.DEFAULT_FIXTURE.read_text(encoding="utf-8"), json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        self.assertEqual(g56.DEFAULT_DOC.read_text(encoding="utf-8"), g56.render_markdown(report))
        self.assertEqual(report["covered_bytes"], 11768)
        self.assertEqual(report["unreviewed_bytes"], 4104)
        self.assertTrue(report["all_fixup_targets_covered_below_2e00"])
        self.assertIn("## Что сделать Claude", g56.DEFAULT_DOC.read_text(encoding="utf-8"))

    def test_sabotage_removed_2ac0_annotation_fails(self) -> None:
        ann = json.loads(g56.ANNOTATIONS_PATH.read_text(encoding="utf-8"))
        ann["regions"] = [r for r in ann["regions"] if r["id"] != "gm-le2-2ac0-crt-stack-seg"]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "annotations.json"
            p.write_text(json.dumps(ann), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unexpected LE:1 fixup inside unreferenced gap 0x2AC0..0x2AC2"):
                g56.build_report(GAME_DIR, annotations_path=p)


if __name__ == "__main__":
    unittest.main()
