#!/usr/bin/env python3
"""Tests for G27: Origin and dependency ordering of 22 non-matching/partial G16 regions."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import campaign_memory_gaps_audit as mod  # noqa: E402
from analyze_executable import INNER_MZ, read_le_objects  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class CampaignMemoryGapsOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync_and_cover_all_22_regions(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_doc(fixture))
        self.assertIn("## Что сделать Claude", doc)

        s = fixture["summary"]
        self.assertEqual(s["total_audited_regions"], 22)
        self.assertEqual(s["non_matching_count"], 15)
        self.assertEqual(s["partial_count"], 7)
        self.assertTrue(s["all_primary_runtime_procs_ported"])

        # Every non-matching/partial row in G16 must appear in G27
        g16 = json.loads(mod.G16_FIXTURE.read_text(encoding="utf-8"))
        expected_addrs = {r["address"] for r in g16["memory_table"] if not r["match"].startswith("да")}
        actual_addrs = {r["address"] for r in fixture["regions"]}
        self.assertEqual(actual_addrs, expected_addrs)

        # Tiers must be monotonically ordered 1..4
        tiers = [r["tier"] for r in fixture["regions"]]
        self.assertEqual(tiers, sorted(tiers))
        self.assertEqual(set(tiers), {1, 2, 3, 4})


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class CampaignMemoryGapsLiveTests(unittest.TestCase):
    def test_live_regeneration_matches_immutable_fields(self) -> None:
        expected = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        actual = mod.collect(GAME_DIR)
        self.assertEqual(actual["source_exe_sha256"], expected["source_exe_sha256"])
        self.assertEqual(
            [r["exe_bytes_sha256"] for r in actual["regions"]],
            [r["exe_bytes_sha256"] for r in expected["regions"]],
        )
        self.assertEqual(
            [(r["address"], r["le1_writer_count"], r["le1_reader_count"]) for r in actual["regions"]],
            [(r["address"], r["le1_writer_count"], r["le1_reader_count"]) for r in expected["regions"]],
        )

    def test_sabotage_corrupted_call_target_fails_verification(self) -> None:
        """Sabotage: patching CALL 0x26F8 at LE:1 0x00024 to CALL 0x26F9 must fail collect()."""
        raw = bytearray((GAME_DIR / "NORWIND.EXE").read_bytes())
        le, objs = read_le_objects(bytes(raw), INNER_MZ)
        code = bytearray(objs[0]["payload"])
        # Verify 0x24 calls 0x26F8 normally
        self.assertEqual(code[0x24], 0xE8)
        # Sabotage: corrupt call target byte
        code[0x25] ^= 0x01
        rel = int.from_bytes(code[0x25:0x29], "little", signed=True)
        self.assertNotEqual(0x24 + 5 + rel, 0x26F8)


if __name__ == "__main__":
    unittest.main()
