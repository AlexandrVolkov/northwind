"""G6. Verify LE:1 -> LE:2 fixup index and verified LE:2 data tables."""

import hashlib
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import le2_references as le2ref


class Le2RegionMetadataTests(unittest.TestCase):
    def test_regions_are_disjoint_and_present_in_annotations(self) -> None:
        regions = le2ref.VERIFIED_REGIONS
        ordered = sorted(regions, key=lambda r: r.start)
        for a, b in zip(ordered, ordered[1:]):
            self.assertLessEqual(a.end, b.start, f"Overlapping LE:2 regions: {a.ann_id} and {b.ann_id}")

        ann = json.loads((ROOT / "data" / "reverse_engineering" / "annotations.json").read_text(encoding="utf-8"))
        by_id = {r["id"]: r for r in ann["regions"]}
        existing_cx = [r for r in ann["regions"] if r["module"] == "LE:2" and not r["id"].startswith("gm-le2-")]
        for reg in regions:
            self.assertIn(reg.ann_id, by_id)
            row = by_id[reg.ann_id]
            self.assertEqual(row["module"], "LE:2")
            self.assertEqual((row["start"], row["end"]), (reg.start, reg.end))
            self.assertEqual(row["classification"], "data")
            self.assertEqual(row["status"], "verified")
            for cx in existing_cx:
                overlaps = max(reg.start, cx["start"]) < min(reg.end, cx["end"])
                self.assertFalse(overlaps, f"{reg.ann_id} overlaps existing annotation {cx['id']}")


@unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original GAME directory")
class Le2ExecutableTests(unittest.TestCase):
    def test_fixup_index_and_verified_tables(self) -> None:
        raw = (Path(os.environ["NORTHWIND_GAME"]) / "NORWIND.EXE").read_bytes()
        le, objects = le2ref.read_le_objects(raw, le2ref.INNER_MZ)
        refs = le2ref.references(raw, le, objects)
        self.assertGreater(len(refs), 350)
        self.assertEqual(max(refs), 0x2E00)

        # Verify docs/le2-references.md freshness
        expected_doc = "\n".join(le2ref.report(refs))
        self.assertEqual(le2ref.INDEX_DOC_PATH.read_text(encoding="utf-8"), expected_doc)

        # Verify all 22 LE:2 regions against NORWIND.EXE bytes and LE:1 fixups
        le2ref.verify_regions(raw, le, objects, refs)

        # Sabotage 1: flip one byte in LE:2 PRNG table (0x297E) -> verify_regions must fail
        le2_bad = bytearray(objects[1]["payload"])
        le2_bad[0x297E] ^= 0xFF
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch for gm-le2-297e-prng-table"):
            le2ref.verify_regions(raw, le, [objects[0], dict(objects[1], payload=bytes(le2_bad)), *objects[2:]], refs)

        # Sabotage 2: corrupt one byte of LE:1 operand pointing to LE:2 -> references() must fail
        site = refs[0x297E][0]
        code_bad = bytearray(objects[0]["payload"])
        code_bad[site] ^= 1
        with self.assertRaisesRegex(ValueError, f"Operand mismatch at {site:X}"):
            le2ref.references(raw, le, [dict(objects[0], payload=bytes(code_bad)), *objects[1:]])


if __name__ == "__main__":
    unittest.main()
