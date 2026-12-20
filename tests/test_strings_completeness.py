"""Tests for G22 (C85) strings completeness proof by code references."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import strings_completeness_audit as audit  # noqa: E402
from fs_initialization_audit import load_verified_exe  # noqa: E402


GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class StringsCompletenessOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fixture = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        doc = audit.DEFAULT_DOC.read_text(encoding="utf-8")
        self.assertEqual(doc, audit.render_markdown(fixture))

    def test_completeness_invariants_and_separation(self) -> None:
        fixture = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(fixture["existing_strings_json_count"], 518)
        self.assertEqual(fixture["dat_unique_offsets_in_game"], fixture["dat_in_strings_json"])
        self.assertEqual(fixture["epi_nonempty_names_in_game"], fixture["epi_in_strings_json"])
        self.assertEqual(fixture["proven_extra_count"], 52)
        self.assertEqual(fixture["unaccounted_code_referenced_4plus_strings"], [])
        self.assertGreaterEqual(fixture["heuristic_unreferenced_count"], 15)

        proven_map = {(r["source"], r["offset"]): r["text"] for r in fixture["proven_extra_strings"]}
        self.assertEqual(proven_map[("LE:2", "0x284F")], " Свободная память: ")
        self.assertEqual(proven_map[("LE:2", "0x2863")], " Kb")
        self.assertEqual(proven_map[("LE:2", "0x00DC")], "Вставьте CD-ROM c игрой!\n")
        self.assertEqual(proven_map[("LE:3", "0x90C9")], "00")

        heur_keys = {(h["source"], h["offset"]) for h in fixture["heuristic_unreferenced_findings"]}
        # Ensure strict separation: proven and heuristic sets are disjoint
        self.assertTrue(heur_keys.isdisjoint(proven_map.keys()))
        self.assertIn(("LE:2", "0x1EC7"), heur_keys)  # our_game.exe (unreferenced)


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class StringsCompletenessLiveTests(unittest.TestCase):
    def test_live_regeneration_matches_fixture(self) -> None:
        expected = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        actual = audit.generate(GAME_DIR)
        self.assertEqual(actual, expected)

    def test_sabotage_corrupting_le2_284f_string_changes_result(self) -> None:
        raw, le, objs = load_verified_exe(GAME_DIR)
        bad_le2 = bytearray(objs[1]["payload"])
        bad_le2[0x284F] ^= 0xFF
        length, text = audit._read_terminated(bytes(bad_le2), 0x284F, 0xFF)
        self.assertNotEqual(text, " Свободная память: ")


if __name__ == "__main__":
    unittest.main()
