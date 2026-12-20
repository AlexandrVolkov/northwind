#!/usr/bin/env python3
"""Tests for tools/fs_loader_audit.py (G15 / C101): FS (285E) binding to campaign loader and first WRK ticks."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import fs_loader_audit as fla


class FsLoaderAuditOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_exist_and_are_in_sync(self) -> None:
        self.assertTrue(fla.DEFAULT_FIXTURE.is_file())
        self.assertTrue(fla.DEFAULT_DOC.is_file())
        data = json.loads(fla.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(len(data["cases"]), 6)
        self.assertEqual(len(data["sabotage"]), 4)
        self.assertTrue(all(s["detected"] for s in data["sabotage"]))

        # Verify two distinct FS linear bases and selectors were tested
        bases = {c["fs_base"] for c in data["cases"]}
        sels = {c["fs_selector"] for c in data["cases"]}
        self.assertGreaterEqual(len(bases), 2)
        self.assertGreaterEqual(len(sels), 2)
        for c in data["cases"]:
            self.assertEqual(c["ldt_descriptor"]["access"], "0xF3")
            self.assertEqual(c["phase_event_counts"].get("285E:W"), 107)
            self.assertEqual(c["phase_event_counts"].get("2D9E:W"), 5)
            self.assertEqual(c["phase_event_counts"].get("FC63:W"), 5)
            self.assertEqual(c["phase_event_counts"].get("A10B:W"), 1)
            self.assertGreater(c["phase_event_counts"].get("42BB:R", 0), 0)

        # Comparison with OriginalBlockH285E.cs
        cs = data["cs_port_comparison"]
        self.assertEqual(cs["orig_static_count"], 107)
        self.assertEqual(cs["cs_static_count"], 107)
        self.assertEqual(cs["exact_match_count"], 107)
        self.assertEqual(cs["mismatched"], [])
        self.assertEqual(cs["missing_in_cs"], [])
        self.assertEqual(cs["extra_in_cs"], [])
        self.assertTrue(cs["cs_sets_seg4"])
        self.assertFalse(cs["cs_sets_segbase4"])

        # Report must match generator output
        expected_doc = fla.render_markdown(data)
        self.assertEqual(fla.DEFAULT_DOC.read_text(encoding="utf-8"), expected_doc)

    def test_observed_fs_reads_include_2c23_and_core_services(self) -> None:
        data = json.loads(fla.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        by_off = {s["fs_offset"]: s for s in data["observed_fs_reads_summary"]}
        self.assertIn("0x01D", by_off)
        self.assertEqual(by_off["0x01D"]["target"], "LE:1:0x81D9")
        self.assertIn("0x177", by_off)
        self.assertEqual(by_off["0x177"]["target"], "LE:1:0x12B29")
        self.assertIn("0x008", by_off)
        self.assertIn("0x010", by_off)
        self.assertIn("0x142", by_off)


@unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "Requires NORTHWIND_GAME")
class FsLoaderAuditLiveTests(unittest.TestCase):
    def test_live_regeneration_and_sabotage_match_fixture(self) -> None:
        game = Path(os.environ["NORTHWIND_GAME"])
        tracked = json.loads(fla.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        regenerated = fla.generate(game)
        self.assertEqual(regenerated, tracked)


if __name__ == "__main__":
    unittest.main()
