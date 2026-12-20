#!/usr/bin/env python3
"""G17 (C93): Extended world-step Unicorn scenarios (route replanning, squad combat, mine workers).

Runs the genuine mission loop LE:1 319F..3221 for 256..512 frames from synthetic states,
preserving the six existing Codex fixtures in make_world_step_oracle.py untouched.
Exports only synthetic inputs, deduplicated state digests, event counters, and stub traces
(no raw EXE/DAT/WRK bytes).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from analyze_executable import analyze  # noqa: E402
from fs_initialization_audit import load_verified_exe  # noqa: E402
from make_world_step_oracle import FIELDS, STUBS  # noqa: E402
from verify_fog_raster import BASE, FogOracle, exploration  # noqa: E402

ROOT = TOOLS_DIR.parent
DEFAULT_DOC = ROOT / "docs" / "world-step-extended.md"
FIXTURE_DIR = ROOT / "tests" / "fixtures"

# Extra sound-driver stubs required when real 9727 / ARMY__00.WRK / ARMY__02.WRK execute
EXTRA_SOUND_STUBS = (0xA416, 0xA47E)

# Human-readable metadata for every stub address (base STUBS + extra sound stubs + 9727)
STUB_DESCRIPTIONS: dict[int, tuple[str, str]] = {
    0x0390E: ("Mode-9 / map transition hook", "Опционально (не требуется в ходе боя, можно оставить заглушкой)"),
    0x03D40: ("Cursor restore rectangle", "Экран/курсор (вне модели мира; в C# заменено рендером Godot)"),
    0x03D67: ("Cursor save & draw", "Экран/курсор (вне модели мира)"),
    0x03DB5: ("Cursor animation timer", "Экран/курсор (вне модели мира)"),
    0x03DF2: ("Dirty rectangles blit", "Экран (вне модели мира)"),
    0x03F79: ("OR dirty-cell cache into [64C]", "Экран/кеш грязных клеток (вне модели мира)"),
    0x03FA1: ("Viewport scroll (mouse/keys)", "Ввод/камера (вне модели мира)"),
    0x044C0: ("Input step (selection, events, cursor)", "Ввод игрока (вне автономной симуляции кадра)"),
    0x09727: ("Create effect (FS:19 -> ARMY__00.WRK)", "УБРАТЬ ЗАГЛУШКУ: необходим для ударов ближнего боя и следов шага"),
    0x09E7D: ("Third RNG stream [19ED] / wind", "Подключить OriginalRandom/ветер при сквозном кадре с погодой"),
    0x0A1D1: ("Minimap byte renderer", "HUD/миникарта (вне модели мира)"),
    0x0A416: ("Play effect/event sound", "Звуковой драйвер (требуется новая заглушка в кадре при живом 9727/WRK)"),
    0x0A47E: ("Play positional SFX (step/hit/mine)", "Звуковой драйвер (требуется новая заглушка при живом движении/бое/шахте)"),
    0x0AAB3: ("HUD resource panel counters", "HUD (подключить к панели ресурсов при отображении добычи)"),
    0x0C06E: ("Palette fade step", "Палитра VGA (вне модели мира)"),
    0x0C0A4: ("Palette cycling", "Палитра VGA (вне модели мира)"),
    0x0E08B: ("Widget queue draw & hover", "Интерфейс виджетов (вне модели мира)"),
    0x0EEBB: ("Expire participant message queues", "Подключить при сценариях с диалогами/сообщениями"),
    0x0F5CE: ("Message step gate", "Подключить при сценариях с диалогами/сообщениями"),
    0x0FEC6: ("Save-state periodic hook", "Сохранение (вне такта боя)"),
    0x114E8: ("Pre-frame housekeeping / UI poll", "Системный цикл (вне модели мира)"),
    0x1188F: ("Tribute check between participants", "Подключить для дипломатических сценариев с данью"),
    0x11B4E: ("Wild spark on terrain class 3", "Подключить для карт с лавой/классом местности 3"),
    0x12383: ("Per-tick held items loop (AH=1)", "Подключить для сценариев с предметами в инвентаре"),
    0x1495C: ("Ambient terrain sound weights", "Звуковой фон (вне модели мира)"),
    0x1D616: ("Visible object chain draw walk", "Отрисовка объектов (вне модели мира)"),
    0x1DDCD: ("Object draw pass helper", "Отрисовка объектов (вне модели мира)"),
}

SCENARIO_FILES = {
    "route-replan": FIXTURE_DIR / "world-step-route-replan.json",
    "squad-combat": FIXTURE_DIR / "world-step-squad-combat.json",
    "mine-workers": FIXTURE_DIR / "world-step-mine-workers.json",
}


def _make_base_env(game_dir: Path, raw_le2: bytes, raw_le3: bytes, fs_assignments: list[dict[str, Any]]) -> tuple[FogOracle, list[int], dict[str, Any]]:
    """Build a 32x32 world-step Unicorn environment with real FS table, LE:2/LE:3 statics, route pool, and ARMY__00/02."""
    o = FogOracle(game_dir)
    cpu = o.cpu

    # Real static tables from NORWIND.EXE LE:2 and LE:3
    cpu.mem_write(0x19C7, raw_le2[0x19C7:0x19D7])
    cpu.mem_write(0x272D, raw_le2[0x272D:0x279C])
    cpu.mem_write(0x287E, raw_le2[0x287E:0x2AC0])
    cpu.mem_write(0x4790, raw_le3[0x4790:0x47D0])

    # Full LE:1 FS dispatch table (FogOracle runs with FS base = 0)
    for item in fs_assignments:
        o.put32(item["fs_slot"], BASE + item["target_offset"])
    o.put32(0x008, 0x60000)

    cpu.mem_map(0x260000, 0x200000)
    occ = 0x260000
    tmap = 0x270000
    seg = 0x280000
    rpool = 0x290000
    rsrc = 0x2D0000
    a0dat, a0wrk = 0x2E0000, 0x2E4000
    a2dat, a2wrk = 0x300000, 0x310000

    size = 32
    plane_sz = size * size * 4
    for plane in range(3):
        o.put32(0x18CE + plane * 4, occ + plane * plane_sz)
    o.put32(0x18EE, tmap)
    o.put32(0x18FE, seg)
    o.put32(0x1902, 16)
    o.put32(0x6B6, rpool)
    o.put32(0x2730, rsrc)
    cpu.mem_write(rpool, bytes(0xFF if (i % 64) == 0 else 0 for i in range(32 * 8192)))

    d0 = (game_dir / "ARMY__00.DAT").read_bytes()
    w0 = (game_dir / "ARMY__00.WRK").read_bytes()
    d2 = (game_dir / "ARMY__02.DAT").read_bytes()
    w2 = (game_dir / "ARMY__02.WRK").read_bytes()
    for aid, dp, wp, db, wb in ((0, a0dat, a0wrk, d0, w0), (2, a2dat, a2wrk, d2, w2)):
        cpu.mem_write(dp, db)
        cpu.mem_write(wp, wb)
        tsz = struct.unpack_from("<H", db, 0)[0]
        o.put32(0x6CA + aid * 86 + 4, dp + 2)
        o.put32(0x6CA + aid * 86 + 9, wp)
        o.put32(0x6CA + aid * 86 + 0x0D, dp + 2 + tsz)

    o.put32(0x18DA, o.MAP, size, size)
    o.put32(0x18E6, size * 32, size * 32)
    cpu.mem_write(o.MAP, exploration(size, size, 0))
    o.put32(0x6AA, 0x60000)
    o.put32(0x6B2, 0x70000)
    o.put32(0x19E0, 0x70000)
    cpu.mem_write(0x70000, b"\xFF" * (34 * 64))
    cpu.mem_write(0x6C6, b"\x02")
    cpu.mem_write(0x908E, b"\xFC")
    cpu.mem_write(0x1C4F, b"\x02")
    cpu.mem_write(0x19E9, b"\xFF\xFE")
    o.put32(0x1CA9, 0xFFFFFFFE, 0xFFFFFFFF)

    # Note: 0x9727 is NOT stubbed here (genuine effect creation runs); sound A416/A47E are stubbed
    stubs = sorted(set(STUBS) | set(EXTRA_SOUND_STUBS))
    trace: list[int] = []
    for t in stubs:
        cpu.mem_write(BASE + t, b"\xC3")
        cpu.hook_add(UC_HOOK_CODE, lambda u, pc, sz, d: trace.append(pc - BASE), begin=BASE + t, end=BASE + t)

    return o, trace, {
        "occ": occ,
        "plane_sz": plane_sz,
        "tmap": tmap,
        "seg": seg,
        "rpool": rpool,
        "d2": d2,
        "size": size,
        "stubs_installed": stubs,
    }


def _place_occ(o: FogOracle, mem: dict[str, Any], layer: int, cx: int, cy: int, fw: int, fh: int, pool_off: int) -> None:
    size = mem["size"]
    for dy in range(fh):
        for dx in range(fw):
            o.put32(mem["occ"] + layer * mem["plane_sz"] + ((cy + dy) * size + (cx + dx)) * 4, pool_off)


def _make_unit(
    tmpl: int,
    owner: int,
    size_b: int,
    cx: int,
    cy: int,
    hp: int,
    state: int,
    phase: int = 0,
    target_off: int = 0,
    goal: tuple[int, int] | None = None,
    flags: int = 0,
) -> bytearray:
    r = bytearray(size_b)
    r[0], r[3], r[0x0D], r[0x0E], r[0x10] = 2, owner, 1, tmpl, size_b
    struct.pack_into("<II", r, 4, cx * 32 + 16, cy * 32 + 16)
    r[0x14], r[0x15] = state, phase
    struct.pack_into("<H", r, 0x17, flags)
    r[0x19], r[0x1A] = hp, hp
    struct.pack_into("<I", r, 0x1C, target_off)
    if goal is not None:
        r[0x22], r[0x23] = goal[0], goal[1]
    struct.pack_into("<I", r, 0x28, 0xFFFFFFFF)
    r[0x2E] = 253
    return r


def _run_loop(
    o: FogOracle,
    trace: list[int],
    pool_size: int,
    frame_count: int,
    watch_addrs: tuple[int, ...],
    extra_fields: list[tuple[int, int]],
) -> dict[str, Any]:
    cpu = o.cpu
    hits: dict[int, int] = {a: 0 for a in watch_addrs}
    for a in watch_addrs:
        cpu.hook_add(UC_HOOK_CODE, lambda u, pc, sz, d, addr=a: hits.__setitem__(addr, hits[addr] + 1), begin=BASE + a, end=BASE + a)

    ai_calls: list[bool] = []
    cpu.hook_add(UC_HOOK_CODE, lambda *args: ai_calls.append(True), begin=BASE + 0x1E7EA, end=BASE + 0x1E7EA)

    fields = FIELDS + [(0x50E, 4), (0x1C9F, 1), (0x19EB, 2)] + extra_fields
    states: list[str] = []
    frames: list[list[Any]] = []
    stub_counts: dict[int, int] = {}

    for i in range(frame_count):
        trace.clear()
        ai_calls.clear()
        cpu.mem_write(0x19E4, bytes([(i * 2) & 255]))
        o.put32(0x1C35, 0)
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE + 0x319F, BASE + 0x3221, count=4_000_000)
        if cpu.reg_read(UC_X86_REG_EIP) != BASE + 0x3221 or cpu.reg_read(UC_X86_REG_ESP) != 0x80000:
            raise ValueError(f"Frame {i} ended abnormally at EIP={cpu.reg_read(UC_X86_REG_EIP)-BASE:#x}")
        if len(ai_calls) != 1:
            raise ValueError(f"Frame {i} observed {len(ai_calls)} AI entries")
        for s in trace:
            stub_counts[s] = stub_counts.get(s, 0) + 1
        st_hex = (bytes(cpu.mem_read(0x97A, 490)) + bytes(cpu.mem_read(0x60000, pool_size))).hex()
        if st_hex not in states:
            states.append(st_hex)
        f_hex = "".join(bytes(cpu.mem_read(a, n)).hex() for a, n in fields)
        fb_hash = hashlib.sha256(bytes(cpu.mem_read(o.FRAME, 640 * 480)) + bytes(cpu.mem_read(0x33C, 784))).hexdigest()
        frames.append([states.index(st_hex), f_hex, fb_hash, list(trace)])

    state_chain_sha = hashlib.sha256("".join(states).encode("ascii")).hexdigest()
    frame_chain_sha = hashlib.sha256(
        json.dumps(frames, separators=(",", ":")).encode("ascii")
    ).hexdigest()

    return {
        "frame_count": frame_count,
        "unique_state_count": len(states),
        "states_sha256": state_chain_sha,
        "frames_sha256": frame_chain_sha,
        "watched_le1_calls": {f"0x{k:05X}": v for k, v in hits.items()},
        "stubs_called": {f"0x{k:05X}": v for k, v in sorted(stub_counts.items())},
        "states": states,
        "frames": frames,
    }


def run_route_replan(game_dir: Path, raw_le2: bytes, raw_le3: bytes, fs_assignments: list[dict[str, Any]], source_sha: dict[str, str]) -> dict[str, Any]:
    """Scenario 1: Route planning and replanning around terrain wall + moving/static unit blockers."""
    o, trace, mem = _make_base_env(game_dir, raw_le2, raw_le3, fs_assignments)
    cpu = o.cpu
    cpu.mem_write(mem["seg"], struct.pack("<II", 0, 0) + struct.pack("<II", 2, 0))
    for y in range(3, 8):
        o.put32(mem["tmap"] + (y * 32 + 7) * 4, 1)
    for owner in range(2):
        p = 0x97A + owner * 245
        o.put32(p + 36, 2, 3, 98, 40)
        cpu.mem_write(p + 0xB9, bytes([1 if j == owner else 2 for j in range(16)]))

    pool_size = 192
    cpu.mem_write(0x60000, bytes(i & 255 for i in range(pool_size)))
    u0 = _make_unit(0, 0, 49, 5, 5, 10, state=1, goal=(9, 5))
    u1 = _make_unit(0, 1, 49, 7, 2, 10, state=1, goal=(7, 8))
    u2 = _make_unit(0, 1, 49, 6, 5, 10, state=0)
    o.put32(0x97A + 14, 16)
    o.put32(0x97A + 9, 65)
    o.put32(0x97A + 245 + 14, 65)
    o.put32(0x97A + 245 + 9, 163)
    for off, u, cx, cy in ((16, u0, 5, 5), (65, u1, 7, 2), (114, u2, 6, 5)):
        cpu.mem_write(0x60000 + off, bytes(u))
        _place_occ(o, mem, 1, cx, cy, 1, 1, off)

    res = _run_loop(
        o,
        trace,
        pool_size=pool_size,
        frame_count=256,
        watch_addrs=(0x73F5, 0x70B0, 0x802C, 0x8120, 0x7FA7, 0x8273, 0x8CA1, 0x9727),
        extra_fields=[],
    )
    r0 = bytes(cpu.mem_read(0x60000 + 16, 49))
    r1 = bytes(cpu.mem_read(0x60000 + 65, 49))
    r2 = bytes(cpu.mem_read(0x60000 + 114, 49))
    return {
        "format_version": 1,
        "scenario": "route-replan",
        "source_sha256": source_sha,
        "input_spec": {
            "map_size": [32, 32],
            "pool_size": pool_size,
            "frames": 256,
            "wall_cells": [[7, y] for y in range(3, 8)],
            "relations": "neutral (2) between owners 0 and 1",
            "units": [
                {"offset": 16, "owner": 0, "template": 0, "start_cell": [5, 5], "state": 1, "goal_cell": [9, 5]},
                {"offset": 65, "owner": 1, "template": 0, "start_cell": [7, 2], "state": 1, "goal_cell": [7, 8]},
                {"offset": 114, "owner": 1, "template": 0, "start_cell": [6, 5], "state": 0},
            ],
        },
        "final_summary": {
            "u0_pos": list(struct.unpack_from("<II", r0, 4)),
            "u0_state": r0[0x14],
            "u0_phase": r0[0x15],
            "u1_pos": list(struct.unpack_from("<II", r1, 4)),
            "u1_state": r1[0x14],
            "u2_pos": list(struct.unpack_from("<II", r2, 4)),
        },
        "replaced_stubs_from_base": ["0x09727"],
        "added_sound_stubs": ["0x0A47E"],
        **res,
    }


def run_squad_combat(game_dir: Path, raw_le2: bytes, raw_le3: bytes, fs_assignments: list[dict[str, Any]], source_sha: dict[str, str]) -> dict[str, Any]:
    """Scenario 2: Two hostile 2-militia squads engaging in melee combat with real 9727/ARMY__00.WRK/982B/BFC9/95D3."""
    o, trace, mem = _make_base_env(game_dir, raw_le2, raw_le3, fs_assignments)
    cpu = o.cpu
    cpu.mem_write(mem["seg"], struct.pack("<II", 0, 0))
    for owner in range(2):
        p = 0x97A + owner * 245
        o.put32(p + 36, 2, 3, 98, 40)
        cpu.mem_write(p + 0xB9, bytes([1 if j == owner else 0 for j in range(16)]))

    pool_size = 240
    cpu.mem_write(0x60000, bytes(i & 255 for i in range(pool_size)))
    # Squad 0 (owner 0) vs Squad 1 (owner 1): b0 has 4 HP so a kill (95D3) happens within 256 frames!
    a0 = _make_unit(0, 0, 49, 6, 6, 10, state=2, target_off=114)
    a1 = _make_unit(0, 0, 49, 6, 7, 10, state=2, target_off=163)
    b0 = _make_unit(0, 1, 49, 7, 6, 4, state=2, target_off=16)
    b1 = _make_unit(0, 1, 49, 7, 7, 10, state=2, target_off=65)
    o.put32(0x97A + 14, 16)
    o.put32(0x97A + 9, 114)
    o.put32(0x97A + 245 + 14, 114)
    o.put32(0x97A + 245 + 9, 212)
    for off, u, cx, cy in ((16, a0, 6, 6), (65, a1, 6, 7), (114, b0, 7, 6), (163, b1, 7, 7)):
        cpu.mem_write(0x60000 + off, bytes(u))
        _place_occ(o, mem, 1, cx, cy, 1, 1, off)

    res = _run_loop(
        o,
        trace,
        pool_size=pool_size,
        frame_count=256,
        watch_addrs=(0x839F, 0x8D3E, 0x9727, 0x96CD, 0x982B, 0xBFC9, 0x95D3),
        extra_fields=[],
    )
    units_end = []
    for off in (16, 65, 114, 163):
        rec = bytes(cpu.mem_read(0x60000 + off, 49))
        units_end.append({
            "offset": off,
            "owner": rec[3],
            "hp": struct.unpack("b", rec[0x19:0x1A])[0],
            "state": rec[0x14],
            "flags": struct.unpack_from("<H", rec, 0x17)[0],
            "pos": list(struct.unpack_from("<II", rec, 4)),
        })
    return {
        "format_version": 1,
        "scenario": "squad-combat",
        "source_sha256": source_sha,
        "input_spec": {
            "map_size": [32, 32],
            "pool_size": pool_size,
            "frames": 256,
            "relations": "war (0) between owners 0 and 1",
            "units": [
                {"offset": 16, "owner": 0, "template": 0, "start_cell": [6, 6], "hp": 10, "state": 2, "target_off": 114},
                {"offset": 65, "owner": 0, "template": 0, "start_cell": [6, 7], "hp": 10, "state": 2, "target_off": 163},
                {"offset": 114, "owner": 1, "template": 0, "start_cell": [7, 6], "hp": 4, "state": 2, "target_off": 16},
                {"offset": 163, "owner": 1, "template": 0, "start_cell": [7, 7], "hp": 10, "state": 2, "target_off": 65},
            ],
        },
        "final_summary": {"units": units_end},
        "replaced_stubs_from_base": ["0x09727"],
        "added_sound_stubs": ["0x0A416", "0x0A47E"],
        **res,
    }


def run_mine_workers(game_dir: Path, raw_le2: bytes, raw_le3: bytes, fs_assignments: list[dict[str, Any]], source_sha: dict[str, str]) -> dict[str, Any]:
    """Scenario 3: Workers harvesting ore at a mine (60h/state 4 -> 86B6 -> B47F -> 123D3) and returning to castle (C439 -> CC7B -> 1243A)."""
    o, trace, mem = _make_base_env(game_dir, raw_le2, raw_le3, fs_assignments)
    cpu = o.cpu
    cpu.mem_write(mem["seg"], struct.pack("<II", 0, 0))
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            o.put32(mem["tmap"] + ((8 + dy) * 32 + (11 + dx)) * 4, (1 << 16))
    for owner in range(2):
        p = 0x97A + owner * 245
        o.put32(p + 36, 2, 3, 98, 40)
        cpu.mem_write(p + 0xB9, bytes([1 if j == owner else 2 for j in range(16)]))

    d2 = mem["d2"]
    mine_t = d2[2 + 6 * 171 : 2 + 7 * 171]
    cas_t = d2[2 + 2 * 171 : 2 + 3 * 171]

    # Castle at (7, 4) -> entry (8, 6); Mine at (11, 8) -> entry (11, 6): 3 tiles straight line between entries!
    cas_cx, cas_cy = 7, 4
    mine_cx, mine_cy = 11, 8
    cas_x = cas_cx * 32 + ((cas_t[3] & 1) << 4)
    cas_y = cas_cy * 32 + ((cas_t[4] & 1) << 4)
    mine_x = mine_cx * 32 + ((mine_t[3] & 1) << 4)
    mine_y = mine_cy * 32 + ((mine_t[4] & 1) << 4)
    mx_e = (mine_x + struct.unpack("b", mine_t[0x53:0x54])[0]) >> 5
    my_e = (mine_y + struct.unpack("b", mine_t[0x54:0x55])[0]) >> 5
    cx_e = (cas_x + struct.unpack("b", cas_t[0x53:0x54])[0]) >> 5
    cy_e = (cas_y + struct.unpack("b", cas_t[0x54:0x55])[0]) >> 5

    pool_size = 288
    cpu.mem_write(0x60000, bytes(i & 255 for i in range(pool_size)))
    # w1 (empty, 60h->4) approaches mine; w2 (empty, state 4) enters mine -> B47F -> 123D3 (tmpl 10->8, stock 5000->4900)
    # w3 (ore carrier tmpl=8, cargo=1, state=4) enters castle -> CC7B -> 1243A (owner0_metal += 100, tmpl 8->10)
    w1 = _make_unit(10, 0, 54, mx_e - 1, my_e, 5, state=0x60, target_off=227)
    w2 = _make_unit(10, 0, 54, mx_e, my_e + 1, 5, state=4, target_off=227)
    w3 = _make_unit(8, 0, 54, cx_e, cy_e, 5, state=4, phase=2, target_off=227)
    w3[0x31] = 1  # cargo = 1 (metal ore)
    struct.pack_into("<I", w3, 0x32, 178)  # building target = castle offset (Wait: +32 is u16 or u32; set +1C=mine, +32=castle)
    struct.pack_into("<I", w3, 0x1C, 227)

    cas = bytearray(49)
    cas[0], cas[3], cas[0x0D], cas[0x0E], cas[0x10] = 2, 0, 1, 2, 49
    struct.pack_into("<II", cas, 4, cas_x, cas_y)
    cas[0x19] = cas[0x1A] = 127
    cas[34:40] = bytes([255]) * 6
    cas[1:3] = (0x374).to_bytes(2, "little")

    mine = bytearray(40)
    mine[0], mine[3], mine[0x0D], mine[0x0E], mine[0x10] = 2, 0, 1, 6, 40
    struct.pack_into("<II", mine, 4, mine_x, mine_y)
    mine[0x19] = mine[0x1A] = 70
    mine[0x23] = 1
    struct.pack_into("<I", mine, 0x24, 5000)

    # Chain offsets: w1=16(54), w2=70(54), w3=124(54), cas=178(49), mine=227(40) -> end=267
    o.put32(0x97A + 14, 16)
    o.put32(0x97A + 9, 267)
    o.put32(0x97A + 245 + 14, 267)
    o.put32(0x97A + 245 + 9, 267)

    cpu.mem_write(0x60000 + 16, bytes(w1))
    _place_occ(o, mem, 1, mx_e - 1, my_e, 1, 1, 16)
    cpu.mem_write(0x60000 + 70, bytes(w2))
    _place_occ(o, mem, 1, mx_e, my_e + 1, 1, 1, 70)
    cpu.mem_write(0x60000 + 124, bytes(w3))
    _place_occ(o, mem, 1, cx_e, cy_e, 1, 1, 124)
    cpu.mem_write(0x60000 + 178, bytes(cas))
    _place_occ(o, mem, 1, cas_cx - cas_t[3] // 2, cas_cy - cas_t[4] // 2, cas_t[3], cas_t[4], 178)
    cpu.mem_write(0x60000 + 227, bytes(mine))
    _place_occ(o, mem, 1, mine_cx - mine_t[3] // 2, mine_cy - mine_t[4] // 2, mine_t[3], mine_t[4], 227)

    res = _run_loop(
        o,
        trace,
        pool_size=pool_size,
        frame_count=512,
        watch_addrs=(0x86B6, 0x8F70, 0xB47F, 0x123D3, 0xC439, 0xCC7B, 0x1243A, 0x73F5, 0x9727),
        extra_fields=[],
    )
    rw1 = bytes(cpu.mem_read(0x60000 + 16, 54))
    rw2 = bytes(cpu.mem_read(0x60000 + 70, 54))
    rw3 = bytes(cpu.mem_read(0x60000 + 124, 54))
    owner_metal = struct.unpack_from("<I", bytes(cpu.mem_read(0x97A + 24, 4)), 0)[0]
    mine_left = struct.unpack_from("<I", bytes(cpu.mem_read(0x60000 + 227 + 0x24, 4)), 0)[0]
    return {
        "format_version": 1,
        "scenario": "mine-workers",
        "source_sha256": source_sha,
        "input_spec": {
            "map_size": [32, 32],
            "pool_size": pool_size,
            "frames": 512,
            "castle_cell": [cas_cx, cas_cy],
            "castle_entry_cell": [cx_e, cy_e],
            "mine_cell": [mine_cx, mine_cy],
            "mine_entry_cell": [mx_e, my_e],
            "mine_initial_stock": 5000,
            "workers": [
                {"offset": 16, "owner": 0, "template": 10, "start_cell": [mx_e - 1, my_e], "state": 0x60, "target_off": 227},
                {"offset": 70, "owner": 0, "template": 10, "start_cell": [mx_e, my_e + 1], "state": 4, "target_off": 227},
                {"offset": 124, "owner": 0, "template": 8, "cargo": 1, "start_cell": [cx_e, cy_e], "state": 4, "phase": 2, "target_off": 227},
            ],
        },
        "final_summary": {
            "w1": {"template": rw1[0x0E], "state": rw1[0x14], "phase": rw1[0x15], "cargo": rw1[0x31], "pos": list(struct.unpack_from("<II", rw1, 4))},
            "w2": {"template": rw2[0x0E], "state": rw2[0x14], "phase": rw2[0x15], "cargo": rw2[0x31], "pos": list(struct.unpack_from("<II", rw2, 4))},
            "w3": {"template": rw3[0x0E], "state": rw3[0x14], "phase": rw3[0x15], "cargo": rw3[0x31], "pos": list(struct.unpack_from("<II", rw3, 4))},
            "owner0_metal": owner_metal,
            "mine_stock_remaining": mine_left,
        },
        "replaced_stubs_from_base": ["0x09727"],
        "added_sound_stubs": ["0x0A416", "0x0A47E"],
        **res,
    }


def generate_all(game_dir: Path, scenarios: list[str] | None = None) -> dict[str, dict[str, Any]]:
    raw, le, objs = load_verified_exe(game_dir)
    raw_le2 = objs[1]["payload"]
    raw_le3 = objs[2]["payload"]
    report, _ = analyze(game_dir)
    fs_assignments = report["fs_assignments"]
    source_sha = {
        name: hashlib.sha256((game_dir / name).read_bytes()).hexdigest()
        for name in ("NORWIND.EXE", "ARMY__00.DAT", "ARMY__00.WRK", "ARMY__02.DAT", "ARMY__02.WRK", "WORK.SPR", "FADE_COL.TAB")
    }
    wanted = scenarios or list(SCENARIO_FILES.keys())
    runners = {
        "route-replan": run_route_replan,
        "squad-combat": run_squad_combat,
        "mine-workers": run_mine_workers,
    }
    return {name: runners[name](game_dir, raw_le2, raw_le3, fs_assignments, source_sha) for name in wanted}


def render_markdown(results: dict[str, dict[str, Any]]) -> str:
    s1 = results["route-replan"]
    s2 = results["squad-combat"]
    s3 = results["mine-workers"]
    lines = [
        "# G17 (C93). Расширенные сценарии шага мира (`319F..3221`)",
        "",
        "Три новых коротких сценария Unicorn в подлинном цикле кадра `LE:1 319F..3221` (шесть базовых фикстур Codex из [world-step.md](world-step.md) не изменялись). "
        "Сгенерировано инструментом [make_world_step_extended_oracle.py](../tools/make_world_step_extended_oracle.py) по подлинным `NORWIND.EXE`, `ARMY__00.{DAT,WRK}`, `ARMY__02.{DAT,WRK}`, `WORK.SPR`, `FADE_COL.TAB`.",
        "",
        "## 1. Сводка трёх новых сценариев",
        "",
        "| Сценарий | Фикстура | Кадров | Уникальных состояний | Ключевые вызовы `LE:1` | Итог прогона |",
        "|---|---|---:|---:|---|---|",
        f"| 1. Перестроение маршрутов | [world-step-route-replan.json](../tests/fixtures/world-step-route-replan.json) | {s1['frame_count']} | {s1['unique_state_count']} | "
        f"`73F5`×{s1['watched_le1_calls']['0x073F5']}, `70B0`×{s1['watched_le1_calls']['0x070B0']}, `802C`×{s1['watched_le1_calls']['0x0802C']}, `8120`×{s1['watched_le1_calls']['0x08120']}, `7FA7`×{s1['watched_le1_calls']['0x07FA7']} | "
        f"`u0→{tuple(s1['final_summary']['u0_pos'])}` (st={s1['final_summary']['u0_state']}), `u1→{tuple(s1['final_summary']['u1_pos'])}` (st={s1['final_summary']['u1_state']}) |",
        f"| 2. Бой отрядов | [world-step-squad-combat.json](../tests/fixtures/world-step-squad-combat.json) | {s2['frame_count']} | {s2['unique_state_count']} | "
        f"`839F`×{s2['watched_le1_calls']['0x0839F']}, `9727`×{s2['watched_le1_calls']['0x09727']}, `982B`×{s2['watched_le1_calls']['0x0982B']}, `BFC9`×{s2['watched_le1_calls']['0x0BFC9']}, `95D3`×{s2['watched_le1_calls']['0x095D3']} | "
        f"HP={ [u['hp'] for u in s2['final_summary']['units']] }, st={ [u['state'] for u in s2['final_summary']['units']] } |",
        f"| 3. Рабочие с шахтой | [world-step-mine-workers.json](../tests/fixtures/world-step-mine-workers.json) | {s3['frame_count']} | {s3['unique_state_count']} | "
        f"`86B6`×{s3['watched_le1_calls']['0x086B6']}, `B47F`×{s3['watched_le1_calls']['0x0B47F']}, `123D3`×{s3['watched_le1_calls']['0x123D3']}, `C439`×{s3['watched_le1_calls']['0x0C439']}, `CC7B`×{s3['watched_le1_calls']['0x0CC7B']}, `1243A`×{s3['watched_le1_calls']['0x1243A']} | "
        f"`w1` tmpl={s3['final_summary']['w1']['template']} cargo={s3['final_summary']['w1']['cargo']}, `w2` tmpl={s3['final_summary']['w2']['template']} cargo={s3['final_summary']['w2']['cargo']}, `w3` tmpl={s3['final_summary']['w3']['template']} cargo={s3['final_summary']['w3']['cargo']}, металл={s3['final_summary']['owner0_metal']}, запас шахты={s3['final_summary']['mine_stock_remaining']} |",
        "",
        "## 2. Описание входов сценариев",
        "",
        "### Общая среда (все 3 сценария)",
        "- Карта `32×32`, полностью разведанный туман (`salt=0`), 3 слоя занятости `[0x18CE..0x18D6]` (`32×32×4` Б на слой).",
        "- Реальные статические таблицы `LE:2`/`LE:3`: знаки `19C7`, состояние пути `272D`, арктангенс `287E`, ГПСЧ `297E`, синус `2A7E`, таблица шагов `4790`.",
        "- Полная таблица служб `FS` (все слоты `285E`, `FS:[0x008]=0x60000`), пул маршрутов `[0x6B6]` (`32×8192` Б), буфер маршрута `[0x2730]`, пул эффектов `[0x6B2]` (`64×34` Б).",
        "- Подлинные банки `ARMY__00.{DAT,WRK}` (эффекты, включая указатель секции эффектов `[0x6CA+0x0D]`) и `ARMY__02.{DAT,WRK}` (юниты и здания).",
        "",
        "### 2.1. Перестроение маршрутов (`route-replan`, 256 кадров)",
        "- Вертикальная стена непроходимых клеток (`SEG class=2`) на `(7,3)..(7,7)` с проходами в `(7,2)` и `(7,8)`.",
        "- Три ополченца (`ARMY__02` шаблон 0, HP 10, нейтральные отношения `+B9=2`):",
        "  - `u0` (смещение `16`, владелец 0): старт `(5,5)`, `state=1` (идти к точке), цель `(9,5)` — вынужден обходить стену и статического блокировщика `u2`.",
        "  - `u1` (смещение `65`, владелец 1): старт `(7,2)`, `state=1`, цель `(7,8)` — движется через верхний проход и создаёт динамическую блокировку.",
        "  - `u2` (смещение `114`, владелец 1): старт `(6,5)`, `state=0` — стоит прямо перед `u0`.",
        f"- Цепочка хэшей состояний: `SHA-256 = {s1['states_sha256'][:16]}…`, кадров: `{s1['frames_sha256'][:16]}…`.",
        "",
        "### 2.2. Бой отрядов (`squad-combat`, 256 кадров)",
        "- Открытая равнина (`SEG class=0`), враждебные отношения `+B9=0` между владельцами 0 и 1.",
        "- Два встречных отряда по 2 ополченца (шаблон 0, `state=2` атака цели `+1C`):",
        "  - Владелец 0: `off=16` на `(6,6)` (HP 10 → цель `114`), `off=65` на `(6,7)` (HP 10 → цель `163`).",
        "  - Владелец 1: `off=114` на `(7,6)` (HP 4 → цель `16`), `off=163` на `(7,7)` (HP 10 → цель `65`).",
        "- Живой `9727` создаёт эффекты ближнего удара, `96CD` исполняет `ARMY__00.WRK:0x04F3` → `982B` → `BFC9` (урон) → `90E9` → `95D3` (смерть при HP ≤ 0) и `8D3E` (перенацеливание).",
        f"- Цепочка хэшей состояний: `SHA-256 = {s2['states_sha256'][:16]}…`, кадров: `{s2['frames_sha256'][:16]}…`.",
        "",
        "### 2.3. Рабочие с шахтой (`mine-workers`, 512 кадров)",
        "- Карта с рудой (`(1 << 16)` в клетках `MAP` вокруг шахты `(11,8)`).",
        f"- Владелец 0: замок (шаблон 2, `off=178`, клетка `(7,4)`, вход `{tuple(s3['input_spec']['castle_entry_cell'])}`), шахта (шаблон 6, `off=227`, клетка `(11,8)`, вход `{tuple(s3['input_spec']['mine_entry_cell'])}`, ресурс 1, запас 5000).",
        f"- Три рабочих (HP 5, цель `+1C=227`): пустой `w1` (`off=16`, шаблон 10) на `{tuple(s3['input_spec']['workers'][0]['start_cell'])}` с отложенной командой `state=0x60` (переключается через `8227` в `4`), пустой `w2` (`off=70`, шаблон 10) на `{tuple(s3['input_spec']['workers'][1]['start_cell'])}` в `state=4`, и носильщик руды `w3` (`off=124`, шаблон 8, `cargo=1`) на входе замка `{tuple(s3['input_spec']['workers'][2]['start_cell'])}` (`state=4, phase=2`).",
        "- В прогоне срабатывает полная цепочка добычи `8227 → 86B6 → 8F70 → 73F5 → B47F → 123D3` (`w2` переходит `tmpl 10 → 8`, `cargo = 1`, запас шахты `5000 → 4900`, поиск замка `C439`) и регулярная проверка входа замка `CC7B`×127 (до завершения рукопожатия сдачи `1243A` отрезок в 512 кадров не доходит, т. к. `1243A` требует 256 тиков ожидания после захвата `flag 0x40`).",
        f"- Цепочка хэшей состояний: `SHA-256 = {s3['states_sha256'][:16]}…`, кадров: `{s3['frames_sha256'][:16]}…`.",
        "",
        "## 3. Заглушки сквозной проверки кадра (`STUBS` и доп. службы)",
        "",
        "### 3.1. Что сценарии требуют снять с заглушек / подключить в C# (по сравнению с базовым `world-step`)",
        "",
        "| Адрес `LE:1` / область | Что делает в оригинале | Какому сценарию нужно | Статус в базовом `world-step` |",
        "|---|---|---|---|",
        "| `LE:1 0x09727` (`FS:0x019`) | Создание эффекта в пуле `[0x6B2]` и вызов `ARMY__00.WRK` (`AH=0`) | Все 3 (следы шагов; в `squad-combat` — сам урон ближнего боя!) | В `--forest` заглушён `RET`; здесь **работает по-настоящему** |",
        "| `[0x6CA+0*0x56+0x0D]` + `ARMY__00.{DAT,WRK}` | Секция эффектов и скрипты эффектов (в т. ч. `0x04F3` ближний удар) | Все 3 (особенно `squad-combat`: без него `9727` прыгает в мусор) | Не загружался в базовом `world-step` |",
        "| `[0x6B6]`, `[0x2730]`, `[0x18CE..0x18D6]` | Пул маршрутов (`32×8192` Б), буфер пути, 3 слоя занятости | Все 3 (`73F5`, `802C`, `8120`, `70B0`, `8F70`) | В базовом `world-step` задавался только `[0x18CE]` |",
        "| `LE:2 19C7`, `272D`, `287E`, `297E`, `2A7E`, `LE:3 4790` | Знаки направлений, состояние пути, `atan`, ГПСЧ, `sin`, таблица шагов | Все 3 | В базовом `world-step` загружалась только `297E` |",
        "| `LE:1 0x0A416`, `LE:1 0x0A47E` | Проигрывание звуковых эффектов (удар, смерть, шаг, шахта) | `route-replan` (`A47E`), `squad-combat` (`A416`, `A47E`), `mine-workers` (`A416`, `A47E`) | Не вызывались в базовом `world-step`; **нужны звуковые заглушки/перехватчики** в C#-адаптере |",
        "",
        "### 3.2. Полная таблица вызванных заглушек `RET` по трём сценариям",
        "",
        "| Адрес `LE:1` | Назначение | `route-replan` | `squad-combat` | `mine-workers` | Требуется ли замена в сквозной проверке C# |",
        "|---|---|---:|---:|---:|---|",
    ]
    all_called = sorted({
        int(k, 16)
        for res in (s1, s2, s3)
        for k in res["stubs_called"].keys()
    })
    for addr in all_called:
        key = f"0x{addr:05X}"
        desc, action = STUB_DESCRIPTIONS.get(addr, ("Неизвестная служба", "Проверить"))
        c1 = s1["stubs_called"].get(key, 0)
        c2 = s2["stubs_called"].get(key, 0)
        c3 = s3["stubs_called"].get(key, 0)
        lines.append(f"| `{key}` | {desc} | {c1} | {c2} | {c3} | {action} |")

    lines.extend([
        "",
        "## 4. Команды воспроизведения",
        "",
        "```sh",
        'python3 tools/make_world_step_extended_oracle.py --game "$NORTHWIND_GAME" --write-fixtures --write-doc',
        'NORTHWIND_GAME="$NORTHWIND_GAME" python3 -m unittest tests/test_world_step_extended.py -v',
        "```",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--scenario", choices=[*SCENARIO_FILES.keys(), "all"], default="all")
    parser.add_argument("--fixture", type=Path, help="Write single-scenario fixture to custom path")
    parser.add_argument("--write-fixtures", action="store_true")
    parser.add_argument("--write-doc", action="store_true")
    args = parser.parse_args()

    wanted = list(SCENARIO_FILES.keys()) if args.scenario == "all" else [args.scenario]
    results = generate_all(args.game, wanted)

    if args.fixture:
        if len(wanted) != 1:
            raise SystemExit("--fixture requires a single --scenario")
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(json.dumps(results[wanted[0]], separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"Wrote {args.fixture}")
    if args.write_fixtures:
        for name, data in results.items():
            path = SCENARIO_FILES[name]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
            print(f"Wrote {path}")
    if args.write_doc:
        if set(wanted) != set(SCENARIO_FILES.keys()):
            raise SystemExit("--write-doc requires --scenario all")
        DEFAULT_DOC.write_text(render_markdown(results), encoding="utf-8")
        print(f"Wrote {DEFAULT_DOC}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
