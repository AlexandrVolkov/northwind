"""G74 + G141 tests: hardcoded participant slot audit, 12-map verification, and real input sabotage."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import hardcoded_slots_audit as audit  # noqa: E402


class HardcodedSlotsAuditTest(unittest.TestCase):
    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)

    def test_finds_all_port_and_original_sites_across_12_maps(self) -> None:
        payload = audit.build_payload(ROOT)
        self.assertEqual(payload["map_count"], 12)
        m5 = next(m for m in payload["maps"] if m["map"] == 5)
        self.assertEqual(m5["slot_count"], 9)
        self.assertEqual(m5["last_slot"], 8)
        self.assertEqual(m5["slots_3_4_6_7_8"]["7"]["name"], "Кевин")
        self.assertEqual(m5["slots_3_4_6_7_8"]["8"]["scn_character"], 6)

        by_id = {f["id"]: f for f in payload["findings"]}
        # The sites that look at the participants 6 and 7 are flagged on the map 5; the war of the slot 7 is kept for old saves only
        for key in ("S23", "S24", "S07", "S16"):
            self.assertIn(key, by_id)
            self.assertIn(5, by_id[key]["wrong_maps"])
        # Closed regressions (G74, G141) must stay absent
        for closed in ("S01", "S02", "S03", "S04", "S13", "S14", "S15"):
            self.assertNotIn(closed, by_id)
        # No unclassified generic findings in current codebase
        self.assertFalse(any(fid.startswith("U") for fid in by_id))

    def test_closed_sites_are_still_watched(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "scripts" / "SkirmishContainers.cs"
            p.parent.mkdir(parents=True)
            p.write_text(
                "public partial class Skirmish { bool Other(int owner) => owner >= 0 && owner < 8; }\n",
                encoding="utf-8",
            )
            self.assertEqual([f["id"] for f in audit.scan_findings(Path(td), [])], ["S04"])
            p.write_text("public bool Stat5(int owner) => battle.Diplomacy.Dead[owner & 7];\n", encoding="utf-8")
            (p.parent / "Skirmish.cs").write_text("if (them == 6 && Rules.Fauna) _diplomacyRules.Send(Diplomacy, 5, 7, me, 7, 0);\n", encoding="utf-8")
            (p.parent / "SkirmishMessages.cs").write_text(
                "if (type == 5 && owner == me && other == 6 && Rules.Fauna) _diplomacyRules.Send(Diplomacy, 5, 7, me, 7, 0);\n", encoding="utf-8")
            self.assertEqual({f["id"] for f in audit.scan_findings(Path(td), [])}, {"S13", "S14", "S15"})

    def test_sabotage_new_hardcoded_slot_in_cs_is_caught(self) -> None:
        """Real input sabotage: inject an unexpected `owner == 7` check into a temp copy of scripts/."""
        with tempfile.TemporaryDirectory() as td:
            fake_root = Path(td)
            p = fake_root / "scripts" / "SkirmishCustom.cs"
            p.parent.mkdir(parents=True)
            p.write_text(
                "public partial class Skirmish {\n"
                "    public bool IsWild(int owner) {\n"
                "        return owner == 7;\n"
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            res = audit.scan_findings(fake_root, audit.load_scenarios(ROOT))
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0]["id"], "U01")
            self.assertEqual(res[0]["symbol"], "Skirmish.IsWild")
            self.assertEqual(res[0]["number"], "7")
            self.assertIn(5, res[0]["wrong_maps"])

    def test_sabotage_scenario_json_changes_wrong_maps_evaluation(self) -> None:
        """Real data sabotage: turn map 1 into a 9-slot map (slot 7 = mage, slot 8 = beasts) and verify S23/S07 flag map 1."""
        with tempfile.TemporaryDirectory() as td:
            fake_root = Path(td)
            shutil.copytree(ROOT / "scripts", fake_root / "scripts")
            shutil.copytree(ROOT / "assets" / "imported", fake_root / "assets" / "imported")
            map1_path = fake_root / "assets" / "imported" / "scenario.json"
            data = json.loads(map1_path.read_text(encoding="utf-8"))
            data["slot_count"] = 9
            # Change slot 7 character byte (+0x13) from 6 (beasts) to 2 (mage) and append slot 8 (beasts)
            s7 = next(s for s in data["slots"] if s["slot_index"] == 7)
            raw7 = bytearray.fromhex(s7["raw_record_hex"])
            raw7[0x13] = 2
            s7["raw_record_hex"] = raw7.hex()
            raw8 = bytearray(raw7)
            raw8[0x13] = 6
            data["slots"].append(
                {"slot_index": 8, "raw_record_hex": raw8.hex(), "objects": []}
            )
            map1_path.write_text(json.dumps(data), encoding="utf-8")

            sabotaged = audit.build_payload(fake_root)
            by_id = {f["id"]: f for f in sabotaged["findings"]}
            self.assertEqual(by_id["S23"]["wrong_maps"], [1, 5])
            self.assertEqual(by_id["S07"]["wrong_maps"], [1, 5])


if __name__ == "__main__":
    unittest.main()
