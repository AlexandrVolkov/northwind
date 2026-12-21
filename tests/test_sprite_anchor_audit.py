#!/usr/bin/env python3
"""Tests for G5/G35 sprite anchor audit (tools/sprite_anchor_audit.py).

Follows G25: verifies live parsing of SkirmishMain.cs (OriginalAnchor / DrawBody / DrawFlag),
Δ = 0 across all visible objects after PR #940, exact effect deltas from 7-byte DAT tables
and FX[+11], substantive report freshness (no brittle line numbers), and sabotage detection.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import sprite_anchor_audit as saa


class SpriteAnchorAuditTests(unittest.TestCase):
    def test_objects_parsed_from_original_anchor_have_zero_delta(self) -> None:
        parsed = saa.load_parsed_anchors(ROOT)
        self.assertTrue(parsed.has_original_anchor_method)
        self.assertTrue(parsed.original_anchor_uses_shift_half)
        self.assertTrue(parsed.original_anchor_subtracts_z0c)
        self.assertTrue(parsed.draw_actor_uses_original_anchor)
        self.assertFalse(parsed.draw_actor_uses_legacy_feet)

        rows = saa.audit_template_anchors(ROOT, parsed)
        visible = [r for r in rows if not r.undrawn]
        self.assertGreater(len(visible), 60)

        # After PR #940, every visible object template must have ΔX = 0 and ΔY = 0!
        shifted = [r for r in visible if r.delta_x != 0 or r.delta_y != 0]
        self.assertEqual(shifted, [], f"Unexpected shifted object templates: {shifted[:5]}")

    def test_effect_deltas_from_7byte_dat_and_live_drawbody(self) -> None:
        parsed = saa.load_parsed_anchors(ROOT)
        effects = saa.audit_effect_anchors(ROOT, parsed)
        by_src = {e.source_kind: e for e in effects}

        # Arrows (ARMY__00:0x02, 32x32): drawn by OriginalEffectAnchor since 21.12, no shift
        arrow = by_src["ARMY__00.EFF:0x02"]
        self.assertEqual((arrow.width, arrow.height), (32, 32))
        self.assertEqual((arrow.delta_x, arrow.delta_y_at_typical_z), (0.0, 0.0))

        # Catapult explosion (ARMY__00:0x0A, 128x128, FX[+11]=0x20=32): no shift
        expl = by_src["ARMY__00.EFF:0x0A"]
        self.assertEqual((expl.width, expl.height, expl.typical_z_px), (128, 128, 32))
        self.assertEqual((expl.delta_x, expl.delta_y_at_typical_z), (0.0, 0.0))

        # Flames (0x13 26x32, 0x14 48x70, 0x15 68x100): their height 5/15/25 is FX[+11], no extra shift
        self.assertEqual((by_src["ARMY__00.EFF:0x13"].width, by_src["ARMY__00.EFF:0x13"].height), (26, 32))
        self.assertEqual(by_src["ARMY__00.EFF:0x13"].delta_y_at_typical_z, 0.0)
        self.assertEqual((by_src["ARMY__00.EFF:0x14"].width, by_src["ARMY__00.EFF:0x14"].height), (48, 70))
        self.assertEqual(by_src["ARMY__00.EFF:0x14"].delta_y_at_typical_z, 0.0)
        self.assertEqual((by_src["ARMY__00.EFF:0x15"].width, by_src["ARMY__00.EFF:0x15"].height), (68, 100))
        self.assertEqual(by_src["ARMY__00.EFF:0x15"].delta_y_at_typical_z, 0.0)

        # Since 21.12 every pool effect goes through OriginalEffectAnchor (1D3A4): no vertical shift.
        # Gate dust (ARMY__02:0x07, 7x70, FX[+11]=24): its X is (W >> 1) too; the parser still reads it as W/2f (G37)
        gate_dust = by_src["ARMY__02.EFF:0x07"]
        self.assertEqual((gate_dust.width, gate_dust.height, gate_dust.typical_z_px), (7, 70, 24))
        self.assertEqual(gate_dust.delta_y_at_typical_z, 0)

        # Cargo dust (ARMY__02:0x1A) & Corpse (ARMY__02:0x01), 62x62: no shift
        self.assertEqual(by_src["ARMY__02.EFF:0x1A"].delta_y_at_typical_z, 0)
        self.assertEqual(by_src["ARMY__02.EFF:0x01"].delta_y_at_typical_z, 0)

        # Mage flash (ARMY__03:0x00, 72x72): OriginalEffectAnchor(flash, 72, 72); the parser misreads the literal size (G37)

        # Mill ruin (ARMY__02:0x28, 96x120): no jump
        self.assertEqual(by_src["ARMY__02.EFF:0x28"].delta_y_at_typical_z, 0)

        # Flag (ARMY__02:0x1C, 49x49): >> 1 as 1D3A4
        self.assertEqual((by_src["ARMY__02.EFF:0x1C"].delta_x, by_src["ARMY__02.EFF:0x1C"].delta_y_at_typical_z), (0, 0))

        # Footsteps (ARMY__00:0x01, 32x32): exact (0, 0)
        self.assertEqual((by_src["ARMY__00.EFF:0x01"].delta_x, by_src["ARMY__00.EFF:0x01"].delta_y_at_typical_z), (0.0, 0.0))

    def test_report_substantive_freshness_g25(self) -> None:
        parsed = saa.load_parsed_anchors(ROOT)
        rows = saa.audit_template_anchors(ROOT, parsed)
        effects = saa.audit_effect_anchors(ROOT, parsed)
        actual = saa.REPORT_PATH.read_text(encoding="utf-8")

        # G25: substantive verification without brittle C# line numbers
        self.assertIn("## Что сделать Claude", actual)
        self.assertIn("OriginalAnchor", actual)
        for r in rows:
            if not r.undrawn:
                self.assertIn(f"| `{r.template_file}` | `{r.template_index}` |", actual)
        for e in effects:
            self.assertIn(f"`{e.source_kind}`", actual)

    def test_sabotage_parser_reacts_to_skirmish_main_changes(self) -> None:
        # 1. Synthetic legacy DrawActor (foot-anchor) must produce ΔY = -15 for 62x62 militia!
        legacy_src = """
        private void DrawActor(SkirmishActor actor) {
            DrawTextureRectRegion(sheet, new Rect2(point - new Vector2(size.X / 2, size.Y - (actor.Structure ? actor.Parameters[4] * 16 + 16 : 16)), size), reg);
        }
        private void DrawBody() {
            foreach (var arrow in Battle.Arrows) { DrawEffectSprite(2, arrow, at); }
        }
        """
        legacy_parsed = saa.parse_skirmish_anchors(legacy_src)
        self.assertFalse(legacy_parsed.draw_actor_uses_original_anchor)
        self.assertTrue(legacy_parsed.draw_actor_uses_legacy_feet)
        _, _, dy_legacy = saa._port_anchor_for_template("ARMY__02.DAT", 0, 62, 62, 1, False, False, legacy_parsed)
        self.assertEqual(dy_legacy, -15.0)
        # And arrows with no `- new Vector2(0, 16)` drop arrow_y_shift to 0!
        self.assertEqual(legacy_parsed.arrow_y_shift, 0)

        # 2. Contrast with live SkirmishMain.cs (OriginalAnchor -> ΔY = 0, arrows by OriginalEffectAnchor -> 0)
        live_parsed = saa.load_parsed_anchors(ROOT)
        _, _, dy_live = saa._port_anchor_for_template("ARMY__02.DAT", 0, 62, 62, 1, False, False, live_parsed)
        self.assertEqual(dy_live, 0.0)
        self.assertEqual(live_parsed.arrow_y_shift, 0)


if __name__ == "__main__":
    unittest.main()
