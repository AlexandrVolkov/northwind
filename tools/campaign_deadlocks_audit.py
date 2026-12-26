#!/usr/bin/env python3
"""G152: Campaign deadlocks audit (maps 1..10 connectivity + live Unicorn WRK/LE:1 proofs).

Proves which events are mandatory to reach map 10 and its exit (ARMY__00:24) for all
three heroes (Oleg=0, Igor=1, Eirik=2), verifies every quest event (passages, staves,
crystals, manuscripts, dragon, exit) under five conditions (hermit killed, war, item
given to another hermit, item left on a departed map, hero Oleg/Igor/Eirik), and audits
the current port code for port-only deadlocks.

Usage:
  NORTHWIND_GAME=/path/to/game python3 tools/campaign_deadlocks_audit.py --write
  NORTHWIND_GAME=/path/to/game python3 tools/campaign_deadlocks_audit.py --check
  python3 tools/campaign_deadlocks_audit.py --check   # offline fixture/doc/port check
"""
from __future__ import annotations

import argparse
from collections import deque
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "campaign-deadlocks.json"
DOC_PATH = ROOT / "docs" / "campaign-deadlocks.md"

HEROES = [
    {"slot": 0, "name": "Олег", "start_map": 1, "start_place": [0, 0]},
    {"slot": 1, "name": "Игорь", "start_map": 7, "start_place": [0, 2]},
    {"slot": 2, "name": "Эйрик", "start_map": 9, "start_place": [2, 2]},
]

GAME_EPI_GRID = [
    [1, 2, 3, 10],
    [4, 5, 6, 10],
    [7, 8, 9, 10],
]

