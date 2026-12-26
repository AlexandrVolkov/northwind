#!/usr/bin/env python3
"""Tests for G91 real 9727 + double 96CD wiring inside tools/compare_soak_with_original.py."""

from __future__ import annotations

import os
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from unicorn.x86_const import (  # noqa: E402
    UC_X86_REG_EAX as AX,
    UC_X86_REG_EBX as BX,
    UC_X86_REG_ECX as CX,
    UC_X86_REG_EDX as DX,
    UC_X86_REG_EFLAGS as FL,
    UC_X86_REG_ESP as SP,
)

import compare_soak_with_original as mod  # noqa: E402

GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))


class CompareSoakEffectsTests(unittest.TestCase):
    def test_9727_cfac_and_double_96cd_run_natively_and_813e_stays_stubbed(self) -> None:
        w, h = 16, 16
        # Minimal synthetic dump with ARMY__00 (effects) and one standing structure
        rec = bytearray(0x40)
        rec[0] = 0
        rec[3] = 0
        rec[0x0E] = 2  # building? just dummy struct record for `other`
        struct.pack_into("<I", rec, 4, 8 * 32 + 16)
        struct.pack_into("<I", rec, 8, 8 * 32 + 16)
        struct.pack_into("<I", rec, 0x10, 0x40)
        rec[0x19] = 100
        dump = {
            "width": w,
            "height": h,
            "hostile": [0],
            "routes": "00" * 0x2000,
            "properties": "00" * 32,
            "cells": [0] * (w * h),
            "armies": ["ARMY__00.DAT"],
            "participants": ["00" * 0xF5],
            "planes": [0] * (w * h * 3),
            "units": [
                {"id": 1, "pool": 0, "alive": True, "structure": True, "record": rec.hex()},
            ],
            "frames": [],
        }
        world = mod.World(GAME, dump)
        # 9727 and CFAC (since 25.12) must NOT be stubbed; 813E must STILL be stubbed (0xC3)
        self.assertNotEqual(world.read(mod.CODE + 0x9727, 1), b"\xc3")
        self.assertEqual(world.read(mod.CODE + 0x813E, 1), b"\xc3")
        self.assertNotEqual(world.read(mod.CODE + 0xCFAC, 1), b"\xc3")
        self.assertEqual(struct.unpack("<I", world.read(0x6B2, 4))[0], mod.EFFECTS)
        self.assertEqual(struct.unpack("<I", world.read(0x19E0, 4))[0], mod.EFFECTS)
        self.assertEqual(world.read(0x1C4E, 1), b"\x01")

        # Spawn real arrow effect (ARMY__00, type 2, WRK 593) via REAL 9727!
        world.write(0x19EB, b"\x00\x00")
        parent = mod.POOL + world.at[1]
        tx, ty = 12 * 32 + 16, 8 * 32 + 16
        # Stack args for 9727: [ESP+4]=parent, [ESP+8]=tx, [ESP+C]=ty
        world.store(mod.STACK, mod.STOP)
        world.store(mod.STACK + 4, parent)
        world.store(mod.STACK + 8, tx)
        world.store(mod.STACK + 12, ty)
        world.cpu.reg_write(SP, mod.STACK)
        world.cpu.reg_write(FL, 2)
        world.cpu.reg_write(AX, 0)       # army 0 (ARMY__00)
        world.cpu.reg_write(BX, 0x0102)  # layer 1, type 2 (arrow)
        world.cpu.reg_write(CX, 8 * 32 + 16)
        world.cpu.reg_write(DX, 8 * 32 + 16)
        world.cpu.emu_start(mod.CODE + 0x9727, mod.STOP, count=200000)
        # Arrow slot allocated, high-water mark moved, RNG drawn (1, 1) by 9A1B!
        self.assertGreater(struct.unpack("<I", world.read(0x19E0, 4))[0], mod.EFFECTS)
        self.assertEqual(world.read(mod.EFFECTS, 1), b"\x02")
        self.assertEqual(tuple(world.read(0x19EB, 2)), (1, 1))
        # Real double 96CD pass completes cleanly without error
        world.step_effects()


if __name__ == "__main__":
    unittest.main()
