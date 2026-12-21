"""Tests for G21 (C77) LE:3 tables verification and gm-le3-* annotations."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import le3_tables_audit as audit  # noqa: E402
from fs_initialization_audit import load_verified_exe  # noqa: E402


GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class Le3TablesAuditOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fixture = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        doc = audit.DEFAULT_DOC.read_text(encoding="utf-8")
        self.assertEqual(doc, audit.render_markdown(fixture))

    def test_all_gm_le3_annotations_present_and_valid(self) -> None:
        fixture = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        self.assertTrue(fixture["all_verified"])
        self.assertFalse(fixture["any_overlap"])
        self.assertEqual(fixture["region_count"], 34)
        self.assertGreater(fixture["le3_added_bytes"], 25000)

        ann = json.loads(audit.ANNOTATIONS_PATH.read_text(encoding="utf-8"))
        own = {spec["id"] for spec in fixture["regions"]} if "regions" in fixture else None
        gm_le3 = {r["id"]: r for r in ann["regions"] if r["id"].startswith("gm-le3-") and (own is None or r["id"] in own)}
        self.assertEqual(len(gm_le3), 34)   # this audit's own regions; later G53/G55 add more gm-le3-* of their own
        for gid, rec in gm_le3.items():
            self.assertEqual(rec["module"], "LE:3")
            self.assertEqual(rec["classification"], "data")
            self.assertEqual(rec["status"], "verified")
            for p in rec["evidence"]:
                self.assertTrue((ROOT / p).is_file(), f"Missing evidence {p} in {gid}")


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class Le3TablesAuditLiveTests(unittest.TestCase):
    def test_live_regeneration_matches_fixture(self) -> None:
        expected = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        actual = audit.generate(GAME_DIR)
        self.assertEqual(actual, expected)

    def test_sabotage_corrupting_ail3dig_and_formations_detected(self) -> None:
        raw, le, objs = load_verified_exe(GAME_DIR)
        le3 = bytearray(objs[2]["payload"])
        ai_data = json.loads(audit.ORIGINAL_AI_JSON.read_text(encoding="utf-8"))
        refs = audit._parse_le3_refs()

        # 1. Corrupt AIL3DIG magic at 0x47D0
        bad1 = bytearray(le3)
        bad1[0x47D0] ^= 0xFF
        spec_ail = next(s for s in audit.LE3_TABLE_SPECS if s["id"] == "gm-le3-47d0-ail3dig-driver-0")
        ok1, _ = audit.verify_spec_against_exe(spec_ail, bytes(bad1), ai_data, refs)
        self.assertFalse(ok1)

        # 2. Corrupt Formations byte at 0x3D55
        bad2 = bytearray(le3)
        bad2[0x3D55] ^= 0xFF
        spec_form = next(s for s in audit.LE3_TABLE_SPECS if s["id"] == "gm-le3-3d45-ai-formations")
        ok2, _ = audit.verify_spec_against_exe(spec_form, bytes(bad2), ai_data, refs)
        self.assertFalse(ok2)


if __name__ == "__main__":
    unittest.main()
