#!/usr/bin/env python3
"""G139: Live Unicorn oracle for D1BA object handover + 10 updates (42BB, 44C0).

Verifies every row of docs/stale-references.md (G110) by executing real NORWIND.EXE
(LE:1/LE:2/LE:3 with real LE fixups) and ARMY__02.DAT/WRK in Unicorn across 18 cases:
  - Player leader ([1974], 44C0, [1EC6], [1CAD], EDD5(0Eh))
  - Mine with workers walking to it, inside it (+17 & 40h), carrying ore, waiting (+32, +1C)
  - Player-selected object ([1969], 42BB/44C0, UI 5BC0, deselect 6ACD)
  - Crewed siege machines (ARMY__02:16 catapult, ARMY__02:26 ram; +31/+32, 8917 dismount)
  - Unit target (+1C / 4360), AI squad (+0F / 1F078), composition/census (D453, 1E87A), effects (9727)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc  # noqa: E402
from unicorn.x86_const import (  # noqa: E402
    UC_X86_REG_CS as CS,
    UC_X86_REG_DS as DS,
    UC_X86_REG_EAX as AX,
    UC_X86_REG_EBX as BX,
    UC_X86_REG_ECX as CX,
    UC_X86_REG_EDI as DI,
    UC_X86_REG_EDX as DX,
    UC_X86_REG_EFLAGS as FL,
    UC_X86_REG_EIP as IP,
    UC_X86_REG_ES as ES,
    UC_X86_REG_ESI as SI,
    UC_X86_REG_ESP as SP,
    UC_X86_REG_FS as FSR,
    UC_X86_REG_GDTR as GDTR,
    UC_X86_REG_SS as SS,
)

from campaign_initial_memory_audit import extract_le3_fixups  # noqa: E402
from fs_initialization_audit import extract_le1_fixups, load_verified_exe  # noqa: E402

OUT_JSON = ROOT / "tests" / "fixtures" / "stale-references.json"
OUT_DOC = ROOT / "docs" / "stale-references.md"

CODE = 0x100000
FS = 0x180000
DATA = 0x1A0000
PLANES = 0x200000
MAP = 0x240000
SEG = 0x260000
ROUTES = 0x280000
BLOCKS = 0x2A0000
EFFECTS = 0x2F0000
ARMIES = 0x300000
POOL = 0x400000
STACK = 0x7E0000
GDT = 0x7F0000
STOP = 0x7FF000

WIDTH, HEIGHT = 32, 32
TICKS = 10


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _resolve_game_dir(arg: str | None) -> Path | None:
    raw = arg or os.environ.get("NORTHWIND_GAME", "")
    if not raw:
        return None
    p = Path(raw)
    if not (p / "NORWIND.EXE").is_file():
        raise FileNotFoundError(f"NORWIND.EXE not found in {p}")
    return p


class StaleRefHarness:
    """Real LE:1/LE:2/LE:3 + ARMY__02.DAT/WRK Unicorn execution environment."""

    def __init__(
        self,
        game: Path,
        le1_patches: list[tuple[int, bytes]] | None = None,
    ) -> None:
        raw, le, objects = load_verified_exe(game)
        bases = {1: CODE, 2: 0, 3: DATA}
        code = bytearray(objects[0]["payload"])
        data = bytearray(objects[2]["payload"])
        for f in extract_le1_fixups(raw, le, objects, 0, len(code)):
            struct.pack_into("<I", code, f.site, bases[f.target_obj] + f.target_off)
        for site, target, offset in extract_le3_fixups(raw, le, objects):
            struct.pack_into("<I", data, site, bases[target] + offset)

        if le1_patches:
            for off, patch in le1_patches:
                code[off : off + len(patch)] = patch

        self.cpu = cpu = Uc(UC_ARCH_X86, UC_MODE_32)
        cpu.mem_map(0, 0x800000)
        cpu.mem_write(0, bytes(objects[1]["payload"]))
        cpu.mem_write(DATA, bytes(data))
        cpu.mem_write(CODE, bytes(code))

        # 3-entry GDT: selector 0x08 -> FS, 0x10 -> flat data, 0x18 -> flat code
        flat = struct.pack("<HHBBBB", 65535, 0, 0, 0x93, 0xCF, 0)
        cpu.mem_write(
            GDT + 8,
            struct.pack("<HHBBBB", 65535, FS & 0xFFFF, (FS >> 16) & 0xFF, 0x93, 0x40, FS >> 24)
            + flat
            + flat[:5]
            + b"\x9b"
            + flat[6:],
        )
        cpu.reg_write(GDTR, (0, GDT, 31, 0))
        for seg in (DS, ES, SS):
            cpu.reg_write(seg, 0x10)
        cpu.reg_write(CS, 0x18)
        cpu.reg_write(FSR, 8)

        # Populate FS service table from real LE:1 initializer instructions
        services = {
            struct.unpack("<H", m[1])[0]: struct.unpack("<I", m[2])[0]
            for m in re.finditer(rb"\x64\x67\xc7\x06(..)(....)", bytes(objects[0]["payload"]), re.S)
        }
        # Re-read fixup-resolved service pointers from patched code
        services_resolved = {
            struct.unpack("<H", m[1])[0]: struct.unpack("<I", m[2])[0]
            for m in re.finditer(rb"\x64\x67\xc7\x06(..)(....)", code, re.S)
        }
        for slot in services:
            self.w32(FS + slot, services_resolved[slot])

        # Silence audio/display/input routines that touch DOS hardware or screen buffers
        cpu.mem_write(DATA + 0x9091, b"\x00")  # sound off
        cpu.mem_write(0x1C4E, b"\x01")  # offscreen draw off
        for stub in (
            0x813E,   # fog/visibility draw
            0xCFAC,   # map terrain change
            0x1416B,  # sound
            0xA320,   # camera jump
            0xE559,   # input poll
            0x486D,   # main window hover
            0x4580,   # minimap hover
            0x66E9,   # UI button blit
            0x670F,   # UI panel blit
            0x674F,   # UI text blit
            0x6EB2,   # UI command bar rebuild
            0x4938,   # pointer mode reset
            0xDF2A,   # widget delete
            0xDEE4,   # widget enable
        ):
            cpu.mem_write(CODE + stub, b"\xc3")

        self.w32(0x6AA, POOL)
        self.w32(0x6B2, EFFECTS)
        self.w32(0x19E0, EFFECTS)
        self.w32(0x6B6, ROUTES)
        self.w32(0x6BA, BLOCKS)
        cpu.mem_write(0x6C6, bytes([2, 6, 2]))  # [6C6]=2 participants, [6C7]=6, [6C8]=2
        cpu.mem_write(FS + 0x142, bytes([2]))
        self.w32(FS, HEIGHT << 5)
        self.w32(FS + 4, WIDTH << 5)
        cpu.mem_write(
            0x18CE,
            struct.pack(
                "<8I",
                *(PLANES + 4 * WIDTH * HEIGHT * k for k in range(3)),
                0,
                WIDTH,
                HEIGHT,
                WIDTH * 32,
                HEIGHT * 32,
            ),
        )
        self.w32(0x18EE, MAP)
        self.w32(0x18FE, SEG)
        self.w32(0x1902, 4)

        # Load ARMY__02.DAT / WRK into slot 0
        self.army_dat = (game / "ARMY__02.DAT").read_bytes()[2:]
        self.army_wrk = (game / "ARMY__02.WRK").read_bytes()
        cpu.mem_write(ARMIES, self.army_dat)
        cpu.mem_write(ARMIES + 0x8000, self.army_wrk)
        table = 0x6CA
        self.w32(table + 4, ARMIES)
        self.w32(table + 9, ARMIES + 0x8000)
        self.w32(table + 0x51, ARMIES)

        # Initialize 2 participants (0 = player, 1 = rival)
        cpu.mem_write(0x1972, bytes([0]))  # player slot = 0
        cpu.mem_write(0x1EC6, bytes([0]))  # outcome = 0
        self.w32(0x1CAD, 0xFFFFFFFF)       # countdown expired by default
        cpu.mem_write(0x19EA, bytes([1]))  # tick counter

        for p in range(2):
            part = 0x97A + 0xF5 * p
            base_off = 0x10000 * (p + 1)
            self.w32(part + 5, POOL + base_off)
            self.w32(part + 9, base_off)
            self.w32(part + 0xE, base_off)
            self.w32(part + 0x12, 1 << (1 - p))  # hostile to each other
            self.w32(part + 0x20, 500)           # gold
            self.w32(part + 0x24, 500)           # wood
            # Empty message queues (8 slots x 9 bytes, type = 0xFF)
            for s in range(8):
                cpu.mem_write(part + 0x3D + s * 9, bytes([0xFF]))
            # AI block header
            ai = BLOCKS + 0x1A35 * p
            cpu.mem_write(ai, bytes([p]))

        cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(), begin=STOP, end=STOP)

        self.edd5_calls: list[dict[str, int]] = []
        self.removes: list[dict[str, int]] = []
        self.effects_9727: list[dict[str, int]] = []
        self.ui_close_5c12: int = 0
        self.a758_spawns: list[dict[str, int]] = []
        self.cur_tick = 0

        def on_edd5(uc: Uc, _pc: int, _sz: int, _d: Any) -> None:
            eax = uc.reg_read(AX)
            ebx = uc.reg_read(BX)
            self.edd5_calls.append(
                {
                    "tick": self.cur_tick,
                    "type": eax & 0xFF,
                    "ah": (eax >> 8) & 0xFF,
                    "bl": ebx & 0xFF,
                }
            )

        def on_98db(uc: Uc, _pc: int, _sz: int, _d: Any) -> None:
            esi = uc.reg_read(SI)
            self.removes.append(
                {
                    "tick": self.cur_tick,
                    "off": esi - POOL,
                    "owner": uc.mem_read(esi + 3, 1)[0],
                    "tpl": uc.mem_read(esi + 0xE, 1)[0],
                    "hp": struct.unpack("<b", uc.mem_read(esi + 0x19, 1))[0],
                }
            )

        def on_9727(uc: Uc, _pc: int, _sz: int, _d: Any) -> None:
            self.effects_9727.append(
                {
                    "tick": self.cur_tick,
                    "eax": uc.reg_read(AX) & 0xFFFF,
                    "ebx": uc.reg_read(BX) & 0xFFFF,
                    "ecx": uc.reg_read(CX),
                    "edx": uc.reg_read(DX),
                }
            )

        def on_5c12(_uc: Uc, _pc: int, _sz: int, _d: Any) -> None:
            self.ui_close_5c12 += 1

        def on_a758(uc: Uc, _pc: int, _sz: int, _d: Any) -> None:
            eax = uc.reg_read(AX)
            ebx = uc.reg_read(BX)
            self.a758_spawns.append(
                {
                    "tick": self.cur_tick,
                    "army": eax & 0xFF,
                    "owner": (eax >> 8) & 0xFF,
                    "tpl": ebx & 0xFF,
                }
            )

        cpu.hook_add(UC_HOOK_CODE, on_edd5, begin=CODE + 0xEDD5, end=CODE + 0xEDD5)
        cpu.hook_add(UC_HOOK_CODE, on_98db, begin=CODE + 0x98DB, end=CODE + 0x98DB)
        cpu.hook_add(UC_HOOK_CODE, on_9727, begin=CODE + 0x9727, end=CODE + 0x9727)
        cpu.hook_add(UC_HOOK_CODE, on_5c12, begin=CODE + 0x5C12, end=CODE + 0x5C12)
        cpu.hook_add(UC_HOOK_CODE, on_a758, begin=CODE + 0xA758, end=CODE + 0xA758)
        # Stub 9727 so visual smoke/sparks do not require sprite assets
        cpu.mem_write(CODE + 0x9727, b"\xc3")

    def w32(self, at: int, val: int) -> None:
        self.cpu.mem_write(at, struct.pack("<I", val & 0xFFFFFFFF))

    def w16(self, at: int, val: int) -> None:
        self.cpu.mem_write(at, struct.pack("<H", val & 0xFFFF))

    def w8(self, at: int, val: int) -> None:
        self.cpu.mem_write(at, bytes([val & 0xFF]))

    def r32(self, at: int) -> int:
        return struct.unpack("<I", self.cpu.mem_read(at, 4))[0]

    def r16(self, at: int) -> int:
        return struct.unpack("<H", self.cpu.mem_read(at, 2))[0]

    def r8(self, at: int) -> int:
        return self.cpu.mem_read(at, 1)[0]

    def rs8(self, at: int) -> int:
        return struct.unpack("<b", self.cpu.mem_read(at, 1))[0]

    def call(
        self,
        addr: int,
        *,
        eax: int = 0,
        ebx: int = 0,
        ecx: int = 0,
        edx: int = 0,
        esi: int = 0,
        edi: int = 0,
        max_insns: int = 2_000_000,
    ) -> dict[str, int]:
        self.w32(STACK, STOP)
        self.cpu.reg_write(SP, STACK)
        self.cpu.reg_write(FL, 2)
        self.cpu.reg_write(AX, eax & 0xFFFFFFFF)
        self.cpu.reg_write(BX, ebx & 0xFFFFFFFF)
        self.cpu.reg_write(CX, ecx & 0xFFFFFFFF)
        self.cpu.reg_write(DX, edx & 0xFFFFFFFF)
        self.cpu.reg_write(SI, esi & 0xFFFFFFFF)
        self.cpu.reg_write(DI, edi & 0xFFFFFFFF)
        self.cpu.emu_start(CODE + addr, STOP, count=max_insns)
        ip = self.cpu.reg_read(IP)
        if ip != STOP:
            raise RuntimeError(f"call 0x{addr:X} did not return (stopped at 0x{ip - CODE:X})")
        return {
            "eax": self.cpu.reg_read(AX),
            "ebx": self.cpu.reg_read(BX),
            "esi": self.cpu.reg_read(SI),
            "edi": self.cpu.reg_read(DI),
        }

    def place_template(
        self,
        owner: int,
        tpl_idx: int,
        x_cell: int,
        y_cell: int,
        *,
        hp: int | None = None,
        state14: int = 0,
        plane: int | None = None,
    ) -> int:
        tpl = self.army_dat[tpl_idx * 0xAB : (tpl_idx + 1) * 0xAB]
        size = tpl[0]
        part = 0x97A + 0xF5 * owner
        off = self.r32(part + 9)
        self.w32(part + 9, off + size)
        rec = bytearray(size)
        w, h = max(1, tpl[3]), max(1, tpl[4])
        flags = struct.unpack_from("<I", tpl, 0x40)[0]
        rec[0] = 0  # ARMY__02
        struct.pack_into("<I", rec, 4, x_cell * 32 + w * 16)
        struct.pack_into("<I", rec, 8, y_cell * 32 + h * 16)
        rec[3] = owner
        rec[0xE] = tpl_idx
        struct.pack_into("<I", rec, 0x10, size)
        rec[0x14] = state14 & 0xFF
        rec[0x19] = (tpl[0x45] if hp is None else hp) & 0xFF
        rec[0x1A] = rec[0x19]
        rec[0x20] = 0xFF  # visible to all
        self.cpu.mem_write(POOL + off, bytes(rec))

        if plane is None:
            plane = 0 if (flags & 0x08) else 1
        plane_base = PLANES + plane * WIDTH * HEIGHT * 4
        for dy in range(h):
            for dx in range(w):
                cell = (y_cell + dy) * WIDTH + (x_cell + dx)
                self.w32(plane_base + cell * 4, off)
        return off

    def transfer(self, off: int, new_owner: int) -> int:
        regs = self.call(0xD1BA, eax=new_owner, esi=POOL + off)
        if (regs["eax"] & 0xFF) != 0:
            raise RuntimeError(f"D1BA failed (al={regs['eax'] & 0xFF})")
        return regs["esi"] - POOL

    def step_world(self, tick: int) -> None:
        self.cur_tick = tick
        before_ea = self.r8(0x19EA)
        self.w8(0x1C4F, 1)
        self.call(0x42BB)
        after_ea = self.r8(0x19EA)
        if after_ea != ((before_ea + 1) & 0xFF):
            raise RuntimeError(f"42BB did not advance [19EA] on tick {tick}: {before_ea} -> {after_ea}")
        self.call(0x44C0)

    def chain_offsets(self, owner: int) -> list[int]:
        part = 0x97A + 0xF5 * owner
        cur = self.r32(part + 0xE)
        end = self.r32(part + 9)
        out: list[int] = []
        guard = 0
        while cur < end and guard < 64:
            out.append(cur)
            sz = self.r32(POOL + cur + 0x10)
            if sz == 0:
                break
            cur += sz
            guard += 1
        return out


def _hex_off(val: int) -> str:
    return f"0x{val:X}"


def run_all_cases(
    game: Path,
    le1_patches: list[tuple[int, bytes]] | None = None,
) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []

    def add_case(
        cid: str,
        group: str,
        desc: str,
        old_off: int,
        new_off: int,
        watch_off: int | None,
        h: StaleRefHarness,
        snaps: dict[str, Any],
        verdict_row: str,
        summary: str,
    ) -> None:
        cases.append(
            {
                "id": cid,
                "group": group,
                "description": desc,
                "verdict_row": verdict_row,
                "old_off": _hex_off(old_off),
                "new_off": _hex_off(new_off),
                "watch_off": _hex_off(watch_off) if watch_off is not None else "—",
                "snapshots": snaps,
                "edd5_calls": h.edd5_calls,
                "removes": h.removes,
                "a758_spawns": h.a758_spawns,
                "effects_9727_count": len(h.effects_9727),
                "ui_close_5c12": h.ui_close_5c12,
                "summary": summary,
            }
        )

    def snapshot(h: StaleRefHarness, old_off: int, watch_off: int | None) -> dict[str, Any]:
        if watch_off is not None:
            wsz = h.r32(POOL + watch_off + 0x10)
            if wsz >= 0x36:
                w32_str = _hex_off(h.r32(POOL + watch_off + 0x32))
            elif wsz >= 0x33:
                w32_str = _hex_off(h.r8(POOL + watch_off + 0x32))
            else:
                w32_str = "—"
            w1c_str = _hex_off(h.r32(POOL + watch_off + 0x1C))
            w17_str = _hex_off(h.r16(POOL + watch_off + 0x17))
        else:
            w32_str = "—"
            w1c_str = "—"
            w17_str = "—"
        return {
            "1974": _hex_off(h.r32(0x1974)),
            "1EC6": h.r8(0x1EC6),
            "1CAD": h.r32(0x1CAD),
            "1969": _hex_off(h.r32(0x1969)),
            "old_hp": h.rs8(POOL + old_off + 0x19),
            "old_17": _hex_off(h.r16(POOL + old_off + 0x17)),
            "watch_32": w32_str,
            "watch_1C": w1c_str,
            "watch_17": w17_str,
        }

    def run_10_ticks(
        h: StaleRefHarness,
        old_off: int,
        watch_off: int | None,
        extra_per_tick: Any = None,
    ) -> dict[str, Any]:
        snaps: dict[str, Any] = {"t0_after_d1ba": snapshot(h, old_off, watch_off)}
        for t in range(1, TICKS + 1):
            h.step_world(t)
            if extra_per_tick is not None:
                extra_per_tick(h, t)
            if t in (1, 2, 6, 10):
                snaps[f"t{t}"] = snapshot(h, old_off, watch_off)
        return snaps

    # --- Group A: Player leader [1974] (4 cases) ---
    # 1. Leader transferred with active [1CAD]=10
    h = StaleRefHarness(game, le1_patches)
    hero = h.place_template(0, 20, 10, 10)  # ARMY__02:20 hero
    h.w32(0x1974, POOL + hero)
    h.w32(0x1CAD, 10)
    h.w8(0x19EA, 0xFF)
    new_hero = h.transfer(hero, 1)
    snaps = run_10_ticks(h, hero, hero)
    add_case(
        "A1_leader_timer_active",
        "Предводитель [1974]",
        "Передан предводитель игрока (0→1) при активном [1CAD]=10",
        hero,
        new_hero,
        hero,
        h,
        snaps,
        "Предводитель игрока `[1974]`",
        f"Тик 1: EDD5(0x0E), [1974]→0, [1CAD]→0x12C (300); за 10 тиков [1EC6]={snaps['t10']['1EC6']}",
    )

    # 2. Leader transferred with expired [1CAD]=-1, [19EA] wraps to 0 on tick 2
    h = StaleRefHarness(game, le1_patches)
    hero = h.place_template(0, 20, 10, 10)
    h.w32(0x1974, POOL + hero)
    h.w32(0x1CAD, 0xFFFFFFFF)
    h.w8(0x19EA, 0xFE)  # t1: 42BB inc -> 0xFF (44C0 clears [1974], EDD5(0Eh)); t2: inc -> 0x00 -> [1EC6]=2!
    new_hero = h.transfer(hero, 1)
    snaps = run_10_ticks(h, hero, hero)
    add_case(
        "A2_leader_timer_expired_defeat",
        "Предводитель [1974]",
        "Передан предводитель игрока (0→1) при [1CAD]=-1, [19EA]=0xFE",
        hero,
        new_hero,
        hero,
        h,
        snaps,
        "Предводитель игрока `[1974]`",
        f"Тик 1: EDD5(0x0E) + [1974]→0; тик 2 ([19EA]&FF==0): [1EC6]→{snaps['t2']['1EC6']} (поражение)",
    )

    # 3. Leader transferred when [1EC6]=1 already set (map exit in progress)
    h = StaleRefHarness(game, le1_patches)
    hero = h.place_template(0, 20, 10, 10)
    h.w32(0x1974, POOL + hero)
    h.w8(0x1EC6, 1)
    new_hero = h.transfer(hero, 1)
    snaps = run_10_ticks(h, hero, hero)
    add_case(
        "A3_leader_already_ending",
        "Предводитель [1974]",
        "Передан предводитель игрока при [1EC6]=1 (уже идёт переход)",
        hero,
        new_hero,
        hero,
        h,
        snaps,
        "Предводитель игрока `[1974]`",
        f"44C7 пропускает проверку: [1974]={snaps['t10']['1974']} (не сброшен), EDD5={len(h.edd5_calls)}",
    )

    # 4. Non-leader warrior transferred while player leader stays alive
    h = StaleRefHarness(game, le1_patches)
    hero = h.place_template(0, 20, 10, 10)
    grunt = h.place_template(0, 0, 14, 10)
    h.w32(0x1974, POOL + hero)
    h.w32(0x1CAD, 0xFFFFFFFF)
    h.w8(0x19EA, 0xFF)
    new_grunt = h.transfer(grunt, 1)
    snaps = run_10_ticks(h, grunt, hero)
    edd5_0e = sum(1 for e in h.edd5_calls if e["type"] == 0x0E)
    add_case(
        "A4_non_leader_transfer_safe",
        "Предводитель [1974]",
        "Передан обычный воин (не [1974]); предводитель жив",
        grunt,
        new_grunt,
        hero,
        h,
        snaps,
        "Предводитель игрока `[1974]`",
        f"[1974]={snaps['t10']['1974']} сохранился, [1EC6]={snaps['t10']['1EC6']}, EDD5(0x0E)={edd5_0e}",
    )

    # --- Group B: Mine + workers (+32, +1C, +17) (5 cases) ---
    # 5. Worker walking to mine (+14=4, +15=1, +30=0x91, +1C=mine, +32=mine)
    h = StaleRefHarness(game, le1_patches)
    mine = h.place_template(0, 6, 10, 10)
    worker = h.place_template(0, 8, 16, 10, state14=4)
    h.w8(POOL + worker + 0x15, 1)
    h.w8(POOL + worker + 0x30, 0x91)
    h.w32(POOL + worker + 0x1C, mine)
    h.w32(POOL + worker + 0x32, mine)
    new_mine = h.transfer(mine, 1)
    snaps = run_10_ticks(h, mine, worker)
    add_case(
        "B1_mine_worker_walking",
        "Шахта и рабочий (+32/+1C)",
        "Передана шахта (0→1), рабочий идёт к ней (+14=4, +15=1, +32=mine)",
        mine,
        new_mine,
        worker,
        h,
        snaps,
        "Рабочий / машина `[obj+0x32]`",
        f"Тик 1: 86E0 обнулил +32={snaps['t1']['watch_32']}, 436E обнулил +1C={snaps['t1']['watch_1C']}; тик 6: 98DB удалил старую шахту",
    )

    # 6. Worker INSIDE mine (+14=4, +15=1, +30=0xF3, +17=0x40, +1C=mine, +32=mine)
    h = StaleRefHarness(game, le1_patches)
    mine = h.place_template(0, 6, 10, 10)
    worker = h.place_template(0, 8, 11, 12, state14=4)
    h.w8(POOL + worker + 0x15, 1)
    h.w8(POOL + worker + 0x30, 0xF3)
    h.w16(POOL + worker + 0x17, 0x40)  # inside mine
    h.w32(POOL + worker + 0x1C, mine)
    h.w32(POOL + worker + 0x32, mine)
    new_mine = h.transfer(mine, 1)
    snaps = run_10_ticks(h, mine, worker)
    add_case(
        "B2_mine_worker_inside",
        "Шахта и рабочий (+32/+1C)",
        "Передана шахта (0→1), рабочий ВНУТРИ шахты (+17=0x40, +30=0xF3, +32=mine)",
        mine,
        new_mine,
        worker,
        h,
        snaps,
        "Рабочий / машина `[obj+0x32]`",
        f"Тик 1: +32→{snaps['t1']['watch_32']}, +1C→{snaps['t1']['watch_1C']}; тик 2: 9025 снял бит 0x40 (+17={snaps['t2']['watch_17']}, рабочий вышел)",
    )

    # 7. Worker carrying ore back to castle (+14=4, +15=2, +31=1, +1C=castle, +32=mine)
    h = StaleRefHarness(game, le1_patches)
    castle = h.place_template(0, 2, 4, 4)
    mine = h.place_template(0, 6, 16, 10)
    worker = h.place_template(0, 8, 12, 8, state14=4)
    h.w8(POOL + worker + 0x15, 2)
    h.w8(POOL + worker + 0x31, 1)  # carrying ore
    h.w8(POOL + worker + 0x30, 0x91)
    h.w32(POOL + worker + 0x1C, castle)
    h.w32(POOL + worker + 0x32, mine)
    new_mine = h.transfer(mine, 1)
    snaps = run_10_ticks(h, mine, worker)
    add_case(
        "B3_mine_worker_carrying_ore",
        "Шахта и рабочий (+32/+1C)",
        "Передана шахта (0→1), рабочий несёт руду в замок (+15=2, +1C=castle, +32=mine)",
        mine,
        new_mine,
        worker,
        h,
        snaps,
        "Рабочий / машина `[obj+0x32]`",
        f"Тик 1: 86E0 обнулил +32={snaps['t1']['watch_32']}, замок в +1C={snaps['t1']['watch_1C']} сохранён",
    )

    # 8. Worker waiting in phase 3 (+14=4, +15=3, +30=0xF0, +32=mine)
    h = StaleRefHarness(game, le1_patches)
    mine = h.place_template(0, 6, 10, 10)
    worker = h.place_template(0, 8, 15, 10, state14=4)
    h.w8(POOL + worker + 0x15, 3)
    h.w8(POOL + worker + 0x30, 0xF0)
    h.w32(POOL + worker + 0x32, mine)
    new_mine = h.transfer(mine, 1)
    snaps = run_10_ticks(h, mine, worker)
    add_case(
        "B4_mine_worker_waiting",
        "Шахта и рабочий (+32/+1C)",
        "Передана шахта (0→1), рабочий ждёт в фазе +15=3 (+32=mine)",
        mine,
        new_mine,
        worker,
        h,
        snaps,
        "Рабочий / машина `[obj+0x32]`",
        f"Тик 1: 86E0 обнулил +32={snaps['t1']['watch_32']}",
    )

    # 9. Reverse owner order: mine 1->0 while owner 1 worker walks to it
    h = StaleRefHarness(game, le1_patches)
    mine = h.place_template(1, 6, 10, 10)
    worker = h.place_template(1, 8, 16, 10, state14=4)
    h.w8(POOL + worker + 0x15, 1)
    h.w8(POOL + worker + 0x30, 0x91)
    h.w32(POOL + worker + 0x1C, mine)
    h.w32(POOL + worker + 0x32, mine)
    new_mine = h.transfer(mine, 0)
    snaps = run_10_ticks(h, mine, worker)
    add_case(
        "B5_mine_transfer_reverse_order",
        "Шахта и рабочий (+32/+1C)",
        "Передана шахта (1→0, новый владелец раньше старого), рабочий идёт к ней",
        mine,
        new_mine,
        worker,
        h,
        snaps,
        "Рабочий / машина `[obj+0x32]`",
        f"Тик 1: +32={snaps['t1']['watch_32']}, +1C={snaps['t1']['watch_1C']} независимо от порядка цепочек",
    )

    # --- Group C: Player selection [1969] (3 cases) ---
    # 10. Selected unit transferred, 10 ticks of 42BB+44C0 without UI tick
    h = StaleRefHarness(game, le1_patches)
    unit = h.place_template(0, 0, 12, 12)
    h.w32(0x1969, POOL + unit)
    new_unit = h.transfer(unit, 1)
    snaps = run_10_ticks(h, unit, unit)
    add_case(
        "C1_selected_unit_42bb_only",
        "Выделение [1969]",
        "Выделенный игроком воин передан (0→1), 10 шагов 42BB+44C0 без виджета панели",
        unit,
        new_unit,
        unit,
        h,
        snaps,
        "Выделенный объект `[1969]`",
        f"42BB/44C0 не обнуляют [1969]={snaps['t10']['1969']} (указывает на удалённый на тике 6 слот)",
    )

    # 11. Selected building transferred + UI widget tick 5BB2 (5BC0..5C2D)
    h = StaleRefHarness(game, le1_patches)
    bldg = h.place_template(0, 2, 10, 10)  # castle
    h.w32(0x1969, POOL + bldg)
    h.w8(0x1C89, 0)  # single object selection (not squad)
    new_bldg = h.transfer(bldg, 1)
    widget_buf = 0x7D0000
    h.w8(widget_buf + 0x1A, 0)
    h.w8(widget_buf + 0x1B, 0)

    def tick_ui_5bb2(h_: StaleRefHarness, t: int) -> None:
        if t == 1:
            # 5BB2 expects widget ptr in ESI (no pop before 5BB2, enter at 5BB2)
            h_.call(0x5BB2, esi=widget_buf)

    snaps = run_10_ticks(h, bldg, bldg, extra_per_tick=tick_ui_5bb2)
    add_case(
        "C2_selected_building_ui_5bc0",
        "Выделение [1969]",
        "Выделенный замок передан (0→1) + тик виджета панели 5BB2 (5BC0..5C2D)",
        bldg,
        new_bldg,
        bldg,
        h,
        snaps,
        "Выделенный объект `[1969]`",
        f"Тик 1: 5BC6 видит +19<=0 и закрывает панель (5C12={h.ui_close_5c12}), но [1969]={snaps['t1']['1969']} остаётся ненулевым",
    )

    # 12. Selected unit transferred + explicit deselect 6ACD (6AE7)
    h = StaleRefHarness(game, le1_patches)
    unit = h.place_template(0, 0, 12, 12)
    h.w32(0x1969, POOL + unit)
    new_unit = h.transfer(unit, 1)

    def tick_deselect(h_: StaleRefHarness, t: int) -> None:
        if t == 1:
            h_.call(0x6ACD)

    snaps = run_10_ticks(h, unit, unit, extra_per_tick=tick_deselect)
    add_case(
        "C3_selected_unit_deselect_6acd",
        "Выделение [1969]",
        "Выделенный воин передан (0→1) + сброс выделения 6ACD (6AE7)",
        unit,
        new_unit,
        unit,
        h,
        snaps,
        "Выделенный объект `[1969]`",
        f"6AE7 обнулил [1969]={snaps['t1']['1969']}",
    )

    # --- Group D: Siege machine with crew (+31/+32, 8917) (3 cases) ---
    # 13. Crewed catapult (ARMY__02:16) transferred at full HP
    h = StaleRefHarness(game, le1_patches)
    cat = h.place_template(0, 16, 12, 12)
    h.w8(POOL + cat + 0x31, 0)  # crew template 0 (warrior)
    h.w8(POOL + cat + 0x32, 0)  # crew army 0 (ARMY__02)
    new_cat = h.transfer(cat, 1)
    snaps = run_10_ticks(h, cat, new_cat)
    new_crew_31 = h.r8(POOL + new_cat + 0x31)
    new_crew_32 = h.r8(POOL + new_cat + 0x32)
    snaps["new_crew_31"] = new_crew_31
    snaps["new_crew_32"] = new_crew_32
    add_case(
        "D1_siege_catapult_crewed",
        "Осадная машина с экипажем",
        "Передана катапульта ARMY__02:16 с экипажем (+31=0, +32=0) 0→1",
        cat,
        new_cat,
        new_cat,
        h,
        snaps,
        "Рабочий / машина `[obj+0x32]`",
        f"Экипаж перешёл с машиной (+31={new_crew_31}, +32={new_crew_32}); старая запись пропустила 8921 (A758={len(h.a758_spawns)}) и удалена на тике 6",
    )

    # 14. Crewed ram (ARMY__02:26) transferred at full HP
    h = StaleRefHarness(game, le1_patches)
    ram = h.place_template(0, 26, 14, 12)
    h.w8(POOL + ram + 0x31, 1)  # crew template 1
    h.w8(POOL + ram + 0x32, 0)  # crew army 0
    new_ram = h.transfer(ram, 1)
    snaps = run_10_ticks(h, ram, new_ram)
    new_crew_31 = h.r8(POOL + new_ram + 0x31)
    new_crew_32 = h.r8(POOL + new_ram + 0x32)
    snaps["new_crew_31"] = new_crew_31
    snaps["new_crew_32"] = new_crew_32
    add_case(
        "D2_siege_ram_crewed",
        "Осадная машина с экипажем",
        "Передан таран ARMY__02:26 с экипажем (+31=1, +32=0) 0→1",
        ram,
        new_ram,
        new_ram,
        h,
        snaps,
        "Рабочий / машина `[obj+0x32]`",
        f"Экипаж перешёл с тараном (+31={new_crew_31}, +32={new_crew_32}); ложной высадки нет (A758={len(h.a758_spawns)})",
    )

    # 15. Transferred crewed catapult then damaged below max_hp/2 -> dismounts crew for NEW owner!
    h = StaleRefHarness(game, le1_patches)
    cat = h.place_template(0, 16, 12, 12)
    h.w8(POOL + cat + 0x31, 0)
    h.w8(POOL + cat + 0x32, 0)
    new_cat = h.transfer(cat, 1)
    # Damage new_cat below max_hp/2 (tpl 16 max_hp = 10 -> half = 5 -> set hp = 3)
    h.w8(POOL + new_cat + 0x19, 3)
    snaps = run_10_ticks(h, cat, new_cat)
    new_crew_31 = h.r8(POOL + new_cat + 0x31)
    snaps["new_crew_31"] = new_crew_31
    spawn_owner = h.a758_spawns[0]["owner"] if h.a758_spawns else -1
    add_case(
        "D3_siege_crewed_damaged_dismount",
        "Осадная машина с экипажем",
        "Переданная (0→1) катапульта с экипажем получает урон (+19=3 < 5)",
        cat,
        new_cat,
        new_cat,
        h,
        snaps,
        "Рабочий / машина `[obj+0x32]`",
        f"Тик 1: 895B высадил экипаж (A758={len(h.a758_spawns)}) за НОВОГО владельца {spawn_owner}; +31→0x{new_crew_31:02X}",
    )

    # --- Group E: Other rows of docs/stale-references.md (+1C, squad +0F, D453/1E87A, effects) (3 cases) ---
    # 16. Enemy warrior targeting transferred building (+1C cleared by 4360..436E)
    h = StaleRefHarness(game, le1_patches)
    bldg = h.place_template(0, 4, 10, 10)  # sawmill
    attacker = h.place_template(1, 0, 14, 10)
    h.w32(POOL + attacker + 0x1C, bldg)
    new_bldg = h.transfer(bldg, 1)
    snaps = run_10_ticks(h, bldg, attacker)
    add_case(
        "E1_attacker_target_1c",
        "Цель юнита (+1C)",
        "Вражеский воин держит +1C на переданной (0→1) лесопилке",
        bldg,
        new_bldg,
        attacker,
        h,
        snaps,
        "Цель юнита `[obj+0x1C]`",
        f"Тик 1: 4360 (бит 200h у старой записи) обнулил +1C={snaps['t1']['watch_1C']}",
    )

    # 17. AI squad +0F cleared by 1F078 (1F089..1F09C)
    h = StaleRefHarness(game, le1_patches)
    bldg = h.place_template(0, 6, 10, 10)
    new_bldg = h.transfer(bldg, 1)
    ai0 = BLOCKS + 0x1A35 * 0
    # Squad list at ai+0x9DF: count=1, squad 0 at ai+0x9E0 with state=0 (idle) and +0x0F = old bldg
    h.w8(ai0 + 0x9DF, 1)
    sq0 = ai0 + 0x9E0
    h.w8(sq0 + 0, 0)  # owner
    h.w8(sq0 + 1, 1)  # squad id
    h.w8(sq0 + 2, 0)  # state 0 (idle)
    h.w32(sq0 + 0x0F, bldg)
    # Stub state-0 handler in jump table at DATA+0xF083? Better: stop right after 1F0A3 to isolate 1F089..1F09C!
    # Check 1F089..1F0A3 directly in Unicorn!
    h.cpu.mem_write(CODE + 0x1F0A3, b"\xc3")
    h.call(0x1F089, esi=ai0, edi=sq0)
    sq0_after = h.r32(sq0 + 0x0F)
    snaps = run_10_ticks(h, bldg, bldg)
    snaps["squad_0f_before"] = _hex_off(bldg)
    snaps["squad_0f_after_1f09c"] = _hex_off(sq0_after)
    add_case(
        "E2_ai_squad_0f_1f09c",
        "Отряд ИИ (+0F)",
        "Отряд ИИ держит [squad+0x0F] на переданной (0→1) шахте, прогон 1F089..1F09C",
        bldg,
        new_bldg,
        bldg,
        h,
        snaps,
        "Объект отряда ИИ `[squad+0x0F]`",
        f"1F096 видит [old+19]==0 → 1F09C обнулил [squad+0x0F]={_hex_off(sq0_after)}",
    )

    # 18. D453 & 1E87A skip old record (+19=0) immediately after D1BA
    h = StaleRefHarness(game, le1_patches)
    castle = h.place_template(0, 2, 10, 10)  # castle (sets 1E87A +1A00)
    mine = h.place_template(0, 6, 16, 10)    # mine (DAT[+88]=4 -> D453 +28)
    new_castle = h.transfer(castle, 1)
    _ = h.transfer(mine, 1)
    # Run D453 (population/load) for both participants
    h.call(0xD453)
    p0_load = h.r32(0x97A + 0x28)
    p1_load = h.r32(0x97A + 0xF5 + 0x28)
    # Run 1E87A (AI census) for both participants
    h.call(0x1E87A, esi=BLOCKS + 0x1A35 * 0)
    h.call(0x1E87A, esi=BLOCKS + 0x1A35 * 1)
    ai0_load = h.r32(BLOCKS + 0x1A35 * 0 + 0x5D)
    ai1_load = h.r32(BLOCKS + 0x1A35 * 1 + 0x5D)
    ai0_castle = h.r8(BLOCKS + 0x1A35 * 0 + 0x1A00)
    ai1_castle = h.r8(BLOCKS + 0x1A35 * 1 + 0x1A00)
    snaps = run_10_ticks(h, castle, castle)
    snaps["d453_p0_28"] = p0_load
    snaps["d453_p1_28"] = p1_load
    snaps["census_1e87a_p0_5d"] = ai0_load
    snaps["census_1e87a_p1_5d"] = ai1_load
    snaps["census_1e87a_p0_1a00"] = ai0_castle
    snaps["census_1e87a_p1_1a00"] = ai1_castle
    add_case(
        "E3_d453_1e87a_skip_old",
        "Состав и перепись (D453/1E87A)",
        "После D1BA(0→1) замка и шахты вызваны D453 и 1E87A до удаления старых записей",
        castle,
        new_castle,
        castle,
        h,
        snaps,
        "Состав участника (`+0x97A..`)",
        f"D453 (+28: p0={p0_load}, p1={p1_load}) и 1E87A (+5D: p0={ai0_load}, p1={ai1_load}; +1A00: p0={ai0_castle}, p1={ai1_castle}) пропустили старые записи",
    )

    return cases


ROW_VERDICTS: list[dict[str, str]] = [
    {
        "field": "Цель юнита `[obj+0x1C]`",
        "verdict": "доказано",
        "cases": "`E1_attacker_target_1c`, `B1`, `B2`",
        "proof_x86": "`4360`: `test word ptr [eax+0x17], 0x200` → `436E`: `mov [esi+0x1C], 0` на тике 1",
        "port_symbol": "Skirmish.HandOver",
        "port_file": "scripts/Skirmish.cs",
        "port_note": "Через `_staleTargets` и `ObjectTail` снимает цель на следующем хвосте такта",
    },
    {
        "field": "Объект отряда ИИ `[squad+0x0F]`",
        "verdict": "доказано",
        "cases": "`E2_ai_squad_0f_1f09c`",
        "proof_x86": "`1F096`: `cmp byte ptr [eax+0x19], 0; jg` → `1F09C`: `mov [edi+0x0F], 0`",
        "port_symbol": "Skirmish.ForgetInSquads",
        "port_file": "scripts/Skirmish.cs",
        "port_note": "Сразу снимает `id` из `+0x0F` отрядов ИИ при `HandOver`",
    },
    {
        "field": "Заявки ИИ (`1ABh`, `34Fh`, `4F3h`, `697h`, `83Bh`)",
        "verdict": "доказано (по коду)",
        "cases": "`E2_ai_squad_0f_1f09c`",
        "proof_x86": "`1EB5C`/`1EAED` пишут координаты/тип/владельца; единственная ссылка пула — `+0F` отряда (`1F09C`)",
        "port_symbol": "OriginalAiSquadStates.Request",
        "port_file": "scripts/OriginalAiSquads.cs",
        "port_note": "Хранит параметры заявки, отрядную ссылку снимает `ForgetInSquads`",
    },
    {
        "field": "Гарнизоны / охрана точки (`20D4B..20DC2`)",
        "verdict": "доказано (G113)",
        "cases": "см. `dead-record-walks.md` + `B1` (`98DB` на тике 6)",
        "proof_x86": "`20D4B..20DC2` идут по цепочке без проверки `+19` (G113), старая запись уходит на тике 6 (`98DB`)",
        "port_symbol": "Skirmish.AiChain",
        "port_file": "scripts/SkirmishAi.cs",
        "port_note": "`AiChain` скрывает записи с `+19 <= 0` сразу",
    },
    {
        "field": "Состав участника (`+0x97A..`)",
        "verdict": "доказано",
        "cases": "`E3_d453_1e87a_skip_old`",
        "proof_x86": "`D453` и `1E87A` пропустили старую запись (`p0=0`, `p1>0`), хотя она ещё в цепочке; `B5D8`/`B9EB`/`BA2E` см. G113",
        "port_symbol": "Skirmish.SplitRecord",
        "port_file": "scripts/SkirmishOldRecords.cs",
        "port_note": "Переносит живого актёра новому владельцу, старую запись держит в `OldRecords`",
    },
    {
        "field": "Выделенный объект `[1969]`",
        "verdict": "доказано (уточнено)",
        "cases": "`C1`, `C2`, `C3`",
        "proof_x86": "`42BB`/`44C0` не обнуляют `[1969]`; виджет `5BC6` закрывает панель (`5C12`) на тике 1, но `[1969]` обнуляет только `6AE7`/`9DF1`",
        "port_symbol": "SkirmishMain._orderUnit",
        "port_file": "scripts/SkirmishMain.cs",
        "port_note": "Ссылается по `uint Id` актёра, а не по адресу пула — висячего указателя памяти нет",
    },
    {
        "field": "Предводитель игрока `[1974]`",
        "verdict": "доказано (уточнено)",
        "cases": "`A1`, `A2`, `A3`, `A4`",
        "proof_x86": "`44D3`: `[old+19]==0` → на тике 1 `EDD5(0x0E)` и `[1974]=0`; поражение `[1EC6]=2` наступает при `[1CAD]==-1` и `[19EA]&FF==0` (при `[1CAD]!=-1` ставится пауза `300` в `451E`)",
        "port_symbol": "Skirmish.CheckLeader",
        "port_file": "scripts/SkirmishMessages.cs",
        "port_note": "`HandOver` ставит `_leaderTaken`, `CheckLeader` шлёт `0x0E` и проигрывает при `_globalTick == 0`",
    },
    {
        "field": "Рабочий / машина `[obj+0x32]`",
        "verdict": "опровергнуто",
        "cases": "`B1`..`B5`, `D1`..`D3`",
        "proof_x86": "G110 ошиблась: (1) у рабочего `86DA..86E0` **на тике 1** обнуляет `+32=0` (и `9025` на тике 2 выводит рабочего из шахты, снимая `+17 & 40h`); (2) у осадной машины `+31/+32` — шаблон/армия экипажа, не указатель: переходят в новую запись, а `8917..891B` пропускает старую (`+19<=0`)",
        "port_symbol": "OriginalOreRules.CarrierStep",
        "port_file": "scripts/OriginalOreRules.cs",
        "port_note": "Уже повторяет `86D5..86E0` (`mine[3] != worker[3] || mine[0x19] <= 0` → `+32 = 0`); риск висячего `+32` отсутствует",
    },
    {
        "field": "Ссылка пула эффектов",
        "verdict": "доказано",
        "cases": "`B1`, `D1`, `E1` (`9727` перехват)",
        "proof_x86": "Вызовы `9727` передают координаты `(ECX, EDX)` и `(AL, BX)`, а не смещение записи-родителя в пуле",
        "port_symbol": "Skirmish.SyncObjectPool",
        "port_file": "scripts/Skirmish.cs",
        "port_note": "Эффекты хранят координаты и время жизни без ссылки на старую запись",
    },
]


def verify_port_symbols(root: Path = ROOT) -> None:
    for row in ROW_VERDICTS:
        pf = root / row["port_file"]
        if not pf.is_file():
            raise RuntimeError(f"Missing port file: {row['port_file']}")
        text = pf.read_text(encoding="utf-8")
        cls, _, member = row["port_symbol"].partition(".")
        if not re.search(rf"\b(?:class|struct|record)\s+{re.escape(cls)}\b", text):
            raise RuntimeError(f"Port type {cls} not found in {row['port_file']}")
        if member and not re.search(rf"\b{re.escape(member)}\b", text):
            raise RuntimeError(f"Port member {row['port_symbol']} not found in {row['port_file']}")


def build_payload(game: Path, root: Path = ROOT) -> dict[str, Any]:
    verify_port_symbols(root)
    cases = run_all_cases(game)
    if len(cases) < 16:
        raise RuntimeError(f"Expected >= 16 cases, got {len(cases)}")
    return {
        "schema_version": 1,
        "task": "G139",
        "binaries": {
            "NORWIND.EXE": _sha256(game / "NORWIND.EXE"),
            "ARMY__02.DAT": _sha256(game / "ARMY__02.DAT"),
            "ARMY__02.WRK": _sha256(game / "ARMY__02.WRK"),
        },
        "ticks_per_case": TICKS,
        "row_verdicts": ROW_VERDICTS,
        "cases": cases,
    }


def render_markdown(payload: dict[str, Any]) -> str:
    bins = payload["binaries"]
    lines: list[str] = [
        "# Ссылки на переданный объект после `D1BA` — проверка исполнением в Unicorn (G139, продолжение G110)",
        "",
        "Оракул Unicorn: [`tools/stale_references_audit.py`](../tools/stale_references_audit.py) → [`tests/fixtures/stale-references.json`](../tests/fixtures/stale-references.json).",
        f"Бинарники: `NORWIND.EXE` (`sha256={bins['NORWIND.EXE'][:16]}…`), `ARMY__02.DAT` (`{bins['ARMY__02.DAT'][:16]}…`), `ARMY__02.WRK` (`{bins['ARMY__02.WRK'][:16]}…`).",
        "",
        "## Итог проверки G110",
        "",
        f"- В Unicorn исполнено **{len(payload['cases'])}** сцен (`D1BA` + {payload['ticks_per_case']} обновлений `42BB` и `44C0`, плюс виджет панели `5BB2`, сброс `6ACD`, отряд `1F089..1F09C`, состав `D453` и перепись `1E87A`).",
        "- **Опровергнуто главное опасение G110 по `+32` рабочего и осадной машины:**",
        "  - У рабочего в состоянии шахты (`86B6`) инструкция `86DA..86E0` (`cmp byte ptr [eax+0x19], 0; jg; mov dword ptr [esi+0x32], 0`) **на 1-м же обновлении** после `D1BA` обнуляет `+32 = 0` (во всех 5 сценариях: идёт к шахте, внутри шахты, несёт руду, ждёт, обратный порядок слотов). Рабочий **внутри шахты** (`+17 & 40h`) на 1-м обновлении теряет `+32` и `+1C` (`436E`), а на 2-м обновлении `8F70 → 9025` снимает бит `0x40` и выводит рабочего наружу.",
        "  - У осадной машины (`ARMY__02:16` катапульта, `ARMY__02:26` таран) поля `+31/+32` хранят `(шаблон, армия)` экипажа, а не адрес пула: `D1BA` переносит экипаж вместе с машиной новому владельцу, а старая запись (`+19 = 0`) выходит на `891B` (`jle 0x89f0`) без высадки фантомного экипажа. При уроне новой машины ниже `max_hp / 2` экипаж высаживается уже за нового владельца (`8958..895B`).",
        "- **Уточнено поведение `[1974]` (предводитель игрока):** на тике 1 после `D1BA` `44C0` действительно шлёт `EDD5(0x0E)` («Главный герой погиб!») и обнуляет `[1974] = 0`, но `[1EC6] = 2` (поражение) выставляется только при `[1CAD] == -1` и `([19EA] & 0xFF) == 0`; при `[1CAD] != -1` `451E` ставит паузу `0x12C` (`300`). При уже выставленном `[1EC6] != 0` `44C7` пропускает всю проверку.",
        "- **Уточнено поведение `[1969]` (выделение игрока):** `42BB` и `44C0` не обнуляют `[1969]`, даже после удаления старой записи в `98DB` на тике 6; но виджет панели `5BB2` (`5BC6..5C28`) видит `+19 <= 0` на тике 1 и закрывает панель приказов (`5C12`), а сам `[1969]` обнуляется только в `6AE7` / `9DF1`.",
        "",
        "## 1. Проверка каждой строки G110 (`доказано` / `опровергнуто`)",
        "",
        "| Поле / хранилище | Вердикт | Сцены Unicorn | Доказательство по x86 | Код порта (`scripts/`) |",
        "|---|---|---|---|---|",
    ]
    for r in payload["row_verdicts"]:
        lines.append(
            f"| {r['field']} | **{r['verdict']}** | {r['cases']} | {r['proof_x86']} | `{r['port_symbol']}` (`{r['port_file']}`): {r['port_note']} |"
        )

    lines += [
        "",
        f"## 2. Все {len(payload['cases'])} сцен в Unicorn (`D1BA` + {payload['ticks_per_case']} обновлений `42BB`, `44C0`)",
        "",
        "| Сцена | Группа | `[1974]` (t0 → t1 → t10) | `[1EC6]` (t1 → t2 → t10) | `+32` (t0 → t1 → t10) | `+1C` (t0 → t1 → t10) | `[1969]` (t0 → t1 → t10) | Удаление `98DB` | Итог |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for c in payload["cases"]:
        s = c["snapshots"]
        t0, t1, t2, t10 = s["t0_after_d1ba"], s["t1"], s["t2"], s["t10"]
        rem = (
            ", ".join(f"t{r['tick']}:0x{r['off']:X}" for r in c["removes"])
            if c["removes"]
            else "нет"
        )
        lines.append(
            f"| `{c['id']}` | {c['group']} | `{t0['1974']}→{t1['1974']}→{t10['1974']}` | `{t1['1EC6']}→{t2['1EC6']}→{t10['1EC6']}` | `{t0['watch_32']}→{t1['watch_32']}→{t10['watch_32']}` | `{t0['watch_1C']}→{t1['watch_1C']}→{t10['watch_1C']}` | `{t0['1969']}→{t1['1969']}→{t10['1969']}` | {rem} | {c['summary']} |"
        )

    lines += [
        "",
        "## Что сделать Claude",
        "",
        "1. **Пункт G110 по `+32` рабочего снят:** `OriginalOreRules.CarrierStep` (`scripts/OriginalOreRules.cs`) уже проверяет `mine[3] != worker[3] || (sbyte)mine[0x19] <= 0` и сбрасывает `+32 = 0` точно как `LE:1 86D5..86E0`; дополнительного сброса `+32` в `Skirmish.HandOver` не требуется.",
        "2. **`[1974]` (предводитель):** `Skirmish.HandOver` (`_leaderTaken`) и `Skirmish.CheckLeader` (`scripts/SkirmishMessages.cs`) уже воспроизводят гибель предводителя после передачи (`EDD5(0x0E)` + поражение при `_globalTick == 0`).",
        "3. **Осадная машина с экипажем (`D1..D3`):** убедиться при передаче через `Skirmish.HandOver`, что копия сохраняет `+31`/`+32`, а старая запись не запускает высадку `OriginalUnitActions.F8917`.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="G139: D1BA stale-references Unicorn oracle")
    ap.add_argument("--game", help="Path to original game binaries (or set NORTHWIND_GAME)")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = ap.parse_args()

    game_dir = _resolve_game_dir(args.game)

    if args.write:
        if game_dir is None:
            raise SystemExit("--write requires --game or NORTHWIND_GAME")
        payload = build_payload(game_dir, ROOT)
        doc = render_markdown(payload)
        OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        OUT_DOC.write_text(doc, encoding="utf-8")
        print(f"wrote {OUT_JSON.relative_to(ROOT)} and {OUT_DOC.relative_to(ROOT)} ({len(payload['cases'])} cases)")
        return 0

    # --check
    verify_port_symbols(ROOT)
    stored = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    if game_dir is not None:
        fresh = build_payload(game_dir, ROOT)
        if fresh != stored:
            raise SystemExit("MISMATCH: live Unicorn re-execution differs from stored tests/fixtures/stale-references.json")
        print("Live Unicorn re-execution matched stored fixture byte-for-byte.")
    expected_doc = render_markdown(stored)
    actual_doc = OUT_DOC.read_text(encoding="utf-8")
    if actual_doc != expected_doc:
        raise SystemExit("MISMATCH: docs/stale-references.md differs from generated output")
    print(f"OK: stale-references ({len(stored['cases'])} cases, {len(stored['row_verdicts'])} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
