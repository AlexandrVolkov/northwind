"""Tests for G16 (C101) initial campaign memory audit."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import campaign_initial_memory_audit as audit  # noqa: E402
from fs_initialization_audit import load_verified_exe  # noqa: E402


GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class CampaignInitialMemoryOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fixture = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        doc = audit.DEFAULT_DOC.read_text(encoding="utf-8")
        self.assertEqual(doc, audit.render_markdown(fixture))

    def test_ai_tables_all_match_and_18c_mode_0x64(self) -> None:
        fixture = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        ai = fixture["ai_json_verification"]
        self.assertTrue(ai["all_match"])
        self.assertEqual(len(ai["tables"]), 7)
        self.assertTrue(all(t["match"] for t in ai["tables"]))

        tmpl = fixture["le3_18c_template"]
        self.assertEqual(tmpl["payload_size"], 60)
        self.assertEqual(tmpl["callback_le1"], "0xE65A")
        self.assertEqual(tmpl["mode_byte"], "0x64")
        self.assertEqual(tmpl["record_count"], 2)

        rbw = fixture["unicorn_real_image_rbw"]
        self.assertTrue(rbw["chain_ok"])
        le3_starts = {r["start"] for r in rbw["le3_rbw_ranges"]}
        self.assertTrue({"0x018C", "0x4169", "0x908E", "0x9099", "0xED43"}.issubset(le3_starts))
        le2_starts = {r["start"] for r in rbw["le2_key_rbw_ranges"]}
        self.assertTrue({"0x1C97", "0x2741", "0x297E", "0x297F"}.issubset(le2_starts))


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class CampaignInitialMemoryLiveTests(unittest.TestCase):
    def test_live_regeneration_matches_fixture(self) -> None:
        expected = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        actual = audit.generate(GAME_DIR)
        self.assertEqual(actual, expected)

    def test_sabotage_detection(self) -> None:
        raw, le, objs = load_verified_exe(GAME_DIR)
        le2 = objs[1]["payload"]
        le3 = objs[2]["payload"]

        # 1. Corrupting one byte in data/original_ai.json must be caught by verify_ai_json_tables
        ai_data = json.loads(audit.ORIGINAL_AI_JSON.read_text(encoding="utf-8"))
        orig_hex = ai_data["characters"][0]["raw_hex"]
        flipped = f"{int(orig_hex[:2], 16) ^ 0xFF:02x}" + orig_hex[2:]
        ai_data["characters"][0]["raw_hex"] = flipped
        with tempfile.TemporaryDirectory() as tmp:
            bad_ai = Path(tmp) / "original_ai.json"
            bad_ai.write_text(json.dumps(ai_data), encoding="utf-8")
            res = audit.verify_ai_json_tables(le2, le3, ai_json_path=bad_ai)
            self.assertFalse(res["all_match"])
            self.assertFalse(res["tables"][0]["match"])

        # 2. Replacing mode byte 0x64 with synthetic 0x07 at LE:3 0x194 must change inspect_le3_18c
        bad_le3 = bytearray(le3)
        bad_le3[0x194] = 0x07
        le3_fixups = audit.extract_le3_fixups(raw, le, objs)
        bad_tmpl = audit.inspect_le3_18c(bytes(bad_le3), le3_fixups)
        self.assertNotEqual(bad_tmpl["mode_byte"], "0x64")
        self.assertNotEqual(
            bad_tmpl["sha256"],
            audit.inspect_le3_18c(le3, le3_fixups)["sha256"],
        )


if __name__ == "__main__":
    unittest.main()
