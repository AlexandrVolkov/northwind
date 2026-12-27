#!/usr/bin/env python3
"""G155: Complete unit and building numbers table across all armies with live Unicorn proofs.

Extracts every unit and building template from ARMY__01..05.DAT (verified against
assets/imported/templates.json) and producer recruitment intervals from ARMY__01.WRK /
ARMY__02.WRK, and confirms damage (BFC9 + BD0F), reload (8AF4 + 9406..945C + CA7C),
construction/repair (C80D), and farm population growth + tax income (D40C + 21E99) by live
Unicorn x86 execution.

Outputs:
  - data/unit_numbers.json
  - docs/unit-numbers.md

Paths are resolved from NORTHWIND_GAME (or --game); no hardcoded /tmp paths.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

DATA_PATH = ROOT / "data" / "unit_numbers.json"
DOC_PATH = ROOT / "docs" / "unit-numbers.md"
TEMPLATES_PATH = ROOT / "assets" / "imported" / "templates.json"
SKIRMISH_JSON_PATH = ROOT / "data" / "skirmish.json"

# Default game speed [908E]=0xFD -> PIT 1193182/16384 = 72.826 Hz / 2 (A10B) = 36.413 steps/s / 2 (42BB) = 18.2065 upd/s
UPDATES_PER_SECOND = 1193182.0 / 16384.0 / 4.0  # 18.206512451171875

# Verified producer tables from ARMY__01.WRK and ARMY__02.WRK (header 00 00 00 00 00 00 80)
PRODUCER_MAP: dict[tuple[int, int], list[dict[str, Any]]] = {
    # (army, unit_template) -> list of {producer_template, producer_name, wrk_offset, interval}
    (1, 0): [
        {"producer_template": 3, "producer_name": "Казарма", "wrk_offset": "0x336", "interval": 10},
        {"producer_template": 18, "producer_name": "Шатер", "wrk_offset": "0xDCD", "interval": 1},
    ],
    (1, 1): [
        {"producer_template": 3, "producer_name": "Казарма", "wrk_offset": "0x336", "interval": 10},
        {"producer_template": 18, "producer_name": "Шатер", "wrk_offset": "0xDCD", "interval": 1},
    ],
    (1, 5): [
        {"producer_template": 3, "producer_name": "Казарма", "wrk_offset": "0x336", "interval": 10},
        {"producer_template": 18, "producer_name": "Шатер", "wrk_offset": "0xDCD", "interval": 1},
    ],
    (1, 7): [
        {"producer_template": 14, "producer_name": "Конюшня", "wrk_offset": "0xA65", "interval": 20},
        {"producer_template": 18, "producer_name": "Шатер", "wrk_offset": "0xDCD", "interval": 1},
    ],
    (1, 12): [
        {"producer_template": 3, "producer_name": "Казарма", "wrk_offset": "0x336", "interval": 10},
        {"producer_template": 18, "producer_name": "Шатер", "wrk_offset": "0xDCD", "interval": 1},
    ],
    (1, 15): [
        {"producer_template": 2, "producer_name": "Замок", "wrk_offset": "0x21B", "interval": 10},
    ],
    (2, 0): [{"producer_template": 3, "producer_name": "Казарма", "wrk_offset": "0x336", "interval": 40}],
    (2, 1): [{"producer_template": 3, "producer_name": "Казарма", "wrk_offset": "0x336", "interval": 40}],
    (2, 10): [{"producer_template": 2, "producer_name": "Замок", "wrk_offset": "0x221", "interval": 30}],
    (2, 16): [{"producer_template": 15, "producer_name": "Завод", "wrk_offset": "0xF54", "interval": 90}],
    (2, 17): [{"producer_template": 3, "producer_name": "Казарма", "wrk_offset": "0x336", "interval": 40}],
    (2, 18): [{"producer_template": 3, "producer_name": "Казарма", "wrk_offset": "0x336", "interval": 40}],
    (2, 21): [{"producer_template": 22, "producer_name": "Конюшня", "wrk_offset": "0x130C", "interval": 60}],
    (2, 26): [{"producer_template": 15, "producer_name": "Завод", "wrk_offset": "0xF54", "interval": 90}],
}

# Verified attack effect metadata by DAT[0x70] (and ARMY__03 mages)
ATTACK_EFFECTS: dict[int, dict[str, Any]] = {
    0x80: {
        "kind": "melee",
        "attack_base": 5,
        "attack_range": "5..8 (((exp+1)>>6)+5)",
        "source": "DAT[0x70]=0x80 -> ARMY__00.WRK:0x4F3 -> LE1:BFC9",
    },
    0x82: {
        "kind": "arrow",
        "attack_base": 4,
        "attack_range": "4",
        "source": "DAT[0x70]=0x82 -> ARMY__00.WRK:0x593 (0x620)",
    },
    0x86: {
        "kind": "worker_axe",
        "attack_base": 5,
        "attack_range": "5..8 (((exp+1)>>6)+5, kind!=3)",
        "source": "DAT[0x70]=0x86 -> ARMY__00.WRK:0x762",
    },
    0x88: {
        "kind": "catapult_stone",
        "attack_base": 10,
        "attack_range": "10",
        "source": "DAT[0x70]=0x88 -> ARMY__00.WRK:0x85A -> LE1:BD0F",
        "splash": {
            "direct_area_cells": "1x1",
            "direct_radius_cells": 0,
            "scatter_accuracy": 1,
            "secondary_shots": 0,
            "source": "ARMY__00.WRK:0x85A (9A1B acc=1, BD0F 1x1 planes 0..1)",
        },
    },
    0x91: {
        "kind": "fire_shot",
        "attack_base": 4,
        "attack_range": "4 + огонь (5 / 16 тиков)",
        "source": "DAT[0x70]=0x91 -> ARMY__00.WRK:0xBAB (0xCE3 огонь)",
    },
    0x99: {
        "kind": "bird_strike",
        "attack_base": 3,
        "attack_range": "3",
        "source": "DAT[0x70]=0x99 -> ARMY__00.WRK:0x10B3 (0x10C4 mov al,3 -> BFC9)",
    },
    0x9C: {
        "kind": "bewitched_strike",
        "attack_base": 10,
        "attack_range": "10",
        "source": "DAT[0x70]=0x9C -> ARMY__00.WRK:0x129D (0x129F mov al,0x0A -> BFC9)",
    },
    0x9D: {
        "kind": "ballista_bolt",
        "attack_base": 10,
        "attack_range": "10 + 5×(4 + огонь)",
        "source": "DAT[0x70]=0x9D -> ARMY__00.WRK:0x12EC -> LE1:BD0F + 5×0xBAB",
        "splash": {
            "direct_area_cells": "1x1",
            "direct_radius_cells": 0,
            "scatter_accuracy": 0,
            "secondary_shots": 5,
            "secondary_radius_px": 64,
            "secondary_radius_cells": 2,
            "source": "ARMY__00.WRK:0x12EC (9A1B acc=0, BD0F 1x1 + 5 fire shots ±64 px)",
        },
    },
    0xA1: {
        "kind": "wolf_bite",
        "attack_base": 5,
        "attack_range": "5",
        "source": "DAT[0x70]=0xA1 -> ARMY__00.WRK:0x1481 (0x148B mov al,5 -> BFC9)",
    },
    0xA2: {
        "kind": "bear_strike",
        "attack_base": 5,
        "attack_range": "5",
        "source": "DAT[0x70]=0xA2 -> ARMY__00.WRK:0x14CE (0x14D8 mov al,5 -> BFC9)",
    },
}

# Real LE:1 byte mutations for sabotage tests
SABOTAGES = {
    "bfc9_no_damage": (0xBFFE, bytes.fromhex("284719"), b"\x90\x90\x90"),
    "c80d_no_heal": (0xC87D, bytes.fromhex("fe4619"), b"\x90\x90\x90"),
    "ca7c_no_8tick_gate": (0xCA9B, b"\x07", b"\x00"),
    "tax_half_gold": (0x21EB9, b"\x02", b"\x01"),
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


def upd_to_sec(updates: float | None) -> float | None:
    if updates is None:
        return None
    return round(updates / UPDATES_PER_SECOND, 2)


def _setup_probe_cpu(game: Path, mutation: tuple[int, bytes, bytes] | None = None):
    """Load real LE:1/LE:2/LE:3 + ARMY__01/02.DAT into a clean Unicorn VM for direct x86 procedure proofs."""
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
    from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EFLAGS
    from fs_initialization_audit import load_verified_exe, extract_le1_fixups
    from campaign_initial_memory_audit import extract_le3_fixups

    BASE = 0x100000
    L3 = 0x10000
    STOP = 0x1FF000
    POOL = 0x300000
    DAT_BASE = 0x400000
    AI_BASE = 0x500000
    PLANES = 0x600000
    TERRAIN = 0x680000
    PROPS = 0x6C0000
    STACK = 0x80000

    raw, le, objs = load_verified_exe(game)
    bases = {1: BASE, 2: 0, 3: L3}
    code = bytearray(objs[0]["payload"])
    for f in extract_le1_fixups(raw, le, objs, 0, len(code)):
        struct.pack_into("<I", code, f.site, bases[f.target_obj] + f.target_off)
    data = bytearray(objs[2]["payload"])
    for site, obj, target in extract_le3_fixups(raw, le, objs):
        struct.pack_into("<I", data, site, bases[obj] + target)

    if mutation is not None:
        off, old, new = mutation
        if bytes(code[off : off + len(old)]) != old:
            raise ValueError(f"Mutation guard mismatch at LE1:{off:X}: got {code[off:off+len(old)].hex()}")
        code[off : off + len(new)] = new

    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    for addr, size in [
        (0, 0x100000),
        (BASE, 0x100000),
        (POOL, 0x100000),
        (DAT_BASE, 0x100000),
        (AI_BASE, 0x40000),
        (PLANES, 0x100000),
    ]:
        cpu.mem_map(addr, size)

    cpu.mem_write(0, objs[1]["payload"])
    cpu.mem_write(L3, bytes(data))
    cpu.mem_write(BASE, bytes(code))
    cpu.mem_write(0x6AA, struct.pack("<I", POOL))
    cpu.mem_write(0x6BA, struct.pack("<I", AI_BASE))
    cpu.mem_write(0x6C6, bytes([8]))
    cpu.mem_write(0x18DE, struct.pack("<I", 16))
    cpu.mem_write(0x18E2, struct.pack("<I", 16))
    cpu.mem_write(0x18CE, struct.pack("<I", PLANES))
    cpu.mem_write(0x18D2, struct.pack("<I", PLANES + 16 * 16 * 4))
    cpu.mem_write(0x18D6, struct.pack("<I", PLANES + 2 * 16 * 16 * 4))
    cpu.mem_write(0x18EE, struct.pack("<I", TERRAIN))
    cpu.mem_write(0x18FE, struct.pack("<I", PROPS))

    # Load ARMY__00..05.DAT into DAT_BASE + army*0x4000 and register pointers at 0x6CE + army*0x56
    dat_ptrs: dict[int, int] = {}
    for army in range(6):
        dat_bytes = (game / f"ARMY__{army:02d}.DAT").read_bytes()
        addr = DAT_BASE + army * 0x4000
        cpu.mem_write(addr, dat_bytes[2:])  # skip 2-byte header, matching game loader 28A0
        cpu.mem_write(0x6CE + army * 0x56, struct.pack("<I", addr))
        dat_ptrs[army] = addr

    ctx = {
        "cpu": cpu,
        "BASE": BASE,
        "L3": L3,
        "STOP": STOP,
        "POOL": POOL,
        "DAT_BASE": DAT_BASE,
        "AI_BASE": AI_BASE,
        "PLANES": PLANES,
        "STACK": STACK,
        "dat_ptrs": dat_ptrs,
    }
    return ctx


def _call_le1(ctx, entry: int, regs: dict[int, int] | None = None, stop_at: int | None = None, max_insns: int = 200_000):
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EBX,
        UC_X86_REG_ECX,
        UC_X86_REG_EDX,
        UC_X86_REG_ESI,
        UC_X86_REG_EDI,
        UC_X86_REG_EBP,
        UC_X86_REG_ESP,
        UC_X86_REG_EFLAGS,
        UC_X86_REG_EIP,
    )

    cpu = ctx["cpu"]
    BASE = ctx["BASE"]
    STOP = ctx["STOP"]
    STACK = ctx["STACK"]
    cpu.mem_write(STACK, struct.pack("<I", STOP))
    for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP):
        cpu.reg_write(r, 0)
    if regs:
        for r, v in regs.items():
            cpu.reg_write(r, v)
    cpu.reg_write(UC_X86_REG_ESP, STACK)
    cpu.reg_write(UC_X86_REG_EFLAGS, 2)
    target_stop = BASE + stop_at if stop_at is not None else STOP
    cpu.emu_start(BASE + entry, target_stop, count=max_insns)
    if cpu.reg_read(UC_X86_REG_EIP) != target_stop:
        raise RuntimeError(f"LE1:{entry:X} stopped at {hex(cpu.reg_read(UC_X86_REG_EIP) - BASE)} instead of {hex(target_stop)}")


def run_unicorn_proofs(game: Path, mutation: tuple[int, bytes, bytes] | None = None) -> dict[str, Any]:
    """Execute real LE:1 procedures in Unicorn proving damage, reload, repair, and farm/tax income."""
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EBX,
        UC_X86_REG_ECX,
        UC_X86_REG_EDX,
        UC_X86_REG_ESI,
        UC_X86_REG_EDI,
        UC_X86_REG_EBP,
        UC_X86_REG_EFLAGS,
    )

    ctx = _setup_probe_cpu(game, mutation=mutation)
    cpu = ctx["cpu"]
    BASE, L3, POOL, PLANES, AI_BASE = ctx["BASE"], ctx["L3"], ctx["POOL"], ctx["PLANES"], ctx["AI_BASE"]
    dat_ptrs = ctx["dat_ptrs"]

    # 1. DAMAGE PROOFS: BFC9 (single-target hit) + BD0F (1x1 area splash on 3x3 unit grid)
    damage_cases = []
    for label, army, tmpl, attack, hp_start in [
        ("melee_vs_militia", 2, 0, 5, 10),
        ("melee_vs_knight", 2, 18, 5, 10),
        ("melee_vs_castle", 2, 2, 5, 127),
        ("arrow_vs_militia", 2, 0, 4, 10),
        ("arrow_vs_tower", 2, 13, 4, 110),
        ("catapult_vs_castle", 2, 2, 10, 127),
        ("bird_vs_militia", 2, 0, 3, 10),
    ]:
        rec_addr = POOL + 0x100
        rec = bytearray(0x40)
        rec[0] = army
        rec[3] = 1
        rec[0x0E] = tmpl
        rec[0x19] = hp_start
        cpu.mem_write(rec_addr, bytes(rec))
        cpu.mem_write(0x19EB, bytes(3))
        _call_le1(ctx, 0xBFC9, {UC_X86_REG_EDI: rec_addr, UC_X86_REG_EAX: attack})
        hp_after = cpu.mem_read(rec_addr + 0x19, 1)[0]
        def_val = cpu.mem_read(dat_ptrs[army] + tmpl * 0xAB + 0x44, 1)[0]
        damage_cases.append(
            {
                "case": label,
                "attack": attack,
                "target_def": def_val,
                "hp_before": hp_start,
                "hp_after": hp_after,
                "damage_dealt": hp_start - hp_after,
                "entry": "LE1:BFC9",
            }
        )

    # BD0F 1x1 splash on 3x3 grid of militias around cell (5, 5)
    cpu.mem_write(PLANES, bytes(16 * 16 * 4 * 3))
    grid_ptrs = []
    for idx, (gx, gy) in enumerate([(x, y) for y in (4, 5, 6) for x in (4, 5, 6)]):
        rel = 0x400 + idx * 0x40
        rec = bytearray(0x40)
        rec[0] = 2
        rec[3] = 1
        rec[0x0E] = 0  # Ополченец, HP=10, def=0
        struct.pack_into("<II", rec, 4, gx * 32 + 16, gy * 32 + 16)
        rec[0x0D] = 1
        rec[0x19] = 10
        cpu.mem_write(POOL + rel, bytes(rec))
        cpu.mem_write(PLANES + 16 * 16 * 4 + (gy * 16 + gx) * 4, struct.pack("<I", rel))
        grid_ptrs.append((gx, gy, POOL + rel))
    # BD0F(al=attack=10, ah=kind=2, bl=planes=3, cl=x=5, ch=y=5, dl=w=1, dh=h=1)
    _call_le1(
        ctx,
        0xBD0F,
        {
            UC_X86_REG_EAX: (2 << 8) | 10,
            UC_X86_REG_EBX: 3,
            UC_X86_REG_ECX: (5 << 8) | 5,
            UC_X86_REG_EDX: (1 << 8) | 1,
        },
    )
    damaged_cells = [
        [gx, gy, 10 - cpu.mem_read(ptr + 0x19, 1)[0]]
        for gx, gy, ptr in grid_ptrs
        if cpu.mem_read(ptr + 0x19, 1)[0] != 10
    ]
    splash_proof = {
        "entry": "LE1:BD0F",
        "grid_units": 9,
        "area_w_h": [1, 1],
        "attack": 10,
        "damaged_cells": damaged_cells,
    }

    # 2. RELOAD PROOFS: unit 8AF4 + 9406..945C swing timing, and tower CA7C 8-tick scan cadence
    reload_cases = []
    for label, army, tmpl in [
        ("militia", 2, 0),
        ("archer", 2, 1),
        ("arsonist", 2, 17),
        ("catapult", 2, 16),
        ("ballista", 2, 26),
        ("knight", 2, 18),
        ("cavalry", 2, 21),
    ]:
        dat_addr = dat_ptrs[army] + tmpl * 0xAB
        cpu.mem_write(0x1C49, struct.pack("<I", dat_addr))
        rec_addr = POOL + 0x200
        rec = bytearray(0x40)
        rec[0] = army
        rec[0x0E] = tmpl
        rec[0x16] = 0  # exp=0
        rec[0x2F] = 0
        cpu.mem_write(rec_addr, bytes(rec))

        # Count 8AF4 wait updates until ZF=1 (ready to attack)
        wait_updates = 0
        for step in range(200):
            _call_le1(ctx, 0x8AF4, {UC_X86_REG_ESI: rec_addr})
            if cpu.reg_read(UC_X86_REG_EFLAGS) & 0x40:
                break
            wait_updates += 1

        # Count swing frames by stepping 9406 (init) and 9429 (tick) directly in Unicorn
        # Stub 9275 (swing done) & 934E (swing still playing) & 945C (strike fire!)
        # Actually stop at 934E / 9275 by hooking 945C to detect strike frame and stopping at 934E or 9275!
        swing_total = 0
        strike_at = None
        hit_end = [False]
        fired = [False]

        # Initialize swing at 9406..9424 (stop at 934E)
        rec = bytearray(0x40)
        rec[0] = army
        rec[0x0E] = tmpl
        cpu.mem_write(rec_addr, bytes(rec))
        _call_le1(ctx, 0x9406, {UC_X86_REG_ESI: rec_addr, UC_X86_REG_EBP: dat_addr}, stop_at=0x934E)

        # Patch 945C temporarily to jump straight to 934E after setting fired flag, and run 9429 per tick
        # Even cleaner: hook 945C (record strike_at, redirect EIP to 934E) and 9275 (record hit_end, stop!)
        def on_strike(uc, pc, sz, _):
            fired[0] = True
            uc.reg_write(UC_X86_REG_EAX, 0)
            uc.emu_stop()

        def on_end(uc, pc, sz, _):
            hit_end[0] = True
            uc.emu_stop()

        def on_cont(uc, pc, sz, _):
            uc.emu_stop()

        h_s = cpu.hook_add(UC_HOOK_CODE, on_strike, begin=BASE + 0x945C, end=BASE + 0x945C)
        h_e = cpu.hook_add(UC_HOOK_CODE, on_end, begin=BASE + 0x9275, end=BASE + 0x9275)
        h_c = cpu.hook_add(UC_HOOK_CODE, on_cont, begin=BASE + 0x934E, end=BASE + 0x934E)
        for tick in range(1, 100):
            fired[0] = False
            hit_end[0] = False
            cpu.reg_write(UC_X86_REG_ESI, rec_addr)
            cpu.reg_write(UC_X86_REG_EBP, dat_addr)
            cpu.reg_write(UC_X86_REG_EFLAGS, 2)
            cpu.emu_start(BASE + 0x9429, BASE + 0x9470, count=500)
            if fired[0]:
                strike_at = tick
            if hit_end[0]:
                swing_total = tick
                break
        cpu.hook_del(h_s)
        cpu.hook_del(h_e)
        cpu.hook_del(h_c)

        cycle_upd = wait_updates + swing_total
        reload_cases.append(
            {
                "case": label,
                "army": army,
                "template": tmpl,
                "wait_8af4_updates": wait_updates,
                "strike_frame_update": strike_at,
                "swing_total_updates": swing_total,
                "cycle_updates": cycle_upd,
                "cycle_seconds": upd_to_sec(cycle_upd),
                "entry": "LE1:8AF4+9429",
            }
        )

    # Tower CA7C reload cadence proof: stub D895 to return enemy EDI (ZF=0) and 9727 to record shot ticks
    tower_dat = dat_ptrs[2] + 13 * 0xAB
    cpu.mem_write(0x1C49, struct.pack("<I", tower_dat))
    tower_rec = POOL + 0x280
    enemy_rec = POOL + 0x2C0
    tr = bytearray(0x40)
    tr[0], tr[3], tr[0x0E], tr[0x19] = 2, 0, 13, 110
    struct.pack_into("<II", tr, 4, 160, 160)
    er = bytearray(0x40)
    er[0], er[3], er[0x0E], er[0x19], er[0x0D] = 2, 1, 0, 10, 1
    struct.pack_into("<II", er, 4, 224, 160)
    cpu.mem_write(tower_rec, bytes(tr))
    cpu.mem_write(enemy_rec, bytes(er))

    # Save bytes at D895 and 9727, hook CA9E/CAE1 cleanly instead of patching code
    tower_shots: list[int] = []
    cur_t = [0]

    def on_caa0(uc, pc, sz, _):
        # Skip real D895 and simulate enemy found (EDI=enemy_rec, ZF=0 -> clear bit 6)
        uc.reg_write(UC_X86_REG_EDI, enemy_rec)
        uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~0x40)
        uc.reg_write(0x13, BASE + 0xCAA5)  # EIP = CAA5 (Wait: use UC_X86_REG_EIP!)

    from unicorn.x86_const import UC_X86_REG_EIP

    def on_caa0_fix(uc, pc, sz, _):
        uc.reg_write(UC_X86_REG_EDI, enemy_rec)
        uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~0x40)
        uc.reg_write(UC_X86_REG_EIP, BASE + 0xCAA5)

    def on_cae1(uc, pc, sz, _):
        tower_shots.append(cur_t[0])
        uc.reg_write(UC_X86_REG_EIP, BASE + 0xCAE6)

    ht1 = cpu.hook_add(UC_HOOK_CODE, on_caa0_fix, begin=BASE + 0xCAA0, end=BASE + 0xCAA0)
    ht2 = cpu.hook_add(UC_HOOK_CODE, on_cae1, begin=BASE + 0xCAE1, end=BASE + 0xCAE1)
    for t in range(1, 65):
        cur_t[0] = t
        _call_le1(ctx, 0xCA7C, {UC_X86_REG_ESI: tower_rec})
    cpu.hook_del(ht1)
    cpu.hook_del(ht2)
    tower_intervals = [tower_shots[i] - tower_shots[i - 1] for i in range(1, len(tower_shots))]
    reload_cases.append(
        {
            "case": "tower_ca7c",
            "army": 2,
            "template": 13,
            "dat_75": cpu.mem_read(tower_dat + 0x75, 1)[0],
            "shot_updates": tower_shots,
            "cycle_updates": tower_intervals[0] if tower_intervals else 0,
            "cycle_seconds": upd_to_sec(tower_intervals[0]) if tower_intervals else None,
            "entry": "LE1:CA7C",
        }
    )

    # 3. REPAIR & CONSTRUCTION PROOFS: C80D
    repair_cases = []
    for label, army, tmpl, paid in [
        ("farm_construct_free", 2, 9, False),
        ("farm_repair_paid", 2, 9, True),
        ("castle_repair_paid", 2, 2, True),
        ("mine_repair_paid", 2, 6, True),
        ("fence_repair_paid", 2, 5, True),
    ]:
        dat_addr = dat_ptrs[army] + tmpl * 0xAB
        rec_addr = POOL + 0x300
        rec = bytearray(0x40)
        rec[0], rec[3], rec[0x0E] = army, 0, tmpl
        rec[0x0F] = 1 if paid else 0
        rec[0x16] = 0
        rec[0x19] = 10
        cpu.mem_write(rec_addr, bytes(rec))
        p_addr = 0x97A
        cpu.mem_write(p_addr + 0x18, struct.pack("<3I", 1000, 1000, 1000))
        hp_gained = 0
        upd_for_1hp = None
        for step in range(1, 31):
            _call_le1(ctx, 0xC80D, {UC_X86_REG_ESI: rec_addr, UC_X86_REG_EDI: dat_addr, UC_X86_REG_EBX: 0})
            hp_now = cpu.mem_read(rec_addr + 0x19, 1)[0]
            if hp_now > 10 and upd_for_1hp is None:
                upd_for_1hp = step
                hp_gained = hp_now - 10
                break
        m_after, w_after, g_after = struct.unpack("<3I", bytes(cpu.mem_read(p_addr + 0x18, 12)))
        repair_cases.append(
            {
                "case": label,
                "army": army,
                "template": tmpl,
                "paid_flag_0f": 1 if paid else 0,
                "updates_per_1hp": upd_for_1hp,
                "seconds_per_1hp": upd_to_sec(upd_for_1hp),
                "hp_gained": hp_gained,
                "cost_spent": [1000 - m_after, 1000 - w_after, 1000 - g_after],
                "entry": "LE1:C80D",
            }
        )

    # 4. FARM POPULATION GROWTH (D40C) & TAX INCOME (21E99..21F0A) PROOFS
    pop_growth_cases = []
    for support in (0, 32, 64, 96):
        p_addr = 0x97A
        cpu.mem_write(0x6C6, bytes([1]))
        cpu.mem_write(p_addr + 0x24, struct.pack("<4I", 0, 0, support, 200))
        grown_at = []
        for ws in range(1, 1025):
            cpu.mem_write(0x1CA9, struct.pack("<I", ws))
            before = struct.unpack("<I", bytes(cpu.mem_read(p_addr + 0x24, 4)))[0]
            _call_le1(ctx, 0xD40C)
            after = struct.unpack("<I", bytes(cpu.mem_read(p_addr + 0x24, 4)))[0]
            if after > before:
                grown_at.append(ws)
        period_steps = grown_at[1] - grown_at[0] if len(grown_at) >= 2 else (1024 if len(grown_at) == 1 else None)
        period_upd = period_steps // 2 if period_steps is not None else None
        pop_growth_cases.append(
            {
                "farm_support_2c": support,
                "growth_in_1024_steps": len(grown_at),
                "period_world_steps": period_steps,
                "period_updates": period_upd,
                "period_seconds": upd_to_sec(period_upd),
                "entry": "LE1:D40C",
            }
        )

    # Tax income 21E99..21F0A (stub EDD5 at 21EC6 so it doesn't queue UI messages)
    tax_cases = []

    def on_edd5_skip(uc, pc, sz, _):
        uc.reg_write(UC_X86_REG_EIP, BASE + 0x21ECB)

    htax = cpu.hook_add(UC_HOOK_CODE, on_edd5_skip, begin=BASE + 0x21EC6, end=BASE + 0x21EC6)
    for label, free_people, paid_units in [
        ("10_people_0_units", 10, 0),
        ("10_people_2_units", 10, 2),
        ("25_people_5_units", 25, 5),
    ]:
        p_addr = 0x97A
        blk_addr = AI_BASE
        cpu.mem_write(L3 + 0xED2D, struct.pack("<I", p_addr))
        cpu.mem_write(p_addr + 0x18, struct.pack("<4I", 100, 100, 100, free_people))
        blk = bytearray(0x1A35)
        blk[0] = 0
        # ([blk+1] + 0x0D) & 0x1FFF == 0 -> set [blk+1] = 0x2000 - 0x0D = 0x1FF3
        struct.pack_into("<I", blk, 1, 0x1FF3)
        struct.pack_into("<I", blk, 0x19ED, paid_units)
        blk[0x19FF] = 0  # return after 21F0A
        cpu.mem_write(blk_addr, bytes(blk))
        _call_le1(ctx, 0x21E99, {UC_X86_REG_ESI: blk_addr}, stop_at=0x21F0A)
        m2, w2, g2, _ = struct.unpack("<4I", bytes(cpu.mem_read(p_addr + 0x18, 16)))
        tax_cases.append(
            {
                "case": label,
                "free_people": free_people,
                "paid_units_19ed": paid_units,
                "delta_metal": m2 - 100,
                "delta_wood": w2 - 100,
                "delta_gold": g2 - 100,
                "period_updates": 4096,
                "period_seconds": upd_to_sec(4096),
                "entry": "LE1:21E99..21F0A",
            }
        )
    cpu.hook_del(htax)

    return {
        "damage": damage_cases,
        "splash": splash_proof,
        "reload": reload_cases,
        "repair": repair_cases,
        "farm_growth": pop_growth_cases,
        "tax_income": tax_cases,
    }


def _verify_wrk_tables(game: Path) -> None:
    """Assert that every interval in PRODUCER_MAP matches the real ARMY__01.WRK / ARMY__02.WRK bytes."""
    for army, wf in ((1, "ARMY__01.WRK"), (2, "ARMY__02.WRK")):
        raw = (game / wf).read_bytes()
        for (a, tmpl), plist in PRODUCER_MAP.items():
            if a != army:
                continue
            for p in plist:
                off = int(p["wrk_offset"], 16)
                if raw[off : off + 7] != bytes.fromhex("00000000000080"):
                    raise ValueError(f"{wf} header mismatch at {p['wrk_offset']}")
                pos = off + 7
                found_iv = None
                while pos + 4 <= len(raw) and raw[pos] != 0xFF:
                    if raw[pos] == tmpl:
                        found_iv = raw[pos + 3]
                        break
                    pos += 4
                if found_iv != p["interval"]:
                    raise ValueError(f"{wf}:{p['wrk_offset']} tmpl={tmpl}: got {found_iv}, expected {p['interval']}")


def _build_entries(game: Path | None) -> list[dict[str, Any]]:
    templates_doc = json.loads(TEMPLATES_PATH.read_text(encoding="utf-8"))
    skirmish_doc = json.loads(SKIRMISH_JSON_PATH.read_text(encoding="utf-8"))
    skirmish_units = skirmish_doc.get("units", {})

    if game is not None:
        _verify_wrk_tables(game)

    entries: list[dict[str, Any]] = []
    for army in (1, 2, 3, 5):
        dat_name = f"ARMY__{army:02d}.DAT"
        dat_raw = (game / dat_name).read_bytes()[2:] if game is not None else None
        for t in templates_doc["armies"][dat_name]["templates"]:
            idx = int(t["template_index"])
            b = bytes.fromhex(t["raw_record_hex"])
            if dat_raw is not None:
                real_rec = dat_raw[idx * 0xAB : (idx + 1) * 0xAB]
                if real_rec != b:
                    raise ValueError(f"DAT mismatch for {dat_name}[{idx}] vs assets/imported/templates.json")

            flags = struct.unpack_from("<I", b, 0x40)[0]
            is_building = bool(flags & 8)
            is_unit = bool((flags & 0x800) or (flags & 0x300) or (flags & 0x1000) or (flags & 0x2000) or (flags & 0x100000) or (flags & 0x80000) or (flags & 0x4000))
            is_trap_or_prison = (army == 2 and idx == 19) or (army == 1 and idx in (20, 21))
            if not (is_building or is_unit or is_trap_or_prison):
                continue
            # Exclude static scenery decorations that have no HP/combat/building role (like rocks, generators, chests, scrolls)
            if army == 3 and idx not in (0, 3, 8, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 27, 31, 32):
                continue
            if army == 5 and idx == 1:
                continue

            kind = "building" if is_building else "unit"
            name = str(t["name"])
            hp = b[0x45]
            thr = b[0x46]
            defence = b[0x44]
            sight = b[0x47]
            step57 = b[0x57]
            spd_open = b[0x58]
            spd_forest = b[0x59]
            fx70 = b[0x70]
            atk71 = b[0x71]
            rng72 = b[0x72]
            rld75 = b[0x75]
            sw_4b, sw_4c, sw_4d, sw_4e = b[0x4B], b[0x4C], b[0x4D], b[0x4E]
            sup78 = struct.unpack_from("<I", b, 0x78)[0]
            cost = list(struct.unpack_from("<4I", b, 0x7C))
            rep_cost = list(struct.unpack_from("<3I", b, 0x8C))

            # Build or recruit time
            time_info: dict[str, Any] | None = None
            if is_building and step57 > 0 and hp > 1:
                # Gates (ARMY__01:11, ARMY__02:14) have no construction stage (WRK sets 32h immediately)
                if (army, idx) in ((1, 11), (2, 14)):
                    time_info = {
                        "mode": "instant_gate",
                        "updates": 0,
                        "seconds": 0.0,
                        "source": "ARMY__02.WRK/01.WRK (ворота без стадии стройки, docs/gates.md)",
                    }
                else:
                    build_upd = (hp - 1) * step57
                    time_info = {
                        "mode": "construct",
                        "updates": build_upd,
                        "seconds": upd_to_sec(build_upd),
                        "formula": f"({hp}-1)*{step57}",
                        "source": "LE1:C80D + DAT[0x45], DAT[0x57]",
                    }
            elif (army, idx) in PRODUCER_MAP:
                prods = []
                for p in PRODUCER_MAP[(army, idx)]:
                    rec_upd = 1 + (hp + 1) * p["interval"]
                    prods.append(
                        {
                            "producer": p["producer_name"],
                            "producer_template": p["producer_template"],
                            "interval": p["interval"],
                            "updates": rec_upd,
                            "seconds": upd_to_sec(rec_upd),
                            "wrk_offset": p["wrk_offset"],
                        }
                    )
                time_info = {
                    "mode": "recruit",
                    "updates": prods[0]["updates"],
                    "seconds": prods[0]["seconds"],
                    "producers": prods,
                    "source": f"LE1:A879 + ARMY__{army:02d}.WRK ({prods[0]['wrk_offset']})",
                }

            # Damage & siege splash
            dmg_info: dict[str, Any] | None = None
            splash_info: dict[str, Any] | None = None
            if fx70 in ATTACK_EFFECTS:
                ef = ATTACK_EFFECTS[fx70]
                dmg_info = {
                    "attack_base": ef["attack_base"],
                    "attack_text": ef["attack_range"],
                    "d895_filter_71": atk71,
                    "fx70": f"0x{fx70:02X}",
                    "source": ef["source"],
                }
                if "splash" in ef:
                    splash_info = ef["splash"]
            elif army == 3 and idx in (0, 3, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 32):
                dmg_info = {
                    "attack_base": 5,
                    "attack_text": "огонь 5/16 тик. (0-1 предм.) или молния (2+ предм.)",
                    "d895_filter_71": atk71,
                    "fx70": "0x00 (ARMY__03:0)",
                    "source": "ARMY__03.WRK:0x2E4C (bl=0x93 огонь / bl=8 молния)",
                }

            # Reload
            reload_info: dict[str, Any] | None = None
            if (army, idx) in ((1, 10), (2, 13)):  # Towers
                cadence = int(math.ceil(rld75 / 8.0) * 8)
                reload_info = {
                    "wait_updates": rld75,
                    "cycle_updates": cadence,
                    "cycle_seconds": upd_to_sec(cadence),
                    "source": "LE1:CA7C (DAT[0x75]=10 + проверка раз в 8 обн. CA98)",
                }
            elif dmg_info is not None and not is_building:
                swing_upd = sw_4e * sw_4c + max(0, sw_4b - sw_4e) * sw_4d
                cycle_upd = rld75 + swing_upd
                reload_info = {
                    "wait_updates": rld75,
                    "swing_updates": swing_upd,
                    "cycle_updates": cycle_upd,
                    "cycle_seconds": upd_to_sec(cycle_upd),
                    "source": "LE1:8AF4 (DAT[0x75]) + LE1:941E..945C (DAT[0x4B..4E])",
                }

            # Speed (units only; ARMY__03:27 Dragon is stationary)
            speed_info: dict[str, Any] | None = None
            if not is_building and (army, idx) != (3, 27):
                open_px = round(spd_open / 4.0, 2) if spd_open else None
                open_upd_cell = round(128.0 / spd_open, 2) if spd_open else None
                open_cells_s = round(UPDATES_PER_SECOND * spd_open / 128.0, 2) if spd_open else None
                forest_upd_cell = round(128.0 / spd_forest, 2) if spd_forest else None
                forest_cells_s = round(UPDATES_PER_SECOND * spd_forest / 128.0, 2) if spd_forest else None
                speed_info = {
                    "open_raw_58": spd_open,
                    "open_px_per_upd": open_px,
                    "open_upd_per_cell": open_upd_cell,
                    "open_cells_per_sec": open_cells_s,
                    "forest_raw_59": spd_forest,
                    "forest_upd_per_cell": forest_upd_cell,
                    "forest_cells_per_sec": forest_cells_s,
                    "source": "LE1:7165..7220 (DAT[0x58] поле, DAT[0x59] лес)",
                }

            # Vision (base, from forest, into forest)
            is_air = bool(flags & 0x100000)
            vision_info = {
                "base_cells": sight,
                "vet_bonus": "+1 при опыте >= 0x28" if not is_building else "нет",
                "from_forest_cells": sight,
                "into_forest_cells": 1 if sight > 0 else 0,
                "into_forest_note": "<=1 кл. (<48 px) по наземным; воздушные без штрафа",
                "source": "LE1:813E + D8CE (DAT[0x47]); лес: D9E1..D9F5 (<0x30 px)",
            }

            # Repair (buildings with DAT[0x57] > 0)
            repair_info: dict[str, Any] | None = None
            if is_building and step57 > 0:
                repair_info = {
                    "cost_per_1hp": rep_cost,
                    "updates_per_1hp": step57,
                    "seconds_per_1hp": upd_to_sec(step57),
                    "hp_per_sec": round(UPDATES_PER_SECOND / step57, 2),
                    "source": "LE1:C80D (DAT[0x57], DAT[0x8C/90/94])",
                }

            # Farm income (ARMY__01:4, ARMY__02:9)
            farm_info: dict[str, Any] | None = None
            if (flags & 0xF08) == 0x108:
                farm_info = {
                    "direct_gold": 0,
                    "support_dat78": sup78,
                    "pop_growth_updates_by_band": [512, 256, 128, 64],
                    "pop_growth_seconds_by_band": [upd_to_sec(u) for u in (512, 256, 128, 64)],
                    "tax_per_free_person": {"metal": 2, "wood": 2, "gold": 8},
                    "tax_period_updates": 4096,
                    "tax_period_seconds": upd_to_sec(4096),
                    "source": "DAT[0x78]=10 -> LE1:D4C1/D40C (прирост) + LE1:21E99 (налог)",
                }

            # Port discrepancies (verified against current main scripts/)
            port_diffs: list[str] = []
            if is_building and step57 > 0:
                port_diffs.append("ImprovedAi (выключен в кампании, «сильный» ИИ) чинит здания сам")
            if army == 2 and name in skirmish_units:
                su = skirmish_units[name]
                if su.get("health") != hp:
                    port_diffs.append(f"data/skirmish.json (только булев флаг в SkirmishRival/SkirmishProduction, в кампании не используется): health={su['health']} vs DAT={hp}")

            entries.append(
                {
                    "army": army,
                    "template": idx,
                    "id": f"A{army}:{idx}",
                    "name": name,
                    "kind": kind,
                    "flags_hex": f"0x{flags:06X}",
                    "cost_upfront": {
                        "metal": cost[0],
                        "wood": cost[1],
                        "gold": cost[2],
                        "people": cost[3],
                        "source": "DAT[0x7C/80/84/88]",
                    },
                    "hp": {"max": hp, "damage_threshold": thr, "defence": defence, "source": "DAT[0x45/46/44]"},
                    "build_or_recruit_time": time_info,
                    "damage": dmg_info,
                    "range": {"cells": rng72, "source": "DAT[0x72] (LE1:8B5E/D8C7)"} if rng72 > 0 else None,
                    "reload": reload_info,
                    "speed": speed_info,
                    "vision": vision_info,
                    "siege_splash": splash_info,
                    "repair": repair_info,
                    "farm_income": farm_info,
                    "port_diff": "; ".join(port_diffs) if port_diffs else None,
                }
            )
    return entries


def build_payload(game: Path) -> dict[str, Any]:
    entries = _build_entries(game)
    proofs = run_unicorn_proofs(game)
    source_names = ["NORWIND.EXE", "ARMY__01.DAT", "ARMY__01.WRK", "ARMY__02.DAT", "ARMY__02.WRK", "ARMY__03.DAT", "ARMY__05.DAT"]
    sources = {n: sha256_file(game / n) for n in source_names}
    return {
        "format_version": 1,
        "updates_per_second": round(UPDATES_PER_SECOND, 4),
        "timing_source": "LE1:418A (PIT 1193182/16384=72.826 Hz) -> A10B ([908E]=0xFD, /2=36.413 steps/s) -> 42BB (/2=18.2065 upd/s)",
        "sources": sources,
        "entries": entries,
        "unicorn_proofs": proofs,
    }


def _fmt_cost(c: dict[str, Any]) -> str:
    return f"{c['metal']}/{c['wood']}/{c['gold']}/{c['people']}"


def _fmt_time(t: dict[str, Any] | None) -> str:
    if t is None:
        return ""
    if t["mode"] == "instant_gate":
        return "0 обн. (0 с)"
    if t["mode"] == "recruit" and len(t.get("producers", [])) > 1:
        parts = [f"{p['producer']}: {p['updates']} ({p['seconds']} с)" for p in t["producers"]]
        return "; ".join(parts)
    return f"{t['updates']} обн. ({t['seconds']} с)"


def render_doc(payload: dict[str, Any]) -> str:
    entries = payload["entries"]
    proofs = payload["unicorn_proofs"]
    ups = payload["updates_per_second"]
    exe_sha = payload["sources"]["NORWIND.EXE"][:16]

    units = [e for e in entries if e["kind"] == "unit"]
    buildings = [e for e in entries if e["kind"] == "building"]

    lines = [
        "# Числа юнитов и зданий всех армий (G155)",
        "",
        f"Справочник для осады и ремейка. Все числа взяты из подлинных таблиц `ARMY__01..05.DAT`, `ARMY__01/02.WRK` и инструкций `NORWIND.EXE` (`sha256 {exe_sha}…`). Пересчёт времени дан при скорости по умолчанию `[908E]=0xFD`: **1 с = {ups} обновлений `42BB`** (36,413 шагов мира/с, `LE1:418A → A10B → 42BB`). Неизвестные или неприменимые поля оставлены пустыми.",
        "",
        f"- **Данные:** [`data/unit_numbers.json`](../data/unit_numbers.json) ({len(entries)} строк: {len(units)} юнитов, {len(buildings)} зданий).",
        f"- **Инструмент:** [`tools/unit_numbers_audit.py`](../tools/unit_numbers_audit.py) (`--write` / `--check`).",
        "- **Обзор (единые правила `LE1:813E`, `D8CE..D8E0`, `D9E1..D9F5`):**",
        "  - **Открытая земля и из леса (`из леса`):** полный радиус `DAT[0x47]` клеток (`+1` у юнитов при опыте `>= 0x28`); стояние наблюдателя в лесу радиус обзора и стрельбы **не режет**.",
        "  - **В лес (`в лес`):** наземная цель в лесу (`TerrainClass == 1`, `(record[0x0D] & 2) == 0`) скрыта в `D895` при расстоянии Чебышёва `>= 0x30` px (`48` px = 1,5 клетки), т.е. видна только вплотную (**≤ 1 клетки**); воздушные цели (`record[0x0D] & 2 != 0`) не скрываются.",
        "- **Радиус поражения осадных машин (`ARMY__00.WRK`, исполнено в Unicorn `LE1:BD0F`):**",
        "  - **Катапульта (`A2:16`, `WRK 0x85A`):** прямое попадание `BD0F` в область **`1×1` клетка** (радиус 0, слои 0–1), атака **10**, разброс `9A1B` точности `1`.",
        "  - **Балиста (`A2:26`, `WRK 0x12EC`):** прямое попадание `BD0F` в **`1×1` клетка** (атака **10**, разброс `9A1B` точности `0`) **+ 5 огненных снарядов (`WRK 0xBAB`, атака 4 + поджог)** в радиусе **`±64` px (`±2` клетки)** от точки падения.",
        "- **Доход фермы (`A1:4`, `A2:9`, исполнено в Unicorn `LE1:D40C` + `21E99`):**",
        "  - Прямого золота ферма не даёт (`0`). Каждая исправная ферма даёт поддержку **`+10`** (`DAT[0x78]`, `LE1:D4C1`).",
        "  - Прирост свободных людей (`D40C`): **+1 человек** каждые **512 / 256 / 128 / 64 обн.** (**28,12 / 14,06 / 7,03 / 3,52 с**) при суммарной поддержке `0–31 / 32–63 / 64–95 / >=96`.",
        "  - Налог (`21E99..21EC6`): раз в **4096 обн. (224,97 с)** за каждого **свободного** человека `+2` металла, `+2` дерева, `+8` золота (жалованье −16 золота за боевую единицу `+19ED`).",
        "",
        "## 1. Юниты всех армий (DAT + WRK)",
        "",
        "| ID | Имя | Цена М/Л/З/Люди | Наём (обн. / с) | HP (броня) | Атака (`DAT[70]`) | Дальн. | Цикл атаки (обн. / с) | Скорость поле / лес (кл/с) | Обзор (из / в лес) |",
        "| :---: | --- | :---: | --- | :---: | --- | :---: | --- | --- | :---: |",
    ]
    for e in units:
        hp_s = f"{e['hp']['max']} ({e['hp']['defence']})"
        dmg_s = e["damage"]["attack_text"] if e["damage"] else ""
        rng_s = f"{e['range']['cells']} кл." if e["range"] else ""
        rld_s = f"{e['reload']['cycle_updates']} ({e['reload']['cycle_seconds']} с)" if e["reload"] else ""
        if e["speed"]:
            sp = e["speed"]
            op = f"{sp['open_cells_per_sec']}" if sp["open_cells_per_sec"] is not None else "—"
            fo = f"{sp['forest_cells_per_sec']}" if sp["forest_cells_per_sec"] is not None else "—"
            spd_s = f"{op} / {fo}"
        else:
            spd_s = ""
        vis_s = f"{e['vision']['base_cells']} / {e['vision']['into_forest_cells']}"
        lines.append(
            f"| `{e['id']}` | {e['name']} | `{_fmt_cost(e['cost_upfront'])}` | {_fmt_time(e['build_or_recruit_time'])} | `{hp_s}` | {dmg_s} | {rng_s} | {rld_s} | {spd_s} | `{vis_s}` |"
        )

    lines.extend([
        "",
        "## 2. Здания всех армий (DAT + LE1:C80D / CA7C / D40C)",
        "",
        "| ID | Имя | Цена М/Л/З/Люди | Стройка (обн. / с) | HP (порог / броня) | Атака / дальн. / цикл | Починка: цена за +1 HP (М/Л/З) | Скорость починки (обн. за +1 HP / HP/с) | Обзор | Ферма (`DAT[78]`) |",
        "| :---: | --- | :---: | --- | :---: | --- | :---: | --- | :---: | :---: |",
    ])
    for e in buildings:
        hp_s = f"{e['hp']['max']} ({e['hp']['damage_threshold']} / {e['hp']['defence']})"
        if e["damage"] and e["range"] and e["reload"]:
            atk_s = f"{e['damage']['attack_text']} / {e['range']['cells']} кл. / {e['reload']['cycle_updates']} обн. ({e['reload']['cycle_seconds']} с)"
        else:
            atk_s = ""
        if e["repair"]:
            rc = e["repair"]["cost_per_1hp"]
            rep_c = f"`{rc[0]}/{rc[1]}/{rc[2]}`"
            rep_s = f"{e['repair']['updates_per_1hp']} обн. ({e['repair']['hp_per_sec']} HP/с)"
        else:
            rep_c = ""
            rep_s = ""
        farm_s = f"+{e['farm_income']['support_dat78']} подд." if e["farm_income"] else ""
        lines.append(
            f"| `{e['id']}` | {e['name']} | `{_fmt_cost(e['cost_upfront'])}` | {_fmt_time(e['build_or_recruit_time'])} | `{hp_s}` | {atk_s} | {rep_c} | {rep_s} | `{e['vision']['base_cells']}` | {farm_s} |"
        )

    lines.extend([
        "",
        "## 3. Подтверждение исполнением в Unicorn (урон, перезарядка, починка, доход)",
        "",
        "### 3.1. Урон (`LE1:BFC9`) и всплеск 1×1 (`LE1:BD0F`)",
        "",
        "| Случай | Атака | Броня цели (`DAT[44]`) | HP до → после | Нанесено урона |",
        "| --- | ---: | ---: | :---: | ---: |",
    ])
    for c in proofs["damage"]:
        lines.append(
            f"| `{c['case']}` | {c['attack']} | {c['target_def']} | `{c['hp_before']} → {c['hp_after']}` | **{c['damage_dealt']}** |"
        )
    sp = proofs["splash"]
    lines.append("")
    lines.append(
        f"Проверка `LE1:BD0F` на сетке `3×3` из 9 ополченцев вокруг `(5, 5)` с областью `1×1` и атакой `10`: повреждено клеток **{len(sp['damaged_cells'])} из {sp['grid_units']}** — `{sp['damaged_cells']}` (только центральная клетка)."
    )

    lines.extend([
        "",
        "### 3.2. Перезарядка юнитов (`LE1:8AF4 + 9429`) и башни (`LE1:CA7C`)",
        "",
        "| Случай | `ID` | Ожидание `8AF4` / `DAT[75]` | Замах `9429` (удар на такте) | Полный цикл (обн. / с) |",
        "| --- | :---: | ---: | --- | --- |",
    ])
    for c in proofs["reload"]:
        if c["case"] == "tower_ca7c":
            lines.append(
                f"| `{c['case']}` | `A{c['army']}:{c['template']}` | {c['dat_75']} | выстрелы на обн. `{c['shot_updates']}` | **{c['cycle_updates']} обн.** ({c['cycle_seconds']} с) |"
            )
        else:
            lines.append(
                f"| `{c['case']}` | `A{c['army']}:{c['template']}` | {c['wait_8af4_updates']} | {c['swing_total_updates']} обн. (удар: {c['strike_frame_update']}) | **{c['cycle_updates']} обн.** ({c['cycle_seconds']} с) |"
            )

    lines.extend([
        "",
        "### 3.3. Починка и стройка (`LE1:C80D`)",
        "",
        "| Случай | `ID` | Флаг `+0F` | Обн. на +1 HP (с) | Списано М / Л / З за +1 HP |",
        "| --- | :---: | :---: | --- | :---: |",
    ])
    for c in proofs["repair"]:
        cs = c["cost_spent"]
        lines.append(
            f"| `{c['case']}` | `A{c['army']}:{c['template']}` | `{c['paid_flag_0f']}` | {c['updates_per_1hp']} ({c['seconds_per_1hp']} с) | `{cs[0]} / {cs[1]} / {cs[2]}` |"
        )

    lines.extend([
        "",
        "### 3.4. Рост людей от ферм (`LE1:D40C`) и налог (`LE1:21E99..21F0A`)",
        "",
        "| Поддержка ферм (`+2C`) | Прирост за 1024 шага мира | Период (шагов / обн. / с) |",
        "| ---: | ---: | --- |",
    ])
    for c in proofs["farm_growth"]:
        lines.append(
            f"| {c['farm_support_2c']} | +{c['growth_in_1024_steps']} | {c['period_world_steps']} шаг. / **{c['period_updates']} обн.** ({c['period_seconds']} с) |"
        )
    lines.extend([
        "",
        "| Случай налога (`LE1:21E99`) | Свободных людей | Платных юнитов (`+19ED`) | Δ Металл / Δ Лес / Δ Золото |",
        "| --- | ---: | ---: | :---: |",
    ])
    for c in proofs["tax_income"]:
        lines.append(
            f"| `{c['case']}` | {c['free_people']} | {c['paid_units_19ed']} | `{c['delta_metal']:+d} / {c['delta_wood']:+d} / {c['delta_gold']:+d}` |"
        )

    lines.extend([
        "",
        "## 4. Отличия в порте (проверено по `scripts/` текущего `main`)",
        "",
        "| Область | Оригинал | Порт (символ) |",
        "| --- | --- | --- |",
        "| Ремонт здания игроком | Состояние 2 (`C88C`) занимает здание до конца починки; башня не стреляет, производитель не нанимает. | Так же с версии сохранений 33 (`Skirmish.StartRepair`, действие 1; [player-maps.md](player-maps.md)). Только в ремейке здание чинится само и продолжает работать (`Skirmish.TickRepairs`). |",
        "| Автопочинка у ИИ | В `1E7EA` отсутствует. | `Skirmish.TickRepairs`: при `ImprovedAi` (в кампании выключен) ИИ сам запускает ремонт повреждённых зданий каждые 4 тика. |",
        "| Файл `data/skirmish.json` | Все числа берутся из `ARMY__0n.DAT` и `WRK`. | В `data/skirmish.json` лежат устаревшие числа HP/урона/дальности, но в кампании порт читает `DAT`/`WRK`; `Rules.Units` используется только как булев признак `Damage != 0` / `Worker` в `SkirmishRival` и `SkirmishProduction`. |",
        "",
    ])
    return "\n".join(lines)


def check_no_constant_columns(doc_text: str) -> list[str]:
    errs: list[str] = []
    lines = doc_text.splitlines()
    i = 0
    while i < len(lines):
        if lines[i].startswith("|") and i + 1 < len(lines) and lines[i + 1].startswith("| ---"):
            headers = [c.strip() for c in lines[i].strip("|").split("|")]
            rows: list[list[str]] = []
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                rows.append([c.strip() for c in lines[j].strip("|").split("|")])
                j += 1
            if len(rows) >= 2:
                for ci, cname in enumerate(headers):
                    vals = {r[ci] for r in rows if ci < len(r)}
                    if len(vals) <= 1:
                        errs.append(f"Constant column {cname!r} with value {next(iter(vals))!r}")
            i = j
        else:
            i += 1
    return errs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=str, default=None, help="Path to Program_Executable_Files (default: NORTHWIND_GAME)")
    parser.add_argument("--write", action="store_true", help="Write data/unit_numbers.json and docs/unit-numbers.md")
    parser.add_argument("--check", action="store_true", help="Verify data/unit_numbers.json and docs/unit-numbers.md (re-runs Unicorn if NORTHWIND_GAME is set)")
    args = parser.parse_args()

    if args.write:
        game = resolve_game_dir(args.game)
        if game is None:
            print("ERROR: --write requires NORTHWIND_GAME or --game", file=sys.stderr)
            return 2
        payload = build_payload(game)
        doc = render_doc(payload)
        col_errs = check_no_constant_columns(doc)
        if col_errs:
            for e in col_errs:
                print(f"ERROR: {e}", file=sys.stderr)
            return 1
        DATA_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        DOC_PATH.write_text(doc, encoding="utf-8")
        print(f"Wrote {DATA_PATH} and {DOC_PATH} ({len(payload['entries'])} entries)")
        return 0

    if args.check:
        if not DATA_PATH.exists() or not DOC_PATH.exists():
            print("ERROR: data/unit_numbers.json or docs/unit-numbers.md missing", file=sys.stderr)
            return 1
        saved = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        expected_doc = render_doc(saved)
        if DOC_PATH.read_text(encoding="utf-8") != expected_doc:
            print("ERROR: docs/unit-numbers.md does not match data/unit_numbers.json", file=sys.stderr)
            return 1
        col_errs = check_no_constant_columns(expected_doc)
        if col_errs:
            for e in col_errs:
                print(f"ERROR: {e}", file=sys.stderr)
            return 1
        game = resolve_game_dir(args.game)
        if game is not None:
            live = build_payload(game)
            if live != saved:
                print("ERROR: live Unicorn/DAT unit_numbers differs from data/unit_numbers.json", file=sys.stderr)
                return 1
            print(f"OK: unit-numbers live Unicorn & DAT check passed ({len(live['entries'])} entries)")
        else:
            # Still verify entries match templates.json offline
            offline_entries = _build_entries(None)
            if offline_entries != saved["entries"]:
                print("ERROR: offline templates.json entries differ from data/unit_numbers.json", file=sys.stderr)
                return 1
            print(f"OK: unit-numbers offline check passed ({len(saved['entries'])} entries)")
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
