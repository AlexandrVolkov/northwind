"""G53 tests: LE:3 remaining tables/strings freshness and sabotage detection."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import le3_strings_remaining_audit as audit  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))


class Le3MetadataTests(unittest.TestCase):
    def test_new_regions_disjoint_and_in_annotations(self) -> None:
        ordered = sorted(audit.NEW_REGIONS, key=lambda r: r.start)
        for a, b in zip(ordered, ordered[1:]):
            self.assertLessEqual(a.end, b.start, f"Overlapping G53 regions: {a.ann_id} vs {b.ann_id}")

        ann = json.loads(audit.ANNOTATIONS_PATH.read_text(encoding="utf-8"))
        by_id = {r["id"]: r for r in ann["regions"]}
        existing_other = [
            r for r in ann["regions"]
            if r["module"] == "LE:3" and r["id"] not in {c.ann_id for c in audit.NEW_REGIONS}
        ]
        for reg in audit.NEW_REGIONS:
            self.assertIn(reg.ann_id, by_id)
            row = by_id[reg.ann_id]
            self.assertEqual(row["module"], "LE:3")
            self.assertEqual((row["start"], row["end"]), (reg.start, reg.end))
            self.assertEqual(row["classification"], "data")
            self.assertEqual(row["status"], "verified")
            for ex in existing_other:
                overlaps = max(reg.start, ex["start"]) < min(reg.end, ex["end"])
                self.assertFalse(overlaps, f"{reg.ann_id} overlaps existing annotation {ex['id']}")


@unittest.skipUnless((GAME_DIR / "NORWIND.EXE").is_file(), "NORTHWIND_GAME is not available")
class Le3RemainingExecutableTests(unittest.TestCase):
    def test_fixture_and_doc_are_fresh(self) -> None:
        report = audit.verify_and_build(GAME_DIR)
        expected_fixture = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        expected_doc = audit.render_markdown(report)

        self.assertEqual(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"), expected_fixture)
        self.assertEqual(audit.DEFAULT_DOC.read_text(encoding="utf-8"), expected_doc)
        self.assertEqual(report["strings_json_total"], 518)
        self.assertEqual(report["unindexed_code_referenced_long_strings"], [])
        self.assertEqual(report["short_unindexed_glyph_lut"]["text"], " _ +")
        self.assertEqual(report["new_regions_count"], 39)
        self.assertEqual(report["by_category"]["victory_pad"]["bytes"], 2550)
        self.assertTrue(all(e["in_annotations"] for e in report["new_regions"]))
        self.assertIn("## Что сделать Claude", expected_doc)

    def test_sabotage_corrupted_case_swap_lut_fails(self) -> None:
        exe = bytearray((GAME_DIR / "NORWIND.EXE").read_bytes())
        le, objects = audit.read_le_objects(bytes(exe), audit.INNER_MZ)
        le3_obj = next(o for o in objects if o["index"] == 3)
        target_off = 0x0ACBC + ord("A")
        page = next(p for p in le3_obj["pages"] if p["object_offset"] <= target_off < p["object_offset"] + p["bytes"])
        exe[page["file_offset"] + (target_off - page["object_offset"])] ^= 0xFF
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "NORWIND.EXE").write_bytes(exe)
            with self.assertRaisesRegex(ValueError, "toggle-case LUT"):
                audit.verify_and_build(Path(tmp))

    def test_sabotage_corrupted_victory_ff_pad_fails(self) -> None:
        exe = bytearray((GAME_DIR / "NORWIND.EXE").read_bytes())
        le, objects = audit.read_le_objects(bytes(exe), audit.INNER_MZ)
        le3_obj = next(o for o in objects if o["index"] == 3)
        target_off = 0x0E26B
        page = next(p for p in le3_obj["pages"] if p["object_offset"] <= target_off < p["object_offset"] + p["bytes"])
        exe[page["file_offset"] + (target_off - page["object_offset"])] = 0x00
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "NORWIND.EXE").write_bytes(exe)
            with self.assertRaisesRegex(ValueError, "Expected 0xFF-fill"):
                audit.verify_and_build(Path(tmp))

    def test_sabotage_corrupted_glyph_lut_fails(self) -> None:
        exe = bytearray((GAME_DIR / "NORWIND.EXE").read_bytes())
        le, objects = audit.read_le_objects(bytes(exe), audit.INNER_MZ)
        le3_obj = next(o for o in objects if o["index"] == 3)
        target_off = 0x0B756
        page = next(p for p in le3_obj["pages"] if p["object_offset"] <= target_off < p["object_offset"] + p["bytes"])
        exe[page["file_offset"] + (target_off - page["object_offset"])] = ord("X")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "NORWIND.EXE").write_bytes(exe)
            with self.assertRaisesRegex(ValueError, "glyph LUT mismatch"):
                audit.verify_and_build(Path(tmp))


if __name__ == "__main__":
    unittest.main()
