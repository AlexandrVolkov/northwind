#!/usr/bin/env python3
"""Audit sprite anchor formulas parsed live from SkirmishMain.cs vs verified OriginalSpriteRenderer / LE:1 1D3A4 (G5 / G35).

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

    # DrawBody effect anchor expressions parsed from SkirmishMain.cs
    sparks_centered_float: bool
    dust_y_feet_offset: int | None          # e.g. 16 from `dustFrame.Height - 16`
    pits_centered_float: bool
    footsteps_uses_original_anchor: bool
    footsteps_anchor_exact_int: bool
    flag_uses_float_half: bool
    flag_subtracts_fx11: bool
    ruins_uses_structure_bottom: bool
    pool_ruins_uses_footprint_bottom: bool
    corpse_army2_y_feet_offset: int | None  # e.g. 16 from `spriteSize.Y - 16`
    corpse_blood_centered_float: bool
    arrow_y_shift: int                      # e.g. -16 from `at - new Vector2(0, 16)`
    arrow_uses_u16_div_256: bool
    stone_y_shift: int                      # e.g. -16 from `at - new Vector2(0, 16)`
    stone_uses_u16_div_256: bool
    flame_shifts: tuple[int, int, int]      # e.g. (-8, -19, -34) for 0x13, 0x14, 0x15
    fragment_y_shift: int                   # 0
    fragment_uses_u16_div_256: bool
    rock_offset: tuple[int, int] | None     # (8, 8)
    rock_uses_u16_div_256: bool
    jug_remains_offset: tuple[int, int] | None  # (16, 16)
    dragon_fx_centered_float: bool
    dragon_fx_0x12_u16_div_256: bool
    mage_flash_offset: tuple[int, int] | None   # (36, 52)
    adapter_effects_y_shift: int            # -16


def _extract_method_body(src: str, signature_regex: str) -> str:
    """Extract a C# method/expression-bodied block starting at signature_regex."""
    m = re.search(signature_regex, src)
    if not m:
        return ""
    pos = m.end()
    # Look for '=>' or '{'
    rest = src[pos:]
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


