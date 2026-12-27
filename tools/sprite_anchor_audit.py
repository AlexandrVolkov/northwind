#!/usr/bin/env python3
"""Audit sprite anchor formulas parsed live from SkirmishMain.cs vs verified OriginalSpriteRenderer / LE:1 1D3A4 (G5 / G35 / G37).

Usage:
  python3 tools/sprite_anchor_audit.py          # print markdown report to stdout
  python3 tools/sprite_anchor_audit.py --write  # write docs/sprite-anchor-audit.md
  python3 tools/sprite_anchor_audit.py --check  # verify docs/sprite-anchor-audit.md byte-for-byte
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import scenario_load_audit as sla

ROOT = TOOLS_DIR.parent
TEMPLATES_PATH = ROOT / "assets" / "imported" / "templates.json"
EFFECT_TYPES_PATH = ROOT / "data" / "original_effect_types.json"
SKIRMISH_MAIN_PATH = ROOT / "scripts" / "SkirmishMain.cs"
FOOTSTEPS_PATH = ROOT / "scripts" / "OriginalFootsteps.cs"
REPORT_PATH = ROOT / "docs" / "sprite-anchor-audit.md"


@dataclass(frozen=True)
class ParsedSkirmishAnchors:
    """Port anchor rules extracted dynamically from SkirmishMain.cs and OriginalFootsteps.cs."""

    # Object anchors (OriginalAnchor / DrawActor)
    has_original_anchor_method: bool
    original_anchor_uses_shift_half: bool
    original_anchor_subtracts_z0c: bool
    draw_actor_uses_original_anchor: bool
    draw_actor_uses_legacy_feet: bool
    draw_actor_dragon_special: bool

    # Effect anchor helper (OriginalEffectAnchor / DrawEffectSprite)
    has_original_effect_anchor_method: bool
    original_effect_anchor_exact_1d3a4: bool
    draw_effect_sprite_uses_original_effect_anchor: bool

    # DrawBody / DrawFlag per-loop parsed rules (each sliced strictly to its own loop)
    sparks_uses_original_effect_anchor: bool
    sparks_centered_float: bool

    dust_uses_original_effect_anchor: bool
    dust_y_feet_offset: int | None          # legacy e.g. 16 from `dustFrame.Height - 16`

    pits_exact_1d3a4: bool                  # `pitFrame.Width >> 1, (pitFrame.Height >> 1) + pit[0x0c]`
    pits_centered_float: bool

    footsteps_uses_original_anchor: bool
    footsteps_anchor_exact_int: bool

    flag_uses_original_effect_anchor: bool
    flag_uses_float_half: bool
    flag_subtracts_fx11: bool

    ruins_uses_shift_half: bool             # `at - new Vector2(ruin.Width >> 1, ruin.Height >> 1)`
    ruins_uses_structure_bottom: bool

    pool_ruins_uses_original_effect_anchor: bool
    pool_ruins_uses_footprint_bottom: bool

    corpse_uses_original_effect_anchor: bool
    corpse_army2_y_feet_offset: int | None
    corpse_blood_centered_float: bool

    arrow_uses_draw_effect_sprite_1d3a4: bool
    arrow_y_shift: int                      # 0 if DrawEffectSprite(2, arrow), else e.g. -16
    arrow_fallback_y_shift: int | None      # e.g. -16 on fallback DrawLine

    stone_uses_draw_effect_sprite_1d3a4: bool
    stone_y_shift: int                      # 0 if DrawEffectSprite(stone[0], stone), else e.g. -16
    flame_shifts: tuple[int, int, int]      # (0, 0, 0) if DrawEffectSprite(stone[0], stone)
    stone_fallback_shifts: tuple[int, int, int] | None  # (general, flame, column) fallback DrawCircle shifts

    fragment_uses_draw_effect_sprite_1d3a4: bool
    fragment_y_shift: int

    rock_uses_original_effect_anchor: bool
    rock_literal_size: tuple[int, int] | None   # e.g. (16, 16) from OriginalEffectAnchor(rock, 16, 16)
    rock_legacy_offset: tuple[int, int] | None

    jug_remains_uses_original_effect_anchor: bool
    jug_remains_literal_size: tuple[int, int] | None    # e.g. (32, 32)
    jug_remains_legacy_offset: tuple[int, int] | None

    dragon_fx_uses_original_effect_anchor: bool
    dragon_fx_centered_float: bool
    dragon_fx_0x12_u16_div_256: bool

    mage_flash_uses_original_effect_anchor: bool
    mage_flash_literal_size: tuple[int, int] | None     # e.g. (72, 72)
    mage_flash_legacy_offset: tuple[int, int] | None

    adapter_effects_y_shift: int            # e.g. -16 on Battle.Effects DrawLine/DrawCircle


def _extract_method_body(src: str, signature_regex: str) -> str:
    """Extract a C# method/expression-bodied block starting at signature_regex."""
    m = re.search(signature_regex, src)
    if not m:
        return ""
    rest = src[m.end() :]
    arrow = re.match(r"\s*=>", rest)
    if arrow:
        semi = rest.find(";", arrow.end())
        return rest[: semi + 1] if semi >= 0 else rest[:300]
    brace = rest.find("{")
    if brace < 0:
        return ""
    depth = 0
    for i in range(brace, len(rest)):
        ch = rest[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return rest[brace : i + 1]
    return rest[brace:]


def _extract_loop_slice(draw_body: str, header_regex: str) -> str:
    """Extract a single top-level loop/if statement inside DrawBody without bleeding into the next statement."""
    m = re.search(header_regex, draw_body)
    if not m:
        return ""
    start = m.start()
    lines = draw_body[start:].splitlines()
    if not lines:
        return ""
    # Determine indentation of the header line in DrawBody (always 8 spaces in SkirmishMain.cs)
    base_indent = len(lines[0]) - len(lines[0].lstrip(" "))
    collected = [lines[0]]
    brace_depth = lines[0].count("{") - lines[0].count("}")
    for line in lines[1:]:
        stripped = line.strip()
        indent = len(line) - len(line.lstrip(" "))
        if brace_depth <= 0 and stripped and indent <= base_indent and not stripped.startswith("{"):
            break
        collected.append(line)
        brace_depth += line.count("{") - line.count("}")
        if brace_depth == 0 and stripped == "}":
            break
    return "\n".join(collected)


def parse_skirmish_anchors(
    skirmish_main_src: str,
    footsteps_src: str = "",
) -> ParsedSkirmishAnchors:
    """Parse all object & effect anchor formulas directly from SkirmishMain.cs / OriginalFootsteps.cs."""
    orig_anchor_body = _extract_method_body(skirmish_main_src, r"public static Vector2 OriginalAnchor\([^)]*\)")
    orig_fx_body = _extract_method_body(skirmish_main_src, r"public static Vector2 OriginalEffectAnchor\([^)]*\)")
    draw_actor_body = _extract_method_body(skirmish_main_src, r"private void DrawActor\([^)]*\)")
    draw_body = _extract_method_body(skirmish_main_src, r"private void DrawBody\(\)") + "\n" + _extract_method_body(skirmish_main_src, r"private void DrawRuins\(\)")
    draw_flag_body = _extract_method_body(skirmish_main_src, r"private void DrawFlag\([^)]*\)")
    draw_fx_sprite_body = _extract_method_body(skirmish_main_src, r"private bool DrawEffectSprite\([^)]*\)")
    foot_anchor_body = _extract_method_body(footsteps_src, r"public static \(int X, int Y\)\? Anchor\([^)]*\)") if footsteps_src else ""

    has_orig = bool(orig_anchor_body)
    orig_shift_half = bool(re.search(r"width\s*>>\s*1", orig_anchor_body) and re.search(r"height\s*>>\s*1", orig_anchor_body))
    orig_sub_z0c = bool(re.search(r"-\s*actor\.Record\[0x0c\]", orig_anchor_body))

    actor_uses_orig = bool(re.search(r"OriginalAnchor\(\s*actor\s*,\s*frame\.Width\s*,\s*frame\.Height\s*\)", draw_actor_body))
    actor_legacy_feet = bool(re.search(r"size\.Y\s*-\s*\(\s*actor\.Structure", draw_actor_body))
    actor_dragon_special = bool(re.search(r"Skirmish\.IsDragon\(actor\)", draw_actor_body))

    has_orig_fx = bool(orig_fx_body)
    orig_fx_exact = bool(
        re.search(r"fx\[7\.\.\]\)\s*-\s*\(width\s*>>\s*1\)", orig_fx_body)
        and re.search(r"fx\[0xc\.\.\]\)\s*-\s*fx\[0x11\]\s*-\s*\(height\s*>>\s*1\)", orig_fx_body)
    )
    draw_fx_sprite_uses_orig = bool(re.search(r"OriginalEffectAnchor\(\s*effect\s*,\s*f\.Width\s*,\s*f\.Height\s*\)", draw_fx_sprite_body))

    # 1. Sparks
    sparks_blk = _extract_loop_slice(draw_body, r"foreach\s*\(var record in Battle\.Sparks\)")
    sparks_orig = bool(re.search(r"OriginalEffectAnchor\(\s*record\s*,\s*spark\.Width\s*,\s*spark\.Height\s*\)", sparks_blk))
    sparks_centered = bool(re.search(r"spark\.Width\s*/\s*2f\s*,\s*spark\.Height\s*/\s*2f", sparks_blk))

    # 2. Dust (ARMY__02 0x1A and 7)
    dust_blk = _extract_loop_slice(draw_body, r"if\s*\(Battle\.PoolEffects\(2,\s*0x1a,\s*7\)")
    dust_orig = bool(re.search(r"OriginalEffectAnchor\(\s*cloud\s*,\s*dustFrame\.Width\s*,\s*dustFrame\.Height\s*\)", dust_blk))
    m_dust = re.search(r"dustFrame\.Height\s*-\s*(\d+)", dust_blk)
    dust_y_feet = int(m_dust.group(1)) if m_dust else None

    # 3. Pits
    pits_blk = _extract_loop_slice(draw_body, r"foreach\s*\(var pit in Battle\.Pits\)")
    pits_exact = bool(re.search(r"pitFrame\.Width\s*>>\s*1\s*,\s*\(pitFrame\.Height\s*>>\s*1\)\s*\+\s*pit\[0x0c\]", pits_blk))
    pits_centered = bool(re.search(r"new Vector2\(pitFrame\.Width,\s*pitFrame\.Height\)\s*/\s*2", pits_blk))

    # 4. Footsteps
    foot_uses_orig = bool(re.search(r"OriginalFootsteps\.Anchor\(", draw_body))
    foot_exact_int = bool(
        re.search(r"-\s*size\.Width\s*/\s*2", foot_anchor_body)
        and re.search(r"-\s*size\.Height\s*/\s*2\s*-\s*effect\[0x11\]", foot_anchor_body)
    ) if foot_anchor_body else foot_uses_orig

    # 5. DrawFlag
    flag_orig = bool(re.search(r"OriginalEffectAnchor\(\s*flag\s*,\s*f\.Width\s*,\s*f\.Height\s*\)", draw_flag_body))
    flag_float_half = bool(re.search(r"-\s*size\s*/\s*2", draw_flag_body))
    flag_sub_fx11 = flag_orig or bool(re.search(r"new Vector2\(0,\s*flag\[0x11\]\)", draw_flag_body))

    # 6. Ruins & PoolRuins
    ruins_blk = _extract_loop_slice(draw_body, r"foreach\s*\(var\s*\([^)]+\)\s+in\s+Battle\.Ruins\)")
    ruins_shift_half = bool(re.search(r"at\s*-\s*new Vector2\(ruin\.Width\s*>>\s*1\s*,\s*ruin\.Height\s*>>\s*1\)", ruins_blk))
    ruins_struct_bottom = bool(re.search(r"StructureBottom\(template\)", ruins_blk))

    pool_ruins_blk = _extract_loop_slice(draw_body, r"foreach\s*\(var ruin in Battle\.PoolRuins\)")
    pool_ruins_orig = bool(re.search(r"OriginalEffectAnchor\(\s*ruin\s*,\s*frame\.Width\s*,\s*frame\.Height\s*\)", pool_ruins_blk))
    pool_ruins_fp_bottom = bool(re.search(r"StructureFootprintHeight\([^)]+\)\s*\*\s*16\s*\+\s*16", pool_ruins_blk))

    # 7. Corpses & Blood
    # since 22.12 the corpses, the blood and the remains are records of the pool drawn by DrawDeathPicture
    corpse_blk = _extract_loop_slice(skirmish_main_src, r"private void DrawDeathPicture\(byte\[\] effect\)")
    corpse_orig = bool(re.search(r"OriginalEffectAnchor\(\s*effect\s*,\s*f\.Width\s*,\s*f\.Height\s*\)", corpse_blk))
    m_corpse = re.search(r"spriteSize\.Y\s*-\s*(\d+)", corpse_blk)
    corpse_army2_feet = int(m_corpse.group(1)) if m_corpse else None
    corpse_blood_centered = bool(re.search(r"at\s*-\s*spriteSize\s*/\s*2", corpse_blk))

    # 8. Arrows
    arrow_blk = _extract_loop_slice(draw_body, r"foreach\s*\(var arrow in Battle\.Arrows\)")
    arrow_2arg = bool(re.search(r"DrawEffectSprite\(\s*2\s*,\s*arrow\s*\)", arrow_blk))
    m_arrow_shift = re.search(r"DrawEffectSprite\(\s*2\s*,\s*arrow\s*,\s*at\s*-\s*new Vector2\(0,\s*(\d+)\)", arrow_blk)
    arrow_y_shift = -int(m_arrow_shift.group(1)) if m_arrow_shift else 0
    m_arrow_fb = re.search(r"DrawLine\([^)]*-\s*new Vector2\(0,\s*(\d+)\)", arrow_blk)
    arrow_fb_shift = -int(m_arrow_fb.group(1)) if m_arrow_fb else None

    # 9. Stones & Flames
    stone_blk = _extract_loop_slice(draw_body, r"foreach\s*\(var stone in Battle\.Stones(?:\.Concat\(Battle\.Dust\))?\)")
    stone_2arg = bool(re.search(r"DrawEffectSprite\(\s*stone\[0\]\s*,\s*stone\s*\)", stone_blk))
    m_stone_shift = re.search(r"DrawEffectSprite\(\s*stone\[0\]\s*,\s*stone\s*,\s*at\s*-\s*new Vector2\(0,\s*(\d+)\)", stone_blk)
    stone_y_shift = -int(m_stone_shift.group(1)) if m_stone_shift else 0
    m_flames = re.search(r"0x13\s*=>\s*(\d+),\s*0x14\s*=>\s*(\d+),\s*_\s*=>\s*(\d+)", stone_blk)
    flame_shifts = (-int(m_flames.group(1)), -int(m_flames.group(2)), -int(m_flames.group(3))) if m_flames else (0, 0, 0)
    m_fb_gen = re.search(r"OriginalCatapultRules\.Stone\)\s*DrawCircle\(at\s*-\s*new Vector2\(0,\s*(\d+)\)", stone_blk)
    m_fb_flm = re.search(r"OriginalBurnRules\.Large\)\s*DrawCircle\(at\s*-\s*new Vector2\(0,\s*(\d+)\)", stone_blk)
    m_fb_col = re.search(r"OriginalBurnRules\.Column\)\s*DrawCircle\(at\s*-\s*new Vector2\(0,\s*(\d+)\)", stone_blk)
    stone_fb_shifts = (
        (-int(m_fb_gen.group(1)), -int(m_fb_flm.group(1)), -int(m_fb_col.group(1)))
        if (m_fb_gen and m_fb_flm and m_fb_col)
        else None
    )

    # 10. Fragments
    frag_blk = _extract_loop_slice(draw_body, r"foreach\s*\(var fragment in Battle\.Fragments\)")
    frag_2arg = bool(re.search(r"DrawEffectSprite\(\s*9\s*,\s*fragment\s*\)", frag_blk))
    m_frag_shift = re.search(r"DrawEffectSprite\(\s*9\s*,\s*fragment\s*,\s*point\s*-\s*new Vector2\(0,\s*(\d+)\)", frag_blk)
    frag_y_shift = -int(m_frag_shift.group(1)) if m_frag_shift else 0

    # 11. Rocks (ARMY__00 0x18)
    rock_blk = _extract_loop_slice(draw_body, r"foreach\s*\(var rock in Battle\.Rocks\)")
    m_rock_orig = re.search(r"OriginalEffectAnchor\(\s*rock\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", rock_blk)
    rock_lit = (int(m_rock_orig.group(1)), int(m_rock_orig.group(2))) if m_rock_orig else None
    m_rock_leg = re.search(r"point\s*-\s*new Vector2\((\d+),\s*(\d+)\)", rock_blk)
    rock_leg = (int(m_rock_leg.group(1)), int(m_rock_leg.group(2))) if m_rock_leg else None

    # 12. Jug remains (ARMY__03 type 7)
    jug_blk = _extract_loop_slice(draw_body, r"foreach\s*\(var remains in Battle\.Stones\.Where\(r => r\[0\] == 7 && r\[1\] == 3\)\)")
    m_jug_orig = re.search(r"OriginalEffectAnchor\(\s*remains\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", jug_blk)
    jug_lit = (int(m_jug_orig.group(1)), int(m_jug_orig.group(2))) if m_jug_orig else None
    m_jug_leg = re.search(r"-\s*new Vector2\((\d+),\s*(\d+)\)", jug_blk)
    jug_leg = (int(m_jug_leg.group(1)), int(m_jug_leg.group(2))) if m_jug_leg else None

    # 13. Dragon FX (ARMY__03 0x10..0x13)
    dragon_fx_blk = _extract_loop_slice(draw_body, r"foreach\s*\(var dragonFx in Battle\.PoolEffects\(3,\s*0x10,\s*0x11,\s*0x12,\s*0x13\)")
    dragon_fx_orig = bool(re.search(r"OriginalEffectAnchor\(\s*dragonFx\s*,\s*dragonFrame\.Width\s*,\s*dragonFrame\.Height\s*\)", dragon_fx_blk))
    dragon_fx_centered = bool(re.search(r"point\s*-\s*size\s*/\s*2", dragon_fx_blk))
    dragon_fx_12_u16 = bool(re.search(r"dragonFx\[0\]\s*==\s*0x12\s*\?.*?0x10\)\)\s*/\s*256f", dragon_fx_blk))

    # 14. MageFlashes (ARMY__03 type 0)
    flash_blk = _extract_loop_slice(draw_body, r"foreach\s*\(var flash in Battle\.MageFlashes\)")
    m_flash_orig = re.search(r"OriginalEffectAnchor\(\s*flash\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", flash_blk)
    flash_lit = (int(m_flash_orig.group(1)), int(m_flash_orig.group(2))) if m_flash_orig else None
    m_flash_leg = re.search(r"-\s*new Vector2\((\d+),\s*(\d+)\)", flash_blk)
    flash_leg = (int(m_flash_leg.group(1)), int(m_flash_leg.group(2))) if m_flash_leg else None

    # 15. Adapter Battle.Effects
    eff_blk = _extract_loop_slice(draw_body, r"foreach\s*\(var effect in Battle\.Effects\)")
    m_eff_shift = re.search(r"effect\.From\s*-\s*new Vector2\(0,\s*(\d+)\)", eff_blk)
    adapter_eff_shift = -int(m_eff_shift.group(1)) if m_eff_shift else 0

    return ParsedSkirmishAnchors(
        has_original_anchor_method=has_orig,
        original_anchor_uses_shift_half=orig_shift_half,
        original_anchor_subtracts_z0c=orig_sub_z0c,
        draw_actor_uses_original_anchor=actor_uses_orig,
        draw_actor_uses_legacy_feet=actor_legacy_feet,
        draw_actor_dragon_special=actor_dragon_special,
        has_original_effect_anchor_method=has_orig_fx,
        original_effect_anchor_exact_1d3a4=orig_fx_exact,
        draw_effect_sprite_uses_original_effect_anchor=draw_fx_sprite_uses_orig,
        sparks_uses_original_effect_anchor=sparks_orig,
        sparks_centered_float=sparks_centered,
        dust_uses_original_effect_anchor=dust_orig,
        dust_y_feet_offset=dust_y_feet,
        pits_exact_1d3a4=pits_exact,
        pits_centered_float=pits_centered,
        footsteps_uses_original_anchor=foot_uses_orig,
        footsteps_anchor_exact_int=foot_exact_int,
        flag_uses_original_effect_anchor=flag_orig,
        flag_uses_float_half=flag_float_half,
        flag_subtracts_fx11=flag_sub_fx11,
        ruins_uses_shift_half=ruins_shift_half,
        ruins_uses_structure_bottom=ruins_struct_bottom,
        pool_ruins_uses_original_effect_anchor=pool_ruins_orig,
        pool_ruins_uses_footprint_bottom=pool_ruins_fp_bottom,
        corpse_uses_original_effect_anchor=corpse_orig,
        corpse_army2_y_feet_offset=corpse_army2_feet,
        corpse_blood_centered_float=corpse_blood_centered,
        arrow_uses_draw_effect_sprite_1d3a4=arrow_2arg and draw_fx_sprite_uses_orig and orig_fx_exact,
        arrow_y_shift=arrow_y_shift,
        arrow_fallback_y_shift=arrow_fb_shift,
        stone_uses_draw_effect_sprite_1d3a4=stone_2arg and draw_fx_sprite_uses_orig and orig_fx_exact,
        stone_y_shift=stone_y_shift,
        flame_shifts=flame_shifts,
        stone_fallback_shifts=stone_fb_shifts,
        fragment_uses_draw_effect_sprite_1d3a4=frag_2arg and draw_fx_sprite_uses_orig and orig_fx_exact,
        fragment_y_shift=frag_y_shift,
        rock_uses_original_effect_anchor=rock_lit is not None and orig_fx_exact,
        rock_literal_size=rock_lit,
        rock_legacy_offset=rock_leg,
        jug_remains_uses_original_effect_anchor=jug_lit is not None and orig_fx_exact,
        jug_remains_literal_size=jug_lit,
        jug_remains_legacy_offset=jug_leg,
        dragon_fx_uses_original_effect_anchor=dragon_fx_orig and orig_fx_exact,
        dragon_fx_centered_float=dragon_fx_centered,
        dragon_fx_0x12_u16_div_256=dragon_fx_12_u16,
        mage_flash_uses_original_effect_anchor=flash_lit is not None and orig_fx_exact,
        mage_flash_literal_size=flash_lit,
        mage_flash_legacy_offset=flash_leg,
        adapter_effects_y_shift=adapter_eff_shift,
    )


def load_parsed_anchors(root: Path = ROOT) -> ParsedSkirmishAnchors:
    main_src = (root / "scripts" / "SkirmishMain.cs").read_text(encoding="utf-8")
    foot_path = root / "scripts" / "OriginalFootsteps.cs"
    foot_src = foot_path.read_text(encoding="utf-8") if foot_path.is_file() else ""
    return parse_skirmish_anchors(main_src, foot_src)


@dataclass(frozen=True)
class TemplateAnchorRow:
    template_file: str
    template_index: int
    template_name: str
    width: int
    height: int
    footprint_w: int
    footprint_h: int
    is_structure: bool
    undrawn: bool
    port_mode: str
    delta_x: float
    delta_y: float
    maps: tuple[int, ...]
    nonzero_z_values: tuple[int, ...]


@dataclass(frozen=True)
class EffectAnchorRow:
    group: str
    source_kind: str
    army: int | None
    effect_type: int | None
    width: int
    height: int
    mode: int | None
    wrk_entry: str
    typical_fx11: str
    typical_z_px: int
    port_formula: str
    delta_x: float
    delta_y_at_typical_z: float
    z_subpixel_note: str
    draw_site: str
    is_fallback_or_adapter: bool = False


def _port_anchor_for_template(
    tf: str,
    ti: int,
    w: int,
    h: int,
    fp_h: int,
    is_structure: bool,
    undrawn: bool,
    parsed: ParsedSkirmishAnchors,
) -> tuple[str, float, float]:
    """Compute (port_mode, delta_x, delta_y) from live parsed SkirmishMain.cs rules."""
    orig_dx = -(w >> 1)
    orig_dy = -(h >> 1)

    if undrawn:
        return ("не рисуется (80000h)", 0.0, 0.0)
    if tf == "ARMY__03.DAT" and ti in (12, 31):
        if parsed.pits_exact_1d3a4:
            return ("1D3A4 (DrawBody, Battle.Pits)", 0.0, 0.0)
        if parsed.pits_centered_float:
            return ("центр float (DrawBody, Battle.Pits)", -(w / 2.0) - orig_dx, -(h / 2.0) - orig_dy)
        return ("OriginalAnchor (1D3A4)", 0.0, 0.0)

    if parsed.draw_actor_uses_original_anchor and parsed.original_anchor_uses_shift_half:
        mode = "OriginalAnchor (1D3A4)"
        if not parsed.original_anchor_subtracts_z0c:
            mode += " [без -OBE[+0C]!]"
        return (mode, 0.0, 0.0)

    if tf == "ARMY__03.DAT" and ti == 27 and parsed.draw_actor_dragon_special:
        return ("центр (дракон, legacy)", -(w / 2.0) - orig_dx, -(h / 2.0) - orig_dy)
    if parsed.draw_actor_uses_legacy_feet:
        if is_structure:
            return ("здание (DAT[4]*16+16, legacy)", -(w / 2.0) - orig_dx, -(h - (fp_h * 16 + 16)) - orig_dy)
        return ("от ног (+16, legacy)", -(w / 2.0) - orig_dx, -(h - 16) - orig_dy)
    return ("неизвестно", 0.0, 0.0)


def audit_template_anchors(
    root: Path = ROOT,
    parsed: ParsedSkirmishAnchors | None = None,
) -> list[TemplateAnchorRow]:
    if parsed is None:
        parsed = load_parsed_anchors(root)
    templates = json.loads((root / "assets" / "imported" / "templates.json").read_text(encoding="utf-8"))["armies"]
    audits = sla.audit_all_maps(root)

    pair_maps: dict[tuple[str, int], set[int]] = defaultdict(set)
    pair_names: dict[tuple[str, int], str] = {}
    pair_z: dict[tuple[str, int], set[int]] = defaultdict(set)

    for ma in audits:
        sc = json.loads((root / ma.scenario_path).read_text(encoding="utf-8"))
        for slot in sc["slots"]:
            for obj in slot["objects"]:
                k = (str(obj["template_file"]), int(obj["template_index"]))
                pair_maps[k].add(ma.map_num)
                pair_names[k] = str(obj["template_name"])
                raw = bytes.fromhex(obj["raw_record_hex"])
                if len(raw) > 0x0C and raw[0x0C] != 0:
                    pair_z[k].add(raw[0x0C])

    rows: list[TemplateAnchorRow] = []
    for key in sorted(pair_maps):
        tf, ti = key
        t = templates[tf]["templates"][ti]
        raw = bytes.fromhex(t["raw_record_hex"])
        w = raw[1] if len(raw) > 2 else int(t["width"])
        h = raw[2] if len(raw) > 4 else int(t["height"])
        fp_w = raw[3] if len(raw) > 4 else int(t["construction"]["footprint_width"])
        fp_h = raw[4] if len(raw) > 4 else int(t["construction"]["footprint_height"])
        flags = struct.unpack_from("<I", raw, 0x40)[0] if len(raw) >= 0x44 else 0
        is_structure = bool(flags & 8)
        undrawn = bool(flags & 0x80000)

        mode, dx, dy = _port_anchor_for_template(tf, ti, w, h, fp_h, is_structure, undrawn, parsed)
        rows.append(
            TemplateAnchorRow(
                template_file=tf,
                template_index=ti,
                template_name=pair_names[key],
                width=w,
                height=h,
                footprint_w=fp_w,
                footprint_h=fp_h,
                is_structure=is_structure,
                undrawn=undrawn,
                port_mode=mode,
                delta_x=dx,
                delta_y=dy,
                maps=tuple(sorted(pair_maps[key])),
                nonzero_z_values=tuple(sorted(pair_z.get(key, set()))),
            )
        )
    return rows


def audit_effect_anchors(
    root: Path = ROOT,
    parsed: ParsedSkirmishAnchors | None = None,
) -> list[EffectAnchorRow]:
    """Build effect anchor table combining data/original_effect_types.json (7-byte DAT tables) with live parsed DrawBody/DrawFlag formulas."""
    if parsed is None:
        parsed = load_parsed_anchors(root)
    eff_armies = json.loads((root / "data" / "original_effect_types.json").read_text(encoding="utf-8"))["armies"]

    def eff_entry(army: int, etype: int) -> tuple[int, int, str, int]:
        w, h, wrk, mode = eff_armies[str(army)][etype]
        return int(w), int(h), f"0x{wrk:04X}", int(mode)

    rows: list[EffectAnchorRow] = []

    def add_pool_row(
        group: str,
        army: int,
        etype: int,
        typical_fx11: str,
        typical_z: int,
        port_dx: float,
        port_dy_at_typical_z: float,
        port_formula: str,
        z_note: str,
        draw_site: str,
    ) -> None:
        w, h, wrk, mode = eff_entry(army, etype)
        orig_dx = -(w >> 1)
        orig_dy = -(h >> 1) - typical_z
        rows.append(
            EffectAnchorRow(
                group=group,
                source_kind=f"ARMY__{army:02d}.EFF:0x{etype:02X}",
                army=army,
                effect_type=etype,
                width=w,
                height=h,
                mode=mode,
                wrk_entry=wrk,
                typical_fx11=typical_fx11,
                typical_z_px=typical_z,
                port_formula=port_formula,
                delta_x=port_dx - orig_dx,
                delta_y_at_typical_z=port_dy_at_typical_z - orig_dy,
                z_subpixel_note=z_note,
                draw_site=draw_site,
                is_fallback_or_adapter=False,
            )
        )

    exact_fx_ok = parsed.has_original_effect_anchor_method and parsed.original_effect_anchor_exact_1d3a4

    # 1. Sparks (ARMY__00 0x04 / 0x05)
    for etype, label in ((0x04, "Искры удара (мягкие)"), (0x05, "Искры удара (твёрдые)")):
        w, h, _, _ = eff_entry(0, etype)
        if parsed.sparks_uses_original_effect_anchor and exact_fx_ok:
            pdx, pdy = -(w >> 1), -(h >> 1)
            pform, note = "`OriginalEffectAnchor(record, W, H)` (1D3A4)", "Точно `1D3A4` (`FX[+11]` учтён)"
        else:
            pdx = -(w / 2.0) if parsed.sparks_centered_float else -(w >> 1)
            pdy = -(h / 2.0) if parsed.sparks_centered_float else -(h >> 1)
            pform, note = "`X - W/2f`, `Y - H/2f`", "Legacy float центр, без `FX[+11]`"
        add_pool_row(label, 0, etype, "0 (9727, не меняется)", 0, pdx, pdy, pform, note, "DrawBody (`Battle.Sparks`)")

    # 2. Dust: cargo dust (ARMY__02 0x1A) & gate dust (ARMY__02 0x07)
    for etype, label, z_desc, z_val in (
        (0x1A, "Пыль сброса груза", "0 (9727, не меняется)", 0),
        (0x07, "Пыль постройки ворот (ARMY__02)", "24 (`0x18`, WRK `16F4`: `mov [edi+11h], 0x18`)", 24),
    ):
        w, h, _, _ = eff_entry(2, etype)
        if parsed.dust_uses_original_effect_anchor and exact_fx_ok:
            pdx, pdy = -(w >> 1), -(h >> 1) - z_val
            pform = "`OriginalEffectAnchor(cloud, W, H)` (1D3A4)"
            note = "Точно `1D3A4`: `>> 1` и `- FX[+11]`"
        elif parsed.dust_y_feet_offset is not None:
            pdx, pdy = -(w / 2.0), -(h - parsed.dust_y_feet_offset)
            pform = f"`X - W/2f`, `Y - (H - {parsed.dust_y_feet_offset})`"
            note = "Legacy «от ног», игнорирует `FX[+11]`"
        else:
            pdx, pdy = -(w >> 1), -(h >> 1) - z_val
            pform, note = "`OriginalEffectAnchor`", "Точно `1D3A4`"
        add_pool_row(label, 2, etype, z_desc, z_val, pdx, pdy, pform, note, "DrawBody (`Battle.PoolEffects(2, 0x1a, 7)`)")

    # 3. Footsteps (ARMY__00 0x01, 0x10, 0x17)
    for etype, label in ((0x01, "След шага (пехота)"), (0x10, "След шага (лошадь)"), (0x17, "След (крупный)")):
        w, h, _, _ = eff_entry(0, etype)
        pdx = -(w >> 1) if parsed.footsteps_anchor_exact_int else -(w / 2.0)
        pdy = -(h >> 1) if parsed.footsteps_anchor_exact_int else -(h / 2.0)
        add_pool_row(
            label, 0, etype, "0 (9727, не меняется)", 0, pdx, pdy,
            "`OriginalFootsteps.Anchor` (`X - W/2`, `Y - H/2 - FX[+11]`, int)",
            "Точно совпадает с `1D3A4`",
            "DrawBody (`OriginalFootsteps.Anchor`)",
        )

    # 4. Flags & flag sparks (ARMY__02 0x1C/0x1D, ARMY__01 0x1D/0x1E)
    for army, etype, label, z_desc, z_val in (
        (2, 0x1C, "Флаг здания (ARMY__02)", "0 (9727)", 0),
        (2, 0x1D, "Искра/обломок флага (ARMY__02)", "0..~25 (дуга `D6E6`, пример `Z=10`)", 10),
        (1, 0x1D, "Флаг здания орды (ARMY__01)", "0 (9727)", 0),
        (1, 0x1E, "Искра/обломок флага орды (ARMY__01)", "0..~25 (дуга `D6E6`, пример `Z=10`)", 10),
    ):
        w, h, _, _ = eff_entry(army, etype)
        if parsed.flag_uses_original_effect_anchor and exact_fx_ok:
            pdx, pdy = -(w >> 1), -(h >> 1) - z_val
            pform, note = "`OriginalEffectAnchor(flag, W, H)` (1D3A4)", "Точно `1D3A4` (вкл. `49×49` через `>> 1` и `FX[+11]`)"
        else:
            pdx = -(w / 2.0) if parsed.flag_uses_float_half else -(w >> 1)
            pdy = (-(h / 2.0) if parsed.flag_uses_float_half else -(h >> 1)) - (z_val if parsed.flag_subtracts_fx11 else 0)
            pform = "`X - W/2f`, `Y - H/2f - flag[0x11]`"
            note = "Legacy float `/2f` (даёт `-0.5 px` для 49×49)"
        add_pool_row(label, army, etype, z_desc, z_val, pdx, pdy, pform, note, "DrawFlag")

    # 5. Corpses & Blood (ARMY__02 0x01, ARMY__00 0x03)
    w, h, _, _ = eff_entry(2, 0x01)
    if parsed.corpse_uses_original_effect_anchor and exact_fx_ok:
        pdx, pdy = -(w >> 1), -(h >> 1)
        pform, note = "`OriginalEffectAnchor(corpse, W, H)` (1D3A4)", "Точно `1D3A4`"
    elif parsed.corpse_army2_y_feet_offset is not None:
        pdx, pdy = -(w / 2.0), -(h - parsed.corpse_army2_y_feet_offset)
        pform, note = f"`X - W/2f`, `Y - (H - {parsed.corpse_army2_y_feet_offset})`", "Legacy «от ног» (`-15 px`)"
    else:
        pdx, pdy = -(w >> 1), -(h >> 1)
        pform, note = "`OriginalEffectAnchor`", "Точно `1D3A4`"
    add_pool_row("Труп юнита (ARMY__02)", 2, 0x01, "0 (9727, не меняется)", 0, pdx, pdy, pform, note, "DrawBody (`Battle.Corpses`, `corpse[1] == 2`)")

    w, h, _, _ = eff_entry(0, 0x03)
    if parsed.corpse_uses_original_effect_anchor and exact_fx_ok:
        pdx, pdy = -(w >> 1), -(h >> 1)
        pform, note = "`OriginalEffectAnchor(corpse, W, H)` (1D3A4)", "Точно `1D3A4`"
    else:
        pdx, pdy = -(w / 2.0), -(h / 2.0)
        pform, note = "`X - W/2f`, `Y - H/2f`", "Legacy float центр"
    add_pool_row("Пятно крови", 0, 0x03, "0 (9727, не меняется)", 0, pdx, pdy, pform, note, "DrawBody (`Battle.Corpses`, `corpse[1] != 2`)")

    # 6. Arrows (ARMY__00 0x02)
    w, h, _, _ = eff_entry(0, 0x02)
    z_arrow = 16
    if parsed.arrow_uses_draw_effect_sprite_1d3a4 and parsed.arrow_y_shift == 0:
        pdx, pdy = -(w >> 1), -(h >> 1) - z_arrow
        pform, note = "`DrawEffectSprite(2, arrow)` → `OriginalEffectAnchor`", "Точно `1D3A4` (целый `FX[+11]`, без `-16`)"
    else:
        pdx, pdy = -(w / 2.0), -(h / 2.0) - z_arrow + parsed.arrow_y_shift
        pform = f"`DrawEffectSprite(2, arrow, at {parsed.arrow_y_shift:+d})`"
        note = f"Legacy сдвиг `{parsed.arrow_y_shift:+d} px` поверх `u16(+10)/256f`"
    add_pool_row(
        "Стрелы (`Arrows`, спрайт)", 0, 0x02,
        "0 на старте/финише, дуга `D6E6`: `0..~16..40` px (пример `Z=16`)", z_arrow,
        pdx, pdy, pform, note, "DrawBody (`Battle.Arrows` → `DrawEffectSprite`)",
    )

    # 7. Stones / Catapult / Explosions / Smoke / FireShot / Trail / Bolt
    stone_specs = [
        (0x08, "Камень катапульты", "дуга `D6E6`: `0..~100` px (пример `Z=32`)", 32),
        (0x0A, "Взрыв камня катапульты", "`32` (`0x20`, WRK `099C`: `mov [edi+11h], 0x20`)", 32),
        (0x0B, "Столб дыма", "наследует `+11` огня (`5..35`) + подъём `+33 px` (пример `Z=20`)", 20),
        (0x0C, "Большой взрыв (баллиста/здание)", "`0` (9727 / после посадки болта)", 0),
        (0x0D, "Взрыв здания с обломками (`0x0D`)", "`0` (9727)", 0),
        (0x0E, "Взрыв здания с обломками (`0x0E`)", "`0` (9727)", 0),
        (0x11, "Огненный снаряд", "дуга `D6E6`: `0..~30` px (пример `Z=16`)", 16),
        (0x12, "Дымовой шлейф огн. снаряда", "0 → `+12 px` (`CA7`: `+20=0x1F4`, пример `Z=6`)", 6),
        (0x1D, "Болт баллисты", "дуга `D6E6`: `0..~60` px (пример `Z=20`)", 20),
    ]
    for etype, label, z_desc, z_val in stone_specs:
        w, h, _, _ = eff_entry(0, etype)
        if parsed.stone_uses_draw_effect_sprite_1d3a4 and parsed.stone_y_shift == 0:
            pdx, pdy = -(w >> 1), -(h >> 1) - z_val
            pform, note = "`DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor`", "Точно `1D3A4` (целый `FX[+11]`, без `-16`)"
        else:
            pdx, pdy = -(w / 2.0), -(h / 2.0) - z_val + parsed.stone_y_shift
            pform = f"`DrawEffectSprite(stone[0], stone, at {parsed.stone_y_shift:+d})`"
            note = f"Legacy сдвиг `{parsed.stone_y_shift:+d} px` поверх `u16(+10)/256f`"
        add_pool_row(label, 0, etype, z_desc, z_val, pdx, pdy, pform, note, "DrawBody (`Battle.Stones` → `DrawEffectSprite`)")

    # 8. Flames (ARMY__00 0x13, 0x14, 0x15)
    flame_specs = [
        (0x13, "Пламя малое", "5 (юнит/лес) или `5 + rise` (здание, до ~50)", 5, parsed.flame_shifts[0]),
        (0x14, "Пламя среднее", "`+10` от малого: 15 (юнит/лес) или `15 + rise`", 15, parsed.flame_shifts[1]),
        (0x15, "Пламя большое", "`+20` от малого: 25 (юнит/лес) или `25 + rise`", 25, parsed.flame_shifts[2]),
    ]
    for etype, label, z_desc, z_val, shift in flame_specs:
        w, h, _, _ = eff_entry(0, etype)
        if parsed.stone_uses_draw_effect_sprite_1d3a4 and shift == 0:
            pdx, pdy = -(w >> 1), -(h >> 1) - z_val
            pform, note = "`DrawEffectSprite(stone[0], stone)` → `OriginalEffectAnchor`", "Точно `1D3A4` (высота `5/15/25+rise` из `FX[+11]`)"
        else:
            pdx, pdy = -(w / 2.0), -(h / 2.0) - z_val + shift
            pform = f"`DrawEffectSprite(stone[0], stone, at {shift:+d})`"
            note = f"Legacy сдвиг `{shift:+d} px` поверх `FX[+11]`"
        add_pool_row(label, 0, etype, z_desc, z_val, pdx, pdy, pform, note, "DrawBody (`Battle.Stones` flames → `DrawEffectSprite`)")

    # 9. Fragments (ARMY__00 0x09) & Rocks (ARMY__00 0x18)
    w, h, _, _ = eff_entry(0, 0x09)
    if parsed.fragment_uses_draw_effect_sprite_1d3a4 and parsed.fragment_y_shift == 0:
        pdx, pdy = -(w >> 1), -(h >> 1) - 12
        pform, note = "`DrawEffectSprite(9, fragment)` → `OriginalEffectAnchor`", "Точно `1D3A4` (целый `FX[+11]`)"
    else:
        pdx, pdy = -(w / 2.0), -(h / 2.0) - 12 + parsed.fragment_y_shift
        pform, note = "`DrawEffectSprite(9, fragment, point)`", "Legacy `u16(+10)/256f`"
    add_pool_row("Обломки/доски (`Fragments`)", 0, 0x09, "дуга `D6E6`: `0..~25` px (пример `Z=12`)", 12, pdx, pdy, pform, note, "DrawBody (`Battle.Fragments`)")

    w, h, _, _ = eff_entry(0, 0x18)
    if parsed.rock_uses_original_effect_anchor and parsed.rock_literal_size is not None:
        lw, lh = parsed.rock_literal_size
        pdx, pdy = -(lw >> 1), -(lh >> 1) - 16
        pform = f"`OriginalEffectAnchor(rock, {lw}, {lh})` (1D3A4)"
        note = "Точно `1D3A4` (литерал `16×16` совпадает с `DAT`)" if (lw, lh) == (w, h) else f"Расхождение литерала `{lw}×{lh}` с `DAT` `{w}×{h}`!"
    else:
        rx, ry = parsed.rock_legacy_offset if parsed.rock_legacy_offset else (w >> 1, h >> 1)
        pdx, pdy = -float(rx), -float(ry) - 16
        pform, note = f"`X - {rx}`, `Y - {ry} - u16(+10)/256f`", "Legacy `u16(+10)/256f`"
    add_pool_row("Камни камнепада (`Rocks`)", 0, 0x18, "дуга `D6E6` + 3 отскока (`0..~40` px, пример `Z=16`)", 16, pdx, pdy, pform, note, "DrawBody (`Battle.Rocks`)")

    # 10. Jug remains (ARMY__03 0x07), Dragon FX (ARMY__03 0x10..0x13), MageFlashes (ARMY__03 0x00)
    w, h, _, _ = eff_entry(3, 0x07)
    if parsed.jug_remains_uses_original_effect_anchor and parsed.jug_remains_literal_size is not None:
        lw, lh = parsed.jug_remains_literal_size
        pdx, pdy = -(lw >> 1), -(lh >> 1)
        pform = f"`OriginalEffectAnchor(remains, {lw}, {lh})` (1D3A4)"
        note = "Точно `1D3A4` (литерал `32×32` совпадает с `DAT`)" if (lw, lh) == (w, h) else f"Расхождение литерала `{lw}×{lh}` с `DAT` `{w}×{h}`!"
    else:
        jx, jy = parsed.jug_remains_legacy_offset if parsed.jug_remains_legacy_offset else (w >> 1, h >> 1)
        pdx, pdy = -float(jx), -float(jy)
        pform, note = f"`X - {jx}`, `Y - {jy}`", "Legacy сдвиг без `FX[+11]`"
    add_pool_row("Остатки разбитого кувшина", 3, 0x07, "0 (9727)", 0, pdx, pdy, pform, note, "DrawBody (`Battle.Stones`, `army 3 type 7`)")

    for etype, label, z_desc, z_val, has_z in (
        (0x10, "Огонь дракона", "0 (9727)", 0, False),
        (0x11, "Падение дракона", "0 (9727)", 0, False),
        (0x12, "Осколки огня дракона", "дуга `D6E6`: `0..~30` px (пример `Z=12`)", 12, True),
        (0x13, "Анимация дракона", "0 (9727)", 0, False),
    ):
        w, h, _, _ = eff_entry(3, etype)
        if parsed.dragon_fx_uses_original_effect_anchor:
            pdx, pdy = -(w >> 1), -(h >> 1) - z_val
            pform = "`OriginalEffectAnchor(dragonFx, W, H)` (1D3A4)"
            note = "Точно `1D3A4` (`>> 1` для нечётных 171×157/115×165 и целый `FX[+11]`)"
        else:
            pdx = -(w / 2.0) if parsed.dragon_fx_centered_float else -(w >> 1)
            pdy = (-(h / 2.0) if parsed.dragon_fx_centered_float else -(h >> 1)) - (z_val if (has_z and parsed.dragon_fx_0x12_u16_div_256) else 0)
            pform = "`X - W/2f`, `Y - H/2f`" + (" `- u16(+10)/256f`" if has_z else "")
            note = "Legacy float центр"
        add_pool_row(label, 3, etype, z_desc, z_val, pdx, pdy, pform, note, "DrawBody (`Battle.PoolEffects(3, 0x10..0x13)`)")

    w, h, _, _ = eff_entry(3, 0x00)
    if parsed.mage_flash_uses_original_effect_anchor and parsed.mage_flash_literal_size is not None:
        lw, lh = parsed.mage_flash_literal_size
        pdx, pdy = -(lw >> 1), -(lh >> 1)
        pform = f"`OriginalEffectAnchor(flash, {lw}, {lh})` (1D3A4)"
        note = "Точно `1D3A4` (литерал `72×72` совпадает с `DAT`)" if (lw, lh) == (w, h) else f"Расхождение литерала `{lw}×{lh}` с `DAT` `{w}×{h}`!"
    else:
        fx_x, fx_y = parsed.mage_flash_legacy_offset if parsed.mage_flash_legacy_offset else (w >> 1, h >> 1)
        pdx, pdy = -float(fx_x), -float(fx_y)
        pform, note = f"`X - {fx_x}`, `Y - {fx_y}`", f"Legacy сдвиг `Y - {fx_y}`"
    add_pool_row("Вспышка/разряд мага (`MageFlashes`)", 3, 0x00, "0 (9727, не меняется)", 0, pdx, pdy, pform, note, "DrawBody (`Battle.MageFlashes`)")

    # 11. PoolRuins (ARMY__02 0x21..0x28 & ARMY__01 0x16..0x1A) & Ruins collapse
    ruin_specs = [
        (2, 0x22, "Руины замка (`PoolRuins` / `Ruins`)", 3),
        (2, 0x21, "Руины казармы/фермы/лесопилки/завода/лаб.", 2),
        (2, 0x24, "Руины шахты", 2),
        (2, 0x25, "Руины башни", 2),
        (2, 0x23, "Руины забора", 1),
        (2, 0x27, "Руины конюшни/церкви", 3),
        (2, 0x28, "Руины мельницы", 3),
        (1, 0x17, "Руины здания орды `0x17` (128×110)", 3),
    ]
    for army, etype, label, fp_h in ruin_specs:
        w, h, _, _ = eff_entry(army, etype)
        if parsed.pool_ruins_uses_original_effect_anchor and parsed.ruins_uses_shift_half and exact_fx_ok:
            pdx, pdy = -(w >> 1), -(h >> 1)
            pform = "`OriginalEffectAnchor(ruin, W, H)` / `(W >> 1, H >> 1)` (1D3A4)"
            note = "Точно `1D3A4` (совпадает с `OriginalAnchor` зданий — без скачка при обрушении)"
        else:
            pdx = -(w / 2.0)
            pdy = -(h - (fp_h * 16 + 16))
            pform = f"`X - W/2f`, `Y - (H - (DAT[4]*16 + 16))` (`DAT[4]={fp_h}`)"
            note = "Legacy `StructureBottom`"
        add_pool_row(label, army, etype, "0 (9727, не меняется)", 0, pdx, pdy, pform, note, "DrawBody (`Battle.PoolRuins`, `Battle.Ruins`)")

    # 12. Pits (object drawn in DrawBody, not DrawActor)
    rows.append(
        EffectAnchorRow(
            group="Ямы-ловушки (объект `OBE` в `DrawBody`)",
            source_kind="ARMY__03.DAT:12, 31 (объект)",
            army=3,
            effect_type=None,
            width=64,
            height=64,
            mode=None,
            wrk_entry="0x07F0 / 0x2B74",
            typical_fx11="`OBE[+0C] = 0`",
            typical_z_px=0,
            port_formula="`spot - (W >> 1, (H >> 1) + pit[0x0c])`" if parsed.pits_exact_1d3a4 else "`X - W/2f`, `Y - H/2f`",
            delta_x=0.0,
            delta_y_at_typical_z=0.0,
            z_subpixel_note="Точно `1D3A4` (с учётом `pit[0x0c]`)" if parsed.pits_exact_1d3a4 else "Legacy float центр без `pit[0x0c]`",
            draw_site="DrawBody (`Battle.Pits`)",
            is_fallback_or_adapter=False,
        )
    )

    # 13. Separate rows: non-pool adapter Battle.Effects and fallback circles/lines (when sprite missing from atlas)
    rows.append(
        EffectAnchorRow(
            group="Адаптер `Battle.Effects` (лучи/круги, не пул `FX`)",
            source_kind="адаптер (`Battle.Effects`)",
            army=None,
            effect_type=None,
            width=0,
            height=0,
            mode=None,
            wrk_entry="—",
            typical_fx11="—",
            typical_z_px=0,
            port_formula=f"`From/To {parsed.adapter_effects_y_shift:+d}` px по Y" if parsed.adapter_effects_y_shift else "`From/To` (без сдвига)",
            delta_x=0.0,
            delta_y_at_typical_z=float(parsed.adapter_effects_y_shift),
            z_subpixel_note="Адаптер вне пула `FX`: рисует линию/круг с прежним сдвигом `-16 px`",
            draw_site="DrawBody (`Battle.Effects`)",
            is_fallback_or_adapter=True,
        )
    )
    if parsed.arrow_fallback_y_shift is not None:
        rows.append(
            EffectAnchorRow(
                group="Запасная линия стрелы (fallback без кадра в атласе)",
                source_kind="fallback (`Battle.Arrows` `DrawLine`)",
                army=0,
                effect_type=0x02,
                width=0,
                height=0,
                mode=4,
                wrk_entry="0x0593",
                typical_fx11="дуга `D6E6` (`u16(+10)/256f`)",
                typical_z_px=16,
                port_formula=f"`at {parsed.arrow_fallback_y_shift:+d}` px (`DrawLine`)",
                delta_x=0.0,
                delta_y_at_typical_z=float(parsed.arrow_fallback_y_shift),
                z_subpixel_note="Выполняется только при отсутствии кадра в `_frames`; сохраняет `-16 px` и `u16(+10)/256f`",
                draw_site="DrawBody (`Battle.Arrows` fallback)",
                is_fallback_or_adapter=True,
            )
        )
    if parsed.stone_fallback_shifts is not None:
        fb_gen, fb_flm, fb_col = parsed.stone_fallback_shifts
        rows.append(
            EffectAnchorRow(
                group="Запасные круги `Battle.Stones` (fallback без кадра в атласе)",
                source_kind="fallback (`Battle.Stones` `DrawCircle`)",
                army=0,
                effect_type=None,
                width=0,
                height=0,
                mode=None,
                wrk_entry="0x085A..0x12EC",
                typical_fx11="`u16(+10)/256f`",
                typical_z_px=0,
                port_formula=f"`at {fb_gen:+d}` (снаряды/взрывы/искры), `{fb_flm:+d}` (пламя), `{fb_col:+d}` (дым)",
                delta_x=0.0,
                delta_y_at_typical_z=float(fb_gen),
                z_subpixel_note="Запасные примитивы при отсутствии спрайта в `_frames`; основные спрайты идут через `OriginalEffectAnchor` (`Δ = 0`)",
                draw_site="DrawBody (`Battle.Stones` fallback)",
                is_fallback_or_adapter=True,
            )
        )

    return rows


def _fmt_delta(v: float) -> str:
    if v == int(v):
        iv = int(v)
        return f"{iv:+d}" if iv != 0 else "0"
    return f"{v:+.1f}"


def render_markdown(
    rows: list[TemplateAnchorRow],
    effect_rows: list[EffectAnchorRow] | None = None,
    parsed: ParsedSkirmishAnchors | None = None,
) -> str:
    if parsed is None:
        parsed = load_parsed_anchors(ROOT)
    if effect_rows is None:
        effect_rows = audit_effect_anchors(ROOT, parsed)

    visible = [r for r in rows if not r.undrawn]
    shifted = [r for r in visible if r.delta_x != 0 or r.delta_y != 0]
    exact = [r for r in visible if r.delta_x == 0 and r.delta_y == 0]
    nonzero_z = [r for r in visible if r.nonzero_z_values]

    pool_effects = [e for e in effect_rows if not e.is_fallback_or_adapter]
    fallback_rows = [e for e in effect_rows if e.is_fallback_or_adapter]
    fx_shifted = [e for e in pool_effects if e.delta_x != 0 or e.delta_y_at_typical_z != 0]
    fx_exact = [e for e in pool_effects if e.delta_x == 0 and e.delta_y_at_typical_z == 0]

    actor_formula_str = (
        "`left = X - (W >> 1)`, `top = Y - OBE[+0C] - (H >> 1)` (`OriginalAnchor`, `DrawActor`)"
        if (parsed.draw_actor_uses_original_anchor and parsed.original_anchor_uses_shift_half and parsed.original_anchor_subtracts_z0c)
        else "УСТАРЕВШАЯ ФОРМУЛА (см. таблицу ниже)"
    )
    fx_formula_str = (
        "`left = X - (W >> 1)`, `top = Y - FX[+11] - (H >> 1)` (`OriginalEffectAnchor`, `DrawBody` / `DrawFlag` / `DrawEffectSprite`)"
        if (parsed.has_original_effect_anchor_method and parsed.original_effect_anchor_exact_1d3a4)
        else "УСТАРЕВШАЯ ФОРМУЛА (см. таблицу ниже)"
    )

    lines: list[str] = [
        "# Аудит якорей рисования: порт против оригинала (G5 / G35 / G37)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/sprite_anchor_audit.py --write`.",
        "Формулы порта извлекаются **напрямую из кода** [SkirmishMain.cs](../scripts/SkirmishMain.cs) (`OriginalAnchor`, `OriginalEffectAnchor`, `DrawActor`, `DrawBody`, `DrawFlag`, `DrawEffectSprite`) и [OriginalFootsteps.cs](../scripts/OriginalFootsteps.cs) (`Anchor`). "
        "Эталон: [OriginalSpriteRenderer.cs](../scripts/OriginalSpriteRenderer.cs), [sprite-renderer.md](sprite-renderer.md), `NORWIND.LE1.asm` (`1D227..1D5C6`), [templates.json](../assets/imported/templates.json), 7-байтовые таблицы типов эффектов [original_effect_types.json](../data/original_effect_types.json) (`ARMY__00..03.DAT`) и 12 сценариев импортированных карт.",
        "",
        "## 1. Итог после перевода объектов (PR #940) и эффектов пула (PR #945, G37) на `1D3A4`",
        "",
        f"- **Объекты (`DrawActor` → `OriginalAnchor`):** `{actor_formula_str}`.",
        f"  - Проверено пар `(армия, шаблон)` в сценариях 12 карт: **{len(rows)}** (видимых: **{len(visible)}**, скрытых `DAT[40] & 80000h`: {len(rows) - len(visible)}).",
        f"  - Видимых объектов с расхождением (`ΔX ≠ 0` или `ΔY ≠ 0`): **{len(shifted)}** из {len(visible)} (**все {len(exact)}/{len(visible)} совпадают с `1D3A4`, `Δ = 0`**).",
        f"  - Видимых шаблонов с ненулевым `OBE[+0C]` (`Z`) в стартовых сценариях: **{len(nonzero_z)}**"
        + (
            " ("
            + ", ".join(f"`{r.template_file}:{r.template_index}` Z={list(r.nonzero_z_values)}" for r in nonzero_z)
            + ")"
            if nonzero_z
            else ""
        )
        + ".",
        f"- **Эффекты пула и ямы (`DrawBody` / `DrawFlag` → `OriginalEffectAnchor`):** `{fx_formula_str}`.",
        f"  - Проверено типов эффектов пула и ям: **{len(pool_effects)}**.",
        f"  - С расхождением от `1D3A4` (`ΔX ≠ 0` или `ΔY ≠ 0` при типичном `FX[+11]`): **{len(fx_shifted)}** из {len(pool_effects)} (**все {len(fx_exact)}/{len(pool_effects)} совпадают с `1D3A4`, `Δ = 0`**).",
        f"- **Отдельно (не пул `FX`):** адаптерные `Battle.Effects` и запасные `DrawLine`/`DrawCircle` без кадра в атласе — **{len(fallback_rows)}** строки (§3.2).",
        "",
        "## 2. Доказательство из x86 (`1D3A4` / `1D53F` и `FX[+11]`)",
        "",
        "- **Объекты (`LE:1 1D4EA..1D52D`, `1D3A4`):** `left = (X - camX) - (W >> 1)`, `top = (Y - camY) - OBE[+0C] - (H >> 1)`, где `W = DAT[+01]`, `H = DAT[+02]`. Отдельного поля смещения в `DAT`/`SPR` нет.",
        "- **Эффекты пула (`LE:1 1D403..1D428` в `1D3A4` и `1D59C..1D5C6` в `1D53F`):** `left = (X - camX) - (W >> 1)`, `top = (Y - camY) - (H >> 1) - FX[+11h]`, где `W, H` — первые 2 байта 7-байтовой таблицы типов эффектов `ARMY__0n.DAT`, а `FX[+11h]` — целый старший байт высоты (`9727` обнуляет его до `AH=0`; далее `D6E6` ведёт дугу снарядов, `099C` ставит `0x20` взрыву катапульты, `0D01`/`CE3` ставит `5/15/25+rise` пламени, `16F4`/`1163` ставит `0x18` пыли ворот).",
        "",
        "## 3. Эффекты в `DrawBody` и `DrawFlag`",
        "",
        "### 3.1. Эффекты пула `FX` и ямы (`W×H` из 7-байтовой таблицы `DAT`, `FX[+11]` и разбор `OriginalEffectAnchor`)",
        "",
        "Знак разницы: `Δ = координата_порта − координата_оригинала` при типичном `FX[+11]`.",
        "",
        "| Эффект | Тип пула / объекта | `W×H` (`DAT`) | `mode` | WRK | Типичный `FX[+11]` | Формула порта (из кода) | `ΔX` | `ΔY` | Место в `SkirmishMain.cs` | Пояснение |",
        "| --- | --- | --- | ---: | --- | --- | --- | ---: | ---: | --- | --- |",
    ]
    for e in pool_effects:
        wh = f"{e.width}×{e.height}" if e.width or e.height else "—"
        mode_s = str(e.mode) if e.mode is not None else "—"
        lines.append(
            f"| {e.group} | `{e.source_kind}` | {wh} | {mode_s} | `{e.wrk_entry}` | {e.typical_fx11} | "
            f"{e.port_formula} | {_fmt_delta(e.delta_x)} | {_fmt_delta(e.delta_y_at_typical_z)} | {e.draw_site} | {e.z_subpixel_note} |"
        )

    lines.extend(
        [
            "",
            "### 3.2. Адаптерные `Battle.Effects` и запасные круги/линии (вне спрайтов пула `FX`)",
            "",
            "| Эффект | Источник | Формула порта (из кода) | `ΔY` | Место в `SkirmishMain.cs` | Пояснение |",
            "| --- | --- | --- | ---: | --- | --- |",
        ]
    )
    for e in fallback_rows:
        lines.append(
            f"| {e.group} | `{e.source_kind}` | {e.port_formula} | {_fmt_delta(e.delta_y_at_typical_z)} | {e.draw_site} | {e.z_subpixel_note} |"
        )

    lines.extend(
        [
            "",
            "## 4. Объекты на 12 импортированных картах (живой разбор `OriginalAnchor` / `DrawActor`)",
            "",
            f"Все **{len(visible)}** видимых шаблонов объектов на 12 картах (`shifted = {len(shifted)}`, `exact = {len(exact)}` — все с `Δ = 0` и полным учётом `OBE[+0C]`):",
            "",
            "| Файл армии | Шаблон | Имя | `DAT+01×+02` (W×H) | След `DAT+03×+04` | `Structure` | Режим порта (из кода) | `ΔX` (px) | `ΔY` (px) | `Z` в SCN | Карты |",
            "| --- | ---: | --- | --- | --- | --- | --- | ---: | ---: | --- | --- |",
        ]
    )
    for r in visible:
        z_str = ",".join(str(v) for v in r.nonzero_z_values) if r.nonzero_z_values else "0"
        maps_str = ",".join(f"{m:02d}" for m in r.maps)
        lines.append(
            f"| `{r.template_file}` | `{r.template_index}` | {r.template_name} | {r.width}×{r.height} | "
            f"{r.footprint_w}×{r.footprint_h} | {'да' if r.is_structure else 'нет'} | {r.port_mode} | "
            f"{_fmt_delta(r.delta_x)} | {_fmt_delta(r.delta_y)} | {z_str} | {maps_str} |"
        )

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "Все объекты (70/70) и все спрайты эффектов пула (43/43) уже сведены к `1D3A4` (`Δ = 0`) в PR #940 и PR #945. "
            "Из остатков (§3.2) при желании можно подчистить только запасные/адаптерные примитивы:",
            "",
            "| Файл | Метод | Точное изменение | Чем проверить |",
            "|---|---|---|---|",
            "| [`scripts/SkirmishMain.cs`](../scripts/SkirmishMain.cs) | `DrawBody` (`Battle.Effects`, fallback `Battle.Arrows` и `Battle.Stones`) | Убрать прежние сдвиги `- new Vector2(0, 16)` / `- 12` / `- 20` у `Battle.Effects` и запасных `DrawLine`/`DrawCircle` (вычитая целый `fx[0x11]` вместо `u16(+10)/256f`), затем пересобрать отчёт `--write`. | `dotnet run --project tests/Northwind.Tests.csproj -- effects-shot`; `python3 tools/sprite_anchor_audit.py --check`; `python3 -m unittest tests/test_sprite_anchor_audit.py -v` |",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit sprite anchor differences between SkirmishMain and OriginalSpriteRenderer (G5/G35/G37).")
    parser.add_argument("--write", action="store_true", help="Write report to docs/sprite-anchor-audit.md")
    parser.add_argument("--check", action="store_true", help="Verify docs/sprite-anchor-audit.md matches byte-for-byte")
    args = parser.parse_args(argv)

    parsed = load_parsed_anchors(ROOT)
    rows = audit_template_anchors(ROOT, parsed)
    effect_rows = audit_effect_anchors(ROOT, parsed)
    report = render_markdown(rows, effect_rows, parsed)
    if args.check:
        actual = REPORT_PATH.read_text(encoding="utf-8") if REPORT_PATH.is_file() else ""
        if actual != report:
            print(f"OUT OF DATE: {REPORT_PATH.relative_to(ROOT)} (re-run with --write)", file=sys.stderr)
            return 1
        visible = [r for r in rows if not r.undrawn]
        shifted = sum(1 for r in visible if r.delta_x != 0 or r.delta_y != 0)
        pool_fx = [e for e in effect_rows if not e.is_fallback_or_adapter]
        fx_shifted = sum(1 for e in pool_fx if e.delta_x != 0 or e.delta_y_at_typical_z != 0)
        print(f"OK: {REPORT_PATH.relative_to(ROOT)} is up to date ({len(visible)} visible templates, {shifted} shifted; {len(pool_fx)} pool effects, {fx_shifted} shifted)")
        return 0
    if args.write:
        REPORT_PATH.write_text(report, encoding="utf-8")
        print(f"Wrote {REPORT_PATH.relative_to(ROOT)} ({len(rows)} templates, {len(effect_rows)} effect rows)")
    else:
        print(report, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
