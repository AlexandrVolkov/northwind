#!/usr/bin/env python3
"""G138: Execute full LE:1 319F..3221 frame loop for 32 frames per state in Unicorn.

Measures exact step counts of every counter ([19E4], [19E8], [19E9], [19EA], [1CA9],
[1C4F], [19ED]) and every service past its entry gate (42BB, 96CD, D3E5, 11B4E, 12383,
44C0, F5CE, 1E7EA, 9BF9, C06E, 9D39) across 9 states:
  1. play_max_speed       ([0]=0, [908E]=0xFE)
  2. play_min_speed       ([0]=0, [908E]=0xF0 -> 30 frames with [1C4E]=0, 2 with [1C4E]=1)
  3. pause_busy_wait_112f1 (Menu "Пауза" busy-wait loop 112F1..112F9 inside E08B)
  4. menu_open_2f         ([0]=0x2F, [1C60]=0)
  5. manuscript_open_31   ([0]=0x31, [19C2]=0)
  6. lab_dialog_32        ([0]=0x32)
  7. item_window_33       ([0]=0x33)
  8. diplomacy_open_02    ([0]=0x02)
  9. campaign_map_19a41   (Modal loop 19A41..19A89 outside 319F..3221)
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

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_HOOK_INTR, UC_MODE_32, Uc  # noqa: E402
from unicorn.x86_const import (  # noqa: E402
    UC_X86_REG_CS as CS,
    UC_X86_REG_DS as DS,
    UC_X86_REG_EAX as AX,
    UC_X86_REG_EBX as BX,
    UC_X86_REG_ECX as CX,
    UC_X86_REG_EDX as DX,
    UC_X86_REG_EFLAGS as FL,
    UC_X86_REG_EIP as IP,
    UC_X86_REG_ES as ES,
    UC_X86_REG_ESP as SP,
    UC_X86_REG_FS as FSR,
    UC_X86_REG_GDTR as GDTR,
    UC_X86_REG_SS as SS,
)

from campaign_initial_memory_audit import extract_le3_fixups  # noqa: E402
from fs_initialization_audit import extract_le1_fixups, load_verified_exe  # noqa: E402

OUT_JSON = ROOT / "tests" / "fixtures" / "pause-frames.json"
OUT_DOC = ROOT / "docs" / "pause.md"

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
SCREEN = 0x500000
STACK = 0x7E0000
GDT = 0x7F0000
STOP = 0x7FF000

WIDTH, HEIGHT = 32, 32
FRAMES = 32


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


# Exact post-gate hook addresses in LE:1 (proved from NORWIND.LE1.asm)
SERVICE_HOOKS: dict[str, int] = {
    "42BB_gate": 0x42C8,     # dec [1C4F] (past [1C4E]!=0)
    "42BB_body": 0x42DB,     # inc [19EA] (past [1C4E]!=0 and divider-2 [1C4F]==0)
    "96CD_body": 0x96D6,     # past [1C4E]!=0
    "D3E5_body": 0xD3EE,     # past [1C4E]!=0
    "11B4E_body": 0x11B5B,   # past [1C4E]!=0
    "12383_body": 0x1238C,   # past [1C4E]!=0
    "44C0_body": 0x44C9,     # past [1EC6]==0 (does NOT check [1C4E]!)
    "F5CE_body": 0xF5EC,     # call 0xF629 (past [1C4E]!=0 and [0] window filter)
    "1E7EA_body": 0x1E7F7,   # past [1C4E]!=0
    "9BF9_frame": 0x9BF9,    # inc [19E8] (unconditional)
    "9BF9_world": 0x9C08,    # inc [19E9], inc [1CA9] (past [1C4E]!=0)
    "C06E_body": 0xC07F,     # palette fade step (past [19E4]-[52D]>=2, NO [1C4E] check!)
    "9D39_check": 0x9D39,    # autosave & hotkey check via 9C57
    "9E69_rng": 0x9E69,      # [19ED] sound/UI RNG draw
    "19A41_loop": 0x19A41,   # campaign map modal loop iteration
}


class FrameHarness:
    """Runs real LE:1 319F..3221 (and 112F1 / 19A41 modal loops) in Unicorn."""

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

        # 3-entry GDT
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

        # Populate FS services
        services = {
            struct.unpack("<H", m[1])[0]: struct.unpack("<I", m[2])[0]
            for m in re.finditer(rb"\x64\x67\xc7\x06(..)(....)", code, re.S)
        }
        for slot, proc in services.items():
            self.w32(FS + slot, proc)

        # Stub ONLY pure VGA/framebuffer/audio-DMA/DOS-file blitters; keep ALL logic,
        # gates, counters, A10B, 114E8, 42BB, 96CD, D3E5, 11B4E, 12383, 44C0, F5CE,
        # 1E7EA, 9BF9, C06E, 9C57, 9D39, E08B real!
        for stub in (
            0x3F79,   # VGA scroll/redraw helper
            0x390E,   # 14x14 tile blit
            0x1D616,  # sprite/object framebuffer render
            0x1DDCD,  # selection box blit
            0xA1D1,   # minimap framebuffer draw
            0x9F38,   # fog framebuffer draw
            0x3D67,   # cursor save/draw
            0x3DF2,   # dirty-rect flip to VGA
            0x3D40,   # cursor restore
            0xC010,   # VGA DAC outport inside C06E (after C07F gate!)
            0xC0A4,   # VGA DAC palette cycle inside 9BF9
            0x813E,   # fog draw
            0x9727,   # effect spawn (visual sparkles from 11B4E; 96CD gate/body stays real)
            0xCFAC,   # terrain redraw
            0x1416B,  # sound driver (keep 1495C real, silence [9091]=0)
            0xA4A9,   # UI notification sound inside F629 (after F6EF 9E69!)
            0xA320,   # camera scroll
            0xFEC6,   # autosave DOS file write (keep 9D39 check real!)
            0x1A10E,  # campaign map UI draw inside 19A41
            0x1A8A4,  # campaign map blit inside 19A41
        ):
            cpu.mem_write(CODE + stub, b"\xc3")

        # Handle int 0x33 (mouse poll inside real 114E8) cleanly: return no buttons, (0, 0)
        def on_intr(uc: Uc, intno: int, _data: Any) -> None:
            if intno == 0x33:
                uc.reg_write(BX, 0)
                uc.reg_write(CX, 0)
                uc.reg_write(DX, 0)
            else:
                raise RuntimeError(f"Unexpected interrupt 0x{intno:02X} at 0x{uc.reg_read(IP) - CODE:X}")

        cpu.hook_add(UC_HOOK_INTR, on_intr)

        # World memory & buffers
        self.w32(0x6AA, POOL)
        self.w32(0x6B2, EFFECTS)
        self.w32(0x19E0, EFFECTS)
        cpu.mem_write(EFFECTS, b"\xff" * 0x1000)
        self.w32(0x6B6, ROUTES)
        self.w32(0x6BA, BLOCKS)
        self.w32(0x68E, SCREEN)
        self.w32(0x64C, SCREEN + 0x80000)
        cpu.mem_write(0x6C6, bytes([2, 6, 2]))  # 2 participants, 2 AI blocks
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

        # Load ARMY__02.DAT/WRK so participant chains and 42BB work cleanly
        self.army_dat = (game / "ARMY__02.DAT").read_bytes()[2:]
        self.army_wrk = (game / "ARMY__02.WRK").read_bytes()
        cpu.mem_write(ARMIES, self.army_dat)
        cpu.mem_write(ARMIES + 0x8000, self.army_wrk)
        self.w32(0x6CA + 4, ARMIES)
        self.w32(0x6CA + 9, ARMIES + 0x8000)
        self.w32(0x6CA + 0x51, ARMIES)

        # Participant chains (empty except one alive hero in slot 0 so 44C0 doesn't trigger defeat)
        for p in range(2):
            part = 0x97A + 0xF5 * p
            base_off = 0x10000 * (p + 1)
            self.w32(part + 5, POOL + base_off)
            self.w32(part + 9, base_off)
            self.w32(part + 0xE, base_off)
            self.w32(part + 0x12, 0)
            for s in range(8):
                cpu.mem_write(part + 0x34 + s * 0x0E, bytes([0xFF]))
            ai = BLOCKS + 0x1A35 * p
            cpu.mem_write(ai, bytes([p]))

        # Seed one pending self-notification in participant 0 queue (slot 0 at 0x9AE, type 0x09)
        # so F629 -> F6EF calls 9E69 ([19ED]++) whenever F5CE is not blocked by L3[0]!
        self.w8(0x9AE + 0, 0x09)          # type 0x09 ("Налог собран...")
        self.w32(0x9AE + 1, 5)            # timestamp > [DATA+0x3CDA]=0
        self.w32(0x9AE + 5, 0xFFFFFFFF)   # deadline far in future
        self.w8(0x9AE + 9, 0)             # recipient = player 0
        self.w32(DATA + 0x3CDA, 0)        # last scan time = 0 (LE:3!)

        # Place alive hero for participant 0
        hero_tpl = self.army_dat[20 * 0xAB : 21 * 0xAB]
        hsz = hero_tpl[0]
        hoff = 0x10000
        self.w32(0x97A + 9, hoff + hsz)
        hrec = bytearray(hsz)
        hrec[0] = 0
        struct.pack_into("<I", hrec, 4, 10 * 32 + 16)
        struct.pack_into("<I", hrec, 8, 10 * 32 + 16)
        hrec[3] = 0
        hrec[0xE] = 20
        struct.pack_into("<I", hrec, 0x10, hsz)
        hrec[0x19] = hero_tpl[0x45]
        hrec[0x1A] = hero_tpl[0x45]
        hrec[0x20] = 0xFF
        cpu.mem_write(POOL + hoff, bytes(hrec))
        self.w32(0x1974, POOL + hoff)

        # Empty widget list at LE:3 (DATA+0x7F2, end pointer at DATA+0xDCE)
        self.w8(DATA + 0x7F2, 0x0A)
        self.w32(DATA + 0xDCE, DATA + 0x7F2)
        # Stub E08B widget draw blitters (leave F629/DF7E intact)
        cpu.mem_write(CODE + 0xE08B, b"\xc3")

        # Baseline state
        self.w8(DATA + 0x9091, 0)     # sound off (no DMA)
        self.w8(DATA + 0x9092, 0)
        self.w8(DATA + 0x4169, 0)     # demo off (LE:3!)
        self.w8(0x1972, 0)            # player slot 0
        self.w8(0x1EC6, 0)            # mission running
        self.w32(0x1CAD, 0xFFFFFFFF)  # countdown inactive
        self.w8(0x1C4E, 0)
        self.w8(0x1C4F, 2)            # divider-2 starting at 2
        self.w8(0x19E4, 0)
        self.w8(0x1C4D, 0)            # last [19E4] seen by A10B
        self.w8(DATA + 0x52D, 0)      # last [19E4] seen by C06E (LE:3!)
        self.w8(0x19E8, 0)
        self.w8(0x19E9, 0)
        self.w8(0x19EA, 0)
        self.w32(0x1CA9, 1)           # start at 1 (non-zero so 9D39 doesn't fire on frame 0)
        self.w32(FS + 0x17F, 1)
        self.w8(FS + 0x10, 0)
        self.w8(0x19ED, 0)
        self.w8(0x19C2, 1)            # map scroll enabled
        self.w8(0x1C60, 1)            # minimap enabled
        self.w16(0x1C35, 0)           # no key pressed
        self.w16(DATA + 0x0000, 0)    # window mode L3[0] = 0 (LE:3!)

        self.counts: dict[str, int] = {k: 0 for k in SERVICE_HOOKS}
        for name, off in SERVICE_HOOKS.items():
            def _make_cb(nm: str):
                def _cb(_uc: Uc, _pc: int, _sz: int, _d: Any) -> None:
                    self.counts[nm] += 1
                return _cb
            cpu.hook_add(UC_HOOK_CODE, _make_cb(name), begin=CODE + off, end=CODE + off)

    def w32(self, at: int, val: int) -> None:
        self.cpu.mem_write(at, struct.pack("<I", val & 0xFFFFFFFF))

    def w16(self, at: int, val: int) -> None:
        self.cpu.mem_write(at, struct.pack("<H", val & 0xFFFF))

    def w8(self, at: int, val: int) -> None:
        self.cpu.mem_write(at, bytes([val & 0xFF]))

    def r32(self, at: int) -> int:
        return struct.unpack("<I", self.cpu.mem_read(at, 4))[0]

    def r8(self, at: int) -> int:
        return self.cpu.mem_read(at, 1)[0]

    def run_319f_frames(self, n: int) -> None:
        """Execute full real LE:1 319F..3221 for n frames, advancing timer ISR [19E4] by 1 each frame."""
        for _ in range(n):
            self.w8(0x19E4, (self.r8(0x19E4) + 1) & 0xFF)
            self.cpu.reg_write(SP, STACK)
            self.cpu.reg_write(FL, 2)
            self.cpu.emu_start(CODE + 0x319F, CODE + 0x3221, count=2_000_000)
            ip = self.cpu.reg_read(IP)
            if ip != CODE + 0x3221:
                raise RuntimeError(f"319F frame stopped unexpectedly at 0x{ip - CODE:X}")

    def run_pause_112f1(self, n_isr_ticks: int) -> None:
        """Execute real menu Pause busy-wait loop LE:1 112F1..112F9 across n_isr_ticks timer ticks."""
        self.w16(0x1C35, 0)  # no key pressed yet
        ticks_done = 0

        def on_112f1(uc: Uc, _pc: int, _sz: int, _d: Any) -> None:
            nonlocal ticks_done
            if ticks_done < n_isr_ticks:
                ticks_done += 1
                self.w8(0x19E4, (self.r8(0x19E4) + 1) & 0xFF)
            else:
                # Key arrives on tick n_isr_ticks + 1 -> exits 112F1..112FB -> 11304 ret
                self.w16(0x1C35, 0x39)  # Space

        hk = self.cpu.hook_add(UC_HOOK_CODE, on_112f1, begin=CODE + 0x112F1, end=CODE + 0x112F1)
        self.w32(STACK, STOP)
        self.cpu.reg_write(SP, STACK)
        self.cpu.reg_write(FL, 2)
        self.cpu.emu_start(CODE + 0x112F1, STOP, count=200_000)
        self.cpu.hook_del(hk)
        ip = self.cpu.reg_read(IP)
        if ip != STOP:
            raise RuntimeError(f"112F1 pause loop stopped unexpectedly at 0x{ip - CODE:X}")

    def run_campaign_map_19a41(self, n: int) -> None:
        """Execute real campaign map modal loop LE:1 19A41..19A89 for n frames."""
        iters = 0

        def on_19a41(_uc: Uc, _pc: int, _sz: int, _d: Any) -> None:
            nonlocal iters
            iters += 1
            self.w8(0x19E4, (self.r8(0x19E4) + 1) & 0xFF)
            if iters >= n:
                # Press Esc (scancode 1) on the n-th frame so 19A81 exits to 19A8B
                self.w16(0x1C35, 1)

        hk = self.cpu.hook_add(UC_HOOK_CODE, on_19a41, begin=CODE + 0x19A41, end=CODE + 0x19A41)
        self.cpu.reg_write(SP, STACK)
        self.cpu.reg_write(FL, 2)
        self.cpu.emu_start(CODE + 0x19A41, CODE + 0x19A8B, count=2_000_000)
        self.cpu.hook_del(hk)
        ip = self.cpu.reg_read(IP)
        if ip != CODE + 0x19A8B:
            raise RuntimeError(f"19A41 campaign map loop stopped unexpectedly at 0x{ip - CODE:X}")

    def collect(self, state_id: str, label: str, setup_desc: str, start_ca9: int = 1) -> dict[str, Any]:
        return {
            "id": state_id,
            "label": label,
            "setup": setup_desc,
            "frames": FRAMES,
            "counters": {
                "19E4": self.r8(0x19E4),
                "19E8": self.r8(0x19E8),
                "19E9": self.r8(0x19E9),
                "19EA": self.r8(0x19EA),
                "fs_10": self.r8(FS + 0x10),
                "1CA9_delta": self.r32(0x1CA9) - start_ca9,
                "fs_17F_delta": self.r32(FS + 0x17F) - start_ca9,
                "1C4F_decs": self.counts["42BB_gate"],
                "19ED": self.r8(0x19ED),
            },
            "services": {
                "42BB": self.counts["42BB_body"],
                "96CD": self.counts["96CD_body"],
                "D3E5": self.counts["D3E5_body"],
                "11B4E": self.counts["11B4E_body"],
                "12383": self.counts["12383_body"],
                "44C0": self.counts["44C0_body"],
                "F5CE": self.counts["F5CE_body"],
                "1E7EA": self.counts["1E7EA_body"],
                "9BF9_frame": self.counts["9BF9_frame"],
                "9BF9_world": self.counts["9BF9_world"],
                "C06E": self.counts["C06E_body"],
                "9D39": self.counts["9D39_check"],
                "19A41": self.counts["19A41_loop"],
            },
        }


def run_all_states(
    game: Path,
    le1_patches: list[tuple[int, bytes]] | None = None,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []

    # 1. Play at max speed ([0]=0, [908E]=0xFE -> bl=1 -> [1C4E]=1 every frame)
    h = FrameHarness(game, le1_patches)
    h.w8(DATA + 0x908E, 0xFE)
    h.w16(DATA + 0x0000, 0)
    h.run_319f_frames(FRAMES)
    results.append(h.collect("play_max_speed", "Игра (макс. скорость)", "`L3[0]=0`, `[908E]=0xFE` (`bl=1`)"))

    # 2. Play at min speed ([0]=0, [908E]=0xF0 -> bl=15 -> 30 frames [1C4E]=0, 2 frames [1C4E]=1)
    h = FrameHarness(game, le1_patches)
    h.w8(DATA + 0x908E, 0xF0)
    h.w16(DATA + 0x0000, 0)
    h.run_319f_frames(FRAMES)
    results.append(h.collect("play_min_speed", "Игра (мин. скорость, 30 кадров `[1C4E]=0`)", "`L3[0]=0`, `[908E]=0xF0` (`bl=15`)"))

    # 3. True Pause button inside Menu (busy-wait 112F1..112F9 inside E08B)
    h = FrameHarness(game, le1_patches)
    h.w8(DATA + 0x908E, 0xFE)
    h.w16(DATA + 0x0000, 0x2F)
    h.run_pause_112f1(FRAMES)
    results.append(h.collect("pause_busy_wait_112f1", "Пауза (кнопка «Пауза» `112F1`)", "Цикл ожидания `112F1..112F9` (32 тика ISR `[19E4]`)"))

    # 4. In-game Menu open ([0]=0x2F, [1C60]=0, NOT pressing Pause)
    h = FrameHarness(game, le1_patches)
    h.w8(DATA + 0x908E, 0xFE)
    h.w16(DATA + 0x0000, 0x2F)
    h.w8(0x1C60, 0)
    h.run_319f_frames(FRAMES)
    results.append(h.collect("menu_open_2f", "Меню (`L3[0]=0x2F`, `111BB`)", "`L3[0]=0x2F`, `[1C60]=0`, `[908E]=0xFE`"))

    # 5. Manuscript open ([0]=0x31, [19C2]=0, 12861)
    h = FrameHarness(game, le1_patches)
    h.w8(DATA + 0x908E, 0xFE)
    h.w16(DATA + 0x0000, 0x31)
    h.w8(0x19C2, 0)
    h.run_319f_frames(FRAMES)
    results.append(h.collect("manuscript_open_31", "Рукопись (`L3[0]=0x31`, `12861`)", "`L3[0]=0x31`, `[19C2]=0`, `[908E]=0xFE`"))

    # 6. Lab / invention dialog open ([0]=0x32, 54F6)
    h = FrameHarness(game, le1_patches)
    h.w8(DATA + 0x908E, 0xFE)
    h.w16(DATA + 0x0000, 0x32)
    h.run_319f_frames(FRAMES)
    results.append(h.collect("lab_dialog_32", "Лаборатория (`L3[0]=0x32`, `54F6`)", "`L3[0]=0x32`, `[908E]=0xFE`"))

    # 7. Item / inventory window open ([0]=0x33, 59DE)
    h = FrameHarness(game, le1_patches)
    h.w8(DATA + 0x908E, 0xFE)
    h.w16(DATA + 0x0000, 0x33)
    h.run_319f_frames(FRAMES)
    results.append(h.collect("item_window_33", "Окно предмета (`L3[0]=0x33`, `59DE`)", "`L3[0]=0x33`, `[908E]=0xFE`"))

    # 8. Diplomacy window open ([0]=0x02, E71C)
    h = FrameHarness(game, le1_patches)
    h.w8(DATA + 0x908E, 0xFE)
    h.w16(DATA + 0x0000, 0x02)
    h.run_319f_frames(FRAMES)
    results.append(h.collect("diplomacy_open_02", "Дипломатия (`L3[0]=0x02`, `E71C`)", "`L3[0]=0x02`, `[908E]=0xFE`"))

    # 9. Campaign map modal loop (9D87 -> 199B9 -> 19A41..19A89)
    h = FrameHarness(game, le1_patches)
    h.w8(DATA + 0x908E, 0xFE)
    h.run_campaign_map_19a41(FRAMES)
    results.append(h.collect("campaign_map_19a41", "Карта кампании (`19A41..19A89`)", "Модальный цикл `19A41..19A89` вне `319F..3221`"))

    return results


PORT_MAP: list[dict[str, str]] = [
    {
        "item": "`[19E4]` (тик таймера)",
        "gate_x86": "`41CE` (ISR), читают `A15D`, `C06E`, `3DBA`",
        "port_symbol": "SkirmishMain.RunClock",
        "port_file": "scripts/SkirmishMain.cs",
        "note": "При `Battle.Paused` в порте `RunClock` не зовётся (останавливает и `_paletteFades`), как в реальной паузе `112F1`",
    },
    {
        "item": "`[19E8]` / `9BF9` (счётчик кадров)",
        "gate_x86": "`9BF9: inc [0x19E8]` (безусловно в `319F`, даже при `[1C4E]=0`)",
        "port_symbol": "Skirmish._windTimer",
        "port_file": "scripts/Skirmish.cs",
        "note": "В порте растёт на шаге мира (как `[19E9]`), а не на пустых кадрах `[1C4E]=0`",
    },
    {
        "item": "`[19E9]`, `[1CA9]`, `fs:[17F]`",
        "gate_x86": "`9BFF: cmp [0x1C4E], 0` → `9C08..9C19`",
        "port_symbol": "Skirmish.WorldTime",
        "port_file": "scripts/SkirmishMessages.cs",
        "note": "Растут только на шаге мира (`[1C4E]!=0`), в паузе `112F1` и карте кампании стоят",
    },
    {
        "item": "`[1C4F]` / `[19EA]` / `fs:[10]` / `42BB`",
        "gate_x86": "`42BB: [1C4E]!=0`, `42C8: dec [1C4F]` (делитель 2) → `42DB`",
        "port_symbol": "SkirmishMain._objectCountdown",
        "port_file": "scripts/SkirmishMain.cs",
        "note": "Делитель 2 (`_objectCountdown = 2`) совпадает: 32 шага мира → ровно 16 обновлений объектов",
    },
    {
        "item": "`96CD`, `D3E5`, `11B4E`, `12383`, `1E7EA`",
        "gate_x86": "Каждая проверяет `cmp byte ptr [0x1C4E], 0` на входе",
        "port_symbol": "Skirmish.ExpireMessages",
        "port_file": "scripts/SkirmishMessages.cs",
        "note": "В порте идут в шаге мира; при открытых окнах (меню, рукопись, лаборатория, предмет, дипломатия) мир НЕ останавливается — совпадает с оригиналом",
    },
    {
        "item": "`44C0` (проверка предводителя)",
        "gate_x86": "`44C0: cmp [0x1EC6], 0` (**не** проверяет `[1C4E]`!)",
        "port_symbol": "Skirmish.CheckLeader",
        "port_file": "scripts/SkirmishMessages.cs",
        "note": "В оригинале вызывается все 32 кадра даже при `[1C4E]=0` (30 пустых кадров в `play_min_speed`), в порте — только на шаге мира",
    },
    {
        "item": "`F5CE` (показ сообщений `F629`)",
        "gate_x86": "`F5CE: [1C4E]!=0`, затем `F5D7..F5EA`: блокирует `[0]==0x32`, `0x31`, `< 0x0A`; **пропускает** `0x2F` (меню) и `0x33` (предмет)!",
        "port_symbol": "SkirmishMain.MessagesShown",
        "port_file": "scripts/SkirmishMessageWindow.cs",
        "note": "Порт блокирует `ManuscriptOpen` (`0x31`), `LabDialog` (`0x32`) и дополнительно `Hud.MenuOpen` (`0x2F`), а `InventoryWindow` (`0x33`) пропускает — как в оригинале",
    },
    {
        "item": "`C06E` (анимация палитры)",
        "gate_x86": "`9C33 → C06E`: `sub al, [52D]; cmp al, 2` (каждые 2 тика `[19E4]`, **не** проверяет `[1C4E]`!)",
        "port_symbol": "SkirmishMain._paletteFades",
        "port_file": "scripts/SkirmishMain.cs",
        "note": "В `play_max_speed` и `play_min_speed` даёт ровно 16 шагов за 32 тика `[19E4]`; в паузе `112F1` и карте кампании — 0 (совпадает с `Battle.Paused` порта)",
    },
    {
        "item": "`9D39` (автосохранение / горячие клавиши)",
        "gate_x86": "Вызывается из `9C57` на каждом кадре `319F` (даже при `[1C4E]=0`), проверяет `[1CA9] & 0xFFF == 0` и `Tab`/`F1..F3`",
        "port_symbol": "SkirmishMain.RunClock",
        "port_file": "scripts/SkirmishMain.cs",
        "note": "Автосохранение `9D45` не срабатывает на `[1C4E]=0`, если `[1CA9]` не кратен `0x1000`",
    },
]


def verify_port_symbols(root: Path = ROOT) -> None:
    for row in PORT_MAP:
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
    states = run_all_states(game)
    return {
        "schema_version": 1,
        "task": "G138",
        "frames_per_state": FRAMES,
        "binaries": {
            "NORWIND.EXE": _sha256(game / "NORWIND.EXE"),
            "ARMY__02.DAT": _sha256(game / "ARMY__02.DAT"),
            "ARMY__02.WRK": _sha256(game / "ARMY__02.WRK"),
        },
        "states": states,
        "port_map": PORT_MAP,
    }


def render_markdown(payload: dict[str, Any]) -> str:
    bins = payload["binaries"]
    n = payload["frames_per_state"]
    lines: list[str] = [
        "# Что стоит в паузе и что идёт дальше — проверка 32 кадрами в Unicorn (G138, продолжение G118)",
        "",
        "Оракул Unicorn: [`tools/pause_frames_audit.py`](../tools/pause_frames_audit.py) → [`tests/fixtures/pause-frames.json`](../tests/fixtures/pause-frames.json).",
        f"Бинарник: `NORWIND.EXE` (`sha256={bins['NORWIND.EXE'][:16]}…`). Исполнен настоящий кадр `LE:1 319F..3221` (плюс реальные модальные циклы паузы `112F1..112F9` и карты кампании `19A41..19A89`) по **{n} кадров/тиков** на каждое состояние.",
        "",
        "## Главные исправления выводов G118 (доказано исполнением)",
        "",
        "1. **`[0x4169]` — НЕ флаг паузы, а запись/воспроизведение демо (`11460`, `114E8`).** Настоящая кнопка «Пауза» в меню (`112E5..11304`) крутит жёсткий цикл ожидания клавиши **`112F1: cmp word ptr [0x1c35], 0; je 0x112f1`** прямо внутри `E08B` (`31FE`). Пока игрок на паузе, не исполняется **ни одна** служба `319F..3221` (даже `C06E`, `9BF9`, `44C0`, `9D39` дают **0** шагов!) — тикает только аппаратный таймер ISR (`41CE: inc [0x19E4]`).",
        "2. **Открытые окна меню (`[0]=0x2F`), рукописи (`[0]=0x31`), лаборатории (`[0]=0x32`), предмета (`[0]=0x33`) и дипломатии (`[0]=0x02`) НЕ ставят мир на паузу:** за 32 кадра `319F..3221` во всех пяти окнах мир шагает **32** раза (`[19E9]`, `[1CA9]`, `96CD`, `D3E5`, `11B4E`, `12383`, `1E7EA`), объекты обновляются **16** раз (`42BB`, `[19EA]`, `fs:[10]`).",
        "3. **Фильтр всплывающих сообщений `F5CE` (`F5D7..F5EA`):** блокирует `F629` (**0** вызовов) в рукописи (`0x31`), лаборатории (`0x32`) и дипломатии (`< 0x0A`), но **пропускает (32 вызова!)** в меню (`0x2F`) и в окне предмета (`0x33`). В порте `SkirmishMain.MessagesShown` (`scripts/SkirmishMessageWindow.cs`) блокирует `ManuscriptOpen` (`0x31`), `LabDialog` (`0x32`) и дополнительно `Hud.MenuOpen` (`0x2F`), а `InventoryWindow` (`0x33`) пропускает.",
        "4. **Кадры между шагами скорости (`play_min_speed`, `[908E]=0xF0`, 30 кадров `[1C4E]=0` и 2 кадра `[1C4E]=1`):** доказано, что при `[1C4E]=0` стоят `42BB` (1 обн. за 2 шага), `96CD` (2), `D3E5` (2), `11B4E` (2), `12383` (2), `F5CE` (2), `1E7EA` (2), `[19E9]` (2) и `[1CA9]` (2), а **`44C0` (32)**, **`9BF9` `[19E8]` (32)**, **`C06E` (16)** и **`9D39` (32)** продолжают шагать на каждом кадре!",
        "5. **Карта кампании (`9D87 → 199B9 → 19A41..19A89`):** крутится в собственном модальном цикле вне `319F..3221` — все службы и счётчики мира дают **0** за 32 итерации, тикает только `[19E4]` (`32`).",
        "",
        f"## 1. Измеренные шаги счётчиков за {n} кадров/тиков ISR `[19E4]` (исполнено в Unicorn)",
        "",
        "| Состояние | Настройка | `[19E8]` | `[19E9]` | `[19EA]` / `fs:[10]` | `[1CA9]` / `fs:[17F]` | `[1C4F]` декр. | `[19ED]` (`9E69`) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for s in payload["states"]:
        c = s["counters"]
        lines.append(
            f"| {s['label']} | {s['setup']} | {c['19E8']} | {c['19E9']} | {c['19EA']} / {c['fs_10']} | {c['1CA9_delta']} / {c['fs_17F_delta']} | {c['1C4F_decs']} | {c['19ED']} |"
        )

    lines += [
        "",
        f"## 2. Измеренное число входов в тело служб за {n} кадров (исполнено в Unicorn)",
        "",
        "| Состояние | `42BB` (`42DB`) | `96CD` (`96D6`) | `D3E5` (`D3EE`) | `11B4E` (`11B5B`) | `12383` (`1238C`) | `44C0` (`44C9`) | `F5CE` (`F5EC`) | `1E7EA` (`1E7F7`) | `9BF9` (`9BF9`/`9C08`) | `C06E` (`C07F`) | `9D39` | `19A41` |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in payload["states"]:
        v = s["services"]
        lines.append(
            f"| {s['label']} | {v['42BB']} | {v['96CD']} | {v['D3E5']} | {v['11B4E']} | {v['12383']} | {v['44C0']} | {v['F5CE']} | {v['1E7EA']} | {v['9BF9_frame']} / {v['9BF9_world']} | {v['C06E']} | {v['9D39']} | {v['19A41']} |"
        )

    lines += [
        "",
        "> Примечание по `[19ED]`: при выключенном звуке (`[9091]=0`) и одном ожидающем уведомлении в очереди игрока (`0x9AE`, тип `0x09`) процедура `F629 → F6EF` вызывает `9E69` ровно там, где открыт `F5CE` (`play`, меню `0x2F`, окно предмета `0x33` → `2` раза; `play_min_speed` → `1` раз), и **0** раз в рукописи (`0x31`), лаборатории (`0x32`), дипломатии (`0x02`), паузе `112F1` и карте кампании. Подробный учёт звука в `[19ED]` — см. `G147` и [rng-audit.md](rng-audit.md).",
        "",
        "## 3. Сопоставление с портом (`scripts/`)",
        "",
        "| Счётчик / служба | Ворота в `LE:1` | Код порта (`scripts/`) | Сравнение с оригиналом |",
        "|---|---|---|---|",
    ]
    for p in payload["port_map"]:
        lines.append(
            f"| {p['item']} | {p['gate_x86']} | `{p['port_symbol']}` (`{p['port_file']}`) | {p['note']} |"
        )

    lines += [
        "",
        "## Что сделать Claude",
        "",
        "1. **Поведение `Battle.Paused` в `SkirmishMain` (`scripts/SkirmishMain.cs`) верно соответствует реальной паузе `112F1`:** остановка и мира, и `_paletteFades` (`C06E`) совпадает с циклом ожидания `112F1..112F9` (вывод G118 про `C06E` на паузе относился к кадрам `[1C4E]=0` между тиками скорости, а не к кнопке «Пауза»).",
        "2. **`SkirmishMain.MessagesShown` (`scripts/SkirmishMessageWindow.cs`):** блокировка `ManuscriptOpen` (`0x31`) и `LabDialog` (`0x32`) и пропуск `InventoryWindow` (`0x33`) совпадают с `F5D7..F5EA`; `!Hud.MenuOpen` (`0x2F`) — безопасное отличие порта (в оригинале `0x2F` пропускает `F629`).",
        "3. **`44C0` (`CheckLeader`):** в оригинале не проверяет `[1C4E]`, но срабатывает лишь при мёртвом предводителе — запуск на шаге мира в порте не влияет на игровой процесс.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="G138: 319F..3221 pause and windows 32-frame Unicorn oracle")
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
        print(f"wrote {OUT_JSON.relative_to(ROOT)} and {OUT_DOC.relative_to(ROOT)} ({len(payload['states'])} states x {FRAMES} frames)")
        return 0

    verify_port_symbols(ROOT)
    stored = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    if game_dir is not None:
        fresh = build_payload(game_dir, ROOT)
        if fresh != stored:
            raise SystemExit("MISMATCH: live Unicorn re-execution differs from stored tests/fixtures/pause-frames.json")
        print("Live Unicorn re-execution matched stored fixture byte-for-byte.")
    expected_doc = render_markdown(stored)
    actual_doc = OUT_DOC.read_text(encoding="utf-8")
    if actual_doc != expected_doc:
        raise SystemExit("MISMATCH: docs/pause.md differs from generated output")
    print(f"OK: pause-frames ({len(stored['states'])} states x {stored['frames_per_state']} frames)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