def parse_skirmish_anchors(
    skirmish_main_src: str,
    footsteps_src: str = "",
) -> ParsedSkirmishAnchors:
    """Parse all object & effect anchor formulas directly from SkirmishMain.cs / OriginalFootsteps.cs."""
    orig_anchor_body = _extract_method_body(skirmish_main_src, r"public static Vector2 OriginalAnchor\([^)]*\)")
    draw_actor_body = _extract_method_body(skirmish_main_src, r"private void DrawActor\([^)]*\)")
    draw_body = _extract_method_body(skirmish_main_src, r"private void DrawBody\(\)")
    draw_flag_body = _extract_method_body(skirmish_main_src, r"private void DrawFlag\([^)]*\)")
    foot_anchor_body = _extract_method_body(footsteps_src, r"public static \(int X, int Y\)\? Anchor\([^)]*\)") if footsteps_src else ""

    has_orig = bool(orig_anchor_body)
    orig_shift_half = bool(re.search(r"width\s*>>\s*1", orig_anchor_body) and re.search(r"height\s*>>\s*1", orig_anchor_body))
    orig_sub_z0c = bool(re.search(r"-\s*actor\.Record\[0x0c\]", orig_anchor_body))

    actor_uses_orig = bool(re.search(r"OriginalAnchor\(\s*actor\s*,\s*frame\.Width\s*,\s*frame\.Height\s*\)", draw_actor_body))
    actor_legacy_feet = bool(re.search(r"size\.Y\s*-\s*\(\s*actor\.Structure", draw_actor_body))
    actor_dragon_special = bool(re.search(r"Skirmish\.IsDragon\(actor\)", draw_actor_body))

    # DrawBody: Sparks
    sparks_centered = bool(re.search(r"foreach\s*\(var record in Battle\.Sparks\).*?spark\.Width\s*/\s*2f\s*,\s*spark\.Height\s*/\s*2f", draw_body, re.S))

    # DrawBody: Dust (ARMY__02 0x1A and 7)
    m_dust = re.search(r"Battle\.PoolEffects\(2,\s*0x1a,\s*7\).*?dustFrame\.Height\s*-\s*(\d+)", draw_body, re.S)
    dust_y_feet = int(m_dust.group(1)) if m_dust else None

    # DrawBody: Pits
    pits_centered = bool(re.search(r"foreach\s*\(var pit in Battle\.Pits\).*?new Vector2\(pitFrame\.Width,\s*pitFrame\.Height\)\s*/\s*2", draw_body, re.S))

    # DrawBody: Footsteps
    foot_uses_orig = bool(re.search(r"OriginalFootsteps\.Anchor\(", draw_body))
    foot_exact_int = bool(
        re.search(r"-\s*size\.Width\s*/\s*2", foot_anchor_body)
        and re.search(r"-\s*size\.Height\s*/\s*2\s*-\s*effect\[0x11\]", foot_anchor_body)
    ) if foot_anchor_body else foot_uses_orig

    # DrawFlag
    flag_float_half = bool(re.search(r"-\s*size\s*/\s*2", draw_flag_body))
    flag_sub_fx11 = bool(re.search(r"new Vector2\(0,\s*flag\[0x11\]\)", draw_flag_body))

    # Ruins & PoolRuins
    ruins_struct_bottom = bool(re.search(r"foreach\s*\([^)]+in Battle\.Ruins\).*?StructureBottom\(template\)", draw_body, re.S))
    pool_ruins_fp_bottom = bool(re.search(r"foreach\s*\(var ruin in Battle\.PoolRuins\).*?StructureFootprintHeight\([^)]+\)\s*\*\s*16\s*\+\s*16", draw_body, re.S))

    # Corpses & blood
    m_corpse = re.search(r"foreach\s*\(var corpse in Battle\.Corpses\).*?spriteSize\.Y\s*-\s*(\d+)", draw_body, re.S)
    corpse_army2_feet = int(m_corpse.group(1)) if m_corpse else None
    corpse_blood_centered = bool(re.search(r"foreach\s*\(var corpse in Battle\.Corpses\).*?at\s*-\s*spriteSize\s*/\s*2", draw_body, re.S))

    # Arrows
    arrow_block_m = re.search(r"foreach\s*\(var arrow in Battle\.Arrows\)\s*\{(.*?)\}", draw_body, re.S)
    arrow_block = arrow_block_m.group(1) if arrow_block_m else ""
    m_arrow_shift = re.search(r"DrawEffectSprite\(2,\s*arrow,\s*at\s*-\s*new Vector2\(0,\s*(\d+)\)", arrow_block)
    arrow_y_shift = -int(m_arrow_shift.group(1)) if m_arrow_shift else 0
    arrow_u16 = bool(re.search(r"arrow\.AsSpan\(0x10\)\)\s*/\s*256f", arrow_block))

    # Stones & Flames
    stone_block_m = re.search(r"foreach\s*\(var stone in Battle\.Stones\)\s*\{(.*?)\n\s*\}", draw_body, re.S)
    stone_block = stone_block_m.group(1) if stone_block_m else ""
    m_stone_shift = re.search(r"DrawEffectSprite\(stone\[0\],\s*stone,\s*at\s*-\s*new Vector2\(0,\s*(\d+)\)", stone_block)
    stone_y_shift = -int(m_stone_shift.group(1)) if m_stone_shift else 0
    stone_u16 = bool(re.search(r"stone\.AsSpan\(0x10\)\)\s*/\s*256f", stone_block))
    m_flames = re.search(r"0x13\s*=>\s*(\d+),\s*0x14\s*=>\s*(\d+),\s*_\s*=>\s*(\d+)", stone_block)
    flame_shifts = (-int(m_flames.group(1)), -int(m_flames.group(2)), -int(m_flames.group(3))) if m_flames else (0, 0, 0)

    # Fragments
    frag_block_m = re.search(r"foreach\s*\(var fragment in Battle\.Fragments\)[^{]*\{(.*?)\}", draw_body, re.S)
    frag_block = frag_block_m.group(1) if frag_block_m else ""
    m_frag_shift = re.search(r"DrawEffectSprite\(9,\s*fragment,\s*point\s*-\s*new Vector2\(0,\s*(\d+)\)", frag_block)
    frag_y_shift = -int(m_frag_shift.group(1)) if m_frag_shift else 0
    frag_u16 = bool(re.search(r"fragment\.AsSpan\(0x10\)\)\s*/\s*256f", frag_block))

    # Rocks
    rock_block_m = re.search(r"foreach\s*\(var rock in Battle\.Rocks\).*?\{(.*?)\}", draw_body, re.S)
    rock_block = rock_block_m.group(1) if rock_block_m else ""
    m_rock_off = re.search(r"point\s*-\s*new Vector2\((\d+),\s*(\d+)\)", rock_block)
    rock_offset = (int(m_rock_off.group(1)), int(m_rock_off.group(2))) if m_rock_off else None
    rock_u16 = bool(re.search(r"rock\.AsSpan\(0x10\)\)\s*/\s*256f", rock_block))

    # Jug remains (ARMY__03 type 7)
    m_jug = re.search(r"r\[0\]\s*==\s*7\s*&&\s*r\[1\]\s*==\s*3.*?-\s*new Vector2\((\d+),\s*(\d+)\)", draw_body, re.S)
    jug_offset = (int(m_jug.group(1)), int(m_jug.group(2))) if m_jug else None

    # Dragon FX (ARMY__03 0x10..0x13)
    dragon_fx_m = re.search(r"Battle\.PoolEffects\(3,\s*0x10,\s*0x11,\s*0x12,\s*0x13\).*?\{(.*?)\}", draw_body, re.S)
    dragon_fx_block = dragon_fx_m.group(1) if dragon_fx_m else ""
    dragon_fx_centered = bool(re.search(r"point\s*-\s*size\s*/\s*2", dragon_fx_block))
    dragon_fx_12_u16 = bool(re.search(r"dragonFx\[0\]\s*==\s*0x12\s*\?.*?0x10\)\)\s*/\s*256f", dragon_fx_block))

    # MageFlashes (ARMY__03 type 0)
    m_flash = re.search(r"foreach\s*\(var flash in Battle\.MageFlashes\).*?-\s*new Vector2\((\d+),\s*(\d+)\)", draw_body, re.S)
    mage_flash_offset = (int(m_flash.group(1)), int(m_flash.group(2))) if m_flash else None

    # Adapter Battle.Effects
    m_eff = re.search(r"foreach\s*\(var effect in Battle\.Effects\)\s*\{(.*?)\}", draw_body, re.S)
    eff_block = m_eff.group(1) if m_eff else ""
    m_eff_shift = re.search(r"effect\.From\s*-\s*new Vector2\(0,\s*(\d+)\)", eff_block)
    adapter_eff_shift = -int(m_eff_shift.group(1)) if m_eff_shift else 0

    return ParsedSkirmishAnchors(
        has_original_anchor_method=has_orig,
        original_anchor_uses_shift_half=orig_shift_half,
        original_anchor_subtracts_z0c=orig_sub_z0c,
        draw_actor_uses_original_anchor=actor_uses_orig,
        draw_actor_uses_legacy_feet=actor_legacy_feet,
        draw_actor_dragon_special=actor_dragon_special,
        sparks_centered_float=sparks_centered,
        dust_y_feet_offset=dust_y_feet,
        pits_centered_float=pits_centered,
        footsteps_uses_original_anchor=foot_uses_orig,
        footsteps_anchor_exact_int=foot_exact_int,
        flag_uses_float_half=flag_float_half,
        flag_subtracts_fx11=flag_sub_fx11,
        ruins_uses_structure_bottom=ruins_struct_bottom,
        pool_ruins_uses_footprint_bottom=pool_ruins_fp_bottom,
        corpse_army2_y_feet_offset=corpse_army2_feet,
        corpse_blood_centered_float=corpse_blood_centered,
        arrow_y_shift=arrow_y_shift,
        arrow_uses_u16_div_256=arrow_u16,
        stone_y_shift=stone_y_shift,
        stone_uses_u16_div_256=stone_u16,
        flame_shifts=flame_shifts,
        fragment_y_shift=frag_y_shift,
        fragment_uses_u16_div_256=frag_u16,
        rock_offset=rock_offset,
        rock_uses_u16_div_256=rock_u16,
        jug_remains_offset=jug_offset,
        dragon_fx_centered_float=dragon_fx_centered,
        dragon_fx_0x12_u16_div_256=dragon_fx_12_u16,
        mage_flash_offset=mage_flash_offset,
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
    source_kind: str        # e.g. "ARMY__00.EFF:0x02" or "ARMY__03.DAT:12 (объект)"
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
        if parsed.pits_centered_float:
            return ("центр (DrawBody, Battle.Pits)", -(w / 2.0) - orig_dx, -(h / 2.0) - orig_dy)
        return ("OriginalAnchor (1D3A4)", 0.0, 0.0)

    if parsed.draw_actor_uses_original_anchor and parsed.original_anchor_uses_shift_half:
        mode = "OriginalAnchor (1D3A4)"
        if not parsed.original_anchor_subtracts_z0c:
            mode += " [без -OBE[+0C]!]"
        return (mode, 0.0, 0.0)

    # Legacy fallback path (used if DrawActor still uses foot-anchor — also exercised by sabotage test!)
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
    """Build effect anchor table combining data/original_effect_types.json (7-byte DAT tables) with parsed DrawBody formulas."""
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
            )
        )

    # 1. Sparks (ARMY__00 0x04 / 0x05)
    for etype, label in ((0x04, "Искры удара (мягкие)"), (0x05, "Искры удара (твёрдые)")):
        w, h, _, _ = eff_entry(0, etype)
        pdx = -(w / 2.0) if parsed.sparks_centered_float else -(w >> 1)
        pdy = -(h / 2.0) if parsed.sparks_centered_float else -(h >> 1)
        add_pool_row(
            label, 0, etype, "0 (9727, не меняется)", 0, pdx, pdy,
            "`X - W/2f`, `Y - H/2f`" if parsed.sparks_centered_float else "`OriginalEffectAnchor`",
            "Игнорирует `FX[+11]` (у искр всегда 0)",
            "DrawBody (`Battle.Sparks`)",
        )

    # 2. Dust: cargo dust (ARMY__02 0x1A) & gate dust (ARMY__02 0x07)
    w, h, _, _ = eff_entry(2, 0x1A)
    if parsed.dust_y_feet_offset is not None:
        pdy = -(h - parsed.dust_y_feet_offset)
        pform = f"`X - W/2f`, `Y - (H - {parsed.dust_y_feet_offset})`"
    else:
        pdy = -(h >> 1)
        pform = "`OriginalEffectAnchor`"
    add_pool_row(
        "Пыль сброса груза", 2, 0x1A, "0 (9727, не меняется)", 0, -(w / 2.0), pdy, pform,
        "Игнорирует `FX[+11]` (у 0x1A = 0); формула «от ног»",
        "DrawBody (`Battle.PoolEffects(2, 0x1a, 7)`)",
    )

    w, h, _, _ = eff_entry(2, 0x07)
    if parsed.dust_y_feet_offset is not None:
        pdy = -(h - parsed.dust_y_feet_offset)
        pform = f"`X - W/2f`, `Y - (H - {parsed.dust_y_feet_offset})`"
    else:
        pdy = -(h >> 1) - 24
        pform = "`OriginalEffectAnchor`"
    add_pool_row(
        "Пыль постройки ворот (ARMY__02)", 2, 0x07, "24 (`0x18`, WRK `16F4`: `mov [edi+11h], 0x18`)", 24, -(w / 2.0), pdy, pform,
        "Игнорирует `FX[+11]=24`: `-(70-16)=-54` против `-(35+24)=-59` → **+5 px** (при Z=0 было бы -19 px!)",
        "DrawBody (`Battle.PoolEffects(2, 0x1a, 7)`)",
    )

    # 3. Footsteps (ARMY__00 0x01, 0x10, 0x17)
    for etype, label in ((0x01, "След шага (пехота)"), (0x10, "След шага (лошадь)"), (0x17, "След (крупный)")):
        w, h, _, _ = eff_entry(0, etype)
        pdx = -(w >> 1) if parsed.footsteps_anchor_exact_int else -(w / 2.0)
        pdy = -(h >> 1) if parsed.footsteps_anchor_exact_int else -(h / 2.0)
        add_pool_row(
            label, 0, etype, "0 (9727, не меняется)", 0, pdx, pdy,
            "`X - W/2`, `Y - H/2 - FX[+11]` (int, `OriginalFootsteps.Anchor`)",
            "Точно совпадает с `1D3A4`",
            "DrawBody (`OriginalFootsteps.Anchor`)",
        )

    # 4. Flags & flag sparks (ARMY__02 0x1C/0x1D, ARMY__01 0x1D/0x1E)
    for army, etype, label, z_desc, z_val in (
        (2, 0x1C, "Флаг здания (ARMY__02)", "0 (9727)", 0),
        (2, 0x1D, "Искра/обломок флага (ARMY__02)", "0..~25 (дуга `D6E6`, 0 на земле)", 0),
        (1, 0x1D, "Флаг здания орды (ARMY__01)", "0 (9727)", 0),
        (1, 0x1E, "Искра/обломок флага орды (ARMY__01)", "0..~25 (дуга `D6E6`, 0 на земле)", 0),
    ):
        w, h, _, _ = eff_entry(army, etype)
        pdx = -(w / 2.0) if parsed.flag_uses_float_half else -(w >> 1)
        pdy = (-(h / 2.0) if parsed.flag_uses_float_half else -(h >> 1)) - (z_val if parsed.flag_subtracts_fx11 else 0)
        add_pool_row(
            label, army, etype, z_desc, z_val, pdx, pdy,
            "`X - W/2f`, `Y - H/2f - flag[0x11]`" if parsed.flag_uses_float_half else "`X - (W>>1)`, `Y - (H>>1) - flag[0x11]`",
            "Высота `flag[0x11]` совпадает; для `49×49` float `/2f` даёт `-0.5 px`",
            "DrawFlag",
        )

    # 5. Corpses & Blood (ARMY__02 0x01, ARMY__00 0x03)
    w, h, _, _ = eff_entry(2, 0x01)
    if parsed.corpse_army2_y_feet_offset is not None:
        pdy = -(h - parsed.corpse_army2_y_feet_offset)
        pform = f"`X - W/2f`, `Y - (H - {parsed.corpse_army2_y_feet_offset})`"
    else:
        pdy = -(h >> 1)
        pform = "`OriginalEffectAnchor`"
    add_pool_row(
        "Труп юнита (ARMY__02)", 2, 0x01, "0 (9727, не меняется)", 0, -(w / 2.0), pdy, pform,
        "Игнорирует `FX[+11]` (0); сдвиг «от ног» `-15 px`",
        "DrawBody (`Battle.Corpses`, `corpse[1] == 2`)",
    )
    w, h, _, _ = eff_entry(0, 0x03)
    add_pool_row(
        "Пятно крови", 0, 0x03, "0 (9727, не меняется)", 0,
        -(w / 2.0) if parsed.corpse_blood_centered_float else -(w >> 1),
        -(h / 2.0) if parsed.corpse_blood_centered_float else -(h >> 1),
        "`X - W/2f`, `Y - H/2f`",
        "Игнорирует `FX[+11]` (0); чётные 40×30 → `Δ = 0`",
        "DrawBody (`Battle.Corpses`, `corpse[1] != 2`)",
    )

    # 6. Arrows (ARMY__00 0x02)
    w, h, _, _ = eff_entry(0, 0x02)
    z_arrow = 16
    pdy_arrow = -(h / 2.0) - z_arrow + parsed.arrow_y_shift
    add_pool_row(
        "Стрелы (`Arrows`)", 0, 0x02,
        "0 на старте/финише, дуга `D6E6`: `0..~16..40` px (пример `Z=16`)", z_arrow,
        -(w / 2.0), pdy_arrow,
        f"`X - W/2f`, `Y - H/2f - u16(+10)/256f {parsed.arrow_y_shift:+d}`" if parsed.arrow_y_shift else "`X - W/2f`, `Y - H/2f - u16(+10)/256f`",
        "Лишний сдвиг `-16 px` + дробь `-FX[+10]/256` (`< 1 px`); `9467` уже прибавляет смещение ствола `DAT[+60]` к `X/Y`",
        "DrawBody (`Battle.Arrows` → `DrawEffectSprite`)",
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
        pdy = -(h / 2.0) - z_val + parsed.stone_y_shift
        add_pool_row(
            label, 0, etype, z_desc, z_val, -(w / 2.0), pdy,
            f"`X - W/2f`, `Y - H/2f - u16(+10)/256f {parsed.stone_y_shift:+d}`" if parsed.stone_y_shift else "`X - W/2f`, `Y - H/2f - u16(+10)/256f`",
            f"Лишний сдвиг `{parsed.stone_y_shift:+d} px` поверх `FX[+11]` (+ дробь `-FX[+10]/256`)",
            "DrawBody (`Battle.Stones` → `DrawEffectSprite`)",
        )

    # 8. Flames (ARMY__00 0x13, 0x14, 0x15)
    flame_specs = [
        (0x13, "Пламя малое", "5 (юнит/лес) или `5 + rise` (здание, до ~50)", 5, parsed.flame_shifts[0]),
        (0x14, "Пламя среднее", "`+10` от малого: 15 (юнит/лес) или `15 + rise`", 15, parsed.flame_shifts[1]),
        (0x15, "Пламя большое", "`+20` от малого: 25 (юнит/лес) или `25 + rise`", 25, parsed.flame_shifts[2]),
    ]
    for etype, label, z_desc, z_val, shift in flame_specs:
        w, h, _, _ = eff_entry(0, etype)
        pdy = -(h / 2.0) - z_val + shift
        add_pool_row(
            label, 0, etype, z_desc, z_val, -(w / 2.0), pdy,
            f"`X - W/2f`, `Y - H/2f - u16(+10)/256f {shift:+d}`" if shift else "`X - W/2f`, `Y - H/2f - u16(+10)/256f`",
            f"Лишний сдвиг `{shift:+d} px` поверх `FX[+11]` (оригинал уже хранит высоту пламени 5/15/25+rise в `FX[+11]`!)",
            "DrawBody (`Battle.Stones` flames → `DrawEffectSprite`)",
        )

    # 9. Fragments (ARMY__00 0x09) & Rocks (ARMY__00 0x18)
    w, h, _, _ = eff_entry(0, 0x09)
    add_pool_row(
        "Обломки/доски (`Fragments`)", 0, 0x09, "дуга `D6E6`: `0..~25` px (0 на земле)", 12,
        -(w / 2.0), -(h / 2.0) - 12 + parsed.fragment_y_shift,
        "`X - W/2f`, `Y - H/2f - u16(+10)/256f`",
        "Совпадает по центру; субпиксельная дробь `-FX[+10]/256` (`< 1 px`)",
        "DrawBody (`Battle.Fragments` → `DrawEffectSprite`)",
    )
    w, h, _, _ = eff_entry(0, 0x18)
    rx, ry = parsed.rock_offset if parsed.rock_offset else (w >> 1, h >> 1)
    add_pool_row(
        "Камни камнепада (`Rocks`)", 0, 0x18, "дуга `D6E6` + 3 отскока (`0..~40` px)", 16,
        -float(rx), -float(ry) - 16,
        f"`X - {rx}`, `Y - {ry} - u16(+10)/256f`",
        "Совпадает по центру (`16/2 = 8`); субпиксельная дробь `-FX[+10]/256` (`< 1 px`)",
        "DrawBody (`Battle.Rocks`)",
    )

    # 10. Jug remains (ARMY__03 0x07), Dragon FX (ARMY__03 0x10..0x13), MageFlashes (ARMY__03 0x00)
    w, h, _, _ = eff_entry(3, 0x07)
    jx, jy = parsed.jug_remains_offset if parsed.jug_remains_offset else (w >> 1, h >> 1)
    add_pool_row(
        "Остатки разбитого кувшина", 3, 0x07, "0 (9727)", 0, -float(jx), -float(jy),
        f"`X - {jx}`, `Y - {jy}`",
        "Игнорирует `FX[+11]` (всегда 0); `Δ = 0`",
        "DrawBody (`Battle.Stones`, `army 3 type 7`)",
    )
    for etype, label, z_desc, z_val, has_z in (
        (0x10, "Огонь дракона", "0 (9727)", 0, False),
        (0x11, "Падение дракона", "0 (9727)", 0, False),
        (0x12, "Осколки огня дракона", "дуга `D6E6`: `0..~30` px (пример `Z=12`)", 12, True),
        (0x13, "Анимация дракона", "0 (9727)", 0, False),
    ):
        w, h, _, _ = eff_entry(3, etype)
        pdx = -(w / 2.0) if parsed.dragon_fx_centered_float else -(w >> 1)
        pdy = (-(h / 2.0) if parsed.dragon_fx_centered_float else -(h >> 1)) - (z_val if (has_z and parsed.dragon_fx_0x12_u16_div_256) else 0)
        z_note = (
            "Нечётные W/H: float `/2f` против `>> 1` → `-0.5 px`"
            if (w % 2 or h % 2)
            else ("Субпиксельная дробь `-FX[+10]/256`" if has_z else "Игнорирует `FX[+11]` (всегда 0); `Δ = 0`")
        )
        add_pool_row(
            label, 3, etype, z_desc, z_val, pdx, pdy,
            "`X - W/2f`, `Y - H/2f`" + (" `- u16(+10)/256f`" if has_z else ""),
            z_note,
            "DrawBody (`Battle.PoolEffects(3, 0x10..0x13)`)",
        )

    w, h, _, _ = eff_entry(3, 0x00)
    fx_x, fx_y = parsed.mage_flash_offset if parsed.mage_flash_offset else (w >> 1, h >> 1)
    add_pool_row(
        "Вспышка/разряд мага (`MageFlashes`)", 3, 0x00, "0 (9727, не меняется)", 0,
        -float(fx_x), -float(fx_y),
        f"`X - {fx_x}`, `Y - {fx_y}`",
        f"Жёсткий сдвиг `Y - {fx_y}` вместо `Y - {h >> 1} - FX[+11]` → `{-(fx_y - (h >> 1)):+d} px`",
        "DrawBody (`Battle.MageFlashes`)",
    )

    # 11. PoolRuins (ARMY__02 0x21..0x28 & ARMY__01 0x16..0x1A) — representative distinct sizes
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
        if parsed.pool_ruins_uses_footprint_bottom:
            pdy = -(h - (fp_h * 16 + 16))
            pform = f"`X - W/2f`, `Y - (H - (DAT[4]*16 + 16))` (`DAT[4]={fp_h}`)"
        else:
            pdy = -(h >> 1)
            pform = "`OriginalEffectAnchor`"
        dy = pdy - (-(h >> 1))
        note = "Совпадает случайно (`H - (DAT[4]*16+16) == H>>1`)" if dy == 0 else f"Здания уже на `1D3A4`, а руины ещё на `StructureBottom` → скачок `{dy:+.0f} px` при обрушении!"
        add_pool_row(
            label, army, etype, "0 (9727, не меняется)", 0,
            -(w / 2.0) if parsed.pool_ruins_uses_footprint_bottom else -(w >> 1),
            pdy, pform, note, "DrawBody (`Battle.PoolRuins`, `Battle.Ruins`)",
        )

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
            port_formula="`X - W/2f`, `Y - H/2f`" if parsed.pits_centered_float else "`OriginalAnchor`",
            delta_x=0.0,
            delta_y_at_typical_z=0.0,
            z_subpixel_note="Точное совпадение (чётные 64×64, `OBE[+0C] = 0`)",
            draw_site="DrawBody (`Battle.Pits`)",
        )
    )

    # 13. Synthetic Battle.Effects (adapter lines/circles)
    rows.append(
        EffectAnchorRow(
            group="Синтетические эффекты порта (`Battle.Effects`, адаптер)",
            source_kind="адаптер (не пул `FX`)",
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
            z_subpixel_note="Наследие «от ног» (`-16 px`), привязано к `actor.Position`",
            draw_site="DrawBody (`Battle.Effects`)",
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

    fx_shifted = [e for e in effect_rows if e.delta_x != 0 or e.delta_y_at_typical_z != 0]
    fx_exact = [e for e in effect_rows if e.delta_x == 0 and e.delta_y_at_typical_z == 0]

    actor_formula_str = (
        "`left = X - (W >> 1)`, `top = Y - OBE[+0C] - (H >> 1)` (`OriginalAnchor`, `DrawActor`)"
        if (parsed.draw_actor_uses_original_anchor and parsed.original_anchor_uses_shift_half and parsed.original_anchor_subtracts_z0c)
        else "УСТАРЕВШАЯ ФОРМУЛА (см. таблицу ниже)"
    )

    lines: list[str] = [
        "# Аудит якорей рисования: порт против оригинала (G5 / G35)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/sprite_anchor_audit.py --write`.",
        "Формулы порта извлекаются **напрямую из кода** [SkirmishMain.cs](../scripts/SkirmishMain.cs) (`OriginalAnchor`, `DrawActor`, `DrawBody`, `DrawFlag`, `DrawEffectSprite`) и [OriginalFootsteps.cs](../scripts/OriginalFootsteps.cs) (`Anchor`). "
        "Эталон: [OriginalSpriteRenderer.cs](../scripts/OriginalSpriteRenderer.cs), [sprite-renderer.md](sprite-renderer.md), `NORWIND.LE1.asm` (`1D227..1D5C6`), [templates.json](../assets/imported/templates.json), 7-байтовые таблицы типов эффектов [original_effect_types.json](../data/original_effect_types.json) (`ARMY__00..03.DAT`) и 12 сценариев импортированных карт.",
        "",
        "## 1. Итог после перевода объектов на `1D3A4` (PR #940, G35)",
        "",
        f"- **Объекты (`DrawActor` → `OriginalAnchor`):** `{actor_formula_str}`.",
        f"  - Проверено пар `(армия, шаблон)` в сценариях 12 карт: **{len(rows)}** (видимых: **{len(visible)}**, скрытых `DAT[40] & 80000h`: {len(rows) - len(visible)}).",
        f"  - Видимых объектов с расхождением (`ΔX ≠ 0` или `ΔY ≠ 0`): **{len(shifted)}** из {len(visible)} (**все {len(exact)}/{len(visible)} совпадают с `1D3A4`, `Δ = 0`**; в том числе ворота `ARMY__02:14` и `ARMY__01:11`, птицы/вороны с `OBE[+0C]`, здания, декорации `ARMY__03` и дракон).",
        f"  - Видимых шаблонов с ненулевым `OBE[+0C]` (`Z`) в стартовых сценариях: **{len(nonzero_z)}**"
        + (
            " ("
            + ", ".join(f"`{r.template_file}:{r.template_index}` Z={list(r.nonzero_z_values)}" for r in nonzero_z)
            + ")"
            if nonzero_z
            else ""
        )
        + " — теперь `OriginalAnchor` вычитает `actor.Record[0x0c]` для всех объектов.",
        f"- **Эффекты в `DrawBody` и `DrawFlag` (входные данные для следующего среза Claude):** разобрано **{len(effect_rows)}** строк (типов пула эффектов, ям и адаптеров).",
        f"  - С расхождением от `1D3A4` (`ΔX ≠ 0` или `ΔY ≠ 0` при типичном `FX[+11]`): **{len(fx_shifted)}**.",
        f"  - С точным совпадением (`Δ = 0` при целых `Z`): **{len(fx_exact)}**.",
        "",
        "## 2. Ключевой вывод по полям DAT/SPR и `FX[+11]` (доказательство из x86)",
        "",
        "- **Объекты (`LE:1 1D4EA..1D52D`, `1D3A4`):** `left = (X - camX) - (W >> 1)`, `top = (Y - camY) - OBE[+0C] - (H >> 1)`, где `W = DAT[+01]`, `H = DAT[+02]`. Отдельного поля anchor offset в `DAT`/`SPR` нет; `DAT[+03/+04]` в `1D3A4` не читаются.",
        "- **Эффекты пула (`LE:1 1D403..1D428` в `1D3A4` и `1D59C..1D5C6` в `1D53F`):**",
        "  - `X = dword [FX + 07h]`, `Y = dword [FX + 0Ch]`, `Z = byte [FX + 11h]` (целый старший байт 8.8-высоты `+10h..+11h`);",
        "  - `W = byte [EFF_TYPE + 00h]`, `H = byte [EFF_TYPE + 01h]` из 7-байтовой таблицы типов эффектов в `ARMY__0n.DAT`;",
        "  - `left = (X - camX) - (W >> 1)`, `top = (Y - camY) - (H >> 1) - FX[+11h]`.",
        "- **Как задаётся `FX[+11]` в оригинале:** `9727` (`LE:1 9772`) всегда обнуляет `FX[+11] = 0` до вызова `AH=0`. Далее:",
        "  - **Летящие снаряды и осколки (`0x02, 0x08, 0x09, 0x11, 0x18, 0x1D`, `ARMY__03:0x12`, искры флагов):** стартуют с `0` (смещение ствола `DAT[+60]` уже добавлено к `X/Y` в `9467`/`CAC4`), затем `D6E6` ведёт параболу в `u16(+10h)` (`0 → пик → 0`).",
        "  - **Взрыв катапульты (`ARMY__00:0x0A`, 128×128):** `WRK 099C` (`OriginalCatapultRules.Explode`) явно ставит `FX[+11] = 0x20` (`32 px`).",
        "  - **Пламя (`ARMY__00:0x13/0x14/0x15`):** `WRK 0D01` (`OriginalBurnRules.Ignite`) ставит `FX[+11] = 5` (плюс `rise` на здании), рост `0x13 → 0x14 → 0x15` добавляет `+10` / `+20` (`5 / 15 / 25` + `rise`) — поэтому ручные сдвиги порта `-8 / -19 / -34` удваивают подъём!",
        "  - **Пыль постройки ворот (`ARMY__02:0x07`, `ARMY__01:0x0A`, 7×70):** `WRK 16F4` / `1163` явно ставит `FX[+11] = 0x18` (`24 px`)! Из-за того, что `DrawBody` игнорирует `FX[+11]` и рисует по `H - 16 = 54`, реальная ошибка при `Z = 24` составляет **`+5 px`** (`-54` против `-(35+24) = -59`), а не `-19 px`!",
        "  - **Руины (`Battle.Ruins` / `Battle.PoolRuins`):** `FX[+11] = 0`, но порт всё ещё рисует их через `StructureBottom` (`DAT[4]*16 + 16`), тогда как сами здания уже переведены на `OriginalAnchor` — при разрушении заборы (`+1 px`), конюшни/церкви (`+1 px`) и мельницы (`+4 px`) подпрыгивают вниз.",
        "",
        "## 3. Эффекты в `DrawBody` и `DrawFlag`: `W×H` (7-байтовая таблица `DAT`), `FX[+11]` и сдвиг порта",
        "",
        "Знак разницы: `Δ = координата_порта − координата_оригинала` при типичном `FX[+11]` (отрицательный `ΔY` — порт рисует **выше** оригинала).",
        "",
        "| Эффект | Тип пула / объекта | `W×H` (`DAT`) | `mode` | WRK | Типичный `FX[+11]` | Формула порта (из кода) | `ΔX` | `ΔY` (при тип. `Z`) | Место в `SkirmishMain.cs` | Пояснение |",
        "| --- | --- | --- | ---: | --- | --- | --- | ---: | ---: | --- | --- |",
    ]
    for e in effect_rows:
        wh = f"{e.width}×{e.height}" if e.width or e.height else "—"
        mode_s = str(e.mode) if e.mode is not None else "—"
        lines.append(
            f"| {e.group} | `{e.source_kind}` | {wh} | {mode_s} | `{e.wrk_entry}` | {e.typical_fx11} | "
            f"{e.port_formula} | {_fmt_delta(e.delta_x)} | {_fmt_delta(e.delta_y_at_typical_z)} | {e.draw_site} | {e.z_subpixel_note} |"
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
            "Следующий срез — перевести эффекты в `DrawBody` и `DrawFlag` на единую целочисленную формулу `1D3A4` (как уже сделано для объектов через `OriginalAnchor` в PR #940):",
            "",
            "| Шаг | Файл | Метод | Точное изменение | Чем проверить |",
            "|---:|---|---|---|---|",
            "| 1 | `scripts/SkirmishMain.cs` | добавить `OriginalEffectAnchor(ReadOnlySpan<byte> fx, int width, int height)` | Вернуть `new Vector2((int)BinaryPrimitives.ReadUInt32LittleEndian(fx[7..]) - (width >> 1), (int)BinaryPrimitives.ReadUInt32LittleEndian(fx[0xc..]) - fx[0x11] - (height >> 1))` (точно как `LE:1 1D403..1D428` и `OriginalFootsteps.Anchor`, целый `FX[+11]` без деления `u16(+10)/256f` и без ручных сдвигов). | `python3 tools/sprite_anchor_audit.py --check` (после пересборки отчёта `--write`) |",
            "| 2 | `scripts/SkirmishMain.cs` | `DrawBody` (`Battle.Arrows`, `Battle.Stones`, `Battle.Fragments`, `Battle.Rocks`, `DrawEffectSprite`) | Убрать сдвиги `- new Vector2(0, 16)` (стрелы, камни, взрывы, дым, огн. снаряд, шлейф, болт) и `- {8, 19, 34}` (пламя `0x13/0x14/0x15` — его высота `5/15/25+rise` уже в `FX[+11]`), заменить вычисление `at` и `DrawEffectSprite` на `OriginalEffectAnchor(fx, f.Width, f.Height)`. | `dotnet run --project tests/Northwind.Tests.csproj -- effects-shot`; `dotnet run --project tests/Northwind.Tests.csproj -- rock-shot`; `dotnet run --project tests/Northwind.Tests.csproj -- building-effect-services` |",
            "| 3 | `scripts/SkirmishMain.cs` | `DrawBody` (`Battle.PoolEffects(2, 0x1a, 7)`, `Battle.Corpses`, `Battle.MageFlashes`, `Battle.Sparks`, остатки кувшина `3:7`, эффекты дракона `3:10..13`) | Заменить `dustFrame.Height - 16`, `spriteSize.Y - 16`, `new Vector2(36, 52)` и float `size / 2` (нечётные 171×157, 115×165, 7×70) на `OriginalEffectAnchor(fx, f.Width, f.Height)` — это одновременно исправит `FX[+11]=24` пыли ворот (`+5 px`), пыль груза (`-15 px`), трупы (`-15 px`) и вспышку мага (`-16 px`). | `dotnet run --project tests/Northwind.Tests.csproj -- mage-shot`; `dotnet run --project tests/Northwind.Tests.csproj -- scenery-shot` |",
            "| 4 | `scripts/SkirmishMain.cs` | `DrawBody` (`Battle.Ruins`, `Battle.PoolRuins`) и `DrawFlag` | В `Battle.PoolRuins` заменить `StructureFootprintHeight * 16 + 16` на `OriginalEffectAnchor(ruin, frame.Width, frame.Height)` (и в `Battle.Ruins` заменить `StructureBottom(template)` на `(ruin.Width >> 1, ruin.Height >> 1)`), чтобы убрать скачок заборов (`+1`), конюшен/церквей (`+1`) и мельниц (`+4`); в `DrawFlag` заменить `size / 2` на `OriginalEffectAnchor(flag, f.Width, f.Height)` (убирает `-0.5 px` для флага `49×49`). | `dotnet run --project tests/Northwind.Tests.csproj -- collapse-shot`; `dotnet run --project tests/Northwind.Tests.csproj -- flag-shot` |",
            "| 5 | `scripts/SkirmishMain.cs` | `DrawBody` (`Battle.Pits`, `Battle.Effects`) | Для `Battle.Pits` вычитать `(pitFrame.Width >> 1, pitFrame.Height >> 1) + (0, pit[0x0c])`; для адаптерного `Battle.Effects` убрать сдвиг `- new Vector2(0, 16)` (или удалить после полной замены пулом эффектов). После всех правок пересобрать `python3 tools/sprite_anchor_audit.py --write` и убедиться, что таблица эффектов показывает `Δ = 0`. | `python3 tools/sprite_anchor_audit.py --write && python3 -m unittest tests/test_sprite_anchor_audit.py -v` |",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit sprite anchor differences between SkirmishMain and OriginalSpriteRenderer (G5/G35).")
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
        fx_shifted = sum(1 for e in effect_rows if e.delta_x != 0 or e.delta_y_at_typical_z != 0)
        print(f"OK: {REPORT_PATH.relative_to(ROOT)} is up to date ({len(visible)} visible templates, {shifted} shifted; {len(effect_rows)} effect rows, {fx_shifted} shifted)")
        return 0
    if args.write:
        REPORT_PATH.write_text(report, encoding="utf-8")
        print(f"Wrote {REPORT_PATH.relative_to(ROOT)} ({len(rows)} templates, {len(effect_rows)} effect rows)")
    else:
        print(report, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
