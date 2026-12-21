"""G45 tests: D895 / EDD5 / F250 / EEBB Unicorn oracle and C# manual-contact freshness."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import contact_f250_oracle as oracle  # noqa: E402


class ContactF250OracleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixture = json.loads(oracle.FIXTURE_PATH.read_text(encoding="utf-8"))
        cls.doc_text = oracle.DOC_PATH.read_text(encoding="utf-8")

    def test_five_scenarios_invariants_and_report_freshness(self) -> None:
        scenarios = {s["id"]: s for s in self.fixture["scenarios"]}
        self.assertEqual(len(scenarios), 5)

        # Scenario 1: skips on contact tick, sets mutual Relations[0,1]=Relations[1,0]=1
        s1 = scenarios["d895_first_contact_skips_and_sets_mutual"]
        self.assertEqual(s1["result"]["target_rel"], 0)
        self.assertTrue(s1["result"]["zf"])
        self.assertEqual(s1["relations"][0][1], 1)
        self.assertEqual(s1["relations"][1][0], 1)
        self.assertEqual(s1["queues"]["0"][0]["type"], 3)
        self.assertEqual(s1["queues"]["0"][0]["other"], 0)
        self.assertEqual(s1["queues"]["1"][0]["type"], 3)
        self.assertEqual(s1["queues"]["1"][0]["other"], 1)

        # Scenario 2: after contact finds enemy 0x80
        s2 = scenarios["d895_after_contact_finds_enemy"]
        self.assertEqual(s2["result"]["target_rel"], 0x80)
        self.assertFalse(s2["result"]["zf"])
        self.assertEqual(s2["result"]["enemies"], 1)

        # Scenario 3: EE69 blocks second msg 3 (Other=0), so Relations[0,2] stays 0
        s3 = scenarios["edd5_rejects_second_msg3_blocks_third_party"]
        self.assertEqual(s3["result"]["target_rel"], 0)
        self.assertEqual(s3["relations"][0][2], 0)
        self.assertEqual(s3["relations"][2][0], 0)

        # Scenario 4: EEBB clears expired msg 3 -> contact with owner 2 succeeds -> finds 0xC0
        s4 = scenarios["eebb_expires_msg3_then_third_party_succeeds"]
        self.assertEqual(s4["queues_after_eebb"]["0"], [])
        self.assertEqual(s4["relations"][0][2], 1)
        self.assertEqual(s4["relations"][2][0], 1)
        self.assertEqual(s4["contact_call"]["target_rel"], 0)
        self.assertEqual(s4["followup_call"]["target_rel"], 0xC0)

        # Scenario 5: receiver busy with msg 3 (Other=1) -> one-way contact
        s5 = scenarios["f250_recursive_edd5_blocked_gives_one_way_contact"]
        self.assertEqual(s5["relations"][0][1], 1)
        self.assertEqual(s5["relations"][1][0], 0)

        # G25 substantive freshness: live C# scan matches fixture & report
        live_cs = oracle.scan_manual_contacts(REPO)
        self.assertEqual(live_cs, self.fixture["cs_scan"])
        for sid in scenarios:
            self.assertIn(f"`{sid}`", self.doc_text)
        for item in live_cs["manual_test_overrides"]:
            self.assertIn(f"`{item['file']}`", self.doc_text)
        self.assertIn("## Что сделать Claude", self.doc_text)

    def test_sabotage_manual_contact_and_eebb_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            (root / "scripts").mkdir()
            (root / "scripts/Skirmish.cs").write_text(
                "for (int p = 0; p < count; p++) Diplomacy.Relations[p, count - 1] = 1;\n",
                encoding="utf-8",
            )
            (root / "tests/FakeContactChecks.cs").write_text(
                "battle.Diplomacy.Relations[0, 3] = 1;\n",
                encoding="utf-8",
            )
            res = oracle.scan_manual_contacts(root)
            self.assertTrue(res["skirmish_neutral_init_26dd"])
            self.assertFalse(res["skirmish_expires_queue_eebb"])
            self.assertEqual(len(res["manual_test_overrides"]), 1)
            self.assertEqual(res["manual_test_overrides"][0]["file"], "tests/FakeContactChecks.cs")

            # Sabotage: wire FEEBB in Skirmish.cs -> flag flips to True
            (root / "scripts/Skirmish.cs").write_text(
                "OriginalUnitActions.FEEBB(w, g);\n",
                encoding="utf-8",
            )
            res2 = oracle.scan_manual_contacts(root)
            self.assertTrue(res2["skirmish_expires_queue_eebb"])

    def test_unicorn_reproduction_when_game_available(self) -> None:
        if not (oracle.DEFAULT_GAME / "NORWIND.EXE").exists():
            self.skipTest("NORTHWIND_GAME not present")
        scenarios, meta = oracle.run_unicorn_scenarios(oracle.DEFAULT_GAME)
        self.assertEqual(meta, self.fixture["meta"])
        self.assertEqual(scenarios, self.fixture["scenarios"])


if __name__ == "__main__":
    unittest.main()
