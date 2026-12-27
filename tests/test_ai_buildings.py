"""G154 tests: verify ai-buildings fixture/doc, port-log diff comparator, and 3 real LE:1 x86 sabotages."""

from __future__ import annotations

import copy
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import ai_buildings_audit as aba  # noqa: E402


class AiBuildingsAuditTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync_and_no_constant_columns(self) -> None:
        self.assertTrue(aba.FIXTURE_PATH.exists())
        self.assertTrue(aba.DOC_PATH.exists())
        saved = json.loads(aba.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(saved["updates"], 3000)
        self.assertEqual([r["map"] for r in saved["maps"]], list(range(1, 11)))
        total = sum(len(r["buildings"]) for r in saved["maps"])
        self.assertGreaterEqual(total, 40)

        doc_text = aba.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc_text, aba.render_doc(saved))
        self.assertEqual(aba.check_no_constant_columns(doc_text), [])
        self.assertNotIn("/tmp/", doc_text)
        self.assertNotIn("/tmp/", aba.FIXTURE_PATH.read_text(encoding="utf-8"))

    def test_compare_port_log_reports_first_diff_per_participant(self) -> None:
        saved = json.loads(aba.FIXTURE_PATH.read_text(encoding="utf-8"))
        # Identical log -> 0 diffs
        self.assertEqual(aba.compare_port_log(saved, copy.deepcopy(saved)), [])

        # Mutate port copy:
        #  - map 1 participant 3 first building template 15 -> 12 (plus a second mutation that must be shadowed by first)
        #  - map 2 participant 3 first building cell shifted
        #  - map 3 participant 4 missing its first building
        port = copy.deepcopy(saved)
        m1_b = [b for b in port["maps"][0]["buildings"] if b["participant"] == 3]
        self.assertGreaterEqual(len(m1_b), 2)
        m1_b[0]["template"] = 99
        m1_b[1]["template"] = 88

        m2_b = [b for b in port["maps"][1]["buildings"] if b["participant"] == 3]
        self.assertGreaterEqual(len(m2_b), 1)
        m2_b[0]["cell"] = [0, 0]

        m3 = port["maps"][2]
        p4_before = [b for b in m3["buildings"] if b["participant"] == 4]
        self.assertGreaterEqual(len(p4_before), 1)
        m3["buildings"] = [b for b in m3["buildings"] if b["participant"] != 4]

        diffs = aba.compare_port_log(saved, port)
        by_key = {(d["map"], d["participant"]): d for d in diffs}
        self.assertEqual(len(diffs), 3)
        self.assertEqual(by_key[(1, 3)]["field"], "template")
        self.assertEqual(by_key[(1, 3)]["index"], 0)
        self.assertEqual(by_key[(2, 3)]["field"], "cell")
        self.assertEqual(by_key[(3, 4)]["kind"], "missing_in_port")

    def test_live_unicorn_and_three_le1_sabotages(self) -> None:
        game = aba.resolve_game_dir()
        if game is None:
            self.skipTest("NORTHWIND_GAME not set")

        saved = json.loads(aba.FIXTURE_PATH.read_text(encoding="utf-8"))
        saved_by_map = {r["map"]: r for r in saved["maps"]}

        # 1) Live Unicorn check on map 10 (fast) + map 4 (real buildings) over full 3000 updates
        for m in (4, 10):
            live = aba.run_map_oracle(game, m, updates=3000)
            self.assertEqual(live, saved_by_map[m], f"Live Unicorn mismatch on map {m}")

        # 2) Three real LE:1 instruction sabotages (each patches a 5-byte call 1EB5C to NOPx5)
        for name, map_num, upd, off, old_b, new_b in aba.SABOTAGE_CASES:
            clean = aba.run_map_oracle(game, map_num, updates=upd)
            sabotaged = aba.run_map_oracle(game, map_num, updates=upd, mutation=(off, old_b, new_b))
            addr_tag = f"LE1:{off:X}"
            clean_hits = [b for b in clean["buildings"] if b["choice_addr"] == addr_tag]
            sab_hits = [b for b in sabotaged["buildings"] if b["choice_addr"] == addr_tag]
            self.assertGreater(len(clean_hits), 0, f"{name}: clean run must hit {addr_tag}")
            self.assertEqual(len(sab_hits), 0, f"{name}: sabotage did not suppress {addr_tag}")
            self.assertNotEqual(clean["buildings"], sabotaged["buildings"], f"{name}: buildings unchanged")


if __name__ == "__main__":
    unittest.main()