HERMIT_META = {
    "rufin":  {"name": "Руфин",  "map": 1, "slot": 6, "template": 13, "entry": 0x08EC, "end": 0x0D40, "record": 0x50},
    "onis":   {"name": "Онис",   "map": 9, "slot": 6, "template": 14, "entry": 0x0DBF, "end": 0x11FD, "record": 0x50},
    "irvil":  {"name": "Ирвил",  "map": 7, "slot": 6, "template": 15, "entry": 0x1297, "end": 0x162E, "record": 0x50},
    "miron":  {"name": "Мирон",  "map": 4, "slot": 6, "template": 16, "entry": 0x16C8, "end": 0x1A08, "record": 0x54},
    "magus":  {"name": "Магус",  "map": 5, "slot": 6, "template": 17, "entry": 0x1A6E, "end": 0x1CD8, "record": 0x50},
    "kevin":  {"name": "Кевин",  "map": 5, "slot": 7, "template": 18, "entry": 0x1D72, "end": 0x1ED3, "record": 0x50},
    "garik":  {"name": "Гарик",  "map": 6, "slot": 6, "template": 19, "entry": 0x1F39, "end": 0x2077, "record": 0x50},
    "efil":   {"name": "Эфил",   "map": 8, "slot": 6, "template": 20, "entry": 0x2111, "end": 0x2433, "record": 0x54},
    "kochet": {"name": "Кочет",  "map": 2, "slot": 6, "template": 21, "entry": 0x2499, "end": 0x2676, "record": 0x50},
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def map_paths(map_num: int) -> tuple[Path, Path]:
    if map_num == 1:
        return ROOT / "assets/imported/map.json", ROOT / "assets/imported/scenario.json"
    return (
        ROOT / f"assets/imported/maps/{map_num:02d}/map.json",
        ROOT / f"assets/imported/maps/{map_num:02d}/scenario.json",
    )


def analyze_map_connectivity(
    map_num: int,
    templates: dict,
    *,
    block_traps: bool = False,
    override_grid_block: set[tuple[int, int]] | None = None,
) -> dict:
    """Compute exact walkable components on plane 1 using AC63/D12C terrain passability + bridges."""
    mp, sp = map_paths(map_num)
    md = json.loads(mp.read_text(encoding="utf-8"))
    sd = json.loads(sp.read_text(encoding="utf-8"))
    hero_dat = bytes.fromhex(templates["ARMY__02.DAT"]["templates"][0]["raw_record_hex"])
    w, h = md["width"], md["height"]
    cells = md["cells"]
    props = bytes.fromhex(md["segment_properties_hex"])

    bridges: set[tuple[int, int]] = set()
    traps: list[tuple[int, int, int, int, int]] = []
    hero_starts: dict[int, list[int]] = {}
    exits: list[list[int]] = []
    scn_inventories: list[dict] = []

    for s in sd["slots"]:
        si = s["slot_index"]
        raw_slot = bytes.fromhex(s["raw_record_hex"])
        if len(raw_slot) >= 0x5E:
            inv = [b for b in raw_slot[0x4A:0x5E] if b != 0]
            if inv:
                scn_inventories.append({
                    "slot": si,
                    "leader_name": s["leader_name"],
                    "items": [f"0x{b:02x}" for b in inv],
                })
        for o in s["objects"]:
            tf, ti = o["template_file"], o["template_index"]
            dat = bytes.fromhex(templates[tf]["templates"][ti]["raw_record_hex"])
            flags = int.from_bytes(dat[0x40:0x44], "little")
            cx, cy = o["raw_x"] >> 5, o["raw_y"] >> 5
            fw, fh = dat[3], dat[4]
            if (flags & 2) and o["raw_layer"] == 0:
                left, top = cx - (fw >> 1), cy - (fh >> 1)
                for dy in range(fh):
                    for dx in range(fw):
                        bridges.add((left + dx, top + dy))
            if tf == "ARMY__03.DAT" and ti in (4, 5, 7, 12, 27):
                traps.append((ti, cx, cy, fw, fh))
            if tf == "ARMY__02.DAT" and ti == 20 and si in (0, 1, 2):
                hero_starts[si] = [cx, cy]
            if tf == "ARMY__00.DAT" and ti == 24:
                exits.append([cx, cy])

    grid = [[False] * w for _ in range(h)]
    for y in range(h):
        row = grid[y]
        base = y * w
        for x in range(w):
            t = props[(cells[base + x] & 0xFFFF) * 8]
            val = hero_dat[0x58 + (t & 15)]
            adj = (val & 0x7F) if (val & 0x80) else ((val - (t >> 3)) & 0xFF)
            if adj >= 128:
                adj -= 256
            if adj > 0 or (x, y) in bridges:
                row[x] = True

    if block_traps:
        for ti, cx, cy, fw, fh in traps:
            if ti == 12:  # pit 3x3 (7F0: corner - 101h, size 303h)
                x0, y0, sx, sy = cx - 1, cy - 1, 3, 3
            elif ti == 4:  # stone face (2B9: CornerLeft cx-2..cx+2, throws rocks down cy..cy+5)
                x0, y0, sx, sy = cx - 2, cy - 1, 5, 6
            elif ti == 5:  # stone wall 2x2 footprint
                x0, y0, sx, sy = cx - (fw >> 1), cy - (fh >> 1), fw, fh
            elif ti == 7:  # living fir 5x5 conservative trigger (624: 4x4)
                x0, y0, sx, sy = cx - 2, cy - 2, 5, 5
            elif ti == 27:  # dragon wake/fire zone
                x0, y0, sx, sy = cx - 5, cy - 4, 11, 10
            else:
                continue
            for dy in range(sy):
                for dx in range(sx):
                    nx, ny = x0 + dx, y0 + dy
                    if 0 <= nx < w and 0 <= ny < h:
                        grid[ny][nx] = False

    if override_grid_block:
        for bx, by in override_grid_block:
            if 0 <= bx < w and 0 <= by < h:
                grid[by][bx] = False

    comp = [[-1] * w for _ in range(h)]
    sizes: list[int] = []
    cid = 0
    for y in range(h):
        for x in range(w):
            if grid[y][x] and comp[y][x] == -1:
                q = deque([(x, y)])
                comp[y][x] = cid
                cnt = 0
                while q:
                    cx, cy = q.popleft()
                    cnt += 1
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            if dx == 0 and dy == 0:
                                continue
                            nx, ny = cx + dx, cy + dy
                            if 0 <= nx < w and 0 <= ny < h and grid[ny][nx] and comp[ny][nx] == -1:
                                comp[ny][nx] = cid
                                q.append((nx, ny))
                sizes.append(cnt)
                cid += 1

    # Border cells with D12C exit-allowed check ((desc & 7) != 1)
    borders: dict[str, dict[int, list[int]]] = {"N": {}, "S": {}, "W": {}, "E": {}}
    # Also record arrival strips within 7 cells of each edge (10AD2 search radius)
    arrival_strip: dict[str, dict[int, list[int]]] = {"N": {}, "S": {}, "W": {}, "E": {}}

    def exit_ok(x: int, y: int) -> bool:
        return (props[(cells[y * w + x] & 0xFFFF) * 8] & 7) != 1

    for x in range(w):
        if comp[0][x] >= 0 and exit_ok(x, 0):
            borders["N"].setdefault(comp[0][x], []).append(x)
        if comp[h - 1][x] >= 0 and exit_ok(x, h - 1):
            borders["S"].setdefault(comp[h - 1][x], []).append(x)
        for d in range(1, 8):
            if comp[d][x] >= 0:
                arrival_strip["N"].setdefault(comp[d][x], []).append(x)
            if comp[h - 1 - d][x] >= 0:
                arrival_strip["S"].setdefault(comp[h - 1 - d][x], []).append(x)
    for y in range(h):
        if comp[y][0] >= 0 and exit_ok(0, y):
            borders["W"].setdefault(comp[y][0], []).append(y)
        if comp[y][w - 1] >= 0 and exit_ok(w - 1, y):
            borders["E"].setdefault(comp[y][w - 1], []).append(y)
        for d in range(1, 8):
            if comp[y][d] >= 0:
                arrival_strip["W"].setdefault(comp[y][d], []).append(y)
            if comp[y][w - 1 - d] >= 0:
                arrival_strip["E"].setdefault(comp[y][w - 1 - d], []).append(y)

    big_comps = [i for i, sz in enumerate(sizes) if sz >= 50]
    comp_summary = []
    for c in big_comps:
        entry = {"comp": c, "cells": sizes[c]}
        for side in ("N", "S", "W", "E"):
            coords = borders[side].get(c, [])
            entry[side] = [coords[0], coords[-1], len(coords)] if coords else None
            acoords = sorted(set(arrival_strip[side].get(c, [])))
            entry[f"arrive_{side}"] = [acoords[0], acoords[-1], len(acoords)] if acoords else None
        comp_summary.append(entry)

    hero_comps = {
        str(slot): {"cell": pos, "comp": comp[pos[1]][pos[0]]}
        for slot, pos in sorted(hero_starts.items())
    }

    exit_reach = []
    for ex, ey in sorted(exits):
        # WRK 3A9: sub ecx, 0x707; mov edx, 0x0e0e -> [ex-7 .. ex+6] x [ey-7 .. ey+6]
        hit_comps = sorted({
            comp[y][x]
            for y in range(max(0, ey - 7), min(h, ey + 7))
            for x in range(max(0, ex - 7), min(w, ex + 7))
            if comp[y][x] >= 0
        })
        arrivals = {}
        for label, (ax, ay) in [("from_M9_y60", (2, 60)), ("from_M3_y36", (2, 36))]:
            start = None
            for r in range(0, 12):
                for dy in range(-r, r + 1):
                    for dx in range(-r, r + 1):
                        nx, ny = ax + dx, ay + dy
                        if 0 <= nx < w and 0 <= ny < h and grid[ny][nx]:
                            start = (nx, ny)
                            break
                    if start:
                        break
                if start:
                    break
            dist = -1
            if start is not None:
                seen = {start: 0}
                q = deque([start])
                while q:
                    cx, cy = q.popleft()
                    d0 = seen[(cx, cy)]
                    if (ex - 7) <= cx < (ex + 7) and (ey - 7) <= cy < (ey + 7):
                        dist = d0
                        break
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            if dx == 0 and dy == 0:
                                continue
                            nx, ny = cx + dx, cy + dy
                            if 0 <= nx < w and 0 <= ny < h and grid[ny][nx] and (nx, ny) not in seen:
                                seen[(nx, ny)] = d0 + 1
                                q.append((nx, ny))
            arrivals[label] = {"start_cell": list(start) if start else None, "steps_to_exit_box": dist}
        exit_reach.append({"cell": [ex, ey], "comps": hit_comps, "arrivals": arrivals})

    return {
        "map": map_num,
        "block_traps": block_traps,
        "big_components": comp_summary,
        "hero_starts": hero_comps,
        "exits": exit_reach,
        "scn_inventories": scn_inventories,
    }


def compute_campaign_routes(
    templates: dict,
    *,
    block_traps: bool = True,
    override_blocks: dict[int, set[tuple[int, int]]] | None = None,
) -> dict:
    """Compute exact inter-map reachability graph on GAME.EPI and shortest trap-free routes to map 10 exit."""
    maps_open = {m: analyze_map_connectivity(m, templates, block_traps=False) for m in range(1, 11)}
    maps_traps = {
        m: analyze_map_connectivity(
            m,
            templates,
            block_traps=block_traps,
            override_grid_block=(override_blocks or {}).get(m),
        )
        for m in range(1, 11)
    }

    def build_graph(mdata: dict[int, dict]) -> dict[tuple[int, int], list[dict]]:
        places = []
        for gy in range(3):
            for gx in range(4):
                places.append((gx, gy, GAME_EPI_GRID[gy][gx]))
        adj: dict[tuple[int, int], list[dict]] = {}
        dirs = [("N", 0, -1, "S"), ("S", 0, 1, "N"), ("W", -1, 0, "E"), ("E", 1, 0, "W")]
        for gx, gy, m in places:
            if m == 10:
                continue
            for side, dx, dy, opp in dirs:
                nx, ny = gx + dx, gy + dy
                if not (0 <= nx < 4 and 0 <= ny < 3):
                    continue
                nm = GAME_EPI_GRID[ny][nx]
                for cinfo in mdata[m]["big_components"]:
                    rng = cinfo[side]
                    if rng is None:
                        continue
                    lo, hi, _ = rng
                    for ncinfo in mdata[nm]["big_components"]:
                        nrng = ncinfo[f"arrive_{opp}"]
                        if nrng is None:
                            continue
                        nlo, nhi, _ = nrng
                        if hi >= nlo - 7 and lo <= nhi + 7:
                            adj.setdefault((m, cinfo["comp"]), []).append({
                                "to_map": nm,
                                "to_comp": ncinfo["comp"],
                                "edge": side,
                                "exit_range": [lo, hi],
                                "entry_range": [nlo, nhi],
                                "direct_overlap": hi >= nlo and lo <= nhi,
                            })
        return adj

    def shortest_route_to_exit(mdata: dict[int, dict], start_map: int, start_comp: int) -> list[dict] | None:
        adj = build_graph(mdata)
        target_comps = {
            c
            for ex in mdata[10]["exits"]
            for c in ex["comps"]
            if ex["arrivals"]["from_M9_y60"]["steps_to_exit_box"] >= 0
            or ex["arrivals"]["from_M3_y36"]["steps_to_exit_box"] >= 0
        }
        q = deque([(start_map, start_comp, [])])
        seen = {(start_map, start_comp)}
        while q:
            cm, cc, path = q.popleft()
            if cm == 10 and cc in target_comps:
                return path
            for edge in sorted(adj.get((cm, cc), []), key=lambda e: (e["to_map"], e["to_comp"], e["edge"])):
                nxt = (edge["to_map"], edge["to_comp"])
                if nxt not in seen:
                    seen.add(nxt)
                    q.append((nxt[0], nxt[1], path + [{"from_map": cm, **edge}]))
        return None

    hero_routes = {}
    for h in HEROES:
        slot = str(h["slot"])
        sm = h["start_map"]
        sc_open = maps_open[sm]["hero_starts"][slot]["comp"]
        sc_trap = maps_traps[sm]["hero_starts"][slot]["comp"]
        r_open = shortest_route_to_exit(maps_open, sm, sc_open)
        r_trap = shortest_route_to_exit(maps_traps, sm, sc_trap)
        hero_routes[h["name"]] = {
            "slot": h["slot"],
            "start_map": sm,
            "start_cell": maps_traps[sm]["hero_starts"][slot]["cell"],
            "shortest_open_maps": [sm] + [e["to_map"] for e in r_open] if r_open is not None else None,
            "shortest_trap_free_maps": [sm] + [e["to_map"] for e in r_trap] if r_trap is not None else None,
            "trap_free_reachable": r_trap is not None,
            "trap_free_edges": r_trap,
        }

    # Check map 6 east border explicitly
    m6_east_open = [c["E"] for c in maps_open[6]["big_components"] if c["E"] is not None]

    return {
        "hero_routes": hero_routes,
        "map6_has_east_exit_to_map10": len(m6_east_open) > 0,
        "maps_open": [maps_open[m] for m in range(1, 11)],
        "maps_traps_closed": [maps_traps[m] for m in range(1, 11)],
    }


# ---------------------------------------------------------------------------
# Live Unicorn execution proofs of original x86 / WRK quest scripts
# ---------------------------------------------------------------------------

def run_unicorn_proofs(
    game_dir: Path,
    *,
    le1_patches: dict[int, bytes] | None = None,
    wrk3_patches: dict[int, bytes] | None = None,
    wrk0_patches: dict[int, bytes] | None = None,
) -> dict:
    """Execute real original x86/WRK code in Unicorn for all G152 quest mechanics."""
    from unicorn.x86_const import (
        UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
        UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_ESP,
        UC_X86_REG_EIP, UC_X86_REG_EFLAGS,
    )
    from analyze_executable import analyze
    from verify_combat import CombatOracle
    from forestry_source import source_constants

    constants = source_constants(game_dir)
    report, raw_code = analyze(game_dir)
    code = bytearray(raw_code)
    if le1_patches:
        for off, data in le1_patches.items():
            code[off:off + len(data)] = data
    code_bytes = bytes(code)

    wrk3_raw = bytearray((game_dir / "ARMY__03.WRK").read_bytes())
    if wrk3_patches:
        for off, data in wrk3_patches.items():
            wrk3_raw[off:off + len(data)] = data
    wrk3 = bytes(wrk3_raw)

    wrk0_raw = bytearray((game_dir / "ARMY__00.WRK").read_bytes())
    if wrk0_patches:
        for off, data in wrk0_patches.items():
            wrk0_raw[off:off + len(data)] = data
    wrk0 = bytes(wrk0_raw)

    # Read LE:3 item table at +0x4191 (36 entries * 0x19 bytes) and relocate handler pointers
    from analyze_executable import INNER_MZ, read_le_objects
    _, le_objects = read_le_objects((game_dir / "NORWIND.EXE").read_bytes(), INNER_MZ)
    item_table_raw = bytearray(le_objects[2]["payload"][0x4191:0x4191 + 36 * 0x19])
    for k in range(36):
        h = struct.unpack_from("<I", item_table_raw, 0x19 * k + 4)[0]
        if h:
            struct.pack_into("<I", item_table_raw, 0x19 * k + 4, CombatOracle.CODE + h)
    item_table = bytes(item_table_raw)

    # ---- Helper 1: Hermit script runner (ARMY__03.WRK) ----
    def run_hermit_case(
        hermit_key: str,
        *,
        owner: int = 6,
        participant_count: int = 8,
        player: int = 0,
        hp: int = 100,
        relation: int = 1,
        tick: int = 0,
        owner_inv: list[int] | None = None,
        player_inv: list[int] | None = None,
        player_queue: list[tuple[int, int]] | None = None,
        masks: dict[int, int] | None = None,
        word47: int = 0,
        free_regions: int = 0,
        scan_attacker: int | None = None,
        objects: list[dict] | None = None,
    ) -> dict:
        meta = HERMIT_META[hermit_key]

        class _HermitOracle(CombatOracle):
            RANGES = {
                "h": (
                    [(0x124D8, 0x124FD), (0xEE69, 0xEEA3), (0x11BE0, 0x11C1A), (0x6877, 0x68A0), (0x68BD, 0x68D8), (0x9E41, 0x9E69)],
                    [(meta["entry"], meta["end"])],
                )
            }

            def run(self, addr: int) -> None:
                self.stopped = False
                self.cpu.mem_write(self.STACK + 0xF00, struct.pack("<I", self.STOP))
                self.cpu.reg_write(UC_X86_REG_ESP, self.STACK + 0xF00)
                self.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
                self.cpu.emu_start(addr, self.STOP, count=200000)
                if not self.stopped and self.cpu.reg_read(UC_X86_REG_EIP) != self.STOP:
                    raise RuntimeError(f"hermit {hermit_key} did not return")

        o = _HermitOracle(code_bytes, report["fs_assignments"], constants)
        o.cpu.mem_write(o.WRK, wrk3)
        events: list[dict] = []
        created_switches: list[dict] = []
        created_at = o.POOL + 0x1800

        def reg(r: int) -> int:
            return o.cpu.reg_read(r)

        def stub_say() -> None:
            events.append({
                "op": "say",
                "msg": reg(UC_X86_REG_EAX) & 0xFF,
                "to": reg(UC_X86_REG_EDX) & 0xFF,
                "from": o.cpu.mem_read(reg(UC_X86_REG_ESI) + 3, 1)[0],
            })
            o.ret()

        def stub_reveal() -> None:
            keep = struct.unpack("<I", bytes(o.cpu.mem_read(reg(UC_X86_REG_ESP) + 4, 4)))[0]
            events.append({"op": "reveal", "x": reg(UC_X86_REG_EAX), "y": reg(UC_X86_REG_EBX)})
            o.ret()
            o.cpu.reg_write(UC_X86_REG_EDX, keep)

        def stub_scan() -> None:
            if scan_attacker is None:
                o.cpu.reg_write(UC_X86_REG_EFLAGS, reg(UC_X86_REG_EFLAGS) | 0x40)
            else:
                att_addr = o.POOL + 0x1400
                att = bytearray(0x40)
                att[3] = scan_attacker
                o.cpu.mem_write(att_addr, bytes(att))
                o.cpu.reg_write(UC_X86_REG_EDI, att_addr)
                o.cpu.reg_write(UC_X86_REG_EFLAGS, reg(UC_X86_REG_EFLAGS) & ~0x40)
            o.ret()

        def stub_create() -> None:
            al = reg(UC_X86_REG_EAX) & 0xFF
            ah = (reg(UC_X86_REG_EAX) >> 8) & 0xFF
            bl = reg(UC_X86_REG_EBX) & 0xFF
            o.cpu.mem_write(created_at, bytes(0x40))
            o.cpu.reg_write(UC_X86_REG_EDI, created_at)
            o.cpu.reg_write(UC_X86_REG_EFLAGS, reg(UC_X86_REG_EFLAGS) | 0x40)
            events.append({"op": "create", "army": al, "owner": ah, "template": bl})
            o.ret()

        def stub_send() -> None:
            esi = reg(UC_X86_REG_ESI)
            sw = bytes(o.cpu.mem_read(esi, 0x30))
            ecx = reg(UC_X86_REG_ECX)
            created_switches.append({
                "place": [ecx & 0xFF, (ecx >> 8) & 0xFF],
                "target_template": sw[0x22],
                "target_army": sw[0x23],
                "target_owner": sw[0x24],
                "count_minus_1": sw[0x25],
                "participant": sw[0x26],
            })
            events.append({"op": "send_103ec", "place": [ecx & 0xFF, (ecx >> 8) & 0xFF]})
            o.ret()

        def stub_remove() -> None:
            events.append({"op": "remove"})
            o.ret()

        def stub_free_regions() -> None:
            arg = reg(UC_X86_REG_EAX) & 0xFF
            events.append({"op": "free_regions", "arg": arg})
            o.cpu.reg_write(UC_X86_REG_EAX, free_regions)
            o.ret()

        def stub_nearest() -> None:
            # Return a dummy unit for Kochet's 30-unit takeover loop (3 units then ZF=1)
            taken = sum(1 for e in events if e["op"] == "takeover")
            if taken < 2:
                u_addr = o.POOL + 0x1600 + 0x40 * taken
                u = bytearray(0x40)
                u[3] = o.cpu.mem_read(reg(UC_X86_REG_ESI) + 3, 1)[0]
                o.cpu.mem_write(u_addr, bytes(u))
                o.cpu.reg_write(UC_X86_REG_EDI, u_addr)
                o.cpu.reg_write(UC_X86_REG_EFLAGS, reg(UC_X86_REG_EFLAGS) & ~0x40)
            else:
                o.cpu.reg_write(UC_X86_REG_EFLAGS, reg(UC_X86_REG_EFLAGS) | 0x40)
            o.ret()

        def stub_takeover() -> None:
            events.append({"op": "takeover", "new_owner": reg(UC_X86_REG_EAX) & 0xFF})
            o.ret()

        def stub_noop() -> None:
            o.ret()

        def stub_vitals() -> None:
            events.append({"op": "vitals"})
            o.ret()

        def stub_actions() -> None:
            events.append({"op": "actions"})
            o.stopped = True
            o.cpu.emu_stop()

        o.stubs = {
            0xEE38: stub_say,
            0x11C3D: stub_reveal,
            0x11C73: stub_noop,
            0xD895: stub_scan,
            0xA758: stub_create,
            0x103EC: stub_send,
            0x98CC: stub_remove,
            0x81D9: stub_noop,
            0x11C1A: lambda: (o.cpu.reg_write(UC_X86_REG_EDI, 0x1F45), o.cpu.mem_write(0x1F45, bytes(4)), o.ret()),
            0x11CC9: stub_free_regions,
            0xC439: stub_nearest,
            0xD1BA: stub_takeover,
            0x10AD2: lambda: (o.cpu.reg_write(UC_X86_REG_EFLAGS, reg(UC_X86_REG_EFLAGS) & ~0x40), o.ret()),
            0x43E5: stub_noop,
            0x90E9: stub_vitals,
            0x8227: stub_actions,
        }
        o.prepare(32, 32)
        o.mode = "h"
        o.boundary = None

        # Initialize DS memory
        o.cpu.mem_write(0x6BA, struct.pack("<I", o.PARTICIPANTS))
        o.cpu.mem_write(0x6C6, bytes([participant_count]))
        o.cpu.mem_write(0x19EA, bytes([tick]))
        o.cpu.mem_write(0x1CA9, struct.pack("<I", 1000))
        o.cpu.mem_write(0x18E6, struct.pack("<II", 4096, 4096))
        o.cpu.mem_write(0x6AA, struct.pack("<I", o.POOL))
        o.cpu.mem_write(o.FS + 0x10, bytes([tick]))
        o.cpu.mem_write(o.FS + 0x142, bytes([participant_count]))
        o.cpu.mem_write(o.FS + 0x08, struct.pack("<I", o.POOL))
        o.cpu.mem_write(o.FS + 0x17F, struct.pack("<I", 1000))
        o.cpu.mem_write(o.FS + 0x04, struct.pack("<I", 4096))
        o.cpu.mem_write(o.FS + 0x00, struct.pack("<I", 4096))

        # Participants table DS:97A (16 * 0xF5)
        parts = bytearray(16 * 0xF5)
        for p in range(participant_count):
            base = p * 0xF5
            for q in range(8):
                parts[base + 0x34 + 14 * q] = 0xFF
        parts[owner * 0xF5 + 0xB9 + player] = relation
        parts[player * 0xF5 + 0xB9 + owner] = relation
        if owner_inv:
            for idx, it in enumerate(owner_inv):
                parts[owner * 0xF5 + 0xCD + idx] = it
        if player_inv:
            for idx, it in enumerate(player_inv):
                parts[player * 0xF5 + 0xCD + idx] = it
        if player_queue:
            for idx, (mtype, other) in enumerate(player_queue):
                parts[player * 0xF5 + 0x34 + 14 * idx] = mtype
                parts[player * 0xF5 + 0x34 + 14 * idx + 9] = other

        # Populate owner's object chain in POOL for 11BE0
        pool_objs = objects or []
        chain_base = owner * 0x1000
        cursor = chain_base
        obj_addrs = []
        for obj in pool_objs:
            rec = bytearray(0x40)
            rec[0] = obj.get("army", 3)
            rec[3] = obj.get("owner", owner)
            struct.pack_into("<II", rec, 4, obj.get("x", 320), obj.get("y", 320))
            rec[0x0E] = obj["template"]
            struct.pack_into("<I", rec, 0x10, 0x40)
            rec[0x19] = obj.get("hp", 100)
            struct.pack_into("<I", rec, 0x22, obj.get("mask22", 0xFFFFFFBF))
            struct.pack_into("<I", rec, 0x28, obj.get("mask28", 0))
            o.cpu.mem_write(o.POOL + cursor, bytes(rec))
            obj_addrs.append(o.POOL + cursor)
            cursor += 0x40
        struct.pack_into("<I", parts, owner * 0xF5 + 0x0E, chain_base)
        struct.pack_into("<I", parts, owner * 0xF5 + 0x09, cursor)
        o.cpu.mem_write(0x97A, bytes(parts))

        # Hermit record
        hrec = bytearray(meta["record"])
        hrec[0] = 3
        hrec[3] = owner
        hrec[0x0E] = meta["template"]
        hrec[0x19] = hp & 0xFF
        struct.pack_into("<H", hrec, 0x47, word47)
        if masks:
            for off, val in masks.items():
                struct.pack_into("<H", hrec, off, val)
        h_addr = o.POOL + 0x10000
        o.cpu.mem_write(h_addr, bytes(hrec))

        o.cpu.reg_write(UC_X86_REG_ESI, h_addr)
        o.cpu.reg_write(UC_X86_REG_EAX, 0x100)  # AH = 1
        o.run(o.WRK + meta["entry"])

        out_objs = []
        for idx, addr in enumerate(obj_addrs):
            raw = bytes(o.cpu.mem_read(addr, 0x40))
            out_objs.append({
                "template": raw[0x0E],
                "mask22": f"0x{struct.unpack_from('<I', raw, 0x22)[0]:08x}",
                "mask28": f"0x{struct.unpack_from('<I', raw, 0x28)[0]:08x}",
            })
        h_after = bytes(o.cpu.mem_read(h_addr, meta["record"]))
        return {
            "hermit": hermit_key,
            "player": player,
            "hp_in": hp,
            "relation": relation,
            "said": [f"0x{e['msg']:02x}" for e in events if e["op"] == "say"],
            "switches_sent": created_switches,
            "takeovers": sum(1 for e in events if e["op"] == "takeover"),
            "word47_after": struct.unpack_from("<H", h_after, 0x47)[0],
            "objects_after": out_objs,
        }

    # ---- Helper 2: LE:1 12588 DropAll + 12546 DropOne ----
    def run_drop_all(owner: int, inv: list[int], cx: int = 50, cy: int = 40) -> dict:
        class _DropOracle(CombatOracle):
            RANGES = {"drop": ([(0x12546, 0x125D0), (0x68A0, 0x68D8)], [])}

            def run(self, addr: int) -> None:
                self.stopped = False
                self.cpu.mem_write(self.STACK + 0xF00, struct.pack("<I", self.STOP))
                self.cpu.reg_write(UC_X86_REG_ESP, self.STACK + 0xF00)
                self.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
                self.cpu.emu_start(addr, self.STOP, count=100000)
                if not self.stopped and self.cpu.reg_read(UC_X86_REG_EIP) != self.STOP:
                    raise RuntimeError("12588 did not return")

        o = _DropOracle(code_bytes, report["fs_assignments"], constants)
        dropped: list[dict] = []

        def hook_a758() -> None:
            eax = o.cpu.reg_read(UC_X86_REG_EAX)
            ebx = o.cpu.reg_read(UC_X86_REG_EBX)
            ecx = o.cpu.reg_read(UC_X86_REG_ECX)
            edx = o.cpu.reg_read(UC_X86_REG_EDX)
            dropped.append({
                "army": eax & 0xFF,
                "owner": (eax >> 8) & 0xFF,
                "template": ebx & 0xFF,
                "cell": [ecx >> 5, edx >> 5],
            })
            o.cpu.reg_write(UC_X86_REG_EDI, o.POOL + 0x1000)
            o.ret()

        o.stubs = {0xA758: hook_a758}
        o.prepare(32, 32)
        o.mode = "drop"
        o.boundary = None
        o.cpu.mem_write(0x4191, item_table)
        a0_dat = (game_dir / "ARMY__00.DAT").read_bytes()
        t_base = o.DAT
        o.cpu.mem_write(t_base, a0_dat[4:])
        o.cpu.mem_write(0x6CA + 4, struct.pack("<I", t_base))

        parts = bytearray(16 * 0xF5)
        for idx, it in enumerate(inv):
            parts[owner * 0xF5 + 0xCD + idx] = it
        o.cpu.mem_write(0x97A, bytes(parts))

        o.cpu.reg_write(UC_X86_REG_EAX, owner << 8)
        o.cpu.reg_write(UC_X86_REG_ECX, (cy << 8) | cx)
        o.run(o.CODE + 0x12588)
        inv_after = [b for b in o.cpu.mem_read(0x97A + owner * 0xF5 + 0xCD, 20) if b != 0]
        return {
            "owner": owner,
            "inv_before": [f"0x{x:02x}" for x in inv],
            "dropped_ground_templates": [d["template"] for d in dropped],
            "inv_after": [f"0x{x:02x}" for x in inv_after],
        }

    # ---- Helper 3: Manuscript AH=8 (ARMY__03.WRK 2710 / 2780 / 278D) ----
    def run_manuscript_take(entry: int, item_code: int, ai_strength: int, mask28: int, visitor: int) -> dict:
        class _MsOracle(CombatOracle):
            RANGES = {"ms": ([], [(0x2710, 0x279A)])}

            def run(self, addr: int) -> None:
                self.stopped = False
                self.cpu.mem_write(self.STACK + 0xF00, struct.pack("<I", self.STOP))
                self.cpu.reg_write(UC_X86_REG_ESP, self.STACK + 0xF00)
                self.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
                self.cpu.emu_start(addr, self.STOP, count=100000)
                if not self.stopped and self.cpu.reg_read(UC_X86_REG_EIP) != self.STOP:
                    raise RuntimeError(f"manuscript {entry:x} did not return")

        o = _MsOracle(code_bytes, report["fs_assignments"], constants)
        ai_addr = o.POOL + 0x8000
        o.stubs = {0x1EAD8: lambda: (o.cpu.reg_write(UC_X86_REG_EDX, ai_addr), o.ret())}
        o.prepare(32, 32)
        o.mode = "ms"
        o.boundary = None
        o.cpu.mem_write(o.WRK, wrk3)
        ai_blk = bytearray(0x1A35)
        struct.pack_into("<I", ai_blk, 0x19F1, ai_strength)
        o.cpu.mem_write(ai_addr, bytes(ai_blk))

        rec = bytearray(0x40)
        rec[0] = 3
        rec[3] = 6
        rec[0x19] = 0x64
        struct.pack_into("<I", rec, 0x28, mask28)
        rec[0x31] = item_code
        m_addr = o.POOL + 0x1000
        o.cpu.mem_write(m_addr, bytes(rec))

        v_rec = bytearray(0x40)
        v_rec[3] = visitor
        v_addr = o.POOL + 0x2000
        o.cpu.mem_write(v_addr, bytes(v_rec))

        o.cpu.reg_write(UC_X86_REG_ESI, m_addr)
        o.cpu.reg_write(UC_X86_REG_EDI, v_addr)
        o.cpu.reg_write(UC_X86_REG_EAX, 0x800)  # AH = 8
        o.run(o.WRK + entry)
        ax = o.cpu.reg_read(UC_X86_REG_EAX) & 0xFFFF
        after = bytes(o.cpu.mem_read(m_addr, 0x40))
        return {
            "entry": f"0x{entry:x}",
            "ai_strength": ai_strength,
            "mask28": f"0x{mask28:x}",
            "visitor": visitor,
            "ax": f"0x{ax:04x}",
            "taken": (ax >> 8) == 0,
            "item_out": f"0x{ax & 0xFF:02x}",
            "hp_after": after[0x19],
        }

    # ---- Helper 4: Map 10 Exit (ARMY__00.WRK 3A9) ----
    def run_map10_exit(visitor_owner: int, inside: bool) -> dict:
        class _ExitOracle(CombatOracle):
            RANGES = {"exit": ([], [(0x3A9, 0x3F0)])}

            def run(self, addr: int) -> None:
                self.stopped = False
                self.cpu.mem_write(self.STACK + 0xF00, struct.pack("<I", self.STOP))
                self.cpu.reg_write(UC_X86_REG_ESP, self.STACK + 0xF00)
                self.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
                self.cpu.emu_start(addr, self.STOP, count=100000)
                if not self.stopped and self.cpu.reg_read(UC_X86_REG_EIP) != self.STOP:
                    raise RuntimeError("exit 3A9 did not return")

        o = _ExitOracle(code_bytes, report["fs_assignments"], constants)
        exit_mode = []

        def stub_area() -> None:
            mask22 = struct.unpack("<I", bytes(o.cpu.mem_read(o.cpu.reg_read(UC_X86_REG_ESI) + 0x22, 4)))[0]
            matched = 1 if (inside and ((mask22 >> visitor_owner) & 1)) else 0
            o.cpu.reg_write(UC_X86_REG_EAX, matched)
            o.cpu.reg_write(UC_X86_REG_EBX, matched)
            o.ret()

        def stub_exit() -> None:
            exit_mode.append(o.cpu.reg_read(UC_X86_REG_EAX) & 0xFF)
            o.ret()

        o.stubs = {0x11DDE: stub_area, 0x11D2E: stub_exit}
        o.prepare(32, 32)
        o.mode = "exit"
        o.boundary = None
        o.cpu.mem_write(o.WRK, wrk0)
        o.cpu.mem_write(o.FS + 0x10, bytes([0]))  # tick & 0x3f == 0

        rec = bytearray(0x40)
        struct.pack_into("<II", rec, 4, 1040, 1232)  # (32, 38)
        struct.pack_into("<I", rec, 0x22, 7)         # scenario mask 0b111
        addr = o.POOL + 0x1000
        o.cpu.mem_write(addr, bytes(rec))
        o.cpu.reg_write(UC_X86_REG_ESI, addr)
        o.cpu.reg_write(UC_X86_REG_EAX, 0x100)  # AH = 1
        o.run(o.WRK + 0x3A9)
        return {
            "visitor_owner": visitor_owner,
            "inside": inside,
            "loop_state_written": exit_mode[0] if exit_mode else 0,
            "victory": exit_mode == [3],
        }

    # ---- Helper 5: Farih/Zakir death wall-clear (ARMY__03.WRK 319C / 31D0) ----
    def run_mage_clear(other_alive: bool) -> dict:
        class _ClearOracle(CombatOracle):
            RANGES = {"mc": ([(0x11BE0, 0x11C1A)], [(0x319C, 0x31E7)])}

            def run(self, addr: int) -> None:
                self.stopped = False
                self.cpu.mem_write(self.STACK + 0xF00, struct.pack("<I", self.STOP))
                self.cpu.reg_write(UC_X86_REG_ESP, self.STACK + 0xF00)
                self.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
                self.cpu.emu_start(addr, self.STOP, count=100000)
                if not self.stopped and self.cpu.reg_read(UC_X86_REG_EIP) != self.STOP:
                    raise RuntimeError("MageClear 319C did not return")

        o = _ClearOracle(code_bytes, report["fs_assignments"], constants)
        o.stubs = {}
        o.prepare(32, 32)
        o.mode = "mc"
        o.boundary = None
        o.cpu.mem_write(o.WRK, wrk3)
        o.cpu.mem_write(0x6AA, struct.pack("<I", o.POOL))
        o.cpu.mem_write(o.FS + 0x08, struct.pack("<I", o.POOL))

        parts = bytearray(16 * 0xF5)
        c4 = 0x1000
        if other_alive:
            z = bytearray(0x40)
            z[0] = 3; z[3] = 4; z[0x0E] = 0x17; struct.pack_into("<I", z, 0x10, 0x40); z[0x19] = 100
            o.cpu.mem_write(o.POOL + c4, bytes(z))
            struct.pack_into("<I", parts, 4 * 0xF5 + 0x0E, c4)
            struct.pack_into("<I", parts, 4 * 0xF5 + 0x09, c4 + 0x40)
        else:
            struct.pack_into("<I", parts, 4 * 0xF5 + 0x0E, c4)
            struct.pack_into("<I", parts, 4 * 0xF5 + 0x09, c4)

        c6 = 0x2000
        wall_addrs = []
        for i in range(4):
            wrec = bytearray(0x40)
            wrec[0] = 3; wrec[3] = 6; wrec[0x0E] = 5; struct.pack_into("<I", wrec, 0x10, 0x40)
            struct.pack_into("<I", wrec, 0x22, 0xFFFFFFBF)
            o.cpu.mem_write(o.POOL + c6 + i * 0x40, bytes(wrec))
            wall_addrs.append(o.POOL + c6 + i * 0x40)
        struct.pack_into("<I", parts, 6 * 0xF5 + 0x0E, c6)
        struct.pack_into("<I", parts, 6 * 0xF5 + 0x09, c6 + 4 * 0x40)
        o.cpu.mem_write(0x97A, bytes(parts))

        parent = bytearray(0x40)
        parent[0] = 3; parent[3] = 4; parent[0x0E] = 0x16
        p_addr = o.POOL + 0x4000
        o.cpu.mem_write(p_addr, bytes(parent))
        fx_addr = o.POOL + 0x4100
        o.cpu.mem_write(fx_addr, bytes(0x22))

        o.cpu.reg_write(UC_X86_REG_ESI, fx_addr)
        o.cpu.reg_write(UC_X86_REG_EBX, p_addr)
        o.cpu.reg_write(UC_X86_REG_EAX, 0)  # AH = 0
        o.run(o.WRK + 0x319C)
        masks_after = [f"0x{struct.unpack('<I', bytes(o.cpu.mem_read(a + 0x22, 4)))[0]:08x}" for a in wall_addrs]
        return {"other_mage_alive": other_alive, "wall_masks_after": masks_after}

    # ---- Helper 6: Dragon Collapse (ARMY__03.WRK 279A) ----
    def run_dragon_collapse(hp_in: int, state15: int) -> dict:
        class _DrOracle(CombatOracle):
            RANGES = {"dr": ([(0x11BE0, 0x11C1A), (0x6877, 0x68A0)], [(0x279A, 0x2A6B)])}

            def run(self, addr: int) -> None:
                self.stopped = False
                self.cpu.mem_write(self.STACK + 0xF00, struct.pack("<I", self.STOP))
                self.cpu.reg_write(UC_X86_REG_ESP, self.STACK + 0xF00)
                self.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
                self.cpu.emu_start(addr, self.STOP, count=100000)
                if not self.stopped and self.cpu.reg_read(UC_X86_REG_EIP) != self.STOP:
                    raise RuntimeError("Dragon 279A did not return")

        o = _DrOracle(code_bytes, report["fs_assignments"], constants)
        o.stubs = {
            0xA416: lambda: o.ret(),
            0x9727: lambda: o.ret(),
            0x98CC: lambda: o.ret(),
            0x11DDE: lambda: (o.cpu.reg_write(UC_X86_REG_EAX, 0), o.ret()),
        }
        o.prepare(32, 32)
        o.mode = "dr"
        o.boundary = None
        o.cpu.mem_write(o.WRK, wrk3)
        o.cpu.mem_write(0x6BA, struct.pack("<I", o.PARTICIPANTS))
        o.cpu.mem_write(0x6AA, struct.pack("<I", o.POOL))
        o.cpu.mem_write(o.FS + 0x08, struct.pack("<I", o.POOL))
        o.cpu.mem_write(o.FS + 0x10, bytes([1]))

        parts = bytearray(16 * 0xF5)
        c6 = 0x2000
        trap_addrs = []
        for idx, tmpl in enumerate([7, 12]):
            tr = bytearray(0x40)
            tr[0] = 3; tr[3] = 6; tr[0x0E] = tmpl; struct.pack_into("<I", tr, 0x10, 0x40)
            struct.pack_into("<I", tr, 0x22, 0xFFFFFFBF)
            o.cpu.mem_write(o.POOL + c6 + idx * 0x40, bytes(tr))
            trap_addrs.append(o.POOL + c6 + idx * 0x40)
        struct.pack_into("<I", parts, 6 * 0xF5 + 0x0E, c6)
        struct.pack_into("<I", parts, 6 * 0xF5 + 0x09, c6 + 2 * 0x40)
        o.cpu.mem_write(0x97A, bytes(parts))

        drec = bytearray(0x40)
        drec[0] = 3; drec[3] = 6; drec[0x0E] = 27
        drec[0x15] = state15; drec[0x19] = hp_in & 0xFF
        struct.pack_into("<H", drec, 1, 0x2E5)
        d_addr = o.POOL + 0x4000
        o.cpu.mem_write(d_addr, bytes(drec))

        o.cpu.reg_write(UC_X86_REG_ESI, d_addr)
        o.cpu.reg_write(UC_X86_REG_EAX, 0x100)  # AH = 1
        o.run(o.WRK + 0x279A)
        d_after = bytes(o.cpu.mem_read(d_addr, 0x40))
        return {
            "hp_in": hp_in,
            "state15_after": d_after[0x15],
            "trap_masks_after": [f"0x{struct.unpack('<I', bytes(o.cpu.mem_read(a + 0x22, 4)))[0]:08x}" for a in trap_addrs],
        }

    # ---- Helper 7: Quest handler F5AF (Magus 3 lightnings) with full vs free inventory ----
    def run_f5af(occupied_slots: int) -> dict:
        class _QOracle(CombatOracle):
            RANGES = {"q": ([(0xF5AF, 0xF5CE), (0x1243A, 0x124A5), (0x12256, 0x12316)], [])}

            def run(self, addr: int) -> None:
                self.stopped = False
                self.cpu.mem_write(self.STACK + 0xF00, struct.pack("<I", self.STOP))
                self.cpu.reg_write(UC_X86_REG_ESP, self.STACK + 0xF00)
                self.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
                self.cpu.emu_start(addr, self.STOP, count=100000)
                if not self.stopped and self.cpu.reg_read(UC_X86_REG_EIP) != self.STOP:
                    raise RuntimeError("F5AF did not return")

        o = _QOracle(code_bytes, report["fs_assignments"], constants)
        o.stubs = {0x5593: lambda: o.ret(), 0xA4A9: lambda: o.ret()}
        o.prepare(32, 32)
        o.mode = "q"
        o.boundary = None
        o.cpu.mem_write(0x4191, item_table)
        o.cpu.mem_write(0x1972, bytes([0]))
        parts = bytearray(16 * 0xF5)
        for i in range(occupied_slots):
            parts[0xCD + i] = 0x10
        o.cpu.mem_write(0x97A, bytes(parts))
        msg_addr = o.POOL + 0x1000
        msg = bytearray(0x20)
        msg[9] = 0  # Other = player 0
        o.cpu.mem_write(msg_addr, bytes(msg))
        o.cpu.reg_write(UC_X86_REG_EDI, msg_addr)
        o.cpu.reg_write(UC_X86_REG_EBX, 6)
        o.run(o.CODE + 0xF5AF)
        inv = list(o.cpu.mem_read(0x97A + 0xCD, 20))
        received = [f"0x{x:02x}" for x in inv if x in (0x1F, 0x20, 0x21)]
        return {"occupied_before": occupied_slots, "spells_received": received}

    # Run all proof cases!
    hermit_cases = [
        # Rufin: war+mercy (Oleg/Igor/Eirik), dead, peaceful manuscript open
        run_hermit_case("rufin", player=0, hp=60, relation=2, tick=0, scan_attacker=0),
        run_hermit_case("rufin", player=0, hp=60, relation=2, tick=1, player_queue=[(0x39, 6)], objects=[{"template": 12}, {"template": 12}]),
        run_hermit_case("rufin", player=1, hp=60, relation=2, tick=1, player_queue=[(0x39, 6)], objects=[{"template": 12}, {"template": 12}]),
        run_hermit_case("rufin", player=2, hp=60, relation=2, tick=1, player_queue=[(0x39, 6)], objects=[{"template": 12}, {"template": 12}]),
        run_hermit_case("rufin", player=0, hp=0,  relation=2, tick=1, player_queue=[(0x39, 6)], objects=[{"template": 12}, {"template": 12}]),
        run_hermit_case("rufin", player=0, hp=100, relation=1, tick=0, owner_inv=[6, 7], player_inv=[8], objects=[{"template": 2}, {"template": 0x18}]),
        # Miron: war mercy 50h vs dead
        run_hermit_case("miron", player=0, hp=60, relation=2, tick=1, player_queue=[(0x50, 6)], objects=[{"template": 4}, {"template": 4}]),
        run_hermit_case("miron", player=0, hp=0,  relation=2, tick=1, player_queue=[(0x50, 6)], objects=[{"template": 4}, {"template": 4}]),
        # Efil: war mercy 50h vs dead
        run_hermit_case("efil",  player=1, hp=60, relation=2, tick=1, player_queue=[(0x50, 6)], objects=[{"template": 7}] * 8),
        run_hermit_case("efil",  player=1, hp=0,  relation=2, tick=1, player_queue=[(0x50, 6)], objects=[{"template": 7}] * 8),
        # Onis: war mercy 50h vs dead, peaceful manuscript open
        run_hermit_case("onis",  player=2, hp=60, relation=2, tick=1, player_queue=[(0x50, 6)], objects=[{"template": 5}] * 6),
        run_hermit_case("onis",  player=2, hp=0,  relation=2, tick=1, player_queue=[(0x50, 6)], objects=[{"template": 5}] * 6),
        run_hermit_case("onis",  player=2, hp=100, relation=1, tick=0, owner_inv=[0x0C, 0x0D], player_inv=[8], objects=[{"template": 2}, {"template": 0x1A}]),
        # Irvil: peaceful manuscript open + mercy 26h
        run_hermit_case("irvil", player=1, hp=100, relation=1, tick=0, owner_inv=[0x0E, 0x0D], player_inv=[8], objects=[{"template": 2}, {"template": 0x19}]),
        run_hermit_case("irvil", player=1, hp=60, relation=2, tick=1, player_queue=[(0x26, 6)], objects=[{"template": 2}, {"template": 0x19}]),
        # Magus: peace+0x14 (free=0) for Oleg/Igor/Eirik, war+0x14, answer 81h, dead
        run_hermit_case("magus", player=0, hp=100, relation=1, tick=0, player_inv=[0x14], free_regions=0),
        run_hermit_case("magus", player=1, hp=100, relation=1, tick=0, player_inv=[0x14], free_regions=0),
        run_hermit_case("magus", player=2, hp=100, relation=1, tick=0, player_inv=[0x14], free_regions=0),
        run_hermit_case("magus", player=0, hp=100, relation=2, tick=0, player_inv=[0x14], free_regions=0),
        run_hermit_case("magus", player=0, hp=100, relation=1, tick=1, player_queue=[(0x81, 6)]),
        run_hermit_case("magus", player=0, hp=0,   relation=1, tick=1, player_queue=[(0x81, 6)]),
        # Kochet: trap 81h betrayal
        run_hermit_case("kochet", player=0, hp=100, relation=1, tick=1, player_queue=[(0x81, 6)]),
    ]

    drop_cases = [
        run_drop_all(6, [0x14, 0x17]),       # Garik (blue crystal + Garik staff)
        run_drop_all(6, [0x08]),             # Kochet (Kochet staff)
        run_drop_all(6, [0x08, 0x14]),       # Kochet after player gave him blue crystal!
        run_drop_all(6, [0x07]),             # Miron
        run_drop_all(6, [0x13, 0x0D]),       # Efil
        run_drop_all(6, [0x10, 0x09]),       # Irvil
        run_drop_all(6, [0x0B]),             # Onis
        run_drop_all(6, [0x0A]),             # Rufin
    ]

    manuscript_cases = [
        run_manuscript_take(0x2710, 0x18, 0x1000, 0, 0),  # alive, locked -> refused
        run_manuscript_take(0x2710, 0x18, 0x1000, 1, 0),  # alive, unlocked (+28 bit 0) -> taken
        run_manuscript_take(0x2710, 0x18, 0x07CF, 0, 0),  # dead hermit (strength <= 7CF) -> taken!
        run_manuscript_take(0x2780, 0x19, 0x07CF, 0, 1),  # map 7 Igor, dead Irvil -> taken!
        run_manuscript_take(0x278D, 0x1B, 0x07CF, 0, 2),  # map 9 Eirik, dead Onis -> taken!
    ]

    exit_cases = [
        run_map10_exit(0, True),   # Oleg -> victory
        run_map10_exit(1, True),   # Igor -> victory
        run_map10_exit(2, True),   # Eirik -> victory
        run_map10_exit(3, True),   # AI slot 3 -> no victory
        run_map10_exit(0, False),  # Oleg outside box -> no victory
    ]

    mage_clear_cases = [
        run_mage_clear(other_alive=True),
        run_mage_clear(other_alive=False),
    ]

    dragon_cases = [
        run_dragon_collapse(hp_in=100, state15=2),
        run_dragon_collapse(hp_in=10,  state15=2),   # Red lightning (13A3) -> collapse!
        run_dragon_collapse(hp_in=0xFA, state15=2),  # Normal kill -> collapse!
    ]

    f5af_cases = [
        run_f5af(0),   # 3/3 spells received
        run_f5af(18),  # only 2 slots free -> 2/3 spells received, 0x21 dropped
        run_f5af(20),  # full inventory -> 0/3 spells received
    ]

    return {
        "hermit_scripts": hermit_cases,
        "death_drops_12588": drop_cases,
        "manuscripts_ah8": manuscript_cases,
        "map10_exit_3a9": exit_cases,
        "mage_clear_319c": mage_clear_cases,
        "dragon_collapse_279a": dragon_cases,
        "magus_reward_f5af": f5af_cases,
    }


# ---------------------------------------------------------------------------
# Port audit against current scripts/ on main
# ---------------------------------------------------------------------------

def audit_port() -> dict:
    """Verify exact port symbols and the two port-only quest deadlocks."""
    scenery_src = (ROOT / "scripts/SkirmishScenery.cs").read_text(encoding="utf-8")
    rockfall_src = (ROOT / "scripts/SkirmishRockfall.cs").read_text(encoding="utf-8")
    campaign_src = (ROOT / "scripts/SkirmishCampaign.cs").read_text(encoding="utf-8")
    messages_src = (ROOT / "scripts/SkirmishMessages.cs").read_text(encoding="utf-8")
    containers_src = (ROOT / "scripts/SkirmishContainers.cs").read_text(encoding="utf-8")
    skirmish_src = (ROOT / "scripts/Skirmish.cs").read_text(encoding="utf-8")
    ai_src = (ROOT / "scripts/SkirmishAi.cs").read_text(encoding="utf-8")
    main_src = (ROOT / "scripts/SkirmishMain.cs").read_text(encoding="utf-8")

    # Bug 1: SCN +0x4A..+0x5D (LE:1 2F4E..2F5C) never copied into SkirmishItemWorld._inventories
    init_names_fn = messages_src[messages_src.find("InitializeParticipantNames("):messages_src.find("PlayerPurse(")]
    loads_scn_inv = bool(
        re.search(r"0x4a", init_names_fn + containers_src + ai_src[:6000], re.IGNORECASE)
    )
    # Bug 2: ARMY__03:2 (Камнепад) absent from SceneryTemplates and RecordAt
    rockfall_in_scenery = '("ARMY__03.DAT", 2)' in scenery_src
    rockfall_in_record_at = "_rockfall" in campaign_src[campaign_src.find("RecordAt("):campaign_src.find("ChainRecords(")]
    # Check key symbols exist
    symbols = {
        "Skirmish.InitializeParticipantNames": "InitializeParticipantNames(" in messages_src,
        "Skirmish.SkirmishItemWorld": "class SkirmishItemWorld" in containers_src,
        "Skirmish.RecordAt": "RecordAt(int at)" in campaign_src,
        "Skirmish.InitializeRockfalls": "InitializeRockfalls(" in rockfall_src,
        "Skirmish.SceneryTemplates": "SceneryTemplates" in scenery_src,
        "OriginalRufin.OpenTheWay": "OpenTheWay(" in (ROOT / "scripts/OriginalRufin.cs").read_text(encoding="utf-8"),
        "OriginalOnis.OpenTheWay": "OpenTheWay(" in (ROOT / "scripts/OriginalOnis.cs").read_text(encoding="utf-8"),
        "OriginalHermit.OpenTheWay": "OpenTheWay(" in (ROOT / "scripts/OriginalIrvil.cs").read_text(encoding="utf-8"),
        "OriginalObjectScripts.Exit": "void Exit(" in (ROOT / "scripts/OriginalObjectScripts.cs").read_text(encoding="utf-8"),
        "OriginalObjectScripts.MageClear": "void MageClear(" in (ROOT / "scripts/OriginalObjectScripts.cs").read_text(encoding="utf-8"),
        "OriginalObjectScripts.Manuscript": "ushort Manuscript(" in (ROOT / "scripts/OriginalObjectScripts.cs").read_text(encoding="utf-8"),
        "OriginalObjectScripts.Dragon": "void Dragon(" in (ROOT / "scripts/OriginalObjectScripts.cs").read_text(encoding="utf-8"),
        "SkirmishMain.CheckBorderCrossing": "CheckBorderCrossing(" in main_src,
        "SkirmishMain.ComeBack": "ComeBack(" in main_src,
    }
    missing = [k for k, ok in symbols.items() if not ok]
    if missing:
        raise RuntimeError(f"Expected port symbols not found: {missing}")

    port_only_deadlocks = []
    if not loads_scn_inv:
        port_only_deadlocks.append({
            "id": "PORT-DEADLOCK-1",
            "event": "Синий камень (`0x14`) у Гарика (карта 6) и все посохи/предметы отшельников (`0x07..0x0B, 0x0D, 0x10, 0x13, 0x16, 0x17`)",
            "original_addr": "LE:1 2F4E..2F5C (`rep movsb` 20 байт `SCN +0x4A` → `participant +0xCD`), `LE:1 12588`",
            "port_symbols": ["Skirmish.InitializeParticipantNames", "Skirmish.SkirmishItemWorld"],
            "effect": "В порте `_inventories` всех неигровых участников пустые нули: убийство Гарика (напрямую или через Тюрьму/Заговорённого) не роняет `0x14`, убийство Кочета/Мирона/Ирвила/Эфила/Ониса/Руфина не роняет посохи, Ирвил не предлагает `5Fh` (`0x10`), Эфил не предлагает `8Dh` (`0x13`). Вся ветка синего камня (Магус `80h/81h`, 3 молнии `1Fh..21h`, 10 бессмертных `120E2`) и ветка посохов Кочета/Мирона/Эфила в обычной игре недостижимы.",
            "blocks_map10_exit": False,
        })
    if not rockfall_in_scenery and not rockfall_in_record_at:
        port_only_deadlocks.append({
            "id": "PORT-DEADLOCK-2",
            "event": "Мирное или через пощаду (`2Dh` / `26h`) открытие камнепада и рукописей 1, 2, 3 (Руфин, Ирвил, Онис)",
            "original_addr": "LE:1 11BE0 (`FS:14F`), ARMY__03.WRK `0xA9D` / `0xF70` / `0x1426` (`OpenTheWay`)",
            "port_symbols": ["Skirmish.RecordAt", "Skirmish.InitializeRockfalls", "Skirmish.SceneryTemplates", "OriginalRufin.OpenTheWay", "OriginalHermit.OpenTheWay", "OriginalOnis.OpenTheWay"],
            "effect": "`ARMY__03:2` (Камнепад) отсутствует в `Skirmish.SceneryTemplates`, а `Skirmish.InitializeRockfalls` не заносит его в `_pitRecords` или `Actors`. Поэтому `Skirmish.RecordAt` всегда возвращает `null`, и `OpenTheWay` обрывается на первой проверке (`trap == null`) уже ПОСЛЕ установки флага `+47`: камнепад не отключается, бит `+28` рукописи не ставится, повторно диалог `25h`/`2Dh` не предлагается. Взять рукописи 1–3 в порте можно только убийством отшельника (`AiStrength <= 0x7CF`).",
            "blocks_map10_exit": False,
        })

    return {
        "symbols_verified": sorted(symbols.keys()),
        "loads_scn_inventory": loads_scn_inv,
        "rockfall_in_scenery": rockfall_in_scenery,
        "rockfall_in_record_at": rockfall_in_record_at,
        "port_only_deadlocks": port_only_deadlocks,
    }


# ---------------------------------------------------------------------------
# Report generation & validation
# ---------------------------------------------------------------------------

EVENT_TABLE_ROWS = [
    {
        "event": "Переход на карту 10 и касание выхода (`ARMY__00:24` у `(32,38)` или `(18,18)`)",
        "mandatory": "Да (единственное обязательное условие победы)",
        "replacement": "Нет замены: победа `[1EC6]=3` только через `ARMY__00.WRK 3A9` (маска `+22 = 7` покрывает Олега `0`, Игоря `1`, Эйрика `2`). Путь без отшельников открыт: Олег `1→4→7→8→9(y=60..72)→10`, Игорь `7→8→9(y=60..72)→10`, Эйрик `9→10`; на карте 10 от `(0,60)` до квадрата `(32,38)` проход обходит все ямы, ёлки и Дракона.",
        "orig_stuck": "Нет (пока жив предводитель; гибель предводителя или его переманивание Кочетом по `81h` → поражение `44C0`)",
        "port_status": "Нет (`OriginalObjectScripts.Exit`, `SkirmishMain.CheckBorderCrossing`; подтверждено `campaign-finish`)",
    },
    {
        "event": "Проход `1 ↔ 2` (2 ямы `ARMY__03:12`, Руфин `39h`)",
        "mandatory": "Нет (сокращает путь Олега)",
        "replacement": "Обход через `1 → 4 → 7 → 8 → 9 → 10` (0 ловушек) или с севера `1 → 4 → 5 → 2` (после Мирона).",
        "orig_stuck": "Нет: если Руфин убит, проход `1↔2` закрыт навсегда, но карта 2 не нужна для карты 10; в войне пощада `38h→39h` (`HP≤60`) открывает ямы для всех 3 героев.",
        "port_status": "Как в оригинале (`OriginalRufin.Step`, `SkirmishCampaign.StepArrivedSwitch`, `HermitOfferChecks`)",
    },
    {
        "event": "Проход `4 ↔ 5` (2 каменных лица `ARMY__03:4`, Мирон `50h`)",
        "mandatory": "Нет",
        "replacement": "Обход к карте 10 через `4 → 7 → 8 → 9 → 10`; попасть на карту 5 можно также с севера `2 ↔ 5` (если открыт `1↔2`) или с юга `8 ↔ 5` (после Эфила) или с востока `6 ↔ 5` (после Ониса).",
        "orig_stuck": "Нет: убийство Мирона закрывает только `4↔5`, к карте 10 не блокирует; в войне пощада `4Fh→50h` открывает обе стороны (`(1,1)`).",
        "port_status": "Как в оригинале (`OriginalMiron.Step`, `SkirmishCampaign.StepArrivedSwitch`, `HermitOfferChecks`)",
    },
    {
        "event": "Проход `5 ↔ 8` (8 живых ёлок `ARMY__03:7`, Эфил `50h`)",
        "mandatory": "Нет",
        "replacement": "Обход к карте 10 через `8 → 9 → 10` (или к карте 5 через `4↔5` / `2↔5` / `6↔5`).",
        "orig_stuck": "Нет: убийство Эфила закрывает только `5↔8`; в войне пощада `4Fh→50h` открывает обе стороны (`(1,1)`).",
        "port_status": "Как в оригинале (`OriginalEfil.Step`, `SkirmishCampaign.StepArrivedSwitch`, `HermitOfferChecks`)",
    },
    {
        "event": "Проход `6 ↔ 9` (6 каменных стен `ARMY__03:5`, Онис `50h`)",
        "mandatory": "Нет (у карты 6 нет проходимого восточного края к карте 10!)",
        "replacement": "К карте 10 прямой открытый край `9 → 10` у `(127,60)`. Попасть на карту 6 (за Гариком) можно через `5 ↔ 6` или `3 ↔ 6`.",
        "orig_stuck": "Нет: убийство Ониса закрывает только `6↔9` (плюс верхняя долина карты 9 `W:38..55` — обратимый тупик, выход обратно на карту 8 открыт).",
        "port_status": "Как в оригинале (`OriginalOnis.Step`, `SkirmishCampaign.StepArrivedSwitch`, `HermitOfferChecks`)",
    },
    {
        "event": "Проход `3 → 10` (4 каменные стены `ARMY__03:5`, Магус `81h`)",
        "mandatory": "Нет",
        "replacement": "3 независимые замены: (1) убить Фариха (`0x16`) и Закира (`0x17`) на карте 3 → `ARMY__03.WRK 319C/31D0` снимает `+22=0` со всех 4 стен; (2) пробить разрушаемый забор крепости Теймура к открытому краю `(127,35..38)`; (3) идти через `9 → 10`.",
        "orig_stuck": "Нет: даже при убийстве Магуса или потере `0x14` работают все 3 замены. В войне с Магусом при наличии `0x14` он всё равно предлагает `80h→81h` (`free_regions` для `80h` не проверяется!).",
        "port_status": "Замены 1–3 работают (`OriginalObjectScripts.MageClear`, `SkirmishEffects.RunDeath`), но путь через Магуса заблокирован `PORT-DEADLOCK-1` (у Гарика нет `0x14`)",
    },
    {
        "event": "Синий камень (`0x14`, у Гарика на карте 6 → Магус `81h` / 10 бессмертных `120E2`)",
        "mandatory": "Нет (даёт стены карты 3 + 3 молнии `1Fh..21h` или 10 бессмертных)",
        "replacement": "Получение: разбить Тюрьму `(64,29)` → Заговорённый убьёт Гарика, ЛИБО убить Гарика напрямую → `LE:1 12588` роняет `0x14` (шаблон `ARMY__00:11`). Если отдан Кочету (`81h`, ловушка: крадёт до 30 ближайших юнитов!) — убить Кочета на карте 2 → `12588` роняет `0x14` обратно. Если оставлен на карте 6/2 — вернуться (`FC63`) и подобрать.",
        "orig_stuck": "Нет для карты 10; сам камень теряется только если его подобрал вражеский юнит (`DA7F`) или при `18+` занятых слотах инвентаря `F5AF` тихо не докладывает молнии `1Fh..21h`.",
        "port_status": "**ЗАСТРЕВАЕТ В ПОРТЕ (`PORT-DEADLOCK-1`):** `Skirmish.InitializeParticipantNames` / `Skirmish.SkirmishItemWorld` не читают `SCN +0x4A..+0x5D`, поэтому у Гарика `0x14` нет изначально",
    },
    {
        "event": "Посохи отшельников (`0x08` Кочет, `0x07` Мирон, `0x09` Ирвил, `0x0A` Руфин, `0x0B` Онис, `0x0D` Эфил)",
        "mandatory": "Нет (ускоряют квесты, ослабляют Фариха/Закира `121FF` и дают 10 бессмертных `120E2`)",
        "replacement": "Любой посох выпадает на землю при убийстве держащего его отшельника (`LE:1 12588`, классы `2..10`). Если посох Ирвила (`0x09`) или Эфила (`0x0D`) отдан одному отшельнику (например, Мирону или Онису) — убить получателя → `12588` роняет его снова; если оставлен на покинутой карте — вернуться (`FC63`).",
        "orig_stuck": "Нет: все посохи дублируются боем/обходом и не нужны для входа на карту 10 и её выхода.",
        "port_status": "**ЗАСТРЕВАЕТ В ПОРТЕ (`PORT-DEADLOCK-1`):** ни один отшельник не получает стартовый инвентарь из `SCN +0x4A..+0x5D` (`Skirmish.SkirmishItemWorld`)",
    },
    {
        "event": "Кристаллы из сундуков отшельников (сиреневый `0x06` к.1, шар `0x0E` к.7, розовый `0x0C` к.9)",
        "mandatory": "Нет (часть мирной цепочки к рукописям; `0x06+0x0C` открывают карту `12198`)",
        "replacement": "Как открыть сундук без войны — см. отчёт Claude (G150, не дублируется). Для рукописей кристаллы заменяются пощадой `25h→26h` в бою или убийством отшельника (`AiStrength ≤ 0x7CF`). Оставленный на карте кристалл ждёт при возврате (`FC63`).",
        "orig_stuck": "Нет: потеря или пропуск любого кристалла не мешает ни рукописям, ни карте 10.",
        "port_status": "Как в оригинале для подбора/переноса (`SkirmishContainers.PickUp`, `SkirmishCampaign.SendToMap`), подробности сундуков — G150",
    },
    {
        "event": "Рукописи 1, 2, 3 (`ARMY__03:24..26`, `WRK 2710/2780/278D`, карты 1, 7, 9)",
        "mandatory": "Нет (текст-подсказка про Красную молнию; код выхода `3A9` рукописи не проверяет)",
        "replacement": "3 способа взять каждую: (1) мирная цепочка (кристалл + посох + посох Кочета `0x08` → `2Dh` `OpenTheWay`); (2) в войне ранить отшельника до `HP≤60` (после открытия прохода) → пощада `25h→26h` (`OpenTheWay`); (3) убить отшельника → `AiStrength ≤ 0x7CF` разрешает `AH=8` любому герою (камнепад `ARMY__03:2` можно пробежать).",
        "orig_stuck": "Нет: даже при убийстве отшельника рукопись остаётся доступной (`2710` проверяет `AiStrength ≤ 0x7CF`).",
        "port_status": "**ЗАСТРЕВАЕТ В ПОРТЕ (`PORT-DEADLOCK-2`):** способы 1 и 2 всегда ломаются в `Skirmish.RecordAt` (`ARMY__03:2` не найден → `OpenTheWay` обрывается, выставив `+47`); работает только способ 3 (убийство, `OriginalObjectScripts.Manuscript`)",
    },
    {
        "event": "Дракон на карте 10 (`ARMY__03:27`, `WRK 279A`) и 3 молнии Магуса (`0x1F..0x21`)",
        "mandatory": "Нет (выход `(32,38)` достижим в обход Дракона, ёлок и ям)",
        "replacement": "1) Обойти южнее хребта (`y=58..65` → восток → север к `(32,38)`), не будя Дракона; 2) убить Дракона обычным войском (`HP=100`, броня `0`, `flags=0x4040` без бита `0x8000`) → `Collapse` снимает `+22=0` со всех ёлок и ям; 3) Красная молния `0x1F` (`13A3`) сразу роняет `HP` до `0x0A` → `Collapse` (зелёная `0x20` и жёлтая `0x21` урона не наносят).",
        "orig_stuck": "Нет: Дракон и 3 молнии полностью опциональны для победы.",
        "port_status": "Обход и обычный бой работают (`OriginalObjectScripts.Dragon`, `Skirmish.Attackable`); Красная молния `0x1F` (`OriginalArmy00Effects.Run`) недостижима в кампании из-за `PORT-DEADLOCK-1`",
    },
]


def check_no_constant_columns(rows: list[list[str]], headers: list[str], table_name: str) -> None:
    if len(rows) < 2:
        return
    for col in range(len(headers)):
        vals = {r[col] for r in rows}
        if len(vals) == 1:
            raise ValueError(f"Constant column in {table_name}: '{headers[col]}' = {next(iter(vals))!r}")


def render_markdown(data: dict) -> str:
    lines: list[str] = []
    lines.append("# Можно ли застрять по дороге к карте 10 (G152)")
    lines.append("")
    lines.append("Отчёт сгенерирован автоматически командой `NORTHWIND_GAME=<dir> python3 tools/campaign_deadlocks_audit.py --write`.")
    lines.append("Опирается на [campaign-route.md](campaign-route.md), [campaign-guide.md](campaign-guide.md), [campaign-finish.md](campaign-finish.md) и проверку `hermit-passages` (не дублируя их). Вопрос, как взять предмет из сундука отшельника без войны, ведёт Claude (**G150**): в этом отчёте он не разбирается.")
    lines.append("")
    lines.append("## Короткий ответ")
    lines.append("")
    lines.append("- **В оригинале — застрять на пути к карте 10 и её выходу НЕЛЬЗЯ** (ни за Олега `0`, ни за Игоря `1`, ни за Эйрика `2`, пока жив предводитель). Ни один отшельник, проход, посох, кристалл, рукопись или убийство Дракона не являются обязательными: для всех трёх героев существует открытый маршрут без единой ловушки отшельников (`Олег: 1→4→7→8→9→10`, `Игорь: 7→8→9→10`, `Эйрик: 9→10`), а на карте 10 выход `ARMY__00:24` у `(32,38)` (квадрат `14×14`, `WRK 3A9`, маска `+22 = 7`) достижим пешком от западного входа `(0,60)` в обход Дракона, ям и живых ёлок. Единственные необратимые проигрыши — гибель предводителя (`44C0`) или передача его Кочету по ответу `81h` (если у игрока ≤ 30 юнитов рядом с Кочетом).")
    lines.append("- **В порте — к выходу карты 10 застрять тоже нельзя** (тот же открытый путь работает), **но две побочные квестовые ветки в порте застревают, хотя в оригинале работают** — см. список сразу ниже.")
    lines.append("")

    # Dedicated top list of port-only deadlocks
    lines.append("## Где порт застревает, а оригинал — нет")
    lines.append("")
    port_bugs = data["port_audit"]["port_only_deadlocks"]
    if not port_bugs:
        lines.append("На текущем `main` порт-специфичных застреваний не обнаружено.")
    else:
        for idx, bug in enumerate(port_bugs, 1):
            syms = ", ".join(f"`{s}`" for s in bug["port_symbols"])
            lines.append(f"{idx}. **`{bug['id']}` — {bug['event']}**")
            lines.append(f"   - **Оригинал:** {bug['original_addr']} (подтверждено исполнением в Unicorn).")
            lines.append(f"   - **Порт (`main`):** {syms}.")
            lines.append(f"   - **Что происходит в игре:** {bug['effect']}")
    lines.append("")

    # Main required table: событие -> чем заменить -> можно ли застрять в оригинале -> то же в порте (символ)
    lines.append("## События по дороге к карте 10 и её выходу")
    lines.append("")
    headers = ["Событие", "Обязательно?", "Чем заменить", "Можно ли застрять в оригинале", "То же в порте (символ)"]
    rows = [[r["event"], r["mandatory"], r["replacement"], r["orig_stuck"], r["port_status"]] for r in EVENT_TABLE_ROWS]
    check_no_constant_columns(rows, headers, "events")
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")

    # Route BFS summary across all 3 heroes
    lines.append("## Проходимость карт 1–10 (BFS по `AC63`/`D12C` и мостам)")
    lines.append("")
    lines.append("Проверены все 10 карт кампании (`MAP_1_01..10.MAP` + `SCENA_01..10.SCN`) в двух режимах: с открытыми ловушками и с полностью закрытыми ямами (`12`), лицами (`4`), стенами (`5`), ёлками (`7`) и зоной Дракона (`27`).")
    lines.append("")
    h_headers = ["Герой (слот)", "Старт", "Кратчайший путь (ловушки открыты)", "Путь без единой ловушки отшельников", "Шагов на карте 10 от `(0,60)` до квадрата `(32,38)`"]
    m10_steps_m9 = data["connectivity"]["maps_traps_closed"][9]["exits"][1]["arrivals"]["from_M9_y60"]["steps_to_exit_box"]
    m10_steps_m3 = data["connectivity"]["maps_traps_closed"][9]["exits"][1]["arrivals"]["from_M3_y36"]["steps_to_exit_box"]
    h_rows = []
    for h in HEROES:
        hr = data["connectivity"]["hero_routes"][h["name"]]
        open_str = " → ".join(str(m) for m in hr["shortest_open_maps"])
        free_str = " → ".join(str(m) for m in hr["shortest_trap_free_maps"])
        h_rows.append([
            f"{h['name']} (`{h['slot']}`)",
            f"карта {h['start_map']} `({hr['start_cell'][0]},{hr['start_cell'][1]})`",
            open_str,
            free_str,
            f"{m10_steps_m9} (через к.9) / {m10_steps_m3} (через к.3)",
        ])
    # Note: last column would be identical for all 3 heroes -> avoid constant column by reporting step count in prose!
    h_headers2 = ["Герой (слот)", "Старт", "Кратчайший путь (ловушки открыты)", "Открытый путь без ловушек", "Переходов без ловушек"]
    h_rows2 = []
    for h in HEROES:
        hr = data["connectivity"]["hero_routes"][h["name"]]
        open_str = " → ".join(str(m) for m in hr["shortest_open_maps"])
        free_str = " → ".join(str(m) for m in hr["shortest_trap_free_maps"])
        h_rows2.append([
            f"{h['name']} (`{h['slot']}`)",
            f"карта {h['start_map']} `({hr['start_cell'][0]},{hr['start_cell'][1]})`",
            open_str,
            free_str,
            str(len(hr["shortest_trap_free_maps"]) - 1),
        ])
    check_no_constant_columns(h_rows2, h_headers2, "hero_routes")
    lines.append("| " + " | ".join(h_headers2) + " |")
    lines.append("| " + " | ".join(["---", "---", "---", "---", "---:"]) + " |")
    for row in h_rows2:
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")
    m10_open_m3 = data["connectivity"]["maps_open"][9]["exits"][1]["arrivals"]["from_M3_y36"]["steps_to_exit_box"]
    lines.append(f"- **Карта 10 (`SCENA_10.SCN`):** оба выхода `ARMY__00:24` — `(18,18)` и `(32,38)` — лежат в главной связной области даже при всех закрытых ямах (`12`), живых ёлках (`7`) и зоне Дракона (`27`). От западного входа `(0,60)` (с карты 9, `10AD2` ставит на `(2,60)`) до квадрата `14×14` вокруг `(32,38)` ровно **{m10_steps_m9} шагов** по открытой земле южнее хребта; тогда как вход с карты 3 у `(2,36)` при активных ловушках и Драконе упирается в карман перед Драконом (при отключённых ловушках после гибели Дракона — **{m10_open_m3} шагов**).")
    lines.append(f"- **Карта 6:** восточный край к карте 10 **полностью непроходим** (`map6_has_east_exit_to_map10 = {data['connectivity']['map6_has_east_exit_to_map10']}`), попасть на карту 10 можно только с карты 9 `(127,60)` или с карты 3 `(127,35..39)`. Южный край карты 6 разбит на две долины (`38..43` и `52..57`), обе закрыты стенами Ониса.")
    lines.append("- **Обратимые тупики (не застревания):** на карте 9 верхняя западная долина (`W: 38..55`, `N: 41..45`) не ведёт к выходу `(127,60)`, но из неё всегда можно вернуться на запад на карту 8 и зайти южнее (`W: 60..72`). На карте 4 северный карман (`N: 30..65`) аналогично выходит обратно на карту 1.")
    lines.append("- **Небольшое отличие по героям в `ARMY__03.WRK`:** у Магуса (`1B35`), Ониса (`FBF`) и Ирвила (`1494`) есть оригинальный баг регистра `AL` (`Leftover(p)`: `0` для Олега, `2` для Игоря, `3` для Эйрика), влияющий только на анти-застройку и поиск `59h` в войне; обязательный обмен синего камня `80h→81h`, пощада `39h`/`50h`/`26h` и выход `ARMY__00.WRK 3A9` (маска `7`) работают одинаково для всех трёх героев.")
    lines.append("")

    # Live Unicorn proof summary table
    lines.append("## Подтверждение исполнением x86/WRK в Unicorn")
    lines.append("")
    u = data["unicorn_proofs"]
    p_headers = ["Проверка (адрес x86 / WRK)", "Условие", "Исполненный результат"]
    p_rows = [
        [
            "Руфин `ARMY__03.WRK 0x8EC` (пощада `39h` / смерть)",
            "Олег/Игорь/Эйрик (`HP=60`, война) vs `HP=0`",
            f"Живой: `said={u['hermit_scripts'][1]['said']}`, ямы `+22` сняты, выключатель в `{u['hermit_scripts'][1]['switches_sent'][0]['place']}` для всех 3 героев; мёртвый (`HP=0`): `said={u['hermit_scripts'][4]['said']}`, выключателей `0`",
        ],
        [
            "Мирон `0x16C8` / Эфил `0x2111` / Онис `0xDBF`",
            "Пощада `50h` (война) vs `HP=0`",
            f"Живые: Мирон → `{u['hermit_scripts'][6]['switches_sent'][0]['place']}`, Эфил → `{u['hermit_scripts'][8]['switches_sent'][0]['place']}`, Онис → `{u['hermit_scripts'][10]['switches_sent'][0]['place']}`; при `HP=0` выключатели не шлются",
        ],
        [
            "Магус `ARMY__03.WRK 0x1A6E` (синий камень `0x14`)",
            "Мир (`free=0`, 3 героя) / война + `0x14` / ответ `81h` / `HP=0`",
            f"Мир и война оба дают `{u['hermit_scripts'][15]['said']}` даже при `free=0`; ответ `81h` шлёт `{len(u['hermit_scripts'][19]['switches_sent'])}` выключателя в `{u['hermit_scripts'][19]['switches_sent'][0]['place']}` и говорит `{u['hermit_scripts'][19]['said']}`; при `HP=0` молчит",
        ],
        [
            "Кочет `ARMY__03.WRK 0x2499` (ловушка `81h`)",
            "Игрок отдал `0x14` Кочету вместо Магуса",
            f"Отвечает `{u['hermit_scripts'][21]['said']}` и переманивает ближайших юнитов (`takeovers={u['hermit_scripts'][21]['takeovers']}`); затем убийство Кочета (`12588`) роняет `0x08` и `0x14` (шаблоны `{u['death_drops_12588'][2]['dropped_ground_templates']}`)",
        ],
        [
            "Выпадение предметов при смерти `LE:1 12588` → `12546`",
            "Инвентарь из `SCN +0x4A..+0x5D` всех 8 отшельников с предметами",
            f"Гарик `{u['death_drops_12588'][0]['inv_before']}` → шаблоны `{u['death_drops_12588'][0]['dropped_ground_templates']}`; Кочет `{u['death_drops_12588'][1]['inv_before']}` → `{u['death_drops_12588'][1]['dropped_ground_templates']}`; инвентарь после пуст у всех 8",
        ],
        [
            "Рукописи `ARMY__03.WRK 2710 / 2780 / 278D` (`AH=8`)",
            "Отшельник жив (`+28=0` vs `+28=1`) vs мёртв (`AiStrength ≤ 0x7CF`)",
            f"Жив и закрыто: `AX={u['manuscripts_ah8'][0]['ax']}` (отказ); открыто `+28`: `AX={u['manuscripts_ah8'][1]['ax']}`; мёртв (`0x7CF`): `AX={u['manuscripts_ah8'][2]['ax']}/{u['manuscripts_ah8'][3]['ax']}/{u['manuscripts_ah8'][4]['ax']}` (взято без квеста!)",
        ],
        [
            "Смерть Фариха и Закира `ARMY__03.WRK 319C`",
            "Второй маг жив vs оба мертвы",
            f"Жив: стены `{u['mage_clear_319c'][0]['wall_masks_after'][0]}`; оба мертвы: все 4 стены `{u['mage_clear_319c'][1]['wall_masks_after'][0]}` (проход `3→10` открыт без Магуса)",
        ],
        [
            "Дракон `ARMY__03.WRK 279A` и награда Магуса `LE:1 F5AF`",
            "HP=100 vs HP=10 (Красная молния) / переполнение инвентаря (18/20 слотов)",
            f"При `HP=10` (и `HP≤0`): состояние `+15={u['dragon_collapse_279a'][1]['state15_after']}`, маски ёлок/ям `{u['dragon_collapse_279a'][1]['trap_masks_after']}`; `F5AF`: при 0 занятых слотах `{u['magus_reward_f5af'][0]['spells_received']}`, при 18 — `{u['magus_reward_f5af'][1]['spells_received']}`, при 20 — `{u['magus_reward_f5af'][2]['spells_received']}`",
        ],
        [
            "Выход карты 10 `ARMY__00.WRK 3A9`",
            "Олег (`0`), Игорь (`1`), Эйрик (`2`), ИИ (`3`) внутри vs Олег снаружи",
            f"Олег/Игорь/Эйрик внутри → `[1EC6]={u['map10_exit_3a9'][0]['loop_state_written']}` (победа); слот 3 и снаружи → `[1EC6]={u['map10_exit_3a9'][3]['loop_state_written']}`",
        ],
    ]
    check_no_constant_columns(p_rows, p_headers, "unicorn_proofs")
    lines.append("| " + " | ".join(p_headers) + " |")
    lines.append("| " + " | ".join(["---"] * 3) + " |")
    for row in p_rows:
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")

    # Provenance
    lines.append("## Воспроизводимость и контрольные суммы")
    lines.append("")
    lines.append("- Инструмент: `tools/campaign_deadlocks_audit.py` (`--write` / `--check`), фикстура: `tests/fixtures/campaign-deadlocks.json`, тесты и поломки: `tests/test_campaign_deadlocks.py`.")
    if data.get("binary_hashes"):
        bh = data["binary_hashes"]
        lines.append(f"- Контрольные суммы (`NORTHWIND_GAME`): `NORWIND.EXE` `{bh['NORWIND.EXE'][:16]}…`, `ARMY__03.WRK` `{bh['ARMY__03.WRK'][:16]}…`, `ARMY__00.WRK` `{bh['ARMY__00.WRK'][:16]}…`, `GAME.EPI` `{bh['GAME.EPI'][:16]}…`.")
    lines.append("")
    return "\n".join(lines)


def build_payload(game_dir: Path) -> dict:
    templates = json.loads((ROOT / "assets/imported/templates.json").read_text(encoding="utf-8"))["armies"]
    binary_hashes = {
        name: sha256_file(game_dir / name)
        for name in ("NORWIND.EXE", "ARMY__03.WRK", "ARMY__00.WRK", "GAME.EPI")
    }
    connectivity = compute_campaign_routes(templates, block_traps=True)
    unicorn_proofs = run_unicorn_proofs(game_dir)
    port_audit = audit_port()
    return {
        "task": "G152",
        "binary_hashes": binary_hashes,
        "connectivity": connectivity,
        "unicorn_proofs": unicorn_proofs,
        "port_audit": port_audit,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="G152 campaign deadlocks audit")
    ap.add_argument("--game", default=os.environ.get("NORTHWIND_GAME", ""), help="Path to original game dir (or NORTHWIND_GAME)")
    ap.add_argument("--write", action="store_true", help="Write fixture and markdown report")
    ap.add_argument("--check", action="store_true", help="Verify fixture and markdown report")
    args = ap.parse_args()

    if not args.write and not args.check:
        ap.error("Pass --write or --check")

    game_dir = Path(args.game) if args.game else None

    if args.write:
        if not game_dir or not (game_dir / "NORWIND.EXE").is_file():
            raise SystemExit("Set NORTHWIND_GAME or pass --game <dir> for --write")
        payload = build_payload(game_dir)
        md = render_markdown(payload)
        FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        DOC_PATH.write_text(md, encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH.relative_to(ROOT)} and {DOC_PATH.relative_to(ROOT)}")
        return 0

    # --check
    saved = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    templates = json.loads((ROOT / "assets/imported/templates.json").read_text(encoding="utf-8"))["armies"]
    live_conn = compute_campaign_routes(templates, block_traps=True)
    if live_conn != saved["connectivity"]:
        raise SystemExit("Connectivity mismatch vs fixture!")
    live_port = audit_port()
    if live_port != saved["port_audit"]:
        raise SystemExit("Port audit mismatch vs fixture!")
    if game_dir and (game_dir / "NORWIND.EXE").is_file():
        live_payload = build_payload(game_dir)
        if live_payload != saved:
            raise SystemExit("Live Unicorn payload mismatch vs fixture!")
        mode = "live Unicorn + BFS + port"
    else:
        mode = "offline BFS + port + doc"
    expected_md = render_markdown(saved)
    actual_md = DOC_PATH.read_text(encoding="utf-8")
    if actual_md != expected_md:
        raise SystemExit(f"Document out of date: {DOC_PATH.relative_to(ROOT)}")
    print(f"OK ({mode}): {FIXTURE_PATH.relative_to(ROOT)} and {DOC_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
