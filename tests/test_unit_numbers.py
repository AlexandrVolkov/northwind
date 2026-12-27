"""G155 tests: verify data/unit_numbers.json, docs/unit-numbers.md, port symbols, and 4 real LE:1 x86 sabotages."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import unit_numbers_audit as una  # noqa: E402


class UnitNumbersTests(unittest.TestCase):
    def test_data_doc_sync_and_port_symbols(self) -> None:
        saved = json.loads(una.DATA_PATH.read_text(encoding="utf-8"))
        doc = una.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, una.render_doc(saved))
        self.assertEqual(una.check_no_constant_columns(doc), [])
        self.assertNotIn("/tmp/", doc)
        self.assertNotIn("/tmp/", una.DATA_PATH.read_text(encoding="utf-8"))

        # Check offline entries match assets/imported/templates.json
        self.assertEqual(una._build_entries(None), saved["entries"])
        ids = {e["id"] for e in saved["entries"]}
        for required in ("A1:0", "A1:1", "A1:4", "A1:10", "A1:18", "A2:0", "A2:2", "A2:9", "A2:13", "A2:16", "A2:26", "A3:13", "A5:2"):
            self.assertIn(required, ids)

        # Verify referenced port symbols exist in scripts/
        econ = (ROOT / "scripts" / "SkirmishEconomy.cs").read_text(encoding="utf-8")
        self.assertIn("StartRepair(", econ)
        self.assertIn("TickRepairs()", econ)
        self.assertIn("StepMaintenance(", econ)

    def test_live_unicorn_and_four_le1_sabotages(self) -> None:
        game = una.resolve_game_dir()
        if game is None:
            self.skipTest("NORTHWIND_GAME not set")

        saved = json.loads(una.DATA_PATH.read_text(encoding="utf-8"))
        live = una.build_payload(game)
        self.assertEqual(live, saved)
        self.assertEqual(live["unicorn_proofs"]["splash"]["damaged_cells"], [[5, 5, 10]])

        # Sabotage 1: LE1:BFFE NOPx3 -> BFC9 deals 0 damage
        s1 = una.run_unicorn_proofs(game, mutation=una.SABOTAGES["bfc9_no_damage"])
        self.assertEqual(s1["damage"][0]["damage_dealt"], 0)
        self.assertNotEqual(s1["damage"], live["unicorn_proofs"]["damage"])

        # Sabotage 2: LE1:C87D NOPx3 -> C80D repair never heals HP
        s2 = una.run_unicorn_proofs(game, mutation=una.SABOTAGES["c80d_no_heal"])
        self.assertIsNone(s2["repair"][1]["updates_per_1hp"])
        self.assertNotEqual(s2["repair"], live["unicorn_proofs"]["repair"])

        # Sabotage 3: LE1:CA9B 0x07 -> 0x00 -> tower fires every 10 updates instead of 16
        s3 = una.run_unicorn_proofs(game, mutation=una.SABOTAGES["ca7c_no_8tick_gate"])
        tower_clean = next(c for c in live["unicorn_proofs"]["reload"] if c["case"] == "tower_ca7c")
        tower_sab = next(c for c in s3["reload"] if c["case"] == "tower_ca7c")
        self.assertEqual(tower_clean["cycle_updates"], 16)
        self.assertEqual(tower_sab["cycle_updates"], 10)

        # Sabotage 4: LE1:21EB9 shl 2 -> shl 1 -> tax gold halves from +80 to +40
        s4 = una.run_unicorn_proofs(game, mutation=una.SABOTAGES["tax_half_gold"])
        self.assertEqual(live["unicorn_proofs"]["tax_income"][0]["delta_gold"], 80)
        self.assertEqual(s4["tax_income"][0]["delta_gold"], 40)


if __name__ == "__main__":
    unittest.main()
