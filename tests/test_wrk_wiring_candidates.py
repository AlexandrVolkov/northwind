#!/usr/bin/env python3
"""Tests for G33 WRK wiring candidates audit (tools/wrk_wiring_candidates_audit.py).

Follows G25: verifies structural/semantic invariants, C# symbol anchors (without line numbers),
TestRunner mode existence, FS service coverage, and sabotage detection.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import wrk_wiring_candidates_audit as audit_mod

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "wrk-wiring-candidates.json"
DOC_PATH = ROOT / "docs" / "wrk-wiring-candidates.md"


class WrkWiringCandidatesTests(unittest.TestCase):
    def test_tracked_fixture_and_doc_structure(self) -> None:
        self.assertTrue(FIXTURE_PATH.is_file(), "Missing G33 fixture")
        self.assertTrue(DOC_PATH.is_file(), "Missing G33 report")

        data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        summary = data["summary"]
        self.assertEqual(summary["primary_candidates"], 10)
        self.assertEqual(summary["generic_unit_wrappers_bonus"], 8)
        self.assertEqual(summary["g11_on_map_non_wired_total"], 18)
        self.assertEqual(summary["unported_fs_service_refs"], 0)
        self.assertEqual(summary["new_x86_translations_required"], 0)
        self.assertTrue(summary["all_fs_and_subcalls_ported"])
        self.assertTrue(summary["all_cs_anchors_resolved"])
        self.assertTrue(summary["all_test_runner_modes_exist"])
        self.assertGreaterEqual(summary["ready_now_count"], 4)

        # Verify every C# anchor and TestRunner mode resolves dynamically against live repo
        runner_modes = audit_mod.load_test_runner_modes(ROOT)
        for spec, cand in zip(audit_mod.PRIMARY_CANDIDATES, data["candidates"]):
            self.assertEqual(cand["army_dat"], spec["army_dat"])
            self.assertEqual(cand["template_index"], spec["template_index"])
            self.assertTrue(cand["template_meta"]["dat_3b_matches_wrk_entry"])
            self.assertTrue(cand["all_fs_and_subcalls_ported"])
            self.assertTrue(
                audit_mod.check_cs_anchor(ROOT, spec["port_translation"]["file"], spec["port_translation"]["anchor_regex"]),
                f"Port translation anchor missing for {cand['army_dat']}:{cand['template_index']}",
            )
            for h in spec["skirmish_hooks"]:
                self.assertTrue(
                    audit_mod.check_cs_anchor(ROOT, h["file"], h["anchor_regex"]),
                    f"Skirmish hook anchor missing: {h['file']} ({h['symbol']})",
                )
            for m in spec["verify_modes"]:
                self.assertIn(m, runner_modes, f"TestRunner mode missing: {m}")

        doc_text = DOC_PATH.read_text(encoding="utf-8")
        self.assertIn("## 6. Готовые к подключению", doc_text)
        self.assertIn("## Что сделать Claude", doc_text)
        for cand in data["candidates"]:
            self.assertIn(f"`{cand['army_dat']}:{cand['template_index']}`", doc_text)

    @unittest.skipUnless((GAME_DIR / "ARMY__01.WRK").is_file(), "NORTHWIND_GAME WRK binaries not available")
    def test_reproducible_against_wrk_binaries_and_check_mode(self) -> None:
        fresh = audit_mod.build_audit(game_dir=GAME_DIR, root=ROOT)
        tracked = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fresh["source_sha256"], tracked["source_sha256"])
        self.assertEqual(fresh["summary"], tracked["summary"])
        self.assertEqual(fresh["candidates"], tracked["candidates"])

        rc = audit_mod.main(["--game", str(GAME_DIR), "--check"])
        self.assertEqual(rc, 0)

    def test_sabotage_checks_detect_drift(self) -> None:
        # 1. Broken C# anchor is detected
        self.assertFalse(audit_mod.check_cs_anchor(ROOT, "scripts/OriginalObjectScripts.cs", r"NonExistentMethod_G33_Sabotage"))
        # 2. Unmapped FS service / missing LE:1 annotation is detected
        unannotated = audit_mod.find_le1_annotation(0x000001, [])
        self.assertEqual(unannotated["status"], "unreviewed")
        # 3. --check fails when doc or fixture is corrupted
        if (GAME_DIR / "ARMY__01.WRK").is_file():
            with tempfile.TemporaryDirectory() as td:
                bad_json = Path(td) / "bad.json"
                bad_doc = Path(td) / "bad.md"
                bad_json.write_text("{}", encoding="utf-8")
                bad_doc.write_text("# tampered\n", encoding="utf-8")
                rc = audit_mod.main(["--game", str(GAME_DIR), "--json", str(bad_json), "--doc", str(bad_doc), "--check"])
                self.assertNotEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
