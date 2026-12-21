"""G55 tests: remaining 7 LE:3 gaps freshness and sabotage detection."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import le3_remaining_7gaps_audit as g55  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))


@unittest.skipUnless((GAME_DIR / "NORWIND.EXE").is_file(), "NORTHWIND_GAME is not available")
class Le3Remaining7GapsTest(unittest.TestCase):
    def test_fixture_and_doc_are_fresh(self) -> None:
        report = g55.build_report(GAME_DIR)
        self.assertEqual(g55.DEFAULT_FIXTURE.read_text(encoding="utf-8"), json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        self.assertEqual(g55.DEFAULT_DOC.read_text(encoding="utf-8"), g55.render_markdown(report))
        self.assertEqual(report["g53_remaining_bytes"], 4584)
        self.assertEqual(report["proven_bytes"], 253)
        self.assertEqual(report["unproved_bytes"], 4331)
        self.assertTrue(all(p["in_annotations"] for p in report["proven_annotations"]))
        self.assertEqual(len(report["dip_records"]), 8)
        self.assertEqual(len(report["campaign_widgets"]), 2)
        self.assertIn("## Что сделать Claude", g55.DEFAULT_DOC.read_text(encoding="utf-8"))

    def test_sabotage_corrupted_dip_callback_fails(self) -> None:
        exe = bytearray((GAME_DIR / "NORWIND.EXE").read_bytes())
        _, objects = g55.read_le_objects(bytes(exe), g55.INNER_MZ)
        le3_obj = next(o for o in objects if o["index"] == 3)
        target_off = 0x019BE + 8
        page = next(p for p in le3_obj["pages"] if p["object_offset"] <= target_off < p["object_offset"] + p["bytes"])
        exe[page["file_offset"] + (target_off - page["object_offset"])] ^= 0x01
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "NORWIND.EXE").write_bytes(exe)
            with self.assertRaisesRegex(ValueError, "unexpected callback"):
                g55.build_report(Path(tmp))

    def test_sabotage_corrupted_zero_tail_fails(self) -> None:
        exe = bytearray((GAME_DIR / "NORWIND.EXE").read_bytes())
        _, objects = g55.read_le_objects(bytes(exe), g55.INNER_MZ)
        le3_obj = next(o for o in objects if o["index"] == 3)
        target_off = 0x0B950
        page = next(p for p in le3_obj["pages"] if p["object_offset"] <= target_off < p["object_offset"] + p["bytes"])
        exe[page["file_offset"] + (target_off - page["object_offset"])] = 0xAA
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "NORWIND.EXE").write_bytes(exe)
            with self.assertRaisesRegex(ValueError, "Expected 4100 zero bytes"):
                g55.build_report(Path(tmp))


if __name__ == "__main__":
    unittest.main()
