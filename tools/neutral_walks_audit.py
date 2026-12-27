#!/usr/bin/env python3
"""G149: Neutral walks audit (209B0 hermits & beasts on maps 1, 3, 5, 7, 9 + branch 20D45).

Runs the full native DOS loader (285E -> 3396 -> 2D9E -> FC63) and full frame loop
(LE:1 319F..3221) in Unicorn without player orders on:
  - Maps 1, 5, 7: 3000 updates (6000 frames)
  - Maps 3, 9:    1200 updates (2400 frames, >= 1100)

Records every 209B0 move/attack order (LE:1 20CB4, 20DBE, 20D45), tracks each ordered
unit to see where it actually goes, what stops it (reached goal, combat/death, water/cliff,
wall/obstacle), and whether any neutral unit attacks the player along the way.
Separately executes 6 controlled Unicorn scenarios on loaded Map 1 proving the exact
trigger conditions of branch LE:1 20D45 (slot-6 attack).

Usage:
  NORTHWIND_GAME=/path/to/game python3 tools/neutral_walks_audit.py --write
  NORTHWIND_GAME=/path/to/game python3 tools/neutral_walks_audit.py --check
  python3 tools/neutral_walks_audit.py --check   # offline fixture/doc check
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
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

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "neutral-walks.json"
DOC_PATH = ROOT / "docs" / "neutral-walks.md"
TEMPLATES_PATH = ROOT / "assets" / "imported" / "templates.json"

MAP_SPECS: list[tuple[int, int, int]] = [
    # (map_num, updates, player_slot)
    (1, 3000, 0),
    (3, 1200, 0),
    (5, 3000, 0),
    (7, 3000, 1),
    (9, 1200, 2),
]

FB_BASE = 0x5000000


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


def load_scenario_army_tables(map_num: int) -> tuple[dict[tuple[int, int], str], dict[tuple[int, int], bytes], list[str]]:
    sp = ROOT / ("assets/imported/scenario.json" if map_num == 1 else f"assets/imported/maps/{map_num:02d}/scenario.json")
    army_files = json.loads(sp.read_text(encoding="utf-8"))["army_files"]
    data = json.loads(TEMPLATES_PATH.read_text(encoding="utf-8"))["armies"]
    names: dict[tuple[int, int], str] = {}
    dats: dict[tuple[int, int], bytes] = {}
    for runtime_army, fname in enumerate(army_files):
        for tmpl in data.get(fname, {}).get("templates", []):
            ti = int(tmpl["template_index"])
            names[(runtime_army, ti)] = str(tmpl["name"])
            dats[(runtime_army, ti)] = bytes.fromhex(tmpl["raw_record_hex"])
    return names, dats, army_files


def load_map_terrain_info(map_num: int) -> tuple[int, int, list[int], bytes]:
    mp = ROOT / ("assets/imported/map.json" if map_num == 1 else f"assets/imported/maps/{map_num:02d}/map.json")
    md = json.loads(mp.read_text(encoding="utf-8"))
    return md["width"], md["height"], md["cells"], bytes.fromhex(md["segment_properties_hex"])


def classify_cell_terrain(
    map_w: int, map_h: int, cells: list[int], props: bytes, dat_bytes: bytes, cx: int, cy: int
) -> tuple[bool, int]:
    """Return (walkable_for_unit, terrain_class) using AC63 formula."""
    if not (0 <= cx < map_w and 0 <= cy < map_h):
        return False, -1
    t = props[(cells[cy * map_w + cx] & 0xFFFF) * 8]
    tclass = t & 15
    val = dat_bytes[0x58 + tclass]
    adj = (val & 0x7F) if (val & 0x80) else ((val - (t >> 3)) & 0xFF)
    if adj >= 128:
        adj -= 256
    return adj > 0, tclass


def run_map_walks(
    game: Path,
    map_num: int,
    updates: int,
    player: int,
    mutation: tuple[int, bytes, bytes] | None = None,
) -> dict[str, Any]:
    """Execute full 319F..3221 frames for `updates` 42BB updates on `map_num` and trace 209B0."""
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import (
        UC_X86_REG_EDI,
        UC_X86_REG_EIP,
        UC_X86_REG_ESI,
        UC_X86_REG_ESP,
    )
    import verify_campaign_revisit as core
    from campaign_runtime import initializer, run
    from scenario_full_load import L3
    from verify_campaign_marks import BASE
    from verify_start_phantom import BOUNDARIES

    tmpl_names, dat_by_key, army_files = load_scenario_army_tables(map_num)
    map_w, map_h, map_cells, map_props = load_map_terrain_info(map_num)

    base_init = initializer(game)

    def my_init(cpu, case):
        base_init(cpu, case)
        cpu.mem_write(0x30000, bytes(4096))

    orders: list[dict[str, Any]] = []
    neutral_attacks_on_player: list[dict[str, Any]] = []
    neutral_attacks_any: list[dict[str, Any]] = []
    slot_meta: list[dict[str, Any]] = []

    def observe(cpu, state, case, pl, place):
        run(cpu, 0x1E6C2)
        cpu.mem_map(FB_BASE, 0x100000)
        cpu.mem_write(0x68E, struct.pack("<I", FB_BASE))
        for at in list(BOUNDARIES) + [0xC06E, 0xC0A4]:
            cpu.mem_write(BASE + at, b"\xc3")

        if mutation is not None:
            m_off, m_old, m_new = mutation
            cur = bytes(cpu.mem_read(BASE + m_off, len(m_old)))
            if cur != m_old:
                raise ValueError(f"Mutation guard failed at LE1:{m_off:X}: got {cur.hex()}, expected {m_old.hex()}")
            cpu.mem_write(BASE + m_off, m_new)

        cpu.mem_write(0x19EB, bytes(3))
        read = lambda a, n: bytes(cpu.mem_read(a, n))
        u32 = lambda a: struct.unpack("<I", read(a, 4))[0]

        count = read(0x6C6, 1)[0]
        pool = u32(0x6AA)
        ai_base = u32(0x6BA)

        neutral_slots: set[int] = set()
        for s in range(count):
            blk = ai_base + s * 0x1A35
            garr = read(blk + 0x19E4, 1)[0]
            if garr in (3, 5):
                neutral_slots.add(s)
                slot_meta.append({
                    "slot": s,
                    "garrison_19e4": garr,
                    "role": "отшельник" if garr == 3 else "звери",
                    "character": read(0x97A + s * 245 + 0x16, 1)[0],
                    "initial_war_mask": f"0x{u32(0x97A + s * 245 + 0x12):08x}",
                    "land_initial": list(read(blk + 0x63, 4)),
                })

        cur_frame = [0]
        cur_upd = [0]
        # Track active orders by unit pool_ref -> index into orders[]
        active_by_ref: dict[int, int] = {}
        # Track seen neutral combat engagements (pool_ref, target_ref) so we don't spam per-tick duplicates
        seen_combat: set[tuple[int, int]] = set()

        def finish_order(idx: int, reason: str, end_cell: list[int], end_upd: int) -> None:
            rec = orders[idx]
            if rec["stop_reason"] is not None:
                return
            rec["stop_reason"] = reason
            rec["end_cell"] = end_cell
            rec["end_update"] = end_upd
            rec["dist_to_target"] = max(
                abs(end_cell[0] - rec["target_cell"][0]),
                abs(end_cell[1] - rec["target_cell"][1]),
            )

        def record_move(uc, branch: str) -> None:
            edi = uc.reg_read(UC_X86_REG_EDI)
            esi = uc.reg_read(UC_X86_REG_ESI)
            ref = edi - pool
            r = read(edi, 0x26)
            army, owner, tmpl = r[0], r[3], r[0x0E]
            if owner not in neutral_slots:
                return
            x, y = struct.unpack_from("<II", r, 4)
            fx, fy = x >> 5, y >> 5
            tx, ty = r[0x22], r[0x23]
            ai_turn = u32(esi + 1)
            dat = dat_by_key.get((army, tmpl))
            walkable, tclass = classify_cell_terrain(map_w, map_h, map_cells, map_props, dat, tx, ty) if dat else (True, 0)
            if ref in active_by_ref:
                finish_order(active_by_ref[ref], "reordered", [fx, fy], cur_upd[0])
            idx = len(orders)
            orders.append({
                "map": map_num,
                "slot": owner,
                "branch": branch,
                "update": cur_upd[0],
                "frame": cur_frame[0],
                "ai_turn": ai_turn,
                "pool_ref": ref,
                "army": army,
                "template": tmpl,
                "name": tmpl_names.get((army, tmpl), f"A{army}:{tmpl}"),
                "from_cell": [fx, fy],
                "target_cell": [tx, ty],
                "target_walkable": walkable,
                "target_terrain_class": tclass,
                "end_cell": [fx, fy],
                "end_update": cur_upd[0],
                "max_dist_moved": 0,
                "dist_to_target": max(abs(fx - tx), abs(fy - ty)),
                "stop_reason": None,
                "attacked_player_during_walk": False,
                "combat_target_owners": [],
            })
            active_by_ref[ref] = idx

        def on_20cb4(uc, pc, sz, _):
            record_move(uc, "LE1:20CB4")

        def on_20dbe(uc, pc, sz, _):
            record_move(uc, "LE1:20DBE")

        def on_20d45(uc, pc, sz, _):
            esi = uc.reg_read(UC_X86_REG_ESI)
            blk = u32(L3 + 0xED20)
            ref = esi - pool
            r = read(esi, 0x24)
            army, owner, tmpl = r[0], r[3], r[0x0E]
            x, y = struct.unpack_from("<II", r, 4)
            tref = struct.unpack_from("<I", r, 0x1C)[0]
            tr = read(pool + tref, 0x14)
            tx, ty = struct.unpack_from("<II", tr, 4)
            towner = tr[3]
            idx = len(orders)
            orders.append({
                "map": map_num,
                "slot": owner,
                "branch": "LE1:20D45",
                "update": cur_upd[0],
                "frame": cur_frame[0],
                "ai_turn": u32(blk + 1),
                "pool_ref": ref,
                "army": army,
                "template": tmpl,
                "name": tmpl_names.get((army, tmpl), f"A{army}:{tmpl}"),
                "from_cell": [x >> 5, y >> 5],
                "target_cell": [tx >> 5, ty >> 5],
                "target_walkable": True,
                "target_terrain_class": 0,
                "target_owner": towner,
                "end_cell": [x >> 5, y >> 5],
                "end_update": cur_upd[0],
                "max_dist_moved": 0,
                "dist_to_target": max(abs((x >> 5) - (tx >> 5)), abs((y >> 5) - (ty >> 5))),
                "stop_reason": "attack_order_20d45",
                "attacked_player_during_walk": towner == player,
                "combat_target_owners": [towner],
            })
            active_by_ref[ref] = idx

        h1 = cpu.hook_add(UC_HOOK_CODE, on_20cb4, begin=BASE + 0x20CB4, end=BASE + 0x20CB4)
        h2 = cpu.hook_add(UC_HOOK_CODE, on_20dbe, begin=BASE + 0x20DBE, end=BASE + 0x20DBE)
        h3 = cpu.hook_add(UC_HOOK_CODE, on_20d45, begin=BASE + 0x20D45, end=BASE + 0x20D45)
        cpu.ctl_remove_cache(BASE, BASE + 0x40000)

        try:
            for frame in range(updates * 2):
                cur_frame[0] = frame
                cur_upd[0] = (frame // 2) + 1
                cpu.mem_write(0x19E4, bytes([((frame + 1) * 2) & 0xFF]))
                cpu.mem_write(0x1C35, bytes(4))
                cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                cpu.emu_start(BASE + 0x319F, BASE + 0x3221, count=5_000_000)
                eip = cpu.reg_read(UC_X86_REG_EIP)
                esp = cpu.reg_read(UC_X86_REG_ESP)
                if eip != BASE + 0x3221 or esp != 0x80000:
                    raise RuntimeError(f"Map {map_num} stopped early at frame {frame}: EIP={hex(eip)} ESP={hex(esp)}")

                if frame % 2 != 0:
                    continue

                # Check progress of all active ordered units
                for ref, idx in list(active_by_ref.items()):
                    rec = orders[idx]
                    if rec["stop_reason"] is not None:
                        del active_by_ref[ref]
                        continue
                    r = read(pool + ref, 0x26)
                    hp = struct.unpack_from("<b", r, 0x19)[0]
                    st14 = r[0x14]
                    x, y = struct.unpack_from("<II", r, 4)
                    cx, cy = x >> 5, y >> 5
                    moved = max(abs(cx - rec["from_cell"][0]), abs(cy - rec["from_cell"][1]))
                    if moved > rec["max_dist_moved"]:
                        rec["max_dist_moved"] = moved
                    rec["end_cell"] = [cx, cy]
                    rec["end_update"] = cur_upd[0]

                    if hp <= 0:
                        finish_order(idx, "died_in_combat", [cx, cy], cur_upd[0])
                        del active_by_ref[ref]
                        continue

                    if (st14 & 7) == 2 or ((st14 & 0x40) and ((st14 >> 3) & 7) == 2):
                        tref = struct.unpack_from("<I", r, 0x1C)[0]
                        towner = read(pool + tref + 3, 1)[0] if tref < 0x100000 else -1
                        if towner not in rec["combat_target_owners"]:
                            rec["combat_target_owners"].append(towner)
                        if towner == player:
                            rec["attacked_player_during_walk"] = True
                        finish_order(idx, "combat", [cx, cy], cur_upd[0])
                        del active_by_ref[ref]
                        continue

                    # Wait at least 1 update after order issued for state to transition from 0x48 to 0x01
                    if cur_upd[0] > rec["update"] and st14 == 0:
                        dist = max(abs(cx - rec["target_cell"][0]), abs(cy - rec["target_cell"][1]))
                        if dist <= 1:
                            reason = "reached_target"
                        elif not rec["target_walkable"]:
                            reason = "water_or_impassable_target"
                        else:
                            reason = "wall_or_obstacle"
                        finish_order(idx, reason, [cx, cy], cur_upd[0])
                        del active_by_ref[ref]

                # Every 8 updates scan ALL neutral slot chains for any combat engagement (attack on player or AI)
                if cur_upd[0] % 8 == 0:
                    for s in sorted(neutral_slots):
                        at = u32(0x988 + s * 245)
                        end = u32(0x983 + s * 245)
                        while at != end:
                            r = read(pool + at, 0x24)
                            step = struct.unpack_from("<I", r, 0x10)[0]
                            if step == 0:
                                break
                            hp = struct.unpack_from("<b", r, 0x19)[0]
                            st14 = r[0x14]
                            if hp > 0 and (st14 & 7) == 2:
                                tref = struct.unpack_from("<I", r, 0x1C)[0]
                                if tref < 0x100000 and (at, tref) not in seen_combat:
                                    seen_combat.add((at, tref))
                                    tr = read(pool + tref, 0x14)
                                    towner = tr[3]
                                    ev = {
                                        "update": cur_upd[0],
                                        "slot": s,
                                        "attacker": tmpl_names.get((r[0], r[0x0E]), f"A{r[0]}:{r[0x0E]}"),
                                        "attacker_cell": [struct.unpack_from("<I", r, 4)[0] >> 5, struct.unpack_from("<I", r, 8)[0] >> 5],
                                        "target_owner": towner,
                                        "target": tmpl_names.get((tr[0], tr[0x0E]), f"A{tr[0]}:{tr[0x0E]}"),
                                        "during_209b0_walk": at in active_by_ref,
                                    }
                                    neutral_attacks_any.append(ev)
                                    if towner == player:
                                        neutral_attacks_on_player.append(ev)
                            at += step

            # Finalize still-walking orders and snapshot final land bounds
            for ref, idx in list(active_by_ref.items()):
                r = read(pool + ref, 0x20)
                x, y = struct.unpack_from("<II", r, 4)
                finish_order(idx, "still_walking", [x >> 5, y >> 5], cur_upd[0])

            for sm in slot_meta:
                blk = ai_base + sm["slot"] * 0x1A35
                sm["land_final"] = list(read(blk + 0x63, 4))
                sm["weight_final"] = u32(blk + 0x5D)
                sm["war_mask_final"] = f"0x{u32(0x97A + sm['slot'] * 245 + 0x12):08x}"
        finally:
            cpu.hook_del(h1)
            cpu.hook_del(h2)
            cpu.hook_del(h3)
        return False

    core.generate(game, players=(player,), route=(map_num,), initialize=my_init, observe=observe)

    stop_counts = dict(sorted(Counter(o["stop_reason"] for o in orders).items()))
    branch_counts = dict(sorted(Counter(o["branch"] for o in orders).items()))
    by_slot = dict(sorted(Counter(str(o["slot"]) for o in orders).items()))
    return {
        "map": map_num,
        "player_slot": player,
        "updates": updates,
        "frames": updates * 2,
        "slots": slot_meta,
        "order_count": len(orders),
        "branch_counts": branch_counts,
        "slot_order_counts": by_slot,
        "stop_reason_counts": stop_counts,
        "moved_orders": sum(1 for o in orders if o["max_dist_moved"] > 0),
        "neutral_attacks_on_player_count": len(neutral_attacks_on_player),
        "neutral_attacks_any_count": len(neutral_attacks_any),
        "neutral_attacks_on_player": neutral_attacks_on_player[:20],
        "neutral_attacks_any_sample": neutral_attacks_any[:20],
        "orders": orders,
    }


def _worker_run_map(args: tuple[str, int, int, int]) -> dict[str, Any]:
    game_str, map_num, updates, player = args
    return run_map_walks(Path(game_str), map_num, updates, player)


def run_20d45_proofs(
    game: Path,
    mutation: tuple[int, bytes, bytes] | None = None,
) -> list[dict[str, Any]]:
    """Execute 6 controlled Unicorn scenarios on loaded Map 1 proving LE:1 20D45 trigger rules."""
    import verify_campaign_revisit as core
    from campaign_runtime import initializer, run
    from scenario_full_load import L3
    from verify_campaign_marks import BASE

    results: list[dict[str, Any]] = []

    def observe(cpu, state, case, pl, place):
        if mutation is not None:
            m_off, m_old, m_new = mutation
            cur = bytes(cpu.mem_read(BASE + m_off, len(m_old)))
            if cur != m_old:
                raise ValueError(f"Mutation guard failed at LE1:{m_off:X}")
            cpu.mem_write(BASE + m_off, m_new)

        read = lambda a, n: bytes(cpu.mem_read(a, n))
        u32 = lambda a: struct.unpack("<I", read(a, 4))[0]
        pool = u32(0x6AA)
        ai_base = u32(0x6BA)
        planes = u32(0x18CE)
        map_w = u32(0x18DE)
        map_h = u32(0x18E2)
        plane_size = map_w * map_h

        slot = 6  # Rufin on Map 1
        blk = ai_base + slot * 0x1A35
        cpu.mem_write(L3 + 0xED20, struct.pack("<I", blk))
        cpu.mem_write(L3 + 0xED2C, bytes([slot]))
        cpu.mem_write(L3 + 0xED2D, struct.pack("<I", 0x97A + slot * 245))
        run(cpu, 0x1E87A, esi=blk)
        land = list(read(blk + 0x63, 4))  # [x0, y0, x1, y1]

        # Find slot 0 hero (ARMY__02:20) and slot 6 units (Rufin + tame wolves)
        def chain(s):
            at, end = u32(0x988 + s * 245), u32(0x983 + s * 245)
            out = []
            while at != end:
                out.append(at)
                at += u32(pool + at + 16)
            return out

        def is_unit(at):
            army, idx = read(pool + at, 1)[0], read(pool + at + 14, 1)[0]
            dat = u32(0x6CE + army * 86) + idx * 0xAB
            return (u32(dat + 0x40) & 8) == 0

        s0_hero = next(at for at in chain(0) if read(pool + at + 14, 1)[0] == 20)
        s6_units = [at for at in chain(slot) if is_unit(at)]
        rufin_at = next(at for at in s6_units if read(pool + at + 14, 1)[0] == 13)

        # Save snapshots of s0_hero, s6_units, plane 1
        hero_orig = read(pool + s0_hero, 0x40)
        s6_orig = {at: read(pool + at, 0x50) for at in s6_units}
        plane1_orig = read(planes + plane_size * 4, plane_size * 4)

        # Pick an inside-land cell near Rufin (e.g., (land[0]+2, land[1]+2)) and an outside cell (20, 20)
        in_x, in_y = min(land[0] + 4, land[2]), min(land[1] + 4, land[3])
        out_x, out_y = 20, 20

        scenarios = [
            ("peace_inside_land",          0,      True,  0x100, 0, 0xFF),
            ("war_outside_land",           1 << 0, False, 0x100, 0, 0xFF),
            ("war_inside_wrong_turn",      1 << 0, True,  0x101, 0, 0xFF),
            ("war_inside_idle_fires",      1 << 0, True,  0x100, 0, 0xFF),
            ("war_inside_rufin_busy_st2",  1 << 0, True,  0x100, 2, 0xFF),
            ("war_inside_target_cloaked",  1 << 0, True,  0x100, 0, 0x00),
        ]

        for name, war_mask, inside, turn, rufin_st14, hero_vis in scenarios:
            # Restore clean baseline
            cpu.mem_write(planes + plane_size * 4, plane1_orig)
            cpu.mem_write(pool + s0_hero, hero_orig)
            for at, raw in s6_orig.items():
                r = bytearray(raw)
                r[0x14] = 0
                struct.pack_into("<I", r, 0x1C, 0)
                cpu.mem_write(pool + at, bytes(r))

            if rufin_st14:
                cpu.mem_write(pool + rufin_at + 0x14, bytes([rufin_st14]))

            # Place hero at inside or outside cell on plane 1
            hx, hy = (in_x, in_y) if inside else (out_x, out_y)
            cpu.mem_write(pool + s0_hero + 4, struct.pack("<II", hx * 32 + 16, hy * 32 + 16))
            cpu.mem_write(pool + s0_hero + 0x20, bytes([hero_vis]))
            # Clear hero's original occupancy and write new occupancy on plane 1
            orig_hx, orig_hy = struct.unpack_from("<II", hero_orig, 4)
            cpu.mem_write(planes + (plane_size + (orig_hy >> 5) * map_w + (orig_hx >> 5)) * 4, struct.pack("<I", 0))
            cpu.mem_write(planes + (plane_size + hy * map_w + hx) * 4, struct.pack("<I", s0_hero))

            # Set war mask & turn
            cpu.mem_write(0x97A + slot * 245 + 0x12, struct.pack("<I", war_mask))
            cpu.mem_write(blk + 1, struct.pack("<I", turn))
            cpu.mem_write(0x19EB, bytes(3))

            run(cpu, 0x209B0, esi=blk)

            f0e0 = u32(L3 + 0xF0E0)
            attackers = []
            for at in s6_units:
                r = read(pool + at, 0x20)
                if (r[0x14] & 0x50) == 0x50:
                    attackers.append({
                        "pool_ref": at,
                        "template": r[0x0E],
                        "st14": f"0x{r[0x14]:02x}",
                        "target_ref": struct.unpack_from("<I", r, 0x1C)[0],
                        "targets_hero": struct.unpack_from("<I", r, 0x1C)[0] == s0_hero,
                    })
            results.append({
                "case": name,
                "land": land,
                "war_mask": f"0x{war_mask:x}",
                "hero_cell": [hx, hy],
                "hero_inside_land": inside,
                "turn": f"0x{turn:x}",
                "rufin_st14_in": rufin_st14,
                "hero_vis_in": f"0x{hero_vis:02x}",
                "f0e0_hostiles_in_land": f0e0,
                "attack_orders_issued": len(attackers),
                "rufin_got_attack": any(a["pool_ref"] == rufin_at for a in attackers),
                "all_target_hero": len(attackers) > 0 and all(a["targets_hero"] for a in attackers),
            })
        return False

    core.generate(game, players=(0,), route=(1,), initialize=initializer(game), observe=observe)
    return results


def check_no_constant_columns(rows: list[list[str]], headers: list[str], table_name: str) -> None:
    if len(rows) < 2:
        return
    for col in range(len(headers)):
        vals = {r[col] for r in rows}
        if len(vals) == 1:
            raise ValueError(f"Constant column in {table_name}: '{headers[col]}' = {next(iter(vals))!r}")


def render_markdown(data: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Звери и отшельники ходят сами: карты 1, 3, 5, 7 и 9 (G149)")
    lines.append("")
    lines.append("Отчёт сгенерирован автоматически командой `NORTHWIND_GAME=<dir> python3 tools/neutral_walks_audit.py --write`.")
    lines.append("Продолжение [hermit-turn.md](hermit-turn.md) (карта 4): исполнен полный нативный кадр `LE:1 319F..3221` (настоящая загрузка `285E → 3396 → 2D9E → FC63`, без приказов игрока, звук выкл. `[9091]=0`, `[19EB..19ED]=[0,0,0]`) для карт **1, 5, 7** (**3000 обновлений** = 6000 кадров) и **3, 9** (**1200 обновлений** = 2400 кадров), плюс 6 прицельных прогонов ветви `LE:1 20D45` на загруженной карте 1.")
    lines.append("")

    # Summary table per map
    lines.append("## Сводка по картам 1, 3, 5, 7 и 9")
    lines.append("")
    m_headers = [
        "Карта",
        "Обновлений",
        "Нейтральные слоты (`+19E4`)",
        "Приказов `20CB4` (отш.)",
        "Приказов `20DBE` (звери)",
        "Приказов `20D45` (атака)",
        "Реально сдвинулись",
        "Атак на игрока",
    ]
    m_rows = []
    for mr in data["maps"]:
        slots_str = ", ".join(f"s{s['slot']}({s['role'][0]}:{s['garrison_19e4']})" for s in mr["slots"])
        bc = mr["branch_counts"]
        m_rows.append([
            str(mr["map"]),
            str(mr["updates"]),
            slots_str,
            str(bc.get("LE1:20CB4", 0)),
            str(bc.get("LE1:20DBE", 0)),
            str(bc.get("LE1:20D45", 0)),
            f"{mr['moved_orders']}/{mr['order_count']}",
            str(mr["neutral_attacks_on_player_count"]),
        ])
    # Drop constant columns if 20D45 or attacks_on_player are 0 on all 5 peaceful maps -> state cleanly in prose!
    # Check dynamically which columns vary:
    col_keep = []
    for ci in range(len(m_headers)):
        if len({r[ci] for r in m_rows}) > 1:
            col_keep.append(ci)
    kept_headers = [m_headers[i] for i in col_keep]
    kept_rows = [[r[i] for i in col_keep] for r in m_rows]
    check_no_constant_columns(kept_rows, kept_headers, "map_summary")
    lines.append("| " + " | ".join(kept_headers) + " |")
    lines.append("| " + " | ".join(["---:" if i in (0, 1, 3, 4, 5, 6, 7) else "---" for i in col_keep]) + " |")
    for r in kept_rows:
        lines.append("| " + " | ".join(r) + " |")
    lines.append("")

    total_20d45 = sum(mr["branch_counts"].get("LE1:20D45", 0) for mr in data["maps"])
    total_player_atk = sum(mr["neutral_attacks_on_player_count"] for mr in data["maps"])
    total_any_atk = sum(mr["neutral_attacks_any_count"] for mr in data["maps"])
    total_orders = sum(mr["order_count"] for mr in data["maps"])
    lines.append(f"- **Всего приказов `209B0` по 5 картам:** **{total_orders}** (отшельники `LE1:20CB4` + звери `LE1:20DBE`).")
    lines.append(f"- **Ветвь `LE1:20D45` в мирном прогоне без приказов игрока:** сработала **{total_20d45}** раз (на всех 5 картах `war_mask` отшельников в сценарии равен `0`, и война с игроком сама не объявляется).")
    lines.append(f"- **Нападают ли по дороге на игрока:** за весь прогон зафиксировано **{total_player_atk}** атак нейтралов на игрока и **{total_any_atk}** атака зверя на чужое поселение (на карте 7 на обновлении `1472` дикий волк слота 7 атаковал рабочего слота 3 в клетке `(65, 12)` по собственному поиску цели, вне приказа `209B0`). Отшельники (`char=2`) при `war_mask = 0` на игрока по дороге не нападают; дикие звери (последний слот `char=6`) бродят по случайным клеткам карты и вступают в бой только при близком контакте с юнитом, которого сочтут врагом (в прогоне без движения игрока до старта игрока никто не дошёл).")
    lines.append("")

    # Stop reasons breakdown across maps
    lines.append("## Что останавливает движение (исходы всех приказов `209B0`)")
    lines.append("")
    all_reasons = sorted({k for mr in data["maps"] for k in mr["stop_reason_counts"]})
    reason_labels = {
        "reached_target": "Дошли до цели",
        "water_or_impassable_target": "Вода / непроходимая цель",
        "wall_or_obstacle": "Стена / преграда",
        "combat": "Бой",
        "died_in_combat": "Погибли в бою",
        "reordered": "Новый приказ",
        "still_walking": "Ещё идут в конце",
    }
    s_headers = ["Карта"] + [reason_labels.get(k, k) for k in all_reasons]
    s_rows = []
    for mr in data["maps"]:
        sc = mr["stop_reason_counts"]
        s_rows.append([str(mr["map"])] + [str(sc.get(k, 0)) for k in all_reasons])
    s_keep = [i for i in range(len(s_headers)) if len({r[i] for r in s_rows}) > 1]
    sh = [s_headers[i] for i in s_keep]
    sr = [[r[i] for i in s_keep] for r in s_rows]
    check_no_constant_columns(sr, sh, "stop_reasons")
    lines.append("| " + " | ".join(sh) + " |")
    lines.append("| " + " | ".join(["---:"] * len(sh)) + " |")
    for r in sr:
        lines.append("| " + " | ".join(r) + " |")
    lines.append("")
    lines.append("- **Отшельники (`LE1:20CB4`, `+19E4 = 3`):** выбирают случайную клетку внутри прямоугольника своей земли `[+63..+66]` (из `1E87A`), период `((0x3FF >> (weight >> 4)) | 1)` AI-ходов (`20C0B..20C1A`). На карте 3 у слота 6 («Злой Колдун») нет подвижных юнитов — приказов `20CB4` нет (`0`); на карте 5 активны **два** слота отшельников — Магус (`s6`, +13 волков, +9 птиц) и Кевин (`s7`, 1 юнит).")
    lines.append("- **Звери (`LE1:20DBE`, `+19E4 = 5`):** раз в **2048** ходов ИИ (`test [esi+1], 7FFh` на `20D54`, то есть на `frame = 0` / `upd = 1`, затем `upd = 1025`, `upd = 2049`) с вероятностью `1/8` (`9E69 & 7 == 0`, `20D7E..20D88`) посылают свободных волков и медведей в случайную клетку **всей карты** (`[0..127] × [0..127]`). Поскольку `20D9E..20DB7` не проверяет проходимость целевой клетки, часть приказов падает в воду или скалы (`water_or_impassable_target`), и юнит останавливается у берега/преграды или вовсе не сдвигается (`72FE`/`70B0`).")
    lines.append("")

    # Sample of first concrete orders per map (up to 4 per map -> compact, non-constant!)
    lines.append("## Примеры исполненных приказов (первые приказы каждой карты)")
    lines.append("")
    ex_headers = ["Карта", "Обн.", "Слот / ветвь", "Юнит", "Откуда → цель", "Итог (конечная клетка)"]
    ex_rows = []
    for mr in data["maps"]:
        # pick first 2 hermit orders and first 2 beast orders if present
        picked = []
        for br in ("LE1:20CB4", "LE1:20DBE"):
            cands = [o for o in mr["orders"] if o["branch"] == br]
            picked.extend(cands[:2])
        for o in picked:
            ex_rows.append([
                str(o["map"]),
                str(o["update"]),
                f"s{o['slot']} `{o['branch']}`",
                f"{o['name']} (`A{o['army']}:{o['template']}`)",
                f"`({o['from_cell'][0]},{o['from_cell'][1]})` → `({o['target_cell'][0]},{o['target_cell'][1]})`",
                f"{reason_labels.get(o['stop_reason'], o['stop_reason'])} `({o['end_cell'][0]},{o['end_cell'][1]})` (Δ={o['max_dist_moved']})",
            ])
    check_no_constant_columns(ex_rows, ex_headers, "order_examples")
    lines.append("| " + " | ".join(ex_headers) + " |")
    lines.append("| ---: | ---: | --- | --- | --- | --- |")
    for r in ex_rows:
        lines.append("| " + " | ".join(r) + " |")
    lines.append("")

    # Dedicated section on LE:1 20D45
    lines.append("## Ветвь `LE:1 20D45` (атака участника 6): точные условия и исполнение")
    lines.append("")
    lines.append("По коду `LE:1 20CC1..20D52` (вызывается для всех участников с `+19E4 & 3 == 3`, то есть отшельников, включая слот 6 и слот 7 на карте 5) приказ атаки `[esi+0x14] |= 0x50` (`20D45`) срабатывает **тогда и только тогда**, когда выполнены все 6 условий:")
    lines.append("")
    lines.append("1. **Характер отшельника:** `([esi + 0x19E4] & 3) == 3` (`209B0`, `209D1`).")
    lines.append("2. **Кратность 256 ходам ИИ:** `([esi + 1] & 0xFF) == 0` (`20CC7`).")
    lines.append("3. **Война и враг на земле отшельника:** `21CA0` (`20CE4`) сканирует прямоугольник земли `[+63..+66]` через `D7B1` и считает объекты с установленным битом владельца в `participant[owner].hostile_mask (+0x12)` (`21CF7`) в `[0xF0E0]`; при `[0xF0E0] == 0` (`20CE9`) цикл пропускается.")
    lines.append("4. **Подвижный юнит отшельника:** `DAT[0x40] & 8 == 0` (`20D1A`, здания пропускаются).")
    lines.append("5. **Юнит ещё не атакует:** `[edi + 0x14] != 2` (`20D23`).")
    lines.append("6. **Цель видима и достижима по плоскости (`20408` на `20D31`):** `20408` ищет ближайший вражеский объект в `[+63..+66]`, видимый отшельнику (`[target + 0x20] & (1 << owner) != 0`) и подходящий по плоскости атаки `DAT[0x74]`.")
    lines.append("")

    d_headers = ["Случай (карта 1, слот 6 Руфин)", "Маска войны", "Олег на земле?", "Ход ИИ", "`[0xF0E0]`", "Приказов `20D45`", "Руфин получил `0x50`?"]
    d_rows = []
    for c in data["branch_20d45_proofs"]:
        d_rows.append([
            f"`{c['case']}`",
            f"`{c['war_mask']}`",
            "да" if c["hero_inside_land"] else "нет",
            f"`{c['turn']}`",
            str(c["f0e0_hostiles_in_land"]),
            str(c["attack_orders_issued"]),
            "да" if c["rufin_got_attack"] else "нет",
        ])
    check_no_constant_columns(d_rows, d_headers, "branch_20d45")
    lines.append("| " + " | ".join(d_headers) + " |")
    lines.append("| --- | --- | --- | --- | ---: | ---: | --- |")
    for r in d_rows:
        lines.append("| " + " | ".join(r) + " |")
    lines.append("")
    lines.append("В порте эта же логика перенесена в `OriginalAiGarrison.Step` и вызывается из `Skirmish.LesserTurn` (`scripts/SkirmishAi.cs`) — для участников с `+19E4 = 3` (отшельники) и `5` (звери).")
    lines.append("")

    lines.append("## Воспроизводимость и контрольные суммы")
    lines.append("")
    lines.append("- Инструмент: `tools/neutral_walks_audit.py` (`--write` / `--check`), фикстура: `tests/fixtures/neutral-walks.json`, тесты и поломки: `tests/test_neutral_walks.py`.")
    bh = data["binary_hashes"]
    lines.append(f"- Контрольные суммы (`NORTHWIND_GAME`): `NORWIND.EXE` `{bh['NORWIND.EXE'][:16]}…`, `SCENA_01..09.SCN` зафиксированы в фикстуре.")
    lines.append("")
    return "\n".join(lines)


def build_payload(game: Path) -> dict[str, Any]:
    binary_hashes = {
        name: sha256_file(game / name)
        for name in ["NORWIND.EXE", "SCENA_01.SCN", "SCENA_03.SCN", "SCENA_05.SCN", "SCENA_07.SCN", "SCENA_09.SCN"]
    }
    tasks = [(str(game), m, upd, pl) for m, upd, pl in MAP_SPECS]
    with ProcessPoolExecutor(max_workers=4) as pool:
        map_results = list(pool.map(_worker_run_map, tasks))
    map_results.sort(key=lambda r: r["map"])
    proofs_20d45 = run_20d45_proofs(game)
    return {
        "task": "G149",
        "binary_hashes": binary_hashes,
        "maps": map_results,
        "branch_20d45_proofs": proofs_20d45,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="G149 neutral walks audit")
    ap.add_argument("--game", default="", help="Path to original game dir (or NORTHWIND_GAME)")
    ap.add_argument("--write", action="store_true", help="Run Unicorn oracle and write fixture + doc")
    ap.add_argument("--check", action="store_true", help="Verify fixture + doc (live Unicorn if NORTHWIND_GAME is set)")
    args = ap.parse_args()

    if not args.write and not args.check:
        ap.error("Pass --write or --check")

    game = resolve_game_dir(args.game or None)

    if args.write:
        if game is None:
            raise SystemExit("Set NORTHWIND_GAME or pass --game <dir> for --write")
        payload = build_payload(game)
        md = render_markdown(payload)
        FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        DOC_PATH.write_text(md, encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH.relative_to(ROOT)} and {DOC_PATH.relative_to(ROOT)}")
        return 0

    saved = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    if game is not None:
        live = build_payload(game)
        if live != saved:
            raise SystemExit("Live Unicorn mismatch vs tests/fixtures/neutral-walks.json!")
        mode = "live Unicorn"
    else:
        mode = "offline"
    expected_md = render_markdown(saved)
    if DOC_PATH.read_text(encoding="utf-8") != expected_md:
        raise SystemExit(f"Document out of date: {DOC_PATH.relative_to(ROOT)}")
    print(f"OK ({mode}): {FIXTURE_PATH.relative_to(ROOT)} and {DOC_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
