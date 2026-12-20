#!/usr/bin/env python3
"""Tests for G14: save format field audit (addressed to Codex)."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import INNER_MZ, read_le_objects  # noqa: E402
import save_field_audit as mod  # noqa: E402


class TestSaveFieldAudit(unittest.TestCase):
    def test_fixture_and_doc_offline_consistency(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_doc(fixture))
        self.assertEqual(fixture["addressed_to"], "Codex")
        self.assertEqual(fixture["summary"]["rec11_unreferenced_header_bytes"], 33)
        self.assertEqual(fixture["summary"]["rec11_skipped_participant_prefix_bytes"], 144)
        self.assertTrue(fixture["summary"]["w_times_w_vs_w_times_h_conflict_confirmed"])
        self.assertIn("0x66", fixture["summary"]["record_types_cataloged"])
        # Verify DS:9099 has only 1 LE:1 ref (0x0FAC1) and LE:3 0x3CDA has 5 refs
        self.assertEqual(
            [r["le1"] for r in fixture["le1_xrefs_for_audited_fields"]["DS:9099 (rec 0x11 +00..+12)"]],
            ["0x0FAC1"],
        )
        self.assertEqual(
            len(fixture["le1_xrefs_for_audited_fields"]["LE:3 0x3CDA (rec 0x11 +33)"]),
            5,
        )

    def test_live_regeneration_matches_fixture(self) -> None:
        game = os.environ.get("NORTHWIND_GAME")
        if not game:
            self.skipTest("NORTHWIND_GAME not set")
        fresh = mod.collect(Path(game))
        tracked = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fresh, tracked)

    def test_sabotage_corrupting_le1_anchor_is_detected(self) -> None:
        """Sabotage test: mutating LE:1 0x0FB36 (DS:3CDA read in FAB4) or 0x0FACD (0xFF terminator)
        must fail verify_le1_anchors."""
        game = os.environ.get("NORTHWIND_GAME")
        if not game:
            self.skipTest("NORTHWIND_GAME not set")
        exe = (Path(game) / "NORWIND.EXE").read_bytes()
        le1 = bytearray(read_le_objects(exe, INNER_MZ)[1][0]["payload"])
        mod.verify_le1_anchors(bytes(le1))

        bad1 = bytearray(le1)
        bad1[0x0FB36] ^= 0x01
        with self.assertRaises(AssertionError):
            mod.verify_le1_anchors(bytes(bad1))

        bad2 = bytearray(le1)
        bad2[0x0FACD + 2] = 0x00  # corrupt 0xFF terminator
        with self.assertRaises(AssertionError):
            mod.verify_le1_anchors(bytes(bad2))

    def test_sabotage_xref_scanner_detects_extra_ds9099_reader(self) -> None:
        """Sabotage test: patching a NOP sled in a copy of LE:1 to read [0x9099] is detected
        by find_imm32_mem_refs."""
        game = os.environ.get("NORTHWIND_GAME")
        if not game:
            self.skipTest("NORTHWIND_GAME not set")
        exe = (Path(game) / "NORWIND.EXE").read_bytes()
        le1 = bytearray(read_le_objects(exe, INNER_MZ)[1][0]["payload"])
        before = mod.find_imm32_mem_refs(bytes(le1), [0x9099])
        self.assertEqual([r["le1"] for r in before], ["0x0FAC1"])
        # Inject `mov eax, dword ptr [0x9099]` (`A1 99 90 00 00`) at offset 0x10
        le1[0x10:0x15] = bytes.fromhex("a199900000")
        after = mod.find_imm32_mem_refs(bytes(le1), [0x9099])
        self.assertEqual([r["le1"] for r in after], ["0x00010", "0x0FAC1"])


if __name__ == "__main__":
    unittest.main()
