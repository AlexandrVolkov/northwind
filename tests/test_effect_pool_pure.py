"""G43 tests: SkirmishEffects.Pure completeness audit (G25 freshness + sabotage detection)."""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import effect_pool_pure_audit as audit  # noqa: E402


class EffectPoolPureAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixture = json.loads(audit.FIXTURE_PATH.read_text())
        cls.doc_text = audit.DOC_PATH.read_text()
        cls.cs_text = audit.SKIRMISH_EFFECTS_CS.read_text()

    def test_live_cs_anchors_and_summary_match_report(self) -> None:
        """G25 substantive freshness: re-parse live SkirmishEffects.cs & Skirmish*.cs without brittle line numbers."""
        live = audit.rebuild_from_fixture_and_live_cs(self.fixture, cs_text=self.cs_text)
        self.assertEqual(live["summary"], self.fixture["summary"])
        self.assertEqual(live["skirmish_effects_cs"], self.fixture["skirmish_effects_cs"])

        # Every missing requested effect must appear in section 2 of docs/effect-pool-pure.md
        sec2 = self.doc_text.split("## 2.", 1)[1].split("## 3.", 1)[0]
        missing = [r for r in live["effects"] if r["status"] == "не в пуле (запрашивается)"]
        self.assertGreater(len(missing), 0)
        for r in missing:
            marker = f"| `ARMY__{r['army']:02d}` | `{r['type_hex']}` |"
            self.assertIn(marker, sec2, f"Missing {marker} in section 2 of report")

        # Verify section «Что сделать Claude» exists
        self.assertIn("## Что сделать Claude", self.doc_text)

    def test_army02_flames_1795_1828_are_in_pure_and_requested(self) -> None:
        """21.12 baseline: ARMY__02 types 0x17 (1795) and 0x18 (1828) are requested and in Pure[2]."""
        live = audit.rebuild_from_fixture_and_live_cs(self.fixture, cs_text=self.cs_text)
        by_key = {(r["army"], r["type"]): r for r in live["effects"]}
        for etype, sc in ((0x17, 0x1795), (0x18, 0x1828)):
            row = by_key[(2, etype)]
            self.assertEqual(row["script"], sc)
            self.assertTrue(row["requested"])
            self.assertTrue(row["in_pure"])
            self.assertEqual(row["status"], "в Pure")

    def test_sabotage_removing_army02_k3_k4_from_pure_is_detected(self) -> None:
        """Sabotage: removing k=3,4 from Pure[2] flips ARMY__02:0x17 and 0x18 to missing_requested."""
        sabotaged_cs = re.sub(
            r"(\[0,\s*1,\s*2),\s*3,\s*4,\s*(5,\s*6,\s*7,\s*8,\s*9,\s*10,\s*11,\s*12,\s*13,\s*14,\s*15,\s*16\])",
            r"\1, \2",
            self.cs_text,
            count=1,
        )
        self.assertNotEqual(sabotaged_cs, self.cs_text)
        res = audit.rebuild_from_fixture_and_live_cs(self.fixture, cs_text=sabotaged_cs)
        by_key = {(r["army"], r["type"]): r for r in res["effects"]}
        self.assertEqual(by_key[(2, 0x17)]["status"], "не в пуле (запрашивается)")
        self.assertEqual(by_key[(2, 0x18)]["status"], "не в пуле (запрашивается)")
        self.assertEqual(
            res["summary"]["totals"]["missing_requested"],
            self.fixture["summary"]["totals"]["missing_requested"] + 2,
        )

    def test_sabotage_removing_bolt_from_stone_types_is_detected(self) -> None:
        """Sabotage: removing 0x1d from StoneTypes flips ARMY__00:0x1D (12EC) to missing_requested."""
        sabotaged_cs = self.cs_text.replace(", 0x1d]", "]")
        self.assertNotEqual(sabotaged_cs, self.cs_text)
        res = audit.rebuild_from_fixture_and_live_cs(self.fixture, cs_text=sabotaged_cs)
        by_key = {(r["army"], r["type"]): r for r in res["effects"]}
        self.assertEqual(by_key[(0, 0x1D)]["status"], "не в пуле (запрашивается)")
        self.assertEqual(
            res["summary"]["totals"]["missing_requested"],
            self.fixture["summary"]["totals"]["missing_requested"] + 1,
        )

    def test_sabotage_removing_the_kinds_of_the_death_effects_is_detected(self) -> None:
        """Sabotage: without the line of a kind of the death effects its types are missing again."""
        base = self.fixture["summary"]["totals"]["missing_requested"]
        for text, keys in (
            ("return BlowKind", [(0, 0x19), (0, 0x1C), (0, 0x21), (0, 0x22)]),
            ("return SpentArrowKind", [(0, 0x07), (0, 0x0F)]),
            ("return CorpseKind", [(0, 0x03), (1, 0x01), (2, 0x01)]),
            ("return LightningKind", [(0, 0x1E), (0, 0x1F), (0, 0x20)]),
            ("return DiseaseKind", [(0, 0x1A)]),
        ):
            sabotaged_cs = self.cs_text.replace(text, "return -1")
            self.assertNotEqual(sabotaged_cs, self.cs_text)
            res = audit.rebuild_from_fixture_and_live_cs(self.fixture, cs_text=sabotaged_cs)
            by_key = {(r["army"], r["type"]): r for r in res["effects"]}
            for key in keys:
                self.assertEqual(by_key[key]["status"], "не в пуле (запрашивается)", key)
            self.assertEqual(res["summary"]["totals"]["missing_requested"], base + len(keys))


if __name__ == "__main__":
    unittest.main()
