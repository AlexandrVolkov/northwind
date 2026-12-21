#!/usr/bin/env python3
"""Tests for G5 / G35 / G37 sprite anchor audit (tools/sprite_anchor_audit.py).

Follows G25: verifies live parsing of SkirmishMain.cs (OriginalAnchor / OriginalEffectAnchor /
DrawBody / DrawFlag), Δ = 0 across all 70 visible objects and all pool effects after PR #940/#945,
separate reporting of adapter Battle.Effects & fallback primitives, substantive report freshness,
and sabotage detection (reverting arrows to `- new Vector2(0, 16)` or DrawActor to foot-anchor).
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
        shifted = [r for r in visible if r.delta_x != 0 or r.delta_y != 0]
        self.assertEqual(shifted, [], f"Unexpected shifted object templates: {shifted[:5]}")

    def test_all_pool_effects_parsed_from_original_effect_anchor_have_zero_delta(self) -> None:
        parsed = saa.load_parsed_anchors(ROOT)
        self.assertTrue(parsed.has_original_effect_anchor_method)
        self.assertTrue(parsed.original_effect_anchor_exact_1d3a4)
        self.assertTrue(parsed.draw_effect_sprite_uses_original_effect_anchor)
        self.assertTrue(parsed.sparks_uses_original_effect_anchor)
        self.assertTrue(parsed.dust_uses_original_effect_anchor)
        self.assertTrue(parsed.pits_exact_1d3a4)
        self.assertTrue(parsed.flag_uses_original_effect_anchor)
        self.assertTrue(parsed.ruins_uses_shift_half)
        self.assertTrue(parsed.pool_ruins_uses_original_effect_anchor)
        self.assertTrue(parsed.corpse_uses_original_effect_anchor)
        self.assertTrue(parsed.arrow_uses_draw_effect_sprite_1d3a4)
        self.assertTrue(parsed.stone_uses_draw_effect_sprite_1d3a4)
        self.assertTrue(parsed.fragment_uses_draw_effect_sprite_1d3a4)
        self.assertEqual(parsed.rock_literal_size, (16, 16))
        self.assertEqual(parsed.jug_remains_literal_size, (32, 32))
        self.assertTrue(parsed.dragon_fx_uses_original_effect_anchor)
        self.assertEqual(parsed.mage_flash_literal_size, (72, 72))

        effects = saa.audit_effect_anchors(ROOT, parsed)
        pool_effects = [e for e in effects if not e.is_fallback_or_adapter]
        fallback_rows = [e for e in effects if e.is_fallback_or_adapter]
        self.assertGreaterEqual(len(pool_effects), 35)
        self.assertGreaterEqual(len(fallback_rows), 3)

        # Every single pool effect and pit must now report ΔX = 0, ΔY = 0!
        fx_shifted = [e for e in pool_effects if e.delta_x != 0 or e.delta_y_at_typical_z != 0]
        self.assertEqual(fx_shifted, [], f"Unexpected shifted pool effects: {fx_shifted[:5]}")

        # Specifically check the 4 places called out in G37
        by_src = {e.source_kind: e for e in pool_effects}
        for key in ("ARMY__03.EFF:0x07", "ARMY__03.EFF:0x00", "ARMY__03.EFF:0x12", "ARMY__02.EFF:0x07"):
            e = by_src[key]
            self.assertEqual((e.delta_x, e.delta_y_at_typical_z), (0.0, 0.0), f"{key} must have Δ=0")

        # Adapter Battle.Effects & fallback circles/lines remain tracked in separate rows
        fb_by_src = {e.source_kind: e for e in fallback_rows}
        self.assertEqual(fb_by_src["адаптер (`Battle.Effects`)"].delta_y_at_typical_z, -16.0)
        self.assertEqual(fb_by_src["fallback (`Battle.Arrows` `DrawLine`)"].delta_y_at_typical_z, -16.0)
        self.assertEqual(fb_by_src["fallback (`Battle.Stones` `DrawCircle`)"].delta_y_at_typical_z, -16.0)

    def test_report_substantive_freshness_g25(self) -> None:
        parsed = saa.load_parsed_anchors(ROOT)
        rows = saa.audit_template_anchors(ROOT, parsed)
        effects = saa.audit_effect_anchors(ROOT, parsed)
        actual = saa.REPORT_PATH.read_text(encoding="utf-8")

        self.assertIn("## Что сделать Claude", actual)
        self.assertIn("OriginalEffectAnchor", actual)
        self.assertIn("### 3.2. Адаптерные `Battle.Effects`", actual)
        for r in rows:
            if not r.undrawn:
                self.assertIn(f"| `{r.template_file}` | `{r.template_index}` |", actual)
        for e in effects:
            self.assertIn(f"`{e.source_kind}`", actual)

    def test_sabotage_reverting_arrows_or_objects_restores_nonzero_delta(self) -> None:
        # 1. Sabotage from G37: revert Battle.Arrows in SkirmishMain.cs back to `- new Vector2(0, 16)`
        live_src = (ROOT / "scripts" / "SkirmishMain.cs").read_text(encoding="utf-8")
        self.assertIn("DrawEffectSprite(2, arrow)", live_src)
        sabotaged_arrows_src = live_src.replace(
            "DrawEffectSprite(2, arrow)",
            "DrawEffectSprite(2, arrow, at - new Vector2(0, 16))",
            1,
        )
        sab_parsed = saa.parse_skirmish_anchors(sabotaged_arrows_src)
        self.assertEqual(sab_parsed.arrow_y_shift, -16)
        sab_effects = {e.source_kind: e for e in saa.audit_effect_anchors(ROOT, sab_parsed) if not e.is_fallback_or_adapter}
        self.assertEqual(sab_effects["ARMY__00.EFF:0x02"].delta_y_at_typical_z, -16.0)

        # 2. Sabotage literal W/H on MageFlashes (72 -> 32) must be detected!
        sabotaged_flash_src = live_src.replace(
            "OriginalEffectAnchor(flash, 72, 72)",
            "OriginalEffectAnchor(flash, 32, 32)",
            1,
        )
        sab_flash_parsed = saa.parse_skirmish_anchors(sabotaged_flash_src)
        sab_flash_effects = {e.source_kind: e for e in saa.audit_effect_anchors(ROOT, sab_flash_parsed) if not e.is_fallback_or_adapter}
        self.assertEqual((sab_flash_effects["ARMY__03.EFF:0x00"].delta_x, sab_flash_effects["ARMY__03.EFF:0x00"].delta_y_at_typical_z), (20.0, 20.0))

        # 3. Sabotage DrawActor back to legacy foot-anchor -> Militia 62x62 returns ΔY = -15
        legacy_src = """
        private void DrawActor(SkirmishActor actor) {
            DrawTextureRectRegion(sheet, new Rect2(point - new Vector2(size.X / 2, size.Y - (actor.Structure ? actor.Parameters[4] * 16 + 16 : 16)), size), reg);
        }
        """
        legacy_parsed = saa.parse_skirmish_anchors(legacy_src)
        _, _, dy_legacy = saa._port_anchor_for_template("ARMY__02.DAT", 0, 62, 62, 1, False, False, legacy_parsed)
        self.assertEqual(dy_legacy, -15.0)


if __name__ == "__main__":
    unittest.main()
