#!/usr/bin/env python3
"""Tests for G41 template 6Ah +6/+7 static/Unicorn analysis & snapshot plan."""
from __future__ import annotations

import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import docs_link_audit  # noqa: E402
import template_6a_snapshot_plan as mod  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))


class Template6ASnapshotPlanOfflineTests(unittest.TestCase):
    def test_tracked_fixture_and_doc_invariants(self) -> None:
        self.assertTrue(mod.FIXTURE_PATH.is_file(), "Missing G41 fixture")
        self.assertTrue(mod.DOC_PATH.is_file(), "Missing G41 report")

        plan = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_markdown(plan))
        self.assertIn("## Что сделать Claude", doc)

        s = plan["summary"]
        self.assertTrue(s["relative_offsets_invariant_to_dpmi_base"])
        self.assertTrue(s["all_anchors_resolved"])
        self.assertEqual(s["dpmi_base_ds_offset"], "0x6A2")
        self.assertEqual(s["sound_flag_ds_offset"], "0x9090")

        u0 = plan["unicorn_sound0"]
        u1 = plan["unicorn_sound1"]
        self.assertEqual(u0["dpmi_alloc_count"], 1)
        self.assertEqual(u1["dpmi_alloc_count"], 1)
        self.assertEqual(u0["n_regions_6c9"], 12)
        self.assertEqual(u0["n_armies_1cc9"], 5)
        self.assertEqual([sl["army_num"] for sl in u0["slots"]], [0, 1, 2, 3, 5])
        # Slot 0 (ARMY__00) sits right after 12*0x841 region buffers + 2-byte DAT header in both sound modes
        self.assertEqual(u0["slots"][0]["dat_rel_from_6a2"], 12 * 0x841 + 2)
        self.assertEqual(u1["slots"][0]["dat_rel_from_6a2"], 12 * 0x841 + 2)
        # With sound=1, ARMY__01..05 shift strictly higher because .FX buffers are loaded
        self.assertGreater(u1["slots"][2]["dat_rel_from_6a2"], u0["slots"][2]["dat_rel_from_6a2"])

        # Synthetic snapshot verification + sabotage detection
        with tempfile.TemporaryDirectory() as td:
            snap = Path(td) / "synth.snap"
            buf = bytearray(mod.DS_LINEAR + 0x9100)
            base_b = 0x01234000
            buf[mod.DS_LINEAR + 0x9090] = 1
            struct.pack_into("<I", buf, mod.DS_LINEAR + 0x6A2, base_b)
            for sl in u1["slots"]:
                off = int(sl["ds_dat_ptr_offset"], 16)
                struct.pack_into("<I", buf, mod.DS_LINEAR + off, base_b + sl["dat_rel_from_6a2"])
            snap.write_bytes(buf)
            ok_res = mod.inspect_snapshot(snap, plan)
            self.assertTrue(ok_res["all_5_armies_match_formula"])
            self.assertTrue(ok_res["base_is_4k_aligned"])

            # Sabotage: corrupt ARMY__02 DAT pointer by +4 bytes -> must fail check
            struct.pack_into("<I", buf, mod.DS_LINEAR + 0x77A, base_b + u1["slots"][2]["dat_rel_from_6a2"] + 4)
            snap.write_bytes(buf)
            bad_res = mod.inspect_snapshot(snap, plan)
            self.assertFalse(bad_res["all_5_armies_match_formula"])

        self.assertEqual(docs_link_audit.audit_docs(doc_files=[mod.DOC_PATH]), [])


@unittest.skipUnless((GAME_DIR / "NORWIND.EXE").is_file(), "NORTHWIND_GAME not available")
class Template6ASnapshotPlanLiveTests(unittest.TestCase):
    def test_live_unicorn_3396_reproducible_and_check_passes(self) -> None:
        fresh = mod.build_plan(GAME_DIR, ROOT)
        tracked = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fresh["unicorn_sound0"], tracked["unicorn_sound0"])
        self.assertEqual(fresh["unicorn_sound1"], tracked["unicorn_sound1"])
        self.assertEqual(mod.main(["--game", str(GAME_DIR), "--check"]), 0)


if __name__ == "__main__":
    unittest.main()
