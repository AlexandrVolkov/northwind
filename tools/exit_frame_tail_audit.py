#!/usr/bin/env python3
"""G157: End-of-frame tail after leader departure (LE:1 103EC -> 319F..3221).

Executes real DOS map loads (2D9E + native 103EC->10802 arrivals for maps 2 and 6)
and full native frame steps (LE:1 319F..3221) in Unicorn across maps 1, 2, 6, and 7.

For each case, runs two (or three for port-order proofs) variants on identical
pre-exit memory state:
  - full_tail:      original LE:1 319F..3221 (103EC inside 42BB, then rest of
                    42BB, 96CD, D3E5, 11B4E, 12383, 44C0, F5CE, 1E7EA, 9BF9, 9C57)
  - immediate_cut:  stops immediately at 1078F when 103EC returns with [1EC6]=1
                    (skipping the entire frame tail)
  - port_deferred:  (for port-order proof cases) mimics Skirmish.CrossBorder ->
                    Skirmish.Tick(WorldStep(0)) -> SkirmishMain.CheckBorderCrossing ->
                    Skirmish.Depart: leader remains alive on the border cell during the
                    tail of 42BB..321C and 103EC executes only after 321C.

Measures exact differences in BOTH the departed map (DS/pool/stores/HP/relations/
messages/clock/RNG) and the departing squad (record (dest, 0x22) in the save file).

Usage:
  NORTHWIND_GAME=/path/to/game python3 tools/exit_frame_tail_audit.py --write
  NORTHWIND_GAME=/path/to/game python3 tools/exit_frame_tail_audit.py --check
  python3 tools/exit_frame_tail_audit.py --check   # offline fixture/doc check
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "exit-frame-tail.json"
DOC_PATH = ROOT / "docs" / "campaign-transition.md"
G157_START = "<!-- G157:START -->"
G157_END = "<!-- G157:END -->"
FB_BASE = 0x5000000
STOP = 0x100000

PORT_SYMBOLS: list[tuple[str, str, str]] = [
    ("Skirmish.CrossBorder", "scripts/SkirmishBorder.cs", r"\bbool\s+CrossBorder\s*\("),
    ("Skirmish.Tick", "scripts/Skirmish.cs", r"\bvoid\s+Tick\s*\("),
    ("Skirmish.WorldStep", "scripts/Skirmish.cs", r"\bvoid\s+WorldStep\s*\("),
    ("Skirmish.Advance", "scripts/Skirmish.cs", r"\bvoid\s+Advance\s*\("),
    ("Skirmish.Depart", "scripts/SkirmishRevisit.cs", r"\bbool\s+Depart\s*\("),
    ("SkirmishMain.CheckBorderCrossing", "scripts/SkirmishMain.cs", r"\bbool\s+CheckBorderCrossing\s*\("),
]

# 12 cases across maps 1, 2, 6, and 7:
# - 10 primary cases comparing full_tail (original) vs immediate_cut (stop after 103EC)
# - 2 port-order proof cases also comparing port_deferred (tail runs before 103EC)
CASE_SPECS: list[dict[str, Any]] = [
    {
        "id": "m1_peaceful_south",
        "map": 1,
        "player": 0,
        "route": [1],
        "transit_exits": {},
        "border": [14, 127],
        "dest_place": [0, 1],
        "dest_map": 4,
        "edge": "S",
        "warmup_frames": 4,
        "kind": "peaceful",
        "compare_port_deferred": False,
        "summary": "Мирный уход Олега на юг в карту 4 на обычном кадре",
    },
    {
        "id": "m1_companion_same_pass",
        "map": 1,
        "player": 0,
        "route": [1],
        "transit_exits": {},
        "border": [127, 37],
        "dest_place": [1, 0],
        "dest_map": 2,
        "edge": "E",
        "warmup_frames": 4,
        "kind": "companion_same_pass",
        "companion_border": [127, 38],
        "compare_port_deferred": False,
        "summary": "Олег и воин позади него в цепочке слота 0 одновременно заканчивают шаг на восточном крае",
    },
    {
        "id": "m1_combat_and_msg_expire",
        "map": 1,
        "player": 0,
        "route": [1],
        "transit_exits": {},
        "border": [14, 127],
        "dest_place": [0, 1],
        "dest_map": 4,
        "edge": "S",
        "warmup_frames": 34,
        "kind": "combat_and_msg",
        "compare_port_deferred": False,
        "summary": "Враг слота 3 наносит удар оставшемуся воину игрока в хвосте 42BB + истекает сообщение в EEBB",
    },
    {
        "id": "m2_peaceful_east",
        "map": 2,
        "player": 0,
        "route": [1, 2],
        "transit_exits": {1: [127, 37]},
        "border": [127, 15],
        "dest_place": [2, 0],
        "dest_map": 3,
        "edge": "E",
        "warmup_frames": 4,
        "kind": "peaceful",
        "compare_port_deferred": False,
        "summary": "Мирный уход Олега (приход 1->2) на восток с плотной карты 2 (152+37+26 объектов ИИ)",
    },
    {
        "id": "m2_ai_build_and_pop",
        "map": 2,
        "player": 0,
        "route": [1, 2],
        "transit_exits": {1: [127, 37]},
        "border": [38, 127],
        "dest_place": [1, 1],
        "dest_map": 5,
        "edge": "S",
        "warmup_frames": 122,
        "kind": "ai_build_and_pop",
        "compare_port_deferred": False,
        "summary": "Уход с карты 2 на кадре 122: в остатке 42BB слот 5 закладывает здание (трата запасов), в D40C растёт население, 1E7EA тратит ГСЧ",
    },
    {
        "id": "m2_melee_left_behind",
        "map": 2,
        "player": 0,
        "route": [1, 2],
        "transit_exits": {1: [127, 37]},
        "border": [0, 39],
        "dest_place": [0, 0],
        "dest_map": 1,
        "edge": "W",
        "warmup_frames": 28,
        "kind": "melee_left_behind",
        "compare_port_deferred": False,
        "summary": "Уход Олега с карты 2 во время стычки слотов 3 и 5 в хвосте 42BB (потеря HP в покинутой карте)",
    },
    {
        "id": "m6_peaceful_south",
        "map": 6,
        "player": 0,
        "route": [1, 2, 5, 6],
        "transit_exits": {1: [127, 37], 2: [38, 127], 5: [127, 60]},
        "border": [39, 127],
        "dest_place": [2, 2],
        "dest_map": 9,
        "edge": "S",
        "warmup_frames": 4,
        "kind": "peaceful",
        "compare_port_deferred": False,
        "summary": "Мирный уход Олега (приход 1->2->5->6) на юг с карты 6 (154+37+48 объектов)",
    },
    {
        "id": "m6_ai_build_and_msg",
        "map": 6,
        "player": 0,
        "route": [1, 2, 5, 6],
        "transit_exits": {1: [127, 37], 2: [38, 127], 5: [127, 60]},
        "border": [0, 26],
        "dest_place": [1, 1],
        "dest_map": 5,
        "edge": "W",
        "warmup_frames": 124,
        "kind": "ai_build_and_msg",
        "compare_port_deferred": False,
        "summary": "Уход с карты 6 на кадре 124: в остатке 42BB слот 3 закладывает здание (трата запасов) + истекает сообщение EEBB",
    },
    {
        "id": "m7_peaceful_north",
        "map": 7,
        "player": 1,
        "route": [7],
        "transit_exits": {},
        "border": [2, 0],
        "dest_place": [0, 1],
        "dest_map": 4,
        "edge": "N",
        "warmup_frames": 4,
        "kind": "peaceful",
        "compare_port_deferred": False,
        "summary": "Мирный уход Игоря (слот 1) на север в карту 4 (слоты 2..7 идут после него в 42BB)",
    },
    {
        "id": "m7_companion_and_ai_build",
        "map": 7,
        "player": 1,
        "route": [7],
        "transit_exits": {},
        "border": [127, 53],
        "dest_place": [1, 2],
        "dest_map": 8,
        "edge": "E",
        "warmup_frames": 124,
        "kind": "companion_and_ai_build",
        "companion_border": [127, 54],
        "compare_port_deferred": False,
        "summary": "Игорь и его рабочий позади в цепочке слота 1 выходят на восток на кадре 124 (плюс Завод слота 3 в остатке 42BB и EEBB)",
    },
    {
        "id": "m1_port_hero_under_attack",
        "map": 1,
        "player": 0,
        "route": [1],
        "transit_exits": {},
        "border": [14, 127],
        "dest_place": [0, 1],
        "dest_map": 4,
        "edge": "S",
        "warmup_frames": 28,
        "kind": "port_hero_under_attack",
        "compare_port_deferred": True,
        "summary": "Враг слота 3 бьёт Олега на самой границе в кадре ухода: в оригинале 103EC спасает Олега, при отложенном Depart он получает удар",
    },
    {
        "id": "m7_port_item_and_pop",
        "map": 7,
        "player": 1,
        "route": [7],
        "transit_exits": {},
        "border": [2, 0],
        "dest_place": [0, 1],
        "dest_map": 4,
        "edge": "N",
        "warmup_frames": 4,
        "kind": "port_item_and_pop",
        "compare_port_deferred": True,
        "summary": "Игорь уходит с активным Синим кристаллом в +0xCD: в оригинале 103EC очищает +0xCD до 12383, при отложенном Depart предмет тикает лишний раз",
    },
]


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


def signed_hp(val: int) -> int:
    return val - 256 if val >= 128 else val


def parse_save_container(data: bytes) -> dict[int, bytes]:
    if len(data) < 4:
        return {}
    count = struct.unpack_from("<I", data, 0)[0]
    pos = 4
    out: dict[int, bytes] = {}
    for _ in range(count):
        if pos + 8 > len(data):
            break
        size, key = struct.unpack_from("<II", data, pos)
        pos += 8
        out[key] = data[pos : pos + size]
        pos += size
    return out


def parse_transfer_0x22(data: bytes, dest_place: list[int], player: int) -> dict[str, Any]:
    key = (dest_place[1] << 24) | (dest_place[0] << 16) | 0x22
    recs = parse_save_container(data)
    raw = recs.get(key)
    if raw is None:
        return {"present": False, "key": hex(key), "squad_count": 0, "squad": [], "stores": None, "inventory": [], "sha256": None}
    part_off = player * 0xF5
    part = raw[part_off : part_off + 0xF5]
    stores = [struct.unpack_from("<I", part, o)[0] for o in (0x18, 0x1C, 0x20)]
    inventory = [b for b in part[0xCD : 0xCD + 20] if b != 0]
    used = struct.unpack_from("<I", raw, 0xF50 + player * 4)[0]
    seg_end = 0xF90 + (player + 1) * 0x2000
    seg_start = seg_end - used
    seg = raw[seg_start:seg_end]
    squad: list[dict[str, Any]] = []
    pos = 0
    while pos + 0x20 <= len(seg):
        sz = struct.unpack_from("<I", seg, pos + 0x10)[0]
        if sz == 0 or pos + sz > len(seg):
            break
        rec = seg[pos : pos + sz]
        squad.append({
            "army": rec[0],
            "template": rec[0x0E],
            "hp": signed_hp(rec[0x19]),
            "x": struct.unpack_from("<I", rec, 4)[0] >> 5,
            "y": struct.unpack_from("<I", rec, 8)[0] >> 5,
            "size": sz,
        })
        pos += sz
    squad.sort(key=lambda u: (u["army"], u["template"], u["x"], u["y"], u["hp"]))
    return {
        "present": True,
        "key": hex(key),
        "used_bytes": used,
        "squad_count": len(squad),
        "squad": squad,
        "stores": stores,
        "inventory": inventory,
        "sha256": hashlib.sha256(raw).hexdigest()[:16],
    }


def call_43e5(cpu, base: int, esi_addr: int, val: int) -> None:
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESI, UC_X86_REG_ESP

    cpu.mem_write(0x80000, struct.pack("<I", STOP))
    cpu.reg_write(UC_X86_REG_ESI, esi_addr)
    cpu.reg_write(UC_X86_REG_EAX, val)
    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
    cpu.emu_start(base + 0x43E5, STOP, count=200_000)


def move_unit_with_occ(cpu, base: int, pool: int, unit_addr: int, cx: int, cy: int) -> None:
    call_43e5(cpu, base, unit_addr, 0)
    cpu.mem_write(unit_addr + 4, struct.pack("<II", cx * 32 + 16, cy * 32 + 16))
    call_43e5(cpu, base, unit_addr, unit_addr - pool)


def reveal_fog_box(cpu, cx: int, cy: int, radius: int = 3) -> None:
    read = lambda a, n: bytes(cpu.mem_read(a, n))
    u32 = lambda a: struct.unpack("<I", read(a, 4))[0]
    w = u32(0x18DE)
    h = u32(0x18E2)
    fog = u32(0x18DA)
    for yy in range(max(0, cy - radius), min(h, cy + radius + 1)):
        for xx in range(max(0, cx - radius), min(w, cx + radius + 1)):
            cpu.mem_write(fog + yy * w + xx, bytes([0xFF]))


def declare_mutual_war(cpu, slot_a: int, slot_b: int) -> None:
    read = lambda a, n: bytes(cpu.mem_read(a, n))
    u32 = lambda a: struct.unpack("<I", read(a, 4))[0]
    pa = 0x97A + slot_a * 0xF5
    pb = 0x97A + slot_b * 0xF5
    cpu.mem_write(pa + 0x12, struct.pack("<I", u32(pa + 0x12) | (1 << slot_b)))
    cpu.mem_write(pb + 0x12, struct.pack("<I", u32(pb + 0x12) | (1 << slot_a)))
    cpu.mem_write(pa + 0xB9 + slot_b, bytes([2]))
    cpu.mem_write(pb + 0xB9 + slot_a, bytes([2]))


def list_slot_objects(cpu, slot: int) -> list[dict[str, Any]]:
    read = lambda a, n: bytes(cpu.mem_read(a, n))
    u32 = lambda a: struct.unpack("<I", read(a, 4))[0]
    pool = u32(0x6AA)
    p = 0x97A + slot * 0xF5
    cur = u32(p + 0x0E)
    end = u32(p + 0x09)
    objs: list[dict[str, Any]] = []
    guard = 0
    while cur < end and guard < 2000:
        sz = u32(pool + cur + 0x10)
        if sz == 0:
            break
        rec = read(pool + cur, min(sz, 0x40))
        objs.append({
            "offset": cur,
            "addr": pool + cur,
            "army": rec[0],
            "template": rec[0x0E],
            "hp": signed_hp(rec[0x19]),
            "x": struct.unpack_from("<I", rec, 4)[0] >> 5,
            "y": struct.unpack_from("<I", rec, 8)[0] >> 5,
            "size": sz,
            "flags17": struct.unpack_from("<H", rec, 0x17)[0],
        })
        cur += sz
        guard += 1
    return objs


def capture_world_state(cpu, save_bytes: bytes, dest_place: list[int], player: int, item_table_base: int) -> dict[str, Any]:
    read = lambda a, n: bytes(cpu.mem_read(a, n))
    u32 = lambda a: struct.unpack("<I", read(a, 4))[0]
    count = read(0x6C6, 1)[0]
    participants = []
    for s in range(count):
        base_p = 0x97A + s * 0xF5
        p = read(base_p, 0xF5)
        stores = [struct.unpack_from("<I", p, o)[0] for o in (0x18, 0x1C, 0x20)]
        free_pop = struct.unpack_from("<I", p, 0x24)[0]
        busy_pop = struct.unpack_from("<I", p, 0x28)[0]
        cap_pop = struct.unpack_from("<I", p, 0x30)[0]
        hostile = struct.unpack_from("<I", p, 0x12)[0]
        relations = list(p[0xB9 : 0xB9 + count])
        inventory = [b for b in p[0xCD : 0xCD + 20] if b != 0]
        msgs = []
        for m in range(8):
            moff = 0x34 + m * 0x0E
            mtype = p[moff]
            if mtype != 0xFF:
                msgs.append({
                    "slot": m,
                    "type": mtype,
                    "deadline": struct.unpack_from("<I", p, moff + 5)[0],
                    "other": p[moff + 9],
                })
        objs = list_slot_objects(cpu, s)
        living = [o for o in objs if o["hp"] > 0]
        # Clamp dead/buried records (<= 0) to 0 so 0 vs -1 (A4DF cleanup) is not treated as live HP loss
        live_hp_by_off = {str(o["offset"]): max(0, o["hp"]) for o in objs}
        participants.append({
            "slot": s,
            "stores": stores,
            "free_pop": free_pop,
            "busy_pop": busy_pop,
            "cap_pop": cap_pop,
            "hostile": hostile,
            "relations": relations,
            "inventory": inventory,
            "messages": msgs,
            "living_count": len(living),
            "hp_sum": sum(o["hp"] for o in living),
            "live_hp_by_off": live_hp_by_off,
        })
    item_timers = []
    for k in range(25):
        ent = read(item_table_base + 0x4191 + k * 0x19, 0x19)
        item_timers.append([ent[0x0E], ent[0x15], ent[0x16], ent[0x17], ent[0x18]])
    return {
        "clock": {
            "time_1ca9": u32(0x1CA9),
            "wind_19e8": read(0x19E8, 1)[0],
            "step_19e9": read(0x19E9, 1)[0],
            "obj_19ea": read(0x19EA, 1)[0],
        },
        "rng": [read(0x19EB, 1)[0], read(0x19EC, 1)[0], read(0x19ED, 1)[0]],
        "state_1ec6": read(0x1EC6, 1)[0],
        "hero_ptr_1974": u32(0x1974),
        "participants": participants,
        "item_timers": item_timers,
        "transfer_0x22": parse_transfer_0x22(save_bytes, dest_place, player),
    }


def step_frame(cpu, base: int, frame_idx: int) -> None:
    from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP

    cpu.mem_write(0x19E4, bytes([((frame_idx + 1) * 2) & 0xFF]))
    cpu.mem_write(0x1C35, bytes(4))
    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
    cpu.emu_start(base + 0x319F, base + 0x3221, count=5_000_000)
    if cpu.reg_read(UC_X86_REG_EIP) != base + 0x3221:
        raise RuntimeError(f"Warmup frame {frame_idx} stopped early at {cpu.reg_read(UC_X86_REG_EIP) - base:#x}")


def prepare_before_target_frame(
    cpu,
    base: int,
    l3: int,
    spec: dict[str, Any],
    player: int,
) -> tuple[int, dict[str, Any]]:
    """Run warmup frames and arrange the pre-exit frame state; returns (target_frame_idx, notes)."""
    read = lambda a, n: bytes(cpu.mem_read(a, n))
    u32 = lambda a: struct.unpack("<I", read(a, 4))[0]
    pool = u32(0x6AA)
    hero = u32(0x1974)
    assert hero != 0, f"Hero pointer [0x1974] is 0 on map {spec['map']}"
    bx, by = spec["border"]
    kind = spec["kind"]
    warmup = spec["warmup_frames"]
    notes: dict[str, Any] = {"hero_addr": hex(hero)}

    if kind == "combat_and_msg":
        # Park hero away from (13, 29) so hero stays idle while companion and hostile slot-3
        # unit duel cleanly; slot-3's blow lands on companion right on target frame `warmup` (28)!
        p_objs = list_slot_objects(cpu, player)
        hero_off = hero - pool
        comp = next(o for o in p_objs if o["offset"] > hero_off and o["hp"] > 0 and o["template"] == 3)
        foe = next(o for o in list_slot_objects(cpu, 3) if o["hp"] > 0 and o["template"] == 0)
        declare_mutual_war(cpu, player, 3)
        cpu.mem_write(foe["addr"] + 0x19, bytes([80]))
        move_unit_with_occ(cpu, base, pool, hero, bx, by - 2)
        move_unit_with_occ(cpu, base, pool, foe["addr"], comp["x"] + 1, comp["y"])
        reveal_fog_box(cpu, comp["x"], comp["y"], radius=4)
        for f in range(warmup):
            step_frame(cpu, base, f)
        move_unit_with_occ(cpu, base, pool, hero, bx, by)
        cpu.mem_write(hero + 0x2D, bytes([0x02]))
        cpu.mem_write(hero + 0x2C, bytes([0x20]))
        cpu.mem_write(0x19E9, bytes([0x11]))
        msg_at = 0x97A + player * 0xF5 + 0x34
        msg = bytearray([0xFF] * 0x0E)
        msg[0] = 0x05
        struct.pack_into("<I", msg, 5, u32(0x1CA9))
        msg[9] = 3
        cpu.mem_write(msg_at, bytes(msg))
        notes["companion_off"] = comp["offset"]
        notes["foe_off"] = foe["offset"]
        return warmup, notes

    if kind == "melee_left_behind":
        # Map 2: hostile clash between slot-3 worker and slot-5 worker on two open grass cells
        u3 = next(o for o in list_slot_objects(cpu, 3) if o["hp"] > 0 and o["template"] == 0)
        u5 = next(o for o in list_slot_objects(cpu, 5) if o["hp"] > 0 and o["template"] == 0)
        declare_mutual_war(cpu, 3, 5)
        cpu.mem_write(u3["addr"] + 0x19, bytes([60]))
        cpu.mem_write(u5["addr"] + 0x19, bytes([60]))
        cpu.mem_write(u3["addr"] + 0x14, bytes([0, 0]))
        cpu.mem_write(u5["addr"] + 0x14, bytes([0, 0]))
        move_unit_with_occ(cpu, base, pool, u3["addr"], 38, 125)
        move_unit_with_occ(cpu, base, pool, u5["addr"], 38, 126)
        reveal_fog_box(cpu, 38, 125, radius=4)
        for f in range(warmup):
            step_frame(cpu, base, f)
        move_unit_with_occ(cpu, base, pool, hero, bx, by)
        cpu.mem_write(hero + 0x2D, bytes([0x02]))
        cpu.mem_write(hero + 0x2C, bytes([0x20]))
        notes["u3_off"] = u3["offset"]
        notes["u5_off"] = u5["offset"]
        return warmup, notes

    if kind == "port_hero_under_attack":
        # Place Oleg on grass border (14, 127) and a hostile slot-3 unit on grass (14, 126).
        # Run 26 native frames: Oleg begins melee at f=12, foe at f=14. On f=28, Oleg naturally
        # finishes his attack animation on the border cell (92CA -> 10799 -> 103EC) AND foe
        # lands its blow on that exact same frame!
        foe = next(o for o in list_slot_objects(cpu, 3) if o["hp"] > 0 and o["template"] == 0)
        declare_mutual_war(cpu, player, 3)
        cpu.mem_write(foe["addr"] + 0x19, bytes([60]))
        move_unit_with_occ(cpu, base, pool, hero, bx, by)
        move_unit_with_occ(cpu, base, pool, foe["addr"], bx, by - 1)
        reveal_fog_box(cpu, bx, by, radius=4)
        for f in range(warmup):
            step_frame(cpu, base, f)
        notes["foe_off"] = foe["offset"]
        return warmup, notes

    # Default warmup first (preserves exact AI build frame 124 / 220 on Maps 2, 6, 7!)
    for f in range(warmup):
        step_frame(cpu, base, f)

    move_unit_with_occ(cpu, base, pool, hero, bx, by)
    cpu.mem_write(hero + 0x2D, bytes([0x02]))
    cpu.mem_write(hero + 0x2C, bytes([0x20]))

    p_objs = list_slot_objects(cpu, player)
    hero_off = hero - pool
    later_player_units = [
        o for o in p_objs
        if o["offset"] > hero_off and o["hp"] > 0 and o["template"] in (0, 1, 3, 4, 5, 6, 7)
    ]

    if kind == "companion_same_pass":
        comp = later_player_units[0]
        cx, cy = spec["companion_border"]
        move_unit_with_occ(cpu, base, pool, comp["addr"], cx, cy)
        cpu.mem_write(comp["addr"] + 0x2D, bytes([0x02]))
        cpu.mem_write(comp["addr"] + 0x2C, bytes([0x20]))
        notes["companion_off"] = comp["offset"]

    elif kind == "ai_build_and_pop":
        # Frame 124 on Map 2: slot 3 builds Лаборатория in 1E7EA; also align [1CA9]=0x400 for D40C!
        cpu.mem_write(0x1CA9, struct.pack("<I", 0x400))
        p3 = 0x97A + 3 * 0xF5
        cpu.mem_write(p3 + 0x24, struct.pack("<I", 2))
        cpu.mem_write(p3 + 0x28, struct.pack("<I", 2))

    elif kind == "ai_build_and_msg":
        # Frame 220 on Map 6: slot 3 builds Лаборатория in 1E7EA; also align EEBB + timed-out message!
        cpu.mem_write(0x19E9, bytes([0x11]))
        msg_at = 0x97A + player * 0xF5 + 0x34
        msg = bytearray([0xFF] * 0x0E)
        msg[0] = 0x01
        struct.pack_into("<I", msg, 5, u32(0x1CA9))
        msg[9] = 3
        cpu.mem_write(msg_at, bytes(msg))

    elif kind == "companion_and_ai_build":
        comp = later_player_units[0]
        cx, cy = spec["companion_border"]
        move_unit_with_occ(cpu, base, pool, comp["addr"], cx, cy)
        cpu.mem_write(comp["addr"] + 0x2D, bytes([0x02]))
        cpu.mem_write(comp["addr"] + 0x2C, bytes([0x20]))
        cpu.mem_write(0x19E9, bytes([0x11]))
        msg_at = 0x97A + player * 0xF5 + 0x34
        msg = bytearray([0xFF] * 0x0E)
        msg[0] = 0x05
        struct.pack_into("<I", msg, 5, u32(0x1CA9))
        msg[9] = 3
        cpu.mem_write(msg_at, bytes(msg))
        notes["companion_off"] = comp["offset"]

    elif kind == "port_item_and_pop":
        p1 = 0x97A + player * 0xF5
        cpu.mem_write(p1 + 0xCD, bytes([0x14]))
        ent = l3 + 0x4191 + 0x14 * 0x19
        cpu.mem_write(ent + 0x15, bytes([5, 5, 1, 0]))
        cpu.mem_write(0x19E9, bytes([0x20]))
        cpu.mem_write(0x1CA9, struct.pack("<I", 0x400))
        cpu.mem_write(p1 + 0x30, struct.pack("<I", 50))
        cpu.mem_write(p1 + 0x24, struct.pack("<I", 2))
        cpu.mem_write(p1 + 0x28, struct.pack("<I", 2))

    return warmup, notes


def run_variant(
    game: Path,
    spec: dict[str, Any],
    variant: str,
    mutation: tuple[int, bytes, bytes] | None = None,
) -> dict[str, Any]:
    """Run one variant ('full_tail', 'immediate_cut', or 'port_deferred') for `spec`."""
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EIP,
        UC_X86_REG_ESI,
        UC_X86_REG_ESP,
    )
    import verify_campaign_revisit as core
    from campaign_runtime import initializer, run
    from scenario_full_load import L3
    from verify_campaign_marks import BASE
    from verify_start_phantom import BOUNDARIES

    base_init = initializer(game)

    def my_init(cpu, case):
        base_init(cpu, case)
        cpu.mem_write(0x30000, bytes(4096))

    result_box: dict[str, Any] = {}
    route = tuple(spec["route"])
    target_map = spec["map"]
    transit = {int(k): v for k, v in spec["transit_exits"].items()}

    def observe(cpu, state, case, pl, place):
        m = case["map"]
        run(cpu, 0x1E6C2)
        cpu.mem_map(FB_BASE, 0x100000)
        cpu.mem_write(0x68E, struct.pack("<I", FB_BASE))
        for at in list(BOUNDARIES) + [0xC06E, 0xC0A4]:
            cpu.mem_write(BASE + at, b"\xc3")
        cpu.mem_write(0x19EB, bytes(3))
        cpu.ctl_remove_cache(BASE, BASE + 0x40000)

        if m != route[0]:
            run(cpu, 0x10802)
        run(cpu, 0x10B75)

        read = lambda a, n: bytes(cpu.mem_read(a, n))
        u32 = lambda a: struct.unpack("<I", read(a, 4))[0]
        pool = u32(0x6AA)

        if m in transit:
            hero = u32(0x1974)
            tx, ty = transit[m]
            move_unit_with_occ(cpu, BASE, pool, hero, tx, ty)
            cpu.mem_write(hero + 0x2D, bytes([0x02]))
            cpu.mem_write(hero + 0x2C, bytes([0x20]))
            cpu.mem_write(0x19E4, bytes([2]))
            cpu.mem_write(0x1C35, bytes(4))
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.emu_start(BASE + 0x319F, BASE + 0x3221, count=5_000_000)
            if read(0x1EC6, 1)[0] != 1:
                raise RuntimeError(f"Transit exit failed on map {m}")
            return False

        assert m == target_map

        target_frame, setup_notes = prepare_before_target_frame(cpu, BASE, L3, spec, pl)
        pre_state = capture_world_state(cpu, state["files"].get("save", b""), spec["dest_place"], pl, L3)

        if mutation is not None:
            m_off, m_old, m_new = mutation
            cur = bytes(cpu.mem_read(BASE + m_off, len(m_old)))
            if cur != m_old:
                raise ValueError(f"Mutation guard at LE1:{m_off:X}: got {cur.hex()}, expected {m_old.hex()}")
            cpu.mem_write(BASE + m_off, m_new)
            cpu.ctl_remove_cache(BASE, BASE + 0x40000)

        stage_addrs = {
            0x103EC: "103EC",
            0x31B8: "96CD",
            0x31BD: "D3E5",
            0x31C2: "11B4E",
            0x31C7: "12383",
            0x31CC: "44C0",
            0x31D1: "F5CE",
            0x31D6: "1E7EA",
            0x3217: "9BF9",
            0x321C: "9C57",
        }
        stages_hit: list[str] = []
        deferred_trigger: list[tuple[int, int]] = []
        hero_addr = u32(0x1974)

        cpu.ctl_remove_cache(BASE, BASE + 0x40000)

        def hook(uc, addr, size, ud):
            off = addr - BASE
            if off in stage_addrs:
                stages_hit.append(stage_addrs[off])
            if variant == "immediate_cut" and off == 0x1078F:
                if uc.mem_read(0x1EC6, 1)[0] == 1:
                    uc.emu_stop()
            elif variant == "port_deferred" and off == 0x9337:
                if uc.reg_read(UC_X86_REG_ESI) == hero_addr:
                    deferred_trigger.append((hero_addr, uc.reg_read(UC_X86_REG_EAX) & 0xFF))
                    uc.reg_write(UC_X86_REG_EIP, BASE + 0x9342)

        h = cpu.hook_add(UC_HOOK_CODE, hook)
        try:
            cpu.mem_write(0x19E4, bytes([((target_frame + 1) * 2) & 0xFF]))
            cpu.mem_write(0x1C35, bytes(4))
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.emu_start(BASE + 0x319F, BASE + 0x3221, count=5_000_000)
        finally:
            cpu.hook_del(h)

        end_eip = cpu.reg_read(UC_X86_REG_EIP) - BASE
        if variant == "full_tail":
            if end_eip != 0x3221 or read(0x1EC6, 1)[0] != 1:
                raise RuntimeError(f"{spec['id']} full_tail failed: eip={end_eip:#x}, 1EC6={read(0x1EC6,1)[0]}")
        elif variant == "immediate_cut":
            if end_eip != 0x1078F or read(0x1EC6, 1)[0] != 1:
                raise RuntimeError(f"{spec['id']} immediate_cut failed: eip={end_eip:#x}, 1EC6={read(0x1EC6,1)[0]}")
        elif variant == "port_deferred":
            if end_eip != 0x3221:
                raise RuntimeError(f"{spec['id']} port_deferred tail failed: eip={end_eip:#x}")
            if not deferred_trigger:
                raise RuntimeError(f"{spec['id']} port_deferred never reached 9337 for hero")
            h_addr, direction = deferred_trigger[0]
            if signed_hp(read(h_addr + 0x19, 1)[0]) > 0:
                cpu.mem_write(0x80000, struct.pack("<I", STOP))
                cpu.reg_write(UC_X86_REG_ESI, h_addr)
                cpu.reg_write(UC_X86_REG_EAX, direction)
                cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                cpu.emu_start(BASE + 0x10799, STOP, count=500_000)
                stages_hit.append("deferred_103EC")

        post_state = capture_world_state(cpu, state["files"].get("save", b""), spec["dest_place"], pl, L3)
        result_box["result"] = {
            "variant": variant,
            "end_eip": hex(end_eip),
            "stages_hit": stages_hit,
            "setup_notes": setup_notes,
            "pre": pre_state,
            "post": post_state,
        }
        return False

    core.generate(game, players=(spec["player"],), route=route, initialize=my_init, observe=observe)
    if "result" not in result_box:
        raise RuntimeError(f"No result captured for {spec['id']} ({variant})")
    return result_box["result"]


def diff_states(full: dict[str, Any], other: dict[str, Any], player: int) -> dict[str, Any]:
    fp = full["post"]
    cp = other["post"]

    clock_diff = {
        k: fp["clock"][k] - cp["clock"][k]
        for k in ("time_1ca9", "wind_19e8", "step_19e9", "obj_19ea")
        if fp["clock"][k] != cp["clock"][k]
    }
    rng_diff = [(fp["rng"][i] - cp["rng"][i]) & 0xFF for i in range(3)]
    rng_changed = fp["rng"] != cp["rng"]

    f22 = fp["transfer_0x22"]
    c22 = cp["transfer_0x22"]
    squad_diff = {
        "full_count": f22["squad_count"],
        "other_count": c22["squad_count"],
        "count_delta": f22["squad_count"] - c22["squad_count"],
        "stores_full": f22["stores"],
        "stores_other": c22["stores"],
        "stores_same": f22["stores"] == c22["stores"],
        "hp_full": [u["hp"] for u in f22["squad"]],
        "hp_other": [u["hp"] for u in c22["squad"]],
        "identical_0x22": f22["sha256"] == c22["sha256"],
    }

    hp_changes: list[dict[str, Any]] = []
    store_changes: list[dict[str, Any]] = []
    pop_changes: list[dict[str, Any]] = []
    relation_changes: list[dict[str, Any]] = []
    message_changes: list[dict[str, Any]] = []
    living_changes: list[dict[str, Any]] = []

    for fpart, cpart in zip(fp["participants"], cp["participants"]):
        s = fpart["slot"]
        if fpart["stores"] != cpart["stores"]:
            store_changes.append({
                "slot": s,
                "full": fpart["stores"],
                "other": cpart["stores"],
                "delta": [fpart["stores"][i] - cpart["stores"][i] for i in range(3)],
            })
        if (fpart["free_pop"], fpart["cap_pop"]) != (cpart["free_pop"], cpart["cap_pop"]):
            pop_changes.append({
                "slot": s,
                "free_full": fpart["free_pop"],
                "free_other": cpart["free_pop"],
                "cap_full": fpart["cap_pop"],
                "cap_other": cpart["cap_pop"],
            })
        if fpart["hostile"] != cpart["hostile"] or fpart["relations"] != cpart["relations"]:
            relation_changes.append({
                "slot": s,
                "hostile_full": fpart["hostile"],
                "hostile_other": cpart["hostile"],
                "relations_full": fpart["relations"],
                "relations_other": cpart["relations"],
            })
        if fpart["messages"] != cpart["messages"]:
            message_changes.append({
                "slot": s,
                "full_count": len(fpart["messages"]),
                "other_count": len(cpart["messages"]),
                "full": fpart["messages"],
                "other": cpart["messages"],
            })
        if fpart["living_count"] != cpart["living_count"]:
            living_changes.append({
                "slot": s,
                "full": fpart["living_count"],
                "other": cpart["living_count"],
            })
        for off in sorted(set(fpart["live_hp_by_off"]) | set(cpart["live_hp_by_off"]), key=int):
            fh = fpart["live_hp_by_off"].get(off, 0)
            ch = cpart["live_hp_by_off"].get(off, 0)
            if fh != ch:
                hp_changes.append({"slot": s, "offset": int(off), "full_hp": fh, "other_hp": ch})

    item_timer_changes = []
    for k, (ft, ct) in enumerate(zip(fp["item_timers"], cp["item_timers"])):
        if ft != ct:
            item_timer_changes.append({"item": k, "full": ft, "other": ct})

    player_visible_now = (
        not squad_diff["identical_0x22"]
        or any(m["slot"] == player for m in message_changes)
        or any(r["slot"] == player for r in relation_changes)
        or any(h["slot"] == player for h in hp_changes)
        or bool(item_timer_changes)
    )

    return {
        "clock_diff": clock_diff,
        "rng_full": fp["rng"],
        "rng_other": cp["rng"],
        "rng_delta": rng_diff,
        "rng_changed": rng_changed,
        "squad_diff": squad_diff,
        "hp_changes": hp_changes,
        "store_changes": store_changes,
        "pop_changes": pop_changes,
        "relation_changes": relation_changes,
        "message_changes": message_changes,
        "living_changes": living_changes,
        "item_timer_changes": item_timer_changes,
        "player_visible_now": player_visible_now,
    }


def _run_case_worker(args: tuple[str, dict[str, Any], tuple[int, bytes, bytes] | None]) -> dict[str, Any]:
    game_str, spec, mutation = args
    game = Path(game_str)
    full_res = run_variant(game, spec, "full_tail", mutation=mutation)
    cut_res = run_variant(game, spec, "immediate_cut", mutation=mutation)
    diff_fc = diff_states(full_res, cut_res, spec["player"])
    entry: dict[str, Any] = {
        "id": spec["id"],
        "map": spec["map"],
        "player": spec["player"],
        "edge": spec["edge"],
        "dest_map": spec["dest_map"],
        "dest_place": spec["dest_place"],
        "kind": spec["kind"],
        "summary": spec["summary"],
        "full_stages": full_res["stages_hit"],
        "cut_stages": cut_res["stages_hit"],
        "diff_full_vs_cut": diff_fc,
    }
    if spec.get("compare_port_deferred"):
        port_res = run_variant(game, spec, "port_deferred", mutation=mutation)
        entry["port_stages"] = port_res["stages_hit"]
        entry["diff_full_vs_port"] = diff_states(full_res, port_res, spec["player"])
    return entry


def verify_port_symbols() -> dict[str, bool]:
    out: dict[str, bool] = {}
    for sym, rel, pat in PORT_SYMBOLS:
        p = ROOT / rel
        ok = p.is_file() and bool(re.search(pat, p.read_text(encoding="utf-8")))
        out[sym] = ok
    return out


def run_all_cases(
    game: Path,
    case_ids: list[str] | None = None,
    mutation: tuple[int, bytes, bytes] | None = None,
    workers: int = 4,
) -> dict[str, Any]:
    exe_sha = sha256_file(game / "NORWIND.EXE")
    selected = [s for s in CASE_SPECS if case_ids is None or s["id"] in case_ids]
    tasks = [(str(game), s, mutation) for s in selected]
    if workers > 1 and len(tasks) > 1:
        with ProcessPoolExecutor(max_workers=min(workers, len(tasks))) as pool:
            cases_out = list(pool.map(_run_case_worker, tasks))
    else:
        cases_out = [_run_case_worker(t) for t in tasks]

    return {
        "format_version": 1,
        "source_sha256": exe_sha,
        "case_count": len(cases_out),
        "maps_covered": sorted({c["map"] for c in cases_out}),
        "port_symbols": verify_port_symbols(),
        "cases": cases_out,
    }


def _fmt_rng_delta(d: dict[str, Any]) -> str:
    dl = d["rng_delta"]
    return f"`+{dl[0]}/+{dl[1]}/+{dl[2]}`"


def _fmt_squad(d: dict[str, Any]) -> str:
    sd = d["squad_diff"]
    if sd["identical_0x22"]:
        return f"совпадает ({sd['full_count']} юнит, HP {sd['hp_full'][0]})"
    if sd["count_delta"] != 0:
        return f"**{sd['full_count']} vs {sd['other_count']}** (спутник остался на карте)"
    return f"**HP {sd['hp_full']} vs {sd['hp_other']}**"


def _fmt_left_map(d: dict[str, Any]) -> str:
    parts: list[str] = []
    if d["hp_changes"]:
        hp_s = ", ".join(
            f"сл.{h['slot']} HP {h['other_hp']}→{h['full_hp']}"
            for h in d["hp_changes"][:3]
        )
        parts.append(f"здоровье: {hp_s}")
    if d["store_changes"]:
        st_s = ", ".join(
            f"сл.{s['slot']} Δ{s['delta']}"
            for s in d["store_changes"][:2]
        )
        parts.append(f"запасы: {st_s}")
    if d["pop_changes"]:
        po_s = ", ".join(
            f"сл.{p['slot']} людь {p['free_other']}→{p['free_full']}"
            for p in d["pop_changes"][:2]
        )
        parts.append(f"население: {po_s}")
    if d["relation_changes"]:
        parts.append(f"отношения: сл.{[r['slot'] for r in d['relation_changes']]}")
    if d["message_changes"]:
        ms_s = ", ".join(
            f"сл.{m['slot']} сообщ. {m['other_count']}→{m['full_count']}"
            for m in d["message_changes"]
        )
        parts.append(ms_s)
    if d["item_timer_changes"]:
        it_s = ", ".join(
            f"предмет 0x{x['item']:02X} {x['other']}→{x['full']}"
            for x in d["item_timer_changes"]
        )
        parts.append(it_s)
    if not parts:
        parts.append("часы `[1CA9]/[19E8]/[19E9] +1` и счётчики ИИ")
    return "; ".join(parts)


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


def render_markdown_section(data: dict[str, Any]) -> str:
    cases = data["cases"]
    primary = [c for c in cases if "diff_full_vs_port" not in c]
    port_cases = [c for c in cases if "diff_full_vs_port" in c]

    lines: list[str] = [
        G157_START,
        "",
        "## Сравнение конца кадра после `103EC`: оригинал против немедленного ухода (G157)",
        "",
        f"Оракул Unicorn: [`tools/exit_frame_tail_audit.py`](../tools/exit_frame_tail_audit.py) → "
        f"[`tests/fixtures/exit-frame-tail.json`](../tests/fixtures/exit-frame-tail.json) "
        f"(**{data['case_count']} случаев** на картах {', '.join(str(m) for m in data['maps_covered'])} с настоящей загрузкой `2D9E` и реальным приходом `103EC → 10802` на карты 2 и 6; "
        f"SHA-256 `NORWIND.EXE`: `{data['source_sha256'][:16]}…`), "
        f"тест [`tests/test_exit_frame_tail.py`](../tests/test_exit_frame_tail.py).",
        "",
        "### Прямой ответ: заметит ли это игрок?",
        "",
        "- **При обычном мирном уходе (предводитель один на краю, без боя и спутников на границе) — игрок НЕ заметит.** "
        "В записи переноса `(место, 0x22)` здоровье предводителя, его запасы (уже уполовиненные в `1073D..10743`), предметы (`10746..10754`) и состав отряда **совпадают побайтово**. "
        "Разница на покинутой карте сводится к `+1` шагу часов (`[1CA9]`, `[19E8]`, `[19E9]` в `9BF9`), сдвигу генератора случайных чисел `[19EB..19ED]` (от `11B4E`, `1E7EA`, `9BF9`) и одному ходу ИИ до сохранения `FAB4` — на следующей карте это невидимо, а на покинутой тонет в догоняющих шагах `10E19`.",
        "- **При уходе отрядом, в бою или в кадре постройки/сообщений — игрок МОЖЕТ заметить в трёх конкретных ситуациях:**",
        "  1. **Спутник позади предводителя в цепочке `42BB` заканчивает шаг на краю в тот же кадр** (`m1_companion_same_pass`, `m7_companion_and_ai_build`): "
        "в оригинале остаток `42BB` успевает вызвать для него `10799 → 103EC` — в `0x22` уходят **2 юнита**; при обрыве сразу после `103EC` спутник **остаётся на покинутой карте** (`1` юнит в `0x22`). *(В текущем порте цикл [`Skirmish.WalkPool`](../scripts/Skirmish.cs) тоже доходит до конца после `LeaderExit = true`, поэтому спутник не теряется.)*",
        "  2. **Бой оставшихся юнитов, постройка ИИ или истекающее сообщение в хвосте кадра** (`m1_combat_and_msg_expire`, `m2_ai_build_and_pop`, `m2_melee_left_behind`, `m6_ai_build_and_msg`): "
        "в оригинале остаток `42BB`, `D3E5` (`D453`/`D40C`/`EEBB`) и `1E7EA` успевают нанести один удар по оставшемуся юниту, списать истёкшее сообщение из очереди, вырастить население и заложить здание ИИ (трата запасов: `Лаборатория` слота 5 на кадре 122 карты 2, `Лаборатория` слота 3 на кадре 124 карты 6, `Завод` слота 3 на кадре 124 карты 7); при немедленном выходе это сдвигается на возвращение.",
        "  3. **Особенность порядка текущего порта (`Depart` ПОСЛЕ `WorldStep(0)`):** на текущем `main` [`Skirmish.CrossBorder`](../scripts/SkirmishBorder.cs) ставит `LeaderExit = true` и **не** вызывает `103EC` внутри `WalkPool`; [`Skirmish.Tick`](../scripts/Skirmish.cs) доигрывает остаток `ObjectPass` и [`Skirmish.WorldStep`](../scripts/Skirmish.cs) (`step = 0`), и только после этого [`SkirmishMain.CheckBorderCrossing`](../scripts/SkirmishMain.cs) вызывает [`Skirmish.Depart`](../scripts/SkirmishRevisit.cs). "
        "Пока идёт хвост `WalkPool` + `WorldStep(0)`, предводитель в порте **ещё жив на краю карты**, а его инвентарь `+0xCD` ещё не очищен: враг рядом с краем успевает ударить (или при малом HP убить и отменить уход!) уходящего предводителя (`m1_port_hero_under_attack`), а активный предмет в `12383` (`ItemStep`) тикает один лишний раз на покинутой карте (`m7_port_item_and_pop`). В оригинале `103EC` (`10746..10789`) убирает предводителя (`+19 = 0`, `43B0(0)`) и очищает `+0xCD` **до** остатка `42BB`, `96CD` и `12383`, поэтому в хвосте кадра предводитель неуязвим.",
        "",
        "### Таблица 1. Оригинал (`319F..3221` целиком) против немедленного выхода после `103EC` (10 случаев, карты 1, 2, 6, 7)",
        "",
        "| Случай | Карта (край→куда) | Отряд `0x22` (полный vs срез) | Изменения на покинутой карте | Сдвиг ГСЧ `[19EB/EC/ED]` | Видно игроку сразу? |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for c in primary:
        d = c["diff_full_vs_cut"]
        vis = "Да" if d["player_visible_now"] else "Нет"
        lines.append(
            f"| `{c['id']}` | {c['map']} ({c['edge']}→{c['dest_map']}) | "
            f"{_fmt_squad(d)} | {_fmt_left_map(d)} | {_fmt_rng_delta(d)} | {vis} |"
        )

    lines.extend([
        "",
        "### Таблица 2. Эффект отложенного `Depart` в порте (`WalkPool` + `WorldStep(0)` → `Depart`) против оригинала (`103EC` внутри `42BB`)",
        "",
        "| Случай | Карта (герой) | Оригинал (`103EC` в `42BB`) | Отложенный `Depart` (порядок порта) | Разница в `0x22` и таймерах |",
        "| --- | --- | --- | --- | --- |",
    ])
    for c in port_cases:
        dp = c["diff_full_vs_port"]
        sd = dp["squad_diff"]
        hero_name = "Олег (слот 0)" if c["player"] == 0 else "Игорь (слот 1)"
        if c["id"] == "m1_port_hero_under_attack":
            hp_orig = sd["hp_full"][0]
            hp_port = sd["hp_other"][0] if sd["hp_other"] else 0
            orig_desc = f"уходит до хода слота 3: HP `{hp_orig}`"
            port_desc = f"враг слота 3 бьёт Олега на краю до `Depart`: HP `{hp_port}`"
            diff_desc = f"**потеря {hp_orig - hp_port} HP в отряде `0x22`** (при HP ≤ {hp_orig - hp_port} — гибель и отмена ухода)"
        else:
            it_d = dp["item_timer_changes"]
            it_str = ", ".join(f"`0x{x['item']:02X}`: `{x['full']}` vs `{x['other']}`" for x in it_d) if it_d else "без отличий"
            orig_desc = "`103EC` очищает `+0xCD` (`10746..10754`) до `12383`"
            port_desc = "`12383` (`ItemStep`) тикает `+0xCD` до `Depart`"
            diff_desc = f"таймер предмета: {it_str}"
        lines.append(
            f"| `{c['id']}` | {c['map']} ({hero_name}) | {orig_desc} | {port_desc} | {diff_desc} |"
        )

    lines.extend([
        "",
        "### Проверенные адреса оригинала и символы порта",
        "",
        "- **Оригинал (`LE:1`):** `92CA..9342` (выход с края при переходе в покой), `10799 → 103EC` (`1073D..10743` запасы пополам, `10746..10754` очистка `+0xCD`, `10756` `[1EC6]=1`, `10771..10789` `9A8E`/`43B0(0)`/`+19=0`), хвост кадра `31B8` (`96CD`), `31BD` (`D3E5` → `D453`/`D40C`/`EEBB`/`1188F`), `31C2` (`11B4E`), `31C7` (`12383`), `31CC` (`44C0`, пропуск смерти героя на `44C7`), `31D1` (`F5CE`), `31D6` (`1E7EA`), `3217` (`9BF9`), `321C` (`9C57`), выход из цикла на `3221`.",
        "- **Порт (`main`):** [`Skirmish.CrossBorder`](../scripts/SkirmishBorder.cs), [`Skirmish.Tick`](../scripts/Skirmish.cs), [`Skirmish.WorldStep`](../scripts/Skirmish.cs), [`Skirmish.Advance`](../scripts/Skirmish.cs), [`SkirmishMain.CheckBorderCrossing`](../scripts/SkirmishMain.cs), [`Skirmish.Depart`](../scripts/SkirmishRevisit.cs).",
        "",
        G157_END,
    ])
    return "\n".join(lines) + "\n"


def update_doc_section(section: str) -> None:
    text = DOC_PATH.read_text(encoding="utf-8")
    if G157_START in text and G157_END in text:
        before = text[: text.index(G157_START)]
        after = text[text.index(G157_END) + len(G157_END) :].lstrip("\n")
        new_text = before.rstrip("\n") + "\n\n" + section + ("\n" + after if after else "")
    else:
        new_text = text.rstrip("\n") + "\n\n" + section
    DOC_PATH.write_text(new_text, encoding="utf-8")


def extract_doc_section() -> str:
    text = DOC_PATH.read_text(encoding="utf-8")
    if G157_START not in text or G157_END not in text:
        raise AssertionError(f"Missing {G157_START}..{G157_END} section in {DOC_PATH}")
    return text[text.index(G157_START) : text.index(G157_END) + len(G157_END)] + "\n"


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
        data = run_all_cases(game)
        md_section = render_markdown_section(data)
        const_errs = check_no_constant_columns(md_section)
        if const_errs:
            print("ERROR: constant columns detected:", const_errs, file=sys.stderr)
            return 1
        FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        update_doc_section(md_section)
        print(f"Wrote {FIXTURE_PATH} ({data['case_count']} cases) and updated {DOC_PATH}")
        return 0

    if args.check:
        if not FIXTURE_PATH.is_file():
            print(f"ERROR: missing fixture {FIXTURE_PATH}", file=sys.stderr)
            return 1
        stored = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        if stored.get("case_count", 0) < 8:
            print("ERROR: fewer than 8 cases in fixture", file=sys.stderr)
            return 1
        syms = verify_port_symbols()
        missing_syms = [k for k, v in syms.items() if not v]
        if missing_syms:
            print(f"ERROR: missing port symbols: {missing_syms}", file=sys.stderr)
            return 1
        expected_section = render_markdown_section(stored)
        actual_section = extract_doc_section()
        if actual_section != expected_section:
            print(f"ERROR: {DOC_PATH} G157 section is out of sync with {FIXTURE_PATH}", file=sys.stderr)
            return 1
        const_errs = check_no_constant_columns(actual_section)
        if const_errs:
            print(f"ERROR: constant columns in doc: {const_errs}", file=sys.stderr)
            return 1
        if "/tmp/" in actual_section or "/tmp/" in FIXTURE_PATH.read_text(encoding="utf-8"):
            print("ERROR: hardcoded /tmp/ path found", file=sys.stderr)
            return 1
        if game is not None:
            live = run_all_cases(game)
            if live != stored:
                print("ERROR: live Unicorn output differs from stored fixture!", file=sys.stderr)
                return 1
            print(f"OK (live Unicorn verified {live['case_count']} cases on maps {live['maps_covered']})")
        else:
            print(f"OK (offline verified {stored['case_count']} cases on maps {stored['maps_covered']})")
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
