#!/usr/bin/env python3
"""G156: Frame catalog for remake upscaling (units, buildings, effects, terrain).

Decodes every gameplay frame across ARMY__00..05.SPR (matched against ARMY__00..05.DAT
templates and effect tables) and every 32x32 terrain tile across MAPSEG*.SEG.

Strictly EXCLUDES already-upscaled UI sprites from the work catalog and work summary:
  - Army template portraits (DAT +5, 80x50) and command buttons (DAT +0B, 69x35)
  - Laboratory dialog raw UI frames in ARMY__02.SPR (0x69A..0x6D0)
  - WORK.SPR (hero portraits, resource icons, panel buttons/scrolls) and SCREENS.SCR (panel wood)

Outputs:
  - data/remake_frames.csv   (one row per gameplay frame: resource, frame_index, category,
                              owner, animation, direction, width, height, anchor_x, anchor_y,
                              pixel_sha256, needed_maps_1_3)
  - docs/remake-frames.md    (summary tables of unique frames & pixels overall and for maps 1-3)

Usage:
  NORTHWIND_GAME=/path/to/game python3 tools/remake_frames_audit.py --write
  NORTHWIND_GAME=/path/to/game python3 tools/remake_frames_audit.py --check
  python3 tools/remake_frames_audit.py --check   # offline CSV/doc consistency check
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from import_game import decode_objects, decode_scenario, decode_templates, link_templates
from interface_source import spr_records

CSV_PATH = ROOT / "data" / "remake_frames.csv"
DOC_PATH = ROOT / "docs" / "remake-frames.md"
META_PATH = ROOT / "data" / "remake_frames_meta.json"

CSV_COLUMNS = [
    "resource",
    "frame_index",
    "category",
    "owner",
    "animation",
    "direction",
    "width",
    "height",
    "anchor_x",
    "anchor_y",
    "pixel_sha256",
    "needed_maps_1_3",
]

DIRS_8 = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
DIRS_4 = ["N", "E", "S", "W"]

# Templates that can be built/hired/summoned/dropped during play on Maps 1-3 even if not
# placed at start in SCENA_01..03.SCN (Oleg & AI ARMY__02 economy, Teymur ARMY__01 on maps 1-3,
# ground items dropped by hermits on maps 1-3).
PRODUCIBLE_MAPS_1_3: set[tuple[str, int]] = {
    # ARMY__02: all standard buildable/hireable units & buildings (worker carriers 8/11, pit 19,
    # mine 6, lab 12, catapult 16, arsonist 17, ballista 26)
    *[("ARMY__02.DAT", i) for i in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 26)],
    # ARMY__01: Horde settlement on map 3 + camps on maps 1-2 (swordsman 0, carriers 16/17, gate 11, stable 14)
    *[("ARMY__01.DAT", i) for i in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 20)],
    # ARMY__00: ground items on maps 1-3 (staffs 2..10, lilac crystal 12, manuscripts 16..22, phantom jug 29)
    *[("ARMY__00.DAT", i) for i in (2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 16, 17, 18, 19, 20, 21, 22, 29)],
    # ARMY__05: birds/wolves/bears all on maps 1-3
    *[("ARMY__05.DAT", i) for i in (0, 1, 2, 3, 4)],
}

# Proven effect frame ranges per ARMY__NN.SPR (from DAT effect tables + prepare_skirmish_frames.py + WRK).
# Tuple: (effect_id, first_frame, last_frame_inclusive, label, needed_on_maps_1_3)
EFFECT_RANGES: dict[str, list[tuple[int, int, int, str, bool]]] = {
    "ARMY__00.SPR": [
        (0x10, 0x001, 0x008, "ARMY__00:EFF 0x10 (всплеск/след)", True),
        (0x01, 0x009, 0x010, "ARMY__00:EFF 0x01 (дым/облако)", True),
        (0x17, 0x011, 0x018, "ARMY__00:EFF 0x17 (вспышка 62x62)", True),
        (0x02, 0x019, 0x038, "ARMY__00:EFF 0x02 (стрелы/болты)", True),
        (0x07, 0x039, 0x048, "ARMY__00:EFF 0x07 (воткнутые стрелы)", True),
        (0x12, 0x049, 0x053, "ARMY__00:EFF 0x12 (камни 16x16)", True),
        (0x0B, 0x054, 0x061, "ARMY__00:EFF 0x0B (взрыв малый)", True),
        (0x04, 0x062, 0x071, "ARMY__00:EFF 0x04 (искры удара)", True),
        (0x03, 0x072, 0x07C, "ARMY__00:EFF 0x03 (брызги крови)", True),
        (0x05, 0x07D, 0x084, "ARMY__00:EFF 0x05 (щепки рубки)", True),
        (0x0C, 0x085, 0x096, "ARMY__00:EFF 0x0C (взрыв 128x128)", True),
        (0x0D, 0x097, 0x0A8, "ARMY__00:EFF 0x0D (взрыв огня 128x128)", True),
        (0x0E, 0x0A9, 0x0BA, "ARMY__00:EFF 0x0E (взрыв дыма 128x128)", True),
        (0x08, 0x0BB, 0x0BB, "ARMY__00:EFF 0x08 (камень катапульты)", True),
        (0x0A, 0x0BC, 0x0CD, "ARMY__00:EFF 0x0A (большой взрыв)", True),
        (0x13, 0x0CE, 0x103, "ARMY__00:EFF 0x13 (пламя малое)", True),
        (0x14, 0x104, 0x139, "ARMY__00:EFF 0x14 (пламя среднее)", True),
        (0x15, 0x13A, 0x16F, "ARMY__00:EFF 0x15 (пламя большое)", True),
        (0x16, 0x170, 0x179, "ARMY__00:EFF 0x16 (эффект 62x62)", True),
        (0x09, 0x17A, 0x18B, "ARMY__00:EFF 0x09 (обломки досок)", True),
        (0x18, 0x18C, 0x1A4, "ARMY__00:EFF 0x18 (искры/капли 16x16)", True),
        (0x1E, 0x1C6, 0x1E5, "ARMY__00:EFF 0x1E (красная молния)", False),
        (0x1F, 0x1E6, 0x205, "ARMY__00:EFF 0x1F (зелёная молния)", False),
        (0x20, 0x206, 0x225, "ARMY__00:EFF 0x20 (голубая молния)", False),
        (0x1D, 0x226, 0x235, "ARMY__00:EFF 0x1D (телепорт/вспышка 62x62)", True),
    ],
    "ARMY__01.SPR": [
        (0x01, 0x221, 0x239, "ARMY__01:EFF 0x01 (тела Орды)", True),
        (0x09, 0x532, 0x541, "ARMY__01:EFF 0x09 (тело всадника Орды)", True),
        (0x0A, 0x60E, 0x60E, "ARMY__01:EFF 0x0A (пыль ворот Орды)", True),
        (0x1B, 0x80B, 0x84A, "ARMY__01:EFF 0x1B (пыль груза Орды)", True),
        (0x1C, 0x84B, 0x89A, "ARMY__01:EFF 0x1C (эффект рабочего Орды)", True),
        (0x1D, 0x89B, 0x8EA, "ARMY__01:EFF 0x1D (флаги зданий Орды)", True),
        (0x1E, 0x8EB, 0x8F4, "ARMY__01:EFF 0x1E (искры флага Орды)", True),
    ],
    "ARMY__02.SPR": [
        (0x01, 0x235, 0x24D, "ARMY__02:EFF 0x01 (тела воинов)", True),
        (0x1A, 0x608, 0x647, "ARMY__02:EFF 0x1A (пыль брошенного груза)", True),
        (0x07, 0x663, 0x663, "ARMY__02:EFF 0x07 (пыль ворот)", True),
        (0x09, 0x7CD, 0x7F1, "ARMY__02:EFF 0x09 (обломки катапульты)", True),
        (0x17, 0x7F2, 0x7FB, "ARMY__02:EFF 0x17 (искры/дым 32x32)", True),
        (0x18, 0x7FC, 0x805, "ARMY__02:EFF 0x18 (искры/дым 32x32)", True),
        (0x16, 0x806, 0x819, "ARMY__02:EFF 0x16 (взрыв/пыль 128x128)", True),
        (0x1C, 0x81A, 0x869, "ARMY__02:EFF 0x1C (флаги зданий)", True),
        (0x1D, 0x86A, 0x873, "ARMY__02:EFF 0x1D (искры флага)", True),
        (0x20, 0xA25, 0xA34, "ARMY__02:EFF 0x20 (тело всадника)", True),
        (0x26, 0xA8D, 0xADC, "ARMY__02:EFF 0x26 (эффект рабочего)", True),
    ],
    "ARMY__03.SPR": [
        (0x00, 0x0F0, 0x10F, "ARMY__03:EFF 0x00 (заряд мага)", True),
        (0x07, 0x11B, 0x11B, "ARMY__03:EFF 0x07 (осколки кувшина)", True),
        (0x0F, 0x29D, 0x2AC, "ARMY__03:EFF 0x0F (останки ворона)", False),
        (0x12, 0x2AD, 0x2BB, "ARMY__03:EFF 0x12 (осколки Дракона)", False),
        (0x10, 0x32B, 0x33E, "ARMY__03:EFF 0x10 (пламя Дракона)", False),
        (0x13, 0x33F, 0x3A2, "ARMY__03:EFF 0x13 (эффект Дракона)", False),
        (0x11, 0x3A3, 0x3BC, "ARMY__03:EFF 0x11 (падение Дракона)", False),
    ],
    "ARMY__04.SPR": [
        (0x00, 0x001, 0x023, "ARMY__04:EFF 0x00 (извержение 128x128)", False),
        (0x01, 0x024, 0x037, "ARMY__04:EFF 0x01 (лава/камни 75x75)", False),
        (0x02, 0x038, 0x057, "ARMY__04:EFF 0x02 (искры вулкана 32x32)", False),
    ],
    "ARMY__05.SPR": [
        (0x00, 0x0D4, 0x0E3, "ARMY__05:EFF 0x00 (останки птицы)", True),
    ],
}


def resolve_game_dir(arg: str | None = None) -> Path | None:
    val = arg or os.environ.get("NORTHWIND_GAME")
    if not val:
        return None
    p = Path(val)
    if not (p / "NORWIND.EXE").is_file():
        raise FileNotFoundError(f"NORWIND.EXE not found under {p}")
    return p


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def decode_rle_bytes(rec: bytes) -> bytes:
    """Decode SPR RLE record into signed-index bytes: 2 bytes per pixel (0..255 or -1 -> 0xFF,0x00)
    or compact canonical representation (1 byte alpha + 1 byte palette index) for hashing."""
    out = bytearray()
    i = 0
    n = len(rec)
    while i < n:
        tok = rec[i]
        i += 1
        cnt = tok & 127
        if tok & 128:
            if i + cnt > n:
                raise ValueError("Truncated SPR literal run")
            for b in rec[i : i + cnt]:
                out.append(1)
                out.append(b)
            i += cnt
        else:
            out.extend(b"\x00\x00" * cnt)
    return bytes(out)


def pixel_hash(width: int, height: int, canonical_pixels: bytes) -> str:
    h = hashlib.sha256()
    h.update(f"{width}x{height}:".encode("ascii"))
    h.update(canonical_pixels)
    return h.hexdigest()


def parse_effect_table(dat: bytes, tbl: dict[str, Any]) -> dict[int, tuple[int, int]]:
    tb = struct.unpack_from("<H", dat, 0)[0]
    eff_start = 2 + tb
    min_str = min(t["name_offset"] for t in tbl["templates"])
    for t in tbl["templates"]:
        for c in t["commands"]:
            if c.get("tooltip_offset"):
                min_str = min(min_str, c["tooltip_offset"])
    out: dict[int, tuple[int, int]] = {}
    for k in range((min_str - eff_start) // 7):
        w, h, _hnd, _flg = struct.unpack_from("<BBIB", dat, eff_start + k * 7)
        out[k] = (w, h)
    return out


def collect_scenario_maps_1_3_templates(game: Path, tables: dict[str, dict[str, Any]]) -> set[tuple[str, int]]:
    used: set[tuple[str, int]] = set(PRODUCIBLE_MAPS_1_3)
    for m in (1, 2, 3):
        sp = game / f"SCENA_{m:02d}.SCN"
        sc = decode_scenario(sp.read_bytes())
        for sl in sc["slots"]:
            objs = decode_objects((game / sl["object_file"]).read_bytes())
            link_templates(objs, tables, sc["army_files"])
            for o in objs:
                used.add((o["template_file"], int(o["template_index"])))
    return used


def is_building_template(army_file: str, idx: int, raw: bytes) -> bool:
    if army_file == "ARMY__01.DAT":
        return idx in (2, 3, 4, 6, 8, 9, 10, 11, 13, 14, 18, 21)
    if army_file == "ARMY__02.DAT":
        return idx in (2, 3, 4, 5, 6, 7, 9, 12, 13, 14, 15, 19, 22, 23, 24, 25)
    if army_file == "ARMY__03.DAT":
        return idx in (1, 2, 4, 5, 6, 7, 9, 10, 11, 12, 24, 25, 26, 28, 29, 30, 31, 33, 34, 35, 36)
    if army_file == "ARMY__00.DAT":
        return True  # camps, ground items, switches, exits
    if army_file == "ARMY__04.DAT":
        return True
    if army_file == "ARMY__05.DAT":
        return idx == 1  # bird generator
    return False


def catalog_army_spr(
    game: Path,
    army_num: int,
    tables: dict[str, dict[str, Any]],
    m13_templates: set[tuple[str, int]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    dat_name = f"ARMY__{army_num:02d}.DAT"
    spr_name = f"ARMY__{army_num:02d}.SPR"
    dat = (game / dat_name).read_bytes()
    spr = (game / spr_name).read_bytes()
    tbl = tables[dat_name]
    recs = spr_records(spr)
    eff_dims = parse_effect_table(dat, tbl)

    # 1. Identify excluded UI frames inside this SPR (already upscaled portraits/buttons/lab UI)
    excluded_ui: dict[int, str] = {}
    if army_num != 0 and army_num != 4:
        for t in tbl["templates"]:
            raw = bytes.fromhex(t["raw_record_hex"])
            port = struct.unpack_from("<H", raw, 5)[0]
            if port < len(recs):
                # Verify portrait area is 80x50 = 4000 (not an actual 32x32 game frame like ARMY__00/04)
                px = decode_rle_bytes(recs[port])
                if len(px) // 2 == 80 * 50:
                    excluded_ui[port] = "portrait_80x50"
            for c in t["commands"]:
                btn = c["icon_frame"]
                if btn and btn < len(recs):
                    px = decode_rle_bytes(recs[btn])
                    if len(px) // 2 == 69 * 35:
                        excluded_ui[btn] = "button_69x35"
    # Any additional 80x50 portraits or 69x35 buttons (e.g., unused command slots or extra hero/hermit portraits)
    for idx, rec in enumerate(recs):
        if army_num == 2 and 0x69A <= idx <= 0x6D0:
            excluded_ui[idx] = "lab_dialog_raw"
            continue
        if idx in excluded_ui:
            continue
        px = decode_rle_bytes(rec)
        area = len(px) // 2
        if army_num in (1, 2, 3, 5) and area == 80 * 50:
            excluded_ui[idx] = "portrait_80x50"
        elif army_num in (1, 2, 3, 5) and area == 69 * 35:
            excluded_ui[idx] = "button_69x35"

    # 2. Assign frames from templates and effects
    assigned: dict[int, dict[str, Any]] = {}

    def claim(
        fidx: int,
        category: str,
        owner: str,
        anim: str,
        direction: str,
        w: int,
        h: int,
        needed_m13: bool,
    ) -> None:
        if fidx < 0 or fidx >= len(recs) or fidx in excluded_ui:
            return
        if fidx in assigned:
            # Merge maps 1-3 flag if a shared frame (e.g. Knight/Leader or Mage/Rufin) is needed on maps 1-3
            if needed_m13:
                assigned[fidx]["needed_maps_1_3"] = True
            return
        px = decode_rle_bytes(recs[fidx])
        if len(px) // 2 != w * h:
            return
        assigned[fidx] = {
            "resource": spr_name,
            "frame_index": fidx,
            "category": category,
            "owner": owner,
            "animation": anim,
            "direction": direction,
            "width": w,
            "height": h,
            "anchor_x": w >> 1,
            "anchor_y": h >> 1,
            "pixel_sha256": pixel_hash(w, h, px),
            "needed_maps_1_3": needed_m13,
        }

    # 2a. Explicit effect ranges first (prevents template scans from colliding with adjacent effect blocks)
    for eff_id, first, last, label, needed_m13 in EFFECT_RANGES.get(spr_name, []):
        w, h = eff_dims.get(eff_id, (0, 0))
        if not (w and h):
            continue
        for fidx in range(first, last + 1):
            anim = ""
            direction = ""
            if spr_name == "ARMY__03.SPR" and eff_id == 0x00:
                direction = DIRS_8[(fidx - first) // 4]
                anim = "projectile"
            elif spr_name in ("ARMY__01.SPR", "ARMY__02.SPR") and label.endswith("флаги зданий Орды)") or label.endswith("флаги зданий)"):
                anim = "flag"
            elif spr_name in ("ARMY__01.SPR", "ARMY__02.SPR") and "тела" in label or "тело" in label:
                anim = "corpse"
            elif spr_name in ("ARMY__03.SPR", "ARMY__05.SPR") and "останки" in label:
                direction = DIRS_4[(fidx - first) // 4]
                anim = "corpse"
            claim(fidx, "effect", label, anim, direction, w, h, needed_m13)

    # 2b. Template frames (units & buildings)
    templates = tbl["templates"]
    sorted_bases = sorted({struct.unpack_from("<H", bytes.fromhex(t["raw_record_hex"]), 0x48)[0] for t in templates})

    for t in templates:
        ti = int(t["template_index"])
        raw = bytes.fromhex(t["raw_record_hex"])
        w, h = int(t["width"]), int(t["height"])
        base = struct.unpack_from("<H", raw, 0x48)[0]
        a4a, a4b = raw[0x4A], raw[0x4B]
        d4f = list(raw[0x4F:0x53])
        v78 = raw[0x78]
        owner = f"{dat_name}:{ti} {t['name']}"
        needed = (dat_name, ti) in m13_templates
        bldg = is_building_template(dat_name, ti, raw)
        cat = "building" if bldg else "unit"

        if not bldg:
            # Standard unit animations: walk (8 dirs x 4A), attack (8 dirs x 4B), death (4 dirs x sum(4F..52)), vanish (78)
            if dat_name == "ARMY__01.DAT" and ti == 20:
                for fidx in range(0x907, 0x912):
                    claim(fidx, "unit", owner, "idle", "", w, h, needed)
            elif dat_name == "ARMY__03.DAT" and ti == 27:
                for fidx in range(0x2BD, 0x32B):
                    anim = "hide" if fidx == 0x2BD else "rise" if fidx < 0x2E5 else "breathe" if fidx < 0x32A else "dying"
                    claim(fidx, "unit", owner, anim, "", w, h, needed)
            elif dat_name == "ARMY__05.DAT" and ti in (2, 3, 4):
                claim(base, "unit", owner, "idle", "", w, h, needed)
            else:
                if a4a > 0:
                    for d in range(8):
                        for k in range(a4a):
                            claim(base + d * a4a + k, "unit", owner, "walk", DIRS_8[d], w, h, needed)
                if a4b > 0:
                    atk_base = base + 8 * a4a
                    for d in range(8):
                        for k in range(a4b):
                            claim(atk_base + d * a4b + k, "unit", owner, "attack", DIRS_8[d], w, h, needed)
                d_sum = sum(d4f)
                if d_sum > 0 and max(d4f) < 100:
                    d_base = base + 8 * (a4a + a4b)
                    # A4DF layout: 4 hit kinds, each 4 directions x DAT[4F+kind]
                    cur = d_base
                    for kind_cnt in d4f:
                        for d in range(4):
                            for k in range(kind_cnt):
                                claim(cur, "unit", owner, "death", DIRS_4[d], w, h, needed)
                                cur += 1
                    if v78 > 0 and dat_name in ("ARMY__03.DAT", "ARMY__05.DAT"):
                        for k in range(v78):
                            claim(cur + k, "unit", owner, "vanish", "", w, h, needed)
                # Ensure base frame itself is claimed
                claim(base, "unit", owner, "idle", "", w, h, needed)
        else:
            # Buildings, scenery, items, traps
            if dat_name == "ARMY__00.DAT":
                if 2 <= ti <= 10:
                    span = range(base, base + 4)
                    anim = "item_spin"
                elif 11 <= ti <= 13:
                    span = range(base, base + 6)
                    anim = "item_spin"
                elif ti in (14, 28):
                    span = range(0x1BB, 0x1C0)
                    anim = "item_spin"
                elif ti == 15:
                    span = range(0x1C0, 0x1C5)
                    anim = "item_spin"
                elif ti in (25, 26, 27):
                    span = range(base, base + 8)
                    anim = "item_spin"
                else:
                    span = [base]
                    anim = "idle"
                for fidx in span:
                    claim(fidx, "building", owner, anim, "", w, h, needed)
            elif dat_name == "ARMY__02.DAT" and ti == 19:
                for fidx in range(0x874, 0x8A4):
                    claim(fidx, "building", owner, "pit", "", w, h, needed)
            elif dat_name == "ARMY__02.DAT" and ti == 5:
                for fidx in range(base, base + 10 * (2 * a4a + a4b)):
                    claim(fidx, "building", owner, "fence", "", w, h, needed)
            elif dat_name == "ARMY__02.DAT" and ti == 25:
                for fidx in range(base, base + 21):
                    claim(fidx, "building", owner, "fence", "", w, h, needed)
            elif dat_name == "ARMY__01.DAT" and ti == 8:
                for fidx in range(base, base + 10 * (2 * a4a + a4b)):
                    claim(fidx, "building", owner, "fence", "", w, h, needed)
            elif (dat_name == "ARMY__01.DAT" and ti == 9) or (dat_name == "ARMY__02.DAT" and ti == 7):
                for fidx in range(base, base + 7 * (2 * a4a + a4b)):
                    claim(fidx, "building", owner, "bridge", "", w, h, needed)
            elif (dat_name == "ARMY__01.DAT" and ti == 11) or (dat_name == "ARMY__02.DAT" and ti == 14):
                for fidx in range(base, base + a4a):
                    claim(fidx, "building", owner, "gate", "", w, h, needed)
            elif dat_name == "ARMY__03.DAT" and ti in (1, 30, 33):
                for fidx in range(0x110, 0x11B):
                    claim(fidx, "building", owner, "idle" if fidx == 0x110 else "break", "", w, h, needed)
            elif dat_name == "ARMY__03.DAT" and ti in (9, 10, 11):
                for fidx in range(base, base + 12):
                    claim(fidx, "building", owner, "idle" if fidx == base else "open", "", w, h, needed)
            elif dat_name == "ARMY__03.DAT" and ti == 29:
                for fidx in range(base, base + 12):
                    claim(fidx, "building", owner, "idle" if fidx == base else "open", "", w, h, needed)
            elif dat_name == "ARMY__03.DAT" and ti in (4, 35):
                for fidx in range(0x140, 0x155):
                    claim(fidx, "building", owner, "open", "", w, h, needed)
            elif dat_name == "ARMY__03.DAT" and ti == 5:
                for fidx in range(0x155, 0x176):
                    claim(fidx, "building", owner, "sink", "", w, h, needed)
            elif dat_name == "ARMY__03.DAT" and ti == 6:
                for fidx in range(0x176, 0x1AB):
                    claim(fidx, "building", owner, "", "", w, h, needed)
            elif dat_name == "ARMY__03.DAT" and ti == 7:
                for fidx in range(0x1AB, 0x1B7):
                    claim(fidx, "building", owner, "sway", "", w, h, needed)
            elif dat_name == "ARMY__03.DAT" and ti in (12, 31):
                for fidx in range(0x289, 0x29D):
                    claim(fidx, "building", owner, "pit", "", w, h, needed)
            elif a4a > 0:
                # Standard building: build [0..4A-1], work [4A..4A+4B-1], damage [4A+4B..2*4A+4B-1]
                for k in range(a4a):
                    claim(base + k, "building", owner, "build", "", w, h, needed)
                for k in range(a4b):
                    claim(base + a4a + k, "building", owner, "work" if a4b > 1 else "idle", "", w, h, needed)
                for k in range(a4a):
                    claim(base + a4a + a4b + k, "building", owner, "damage", "", w, h, needed)
            else:
                claim(base, "building", owner, "idle", "", w, h, needed)

    # 3. Verify 100% frame coverage: check if any non-excluded frame was missed!
    unassigned = [idx for idx in range(len(recs)) if idx not in assigned and idx not in excluded_ui]
    if unassigned:
        # Resolve any leftover contiguous frames using exact area match to nearest preceding owner (animation left empty)
        for fidx in unassigned:
            px = decode_rle_bytes(recs[fidx])
            area = len(px) // 2
            prev = assigned.get(fidx - 1)
            if prev is not None and prev["width"] * prev["height"] == area:
                claim(fidx, prev["category"], prev["owner"], "", "", prev["width"], prev["height"], prev["needed_maps_1_3"])
            else:
                # Match unique (w, h) from DAT templates/effects; never guess ambiguous dims
                cand = {(t["width"], t["height"]) for t in templates if t["width"] * t["height"] == area}
                cand |= {(w, h) for (w, h) in eff_dims.values() if w * h == area}
                if len(cand) != 1:
                    raise RuntimeError(f"Unresolved frame {spr_name}:{fidx} (area={area}, candidates={cand})")
                w, h = next(iter(cand))
                claim(fidx, "effect", f"{dat_name}:unresolved", "", "", w, h, False)

    rows = [assigned[k] for k in sorted(assigned)]
    excluded_summary = {
        "resource": spr_name,
        "total_spr_frames": len(recs),
        "work_frames": len(rows),
        "excluded_portraits": sum(1 for v in excluded_ui.values() if v == "portrait_80x50"),
        "excluded_buttons": sum(1 for v in excluded_ui.values() if v == "button_69x35"),
        "excluded_lab_raw": sum(1 for v in excluded_ui.values() if v == "lab_dialog_raw"),
    }
    return rows, excluded_summary


def catalog_terrain_segs(game: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    # Map which tile indices are directly placed on MAP_1..3.MAP
    direct_m13_tiles: dict[str, set[int]] = {}
    for m in (1, 2, 3):
        mb = (game / f"MAP_{m}.MAP").read_bytes()
        seg_name = mb[4:17].split(b"\0")[0].decode("ascii").upper()
        w, h = struct.unpack_from("<II", mb, 17)
        cells = struct.unpack_from(f"<{w * h}I", mb, 25)
        direct_m13_tiles.setdefault(seg_name, set()).update(c & 0xFFFF for c in cells)

    # First pass: collect all hashes appearing in MAPSEG01..03.SEG
    m13_seg_names = {"MAPSEG01.SEG", "MAPSEG02.SEG", "MAPSEG03.SEG"}
    m13_hashes: set[str] = set()
    m13_direct_hashes: set[str] = set()
    seg_files = sorted(p for p in game.iterdir() if p.is_file() and p.name.upper().startswith("MAPSEG") and p.suffix.upper() == ".SEG")

    seg_data_cache: list[tuple[str, bytes, int]] = []
    for sp in seg_files:
        name = sp.name.upper()
        sb = sp.read_bytes()
        if sb[:4] != b"SEG2":
            raise ValueError(f"Invalid SEG2 header in {name}")
        cnt = struct.unpack_from("<I", sb, 4)[0]
        base = 21 + cnt * 9
        seg_data_cache.append((name, sb, cnt))
        if name in m13_seg_names:
            for k in range(cnt):
                tile = sb[base + k * 1024 : base + (k + 1) * 1024]
                h = pixel_hash(32, 32, tile)
                m13_hashes.add(h)
                if k in direct_m13_tiles.get(name, set()):
                    m13_direct_hashes.add(h)

    rows: list[dict[str, Any]] = []
    per_seg: list[dict[str, Any]] = []
    for name, sb, cnt in seg_data_cache:
        base = 21 + cnt * 9
        props = sb[21 + cnt : base]
        local_hashes: set[str] = set()
        for k in range(cnt):
            tile = sb[base + k * 1024 : base + (k + 1) * 1024]
            tclass = props[k * 8] & 7
            h = pixel_hash(32, 32, tile)
            local_hashes.add(h)
            rows.append({
                "resource": name,
                "frame_index": k,
                "category": "terrain",
                "owner": f"{name[:-4]} (class {tclass})",
                "animation": "terrain",
                "direction": "",
                "width": 32,
                "height": 32,
                "anchor_x": 0,
                "anchor_y": 0,
                "pixel_sha256": h,
                "needed_maps_1_3": name in m13_seg_names or h in m13_hashes,
            })
        per_seg.append({
            "resource": name,
            "total_tiles": cnt,
            "unique_in_file": len(local_hashes),
            "in_maps_1_3": name in m13_seg_names,
        })

    terrain_meta = {
        "seg_count": len(seg_files),
        "per_seg": per_seg,
        "maps_1_3_seg_unique_tiles": len(m13_hashes),
        "maps_1_3_direct_placed_unique_tiles": len(m13_direct_hashes),
    }
    return rows, terrain_meta


def build_catalog(game: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    tables = {
        f"ARMY__{i:02d}.DAT": decode_templates((game / f"ARMY__{i:02d}.DAT").read_bytes())
        for i in range(6)
    }
    m13_templates = collect_scenario_maps_1_3_templates(game, tables)

    all_rows: list[dict[str, Any]] = []
    excluded_by_spr: list[dict[str, Any]] = []
    source_hashes: dict[str, str] = {}

    for i in range(6):
        spr_name = f"ARMY__{i:02d}.SPR"
        dat_name = f"ARMY__{i:02d}.DAT"
        source_hashes[spr_name] = sha256_file(game / spr_name)
        source_hashes[dat_name] = sha256_file(game / dat_name)
        rows, excl = catalog_army_spr(game, i, tables, m13_templates)
        all_rows.extend(rows)
        excluded_by_spr.append(excl)

    terrain_rows, terrain_meta = catalog_terrain_segs(game)
    all_rows.extend(terrain_rows)
    for seg in terrain_meta["per_seg"]:
        source_hashes[seg["resource"]] = sha256_file(game / seg["resource"])
    for m in (1, 2, 3):
        source_hashes[f"MAP_{m}.MAP"] = sha256_file(game / f"MAP_{m}.MAP")
        source_hashes[f"SCENA_{m:02d}.SCN"] = sha256_file(game / f"SCENA_{m:02d}.SCN")

    # Document already-upscaled UI containers (excluded from upscale work!)
    work_spr = (game / "WORK.SPR").read_bytes()
    work_cnt = struct.unpack_from("<H", work_spr, 0)[0]
    screens_scr = (game / "SCREENS.SCR").read_bytes()
    screens_cnt = struct.unpack_from("<H", screens_scr, 0)[0]
    source_hashes["WORK.SPR"] = hashlib.sha256(work_spr).hexdigest()
    source_hashes["SCREENS.SCR"] = hashlib.sha256(screens_scr).hexdigest()

    # Propagate needed_maps_1_3 by exact pixel_sha256 so duplicates carry consistent flag
    m13_needed_hashes = {r["pixel_sha256"] for r in all_rows if r["needed_maps_1_3"]}
    for r in all_rows:
        if r["pixel_sha256"] in m13_needed_hashes:
            r["needed_maps_1_3"] = True

    all_rows.sort(key=lambda r: (r["resource"], int(r["frame_index"])))

    meta = {
        "format_version": 1,
        "source_sha256": source_hashes,
        "excluded_army_spr_ui": excluded_by_spr,
        "excluded_work_spr_frames": work_cnt,
        "excluded_screens_scr_frames": screens_cnt,
        "terrain_meta": terrain_meta,
    }
    return all_rows, meta


def rows_to_csv_text(rows: list[dict[str, Any]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    for r in rows:
        row_out = dict(r)
        row_out["needed_maps_1_3"] = "true" if r["needed_maps_1_3"] else "false"
        writer.writerow(row_out)
    return buf.getvalue()


def parse_csv_rows(csv_text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    reader = csv.DictReader(io.StringIO(csv_text))
    for r in reader:
        rows.append({
            "resource": r["resource"],
            "frame_index": int(r["frame_index"]),
            "category": r["category"],
            "owner": r["owner"],
            "animation": r["animation"],
            "direction": r["direction"],
            "width": int(r["width"]),
            "height": int(r["height"]),
            "anchor_x": int(r["anchor_x"]),
            "anchor_y": int(r["anchor_y"]),
            "pixel_sha256": r["pixel_sha256"],
            "needed_maps_1_3": r["needed_maps_1_3"] == "true",
        })
    return rows


def summarize_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    def stats(subset: list[dict[str, Any]]) -> dict[str, int]:
        uniq: dict[str, int] = {}
        total_px = 0
        for r in subset:
            px = r["width"] * r["height"]
            total_px += px
            uniq.setdefault(r["pixel_sha256"], px)
        return {
            "total_frames": len(subset),
            "unique_frames": len(uniq),
            "duplicates": len(subset) - len(uniq),
            "unique_pixels": sum(uniq.values()),
            "total_pixels": total_px,
        }

    cats = ["unit", "building", "effect", "terrain"]
    by_cat_all = {c: stats([r for r in rows if r["category"] == c]) for c in cats}
    by_cat_m13 = {c: stats([r for r in rows if r["category"] == c and r["needed_maps_1_3"]]) for c in cats}
    overall_all = stats(rows)
    overall_m13 = stats([r for r in rows if r["needed_maps_1_3"]])

    resources = sorted({r["resource"] for r in rows})
    by_res = {}
    for res in resources:
        sub = [r for r in rows if r["resource"] == res]
        sub_m13 = [r for r in sub if r["needed_maps_1_3"]]
        by_res[res] = {"all": stats(sub), "m13": stats(sub_m13)}

    return {
        "by_cat_all": by_cat_all,
        "by_cat_m13": by_cat_m13,
        "overall_all": overall_all,
        "overall_m13": overall_m13,
        "by_res": by_res,
    }


def _fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def check_no_constant_columns(md_text: str) -> list[str]:
    errors: list[str] = []
    lines = md_text.splitlines()
    i = 0
    while i < len(lines):
        if lines[i].startswith("|") and i + 2 < len(lines) and lines[i + 1].startswith("| ---"):
            header = [c.strip() for c in lines[i].strip("|").split("|")]
            rows: list[list[str]] = []
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                rows.append([c.strip() for c in lines[j].strip("|").split("|")])
                j += 1
            if len(rows) >= 2:
                for col_idx, col_name in enumerate(header):
                    vals = {r[col_idx] for r in rows if col_idx < len(r)}
                    if len(vals) <= 1:
                        errors.append(f"Constant column '{col_name}': {vals}")
            i = j
        else:
            i += 1
    return errors


def render_markdown(rows: list[dict[str, Any]], meta: dict[str, Any]) -> str:
    s = summarize_rows(rows)
    oa = s["overall_all"]
    om = s["overall_m13"]
    cat_labels = {
        "unit": "Юниты",
        "building": "Здания и объекты карты",
        "effect": "Эффекты",
        "terrain": "Местность (тайлы `32×32`)",
    }

    excl_spr = meta["excluded_army_spr_ui"]
    tot_port = sum(x["excluded_portraits"] for x in excl_spr)
    tot_btn = sum(x["excluded_buttons"] for x in excl_spr)
    tot_lab = sum(x["excluded_lab_raw"] for x in excl_spr)
    tm = meta["terrain_meta"]

    lines: list[str] = [
        "# Опись кадров оригинала для увеличения (G156)",
        "",
        f"Генератор: [`tools/remake_frames_audit.py`](../tools/remake_frames_audit.py) → полная покадровая опись [`data/remake_frames.csv`](../data/remake_frames.csv) "
        f"(**{_fmt_int(oa['total_frames'])}** игровых кадров → **{_fmt_int(oa['unique_frames'])}** уникальных по `pixel_sha256`, **{_fmt_int(oa['unique_pixels'])}** уникальных точек; "
        f"для карт 1–3: **{_fmt_int(om['unique_frames'])}** уникальных кадров, **{_fmt_int(om['unique_pixels'])}** уникальных точек), "
        f"тест [`tests/test_remake_frames.py`](../tests/test_remake_frames.py).",
        "",
        "## Сводка объёма работы по категориям (без уже увеличенного интерфейса)",
        "",
        "| Категория | Кадров всего | Уникальных всего | Уникальных точек всего | Уникальных (карты 1–3) | Уникальных точек (карты 1–3) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for c in ("unit", "building", "effect", "terrain"):
        ca = s["by_cat_all"][c]
        cm = s["by_cat_m13"][c]
        lines.append(
            f"| {cat_labels[c]} | {_fmt_int(ca['total_frames'])} | {_fmt_int(ca['unique_frames'])} | "
            f"{_fmt_int(ca['unique_pixels'])} | {_fmt_int(cm['unique_frames'])} | {_fmt_int(cm['unique_pixels'])} |"
        )
    lines.append(
        f"| **Итого (с глобальной дедупликацией)** | **{_fmt_int(oa['total_frames'])}** | "
        f"**{_fmt_int(oa['unique_frames'])}** | **{_fmt_int(oa['unique_pixels'])}** | "
        f"**{_fmt_int(om['unique_frames'])}** | **{_fmt_int(om['unique_pixels'])}** |"
    )

    lines.extend([
        "",
        f"> **Примечание по дедупликации:** точные дубли определены по `pixel_sha256` (размеры `W×H` + декодированные индексы и маска прозрачности). "
        f"Всего исключено **{_fmt_int(oa['duplicates'])}** точных дублей: например, 11 файлов `MAPSEG*.SEG` содержат 6 875 тайлов, но лишь **{_fmt_int(s['by_cat_all']['terrain']['unique_frames'])}** уникальных по всей игре "
        f"и **{_fmt_int(tm['maps_1_3_seg_unique_tiles'])}** уникальных в `MAPSEG01..03.SEG` (из них **{_fmt_int(tm['maps_1_3_direct_placed_unique_tiles'])}** стоят на старте `MAP_1..3.MAP`, остальные используются динамически для воронок, пней и переходов). "
        f"Общие спрайты юнитов (`ARMY__02:18 Рыцарь`/`20 Предводитель`/`27 Непобедимый`, `ARMY__03` маги/отшельники) также учтены один раз на кадр.",
        "",
        "## Разбивка по файлам ресурсов",
        "",
        "| Файл ресурса | Игровых кадров | Уникальных в файле | Уникальных точек | Уникальных для карт 1–3 | Уникальных точек (карты 1–3) |",
        "| --- | --- | --- | --- | --- | --- |",
    ])
    for res in sorted(s["by_res"]):
        ra = s["by_res"][res]["all"]
        rm = s["by_res"][res]["m13"]
        lines.append(
            f"| `{res}` | {_fmt_int(ra['total_frames'])} | {_fmt_int(ra['unique_frames'])} | "
            f"{_fmt_int(ra['unique_pixels'])} | {_fmt_int(rm['unique_frames'])} | {_fmt_int(rm['unique_pixels'])} |"
        )

    lines.extend([
        "",
        "## Исключено из сводки работы (уже увеличено или интерфейс)",
        "",
        "Перечисленные ниже кадры интерфейса **не входят** в [`data/remake_frames.csv`](../data/remake_frames.csv) и в сводку работы выше:",
        "",
        "| Источник | Что внутри | Количество кадров | Почему исключено |",
        "| --- | --- | --- | --- |",
        f"| `ARMY__01..05.SPR` (портреты `DAT+5`, `80×50`) | портреты юнитов, зданий, героев и отшельников | {tot_port} | уже увеличены (`army*_portraits`) |",
        f"| `ARMY__01..05.SPR` (кнопки `DAT+0B`, `69×35`) | кнопки приказов армии | {tot_btn} | уже увеличены (`army*_buttons`) |",
        f"| `ARMY__02.SPR` (`0x69A..0x6D0`, сырые RAW) | виджеты экрана лаборатории | {tot_lab} | экран интерфейса (`army02_lab_*`), не юнит/здание/эффект |",
        f"| `WORK.SPR` | портреты героев, иконки запасов, кнопки панели, свитки | {meta['excluded_work_spr_frames']} | уже увеличены (`assets/imported/work_large`) |",
        f"| `SCREENS.SCR` | дерево панели, рамки, меню, экран карты похода | {meta['excluded_screens_scr_frames']} | дерево панели уже увеличено; полноэкранные фоны |",
        "",
        "## Поля `data/remake_frames.csv` и точки привязки",
        "",
        "- **Точка привязки (`anchor_x`, `anchor_y`):** по проверенным правилам рендера оригинала (`LE:1 1D3A4`, [`docs/sprite-anchor-audit.md`](sprite-anchor-audit.md)) "
        "для всех юнитов, зданий и эффектов запись `DAT`/`SPR` не хранит отдельного смещения — кадр рисуется от центра `(width >> 1, height >> 1)` (высота полёта `+0Ch`/`+11h` задаётся динамически в записи объекта/эффекта). "
        "Тайлы местности `32×32` рисуются от левого верхнего угла `(0, 0)`.",
        "- **Анимация и направление (`animation`, `direction`):** заполнены только там, где раскладка доказана таблицами `DAT` (`4A` ходьба 8 направлений, `4B` удар 8 направлений, `4F..52` смерть 4 направления, `78` исчезновение, `C88C` стройка/работа/разрушение зданий) и `WRK`; для неподтверждённых кадров оставлены пустыми.",
        "- **Неиспользуемая армия `ARMY__04.SPR` (`Вулкан`):** ни один из 12 сценариев `SCENA_01..10, 21, 22` не загружает `ARMY__04.DAT`; её 88 кадров включены в общую опись с `needed_maps_1_3 = false`.",
        "- **Признак `needed_maps_1_3`:** `true` для всех шаблонов, присутствующих на старте `SCENA_01..03.SCN`, производимых/призываемых игроком (`ARMY__02`), Ордой (`ARMY__01`) и отшельниками (`ARMY__03`) на картах 1–3, их эффектов, а также всех тайлов из `MAPSEG01..03.SEG` (и их точных дублей в других `MAPSEG*.SEG`).",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--game", type=str, default=None)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    game = resolve_game_dir(args.game)

    if args.write:
        if game is None:
            print("ERROR: --write requires NORTHWIND_GAME or --game", file=sys.stderr)
            return 2
        rows, meta = build_catalog(game)
        csv_text = rows_to_csv_text(rows)
        md_text = render_markdown(rows, meta)
        const_errs = check_no_constant_columns(md_text)
        if const_errs:
            print("ERROR: constant columns detected:", const_errs, file=sys.stderr)
            return 1
        CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
        CSV_PATH.write_text(csv_text, encoding="utf-8")
        META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        DOC_PATH.write_text(md_text, encoding="utf-8")
        s = summarize_rows(rows)
        print(
            f"Wrote {CSV_PATH} ({s['overall_all']['total_frames']} rows, "
            f"{s['overall_all']['unique_frames']} unique, "
            f"{s['overall_m13']['unique_frames']} unique on maps 1-3) and {DOC_PATH}"
        )
        return 0

    if args.check:
        for p in (CSV_PATH, META_PATH, DOC_PATH):
            if not p.is_file():
                print(f"ERROR: missing {p}", file=sys.stderr)
                return 1
        csv_text = CSV_PATH.read_text(encoding="utf-8")
        meta = json.loads(META_PATH.read_text(encoding="utf-8"))
        doc_text = DOC_PATH.read_text(encoding="utf-8")
        rows = parse_csv_rows(csv_text)
        if not rows:
            print("ERROR: empty CSV", file=sys.stderr)
            return 1
        expected_md = render_markdown(rows, meta)
        if doc_text != expected_md:
            print(f"ERROR: {DOC_PATH} is out of sync with {CSV_PATH}", file=sys.stderr)
            return 1
        const_errs = check_no_constant_columns(doc_text)
        if const_errs:
            print(f"ERROR: constant columns: {const_errs}", file=sys.stderr)
            return 1
        if "/tmp/" in doc_text or "/tmp/" in csv_text or "/tmp/" in META_PATH.read_text(encoding="utf-8"):
            print("ERROR: hardcoded /tmp/ path found", file=sys.stderr)
            return 1
        if game is not None:
            live_rows, live_meta = build_catalog(game)
            if rows_to_csv_text(live_rows) != csv_text:
                print("ERROR: live CSV differs from stored data/remake_frames.csv", file=sys.stderr)
                return 1
            if live_meta != meta:
                print("ERROR: live metadata differs from stored data/remake_frames_meta.json", file=sys.stderr)
                return 1
            s = summarize_rows(live_rows)
            print(f"OK (live verified {s['overall_all']['total_frames']} frames, {s['overall_all']['unique_frames']} unique)")
        else:
            s = summarize_rows(rows)
            print(f"OK (offline verified {s['overall_all']['total_frames']} frames, {s['overall_all']['unique_frames']} unique)")
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
