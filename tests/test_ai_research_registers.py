#!/usr/bin/env python3
"""Tests for G34 & G36: Register contracts (ECX/EDX/EBP) of 23C11 helpers, 520 main Unicorn cases,
and 24 Unlock 0xFF tree-end cases catching pass-1 (23D26..23D34) and pass-2 (23D67) DL sabotage."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import ai_research_registers_audit as mod  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class AiResearchRegistersOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync_and_cover_g34_and_g36(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_doc(fixture))
        self.assertIn("## Что сделать Claude", doc)

        ms = fixture["matrix_summary"]
        self.assertEqual(ms["total_cases"], 520)
        self.assertEqual(ms["exact_matches"], 520)
        self.assertEqual(len(fixture["cases"]), 520)
        for site in ("23C7B", "23CBF", "23D03"):
            self.assertGreater(ms["site_counts"][site], 50)

        # G36 tree-end cases
        ts = fixture["tree_end_summary"]
        self.assertEqual(ts["total_cases"], 24)
        self.assertEqual(ts["exact_matches"], 24)
        self.assertEqual(len(fixture["tree_end_cases"]), 24)
        self.assertEqual(ts["sabotage_caught"]["pass1_ff_dl"], 12)
        self.assertEqual(ts["sabotage_caught"]["pass2_ff_dl"], 12)
        for c in fixture["tree_end_cases"]:
            self.assertEqual(len(c["out_34f"]), 1)
            dl = bytes.fromhex(c["out_34f"][0]["bytes_4_to_b"])[2]
            self.assertEqual(dl, c["tail_children_count"])
            self.assertGreater(dl, 0)

    def test_g36_sabotage_pass1_and_pass2_dl_caught_offline(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        rng = bytes(json.loads((ROOT / "data" / "original_terrain.json").read_text(encoding="utf-8"))["random_values"])
        templates = [
            bytes.fromhex(t["raw_record_hex"])
            for t in json.loads((ROOT / "assets" / "imported" / "templates.json").read_text(encoding="utf-8"))["armies"]["ARMY__02.DAT"]["templates"]
        ]
        dat_base = int(fixture["addresses"]["dat_addr"], 16)
        tree_base = int(fixture["addresses"]["tree_addr"], 16)
        pool_addr = int(fixture["addresses"]["pool_addr"], 16)

        caught = {"pass1_ff_dl": 0, "pass2_ff_dl": 0}
        for c in fixture["tree_end_cases"]:
            tree = mod._build_synthetic_tree(c["tree_nodes"])
            reqs = [{"mode": 0xFF, "first": 0, "b8": 0, "b9": 0, "ba": 0} for _ in range(20)]
            for r in c["requests_83b"]:
                reqs[r["slot"]] = {"mode": r["mode"], "first": 0, "b8": r["b8"], "b9": r["b9"], "ba": r["ba"]}

            common = dict(
                owner=c["owner"],
                army=c["army"],
                turn=c["turn"],
                ai53=c["ai53"],
                has_lab=False,
                chain_end_addr=pool_addr + 128,
                dat_base=dat_base,
                tree_base=tree_base,
                templates=templates,
                tree=tree,
                rng=rng,
                rng_idx=c["rng_start"],
                requests_83b=reqs,
                existing_34f=[],
                ecx_in=int(c["ecx_in"], 16),
                edx_in=int(c["edx_in"], 16),
                ebp_in=int(c["ebp_in"], 16),
            )
            good = mod.model_23c11(**common)
            self.assertEqual(good["inserted_34f"][0]["bytes_4_to_b"], c["out_34f"][0]["bytes_4_to_b"])

            if c["sabotage_target"] == "pass1_ff_dl":
                bad = mod.model_23c11(**common, sabotage_skip_pass1_dl=True)
            else:
                bad = mod.model_23c11(**common, sabotage_skip_pass2_dl_inc=True)
            if bad["inserted_34f"][0]["bytes_4_to_b"] != c["out_34f"][0]["bytes_4_to_b"]:
                caught[c["sabotage_target"]] += 1

        self.assertEqual(caught["pass1_ff_dl"], 12)
        self.assertEqual(caught["pass2_ff_dl"], 12)


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class AiResearchRegistersLiveTests(unittest.TestCase):
    def test_live_regeneration_and_all_cases_match(self) -> None:
        expected = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        actual = mod.collect(GAME_DIR)
        self.assertEqual(actual["matrix_summary"], expected["matrix_summary"])
        self.assertEqual(actual["tree_end_summary"], expected["tree_end_summary"])
        self.assertEqual(actual["helper_verification"], expected["helper_verification"])
        self.assertEqual(actual["caller_entry_traces_from_1e7ea"], expected["caller_entry_traces_from_1e7ea"])

    def test_sabotage_zeroing_dl_dh_fails_matrix_comparison(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        mismatches = 0
        for row in fixture["cases"]:
            for rec in row["out_34f"]:
                b = bytes.fromhex(rec["bytes_4_to_b"])
                if b[2] != 0 or b[3] != 0:
                    mismatches += 1
                    break
        self.assertGreater(mismatches, 300)


if __name__ == "__main__":
    unittest.main()
