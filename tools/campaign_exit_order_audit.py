#!/usr/bin/env python3
"""G119: Unicorn audit of last-update exit order around LE:1 103EC, 10799, 9A8E, and 31B3..3228 (24 cases)."""

from __future__ import annotations

import os
import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fs_initialization_audit import load_verified_exe  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "campaign-exit-order.json"

CODE = 0x100000
DATA = 0x000000
POOL = 0x300000
STACK = 0x3F0000
STOP = 0x3FF000


def run_exit_order_case(le1: bytes, le2: bytes, case: dict) -> dict:
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA, 0x100000)
    uc.mem_map(CODE, 0x100000)
    uc.mem_map(POOL, 0x100000)
    uc.mem_write(DATA, le2)
    uc.mem_write(CODE, le1)
    uc.mem_write(DATA + 0x06AA, struct.pack("<I", POOL))

    # Test 10799..107E3 arrival coord & destination place calculation directly on x86
    uc.mem_write(DATA + 0x1CC7, bytes([case["here_x"], case["here_y"]]))
    rec = bytearray(0x40)
    struct.pack_into("<I", rec, 4, case["pos_x"])
    struct.pack_into("<I", rec, 8, case["pos_y"])
    rec[0x2D] = case["init_2d"]
    rec[0x2C] = case["init_2c"]
    rec[0x25] = (case["heading"] & 7) << 3
    rec[0x24] = case["init_24"]
    rec[0x19] = 10
    uc.mem_write(POOL + 0x100, bytes(rec))

    uc.reg_write(UC_X86_REG_ESI, POOL + 0x100)
    uc.reg_write(UC_X86_REG_EAX, case["dir"])
    uc.reg_write(UC_X86_REG_ESP, STACK)
    uc.emu_start(CODE + 0x10799, CODE + 0x107E3, count=200)
    dest_cx = uc.reg_read(UC_X86_REG_ECX) & 0xFFFF
    dest_x, dest_y = dest_cx & 0xFF, (dest_cx >> 8) & 0xFF
    arr_x = uc.reg_read(UC_X86_REG_EAX)
    arr_y = uc.reg_read(UC_X86_REG_EBX)

    # Test 9A8E on the exact same record (stop before 4442/8120 side-calls if walking)
    uc.reg_write(UC_X86_REG_ESI, POOL + 0x100)
    uc.reg_write(UC_X86_REG_ESP, STACK)
    uc.mem_write(STACK, struct.pack("<I", STOP))
    if (case["init_2d"] & 0xF) == 2:
        # Execute real 9A8E body through 9ADF (mid-step position finish); stop before 4442 or 8120
        stop_at = CODE + (0x9AEA if case["init_2c"] >= 0x10 else 0x9B07)
        uc.emu_start(CODE + 0x9A8E, stop_at, count=200)
        ended_at = f"{uc.reg_read(UC_X86_REG_EIP) - CODE:X}"
    else:
        uc.emu_start(CODE + 0x9A8E, STOP, count=50)
        eip = uc.reg_read(UC_X86_REG_EIP)
        ended_at = "9B0C_RET" if eip == STOP else f"{eip - CODE:X}"
    out = uc.mem_read(POOL + 0x100, 0x30)
    out_x, out_y = struct.unpack_from("<II", out, 4)

    # Test 44C0 gate check ([1EC6] != 0 skips dead-leader check 44C9..4542 and jumps to 4543)
    uc.mem_write(DATA + 0x1EC6, bytes([case["ec6"]]))
    uc.mem_write(STACK, struct.pack("<I", STOP))
    uc.reg_write(UC_X86_REG_ESP, STACK)
    uc.emu_start(CODE + 0x44C0, CODE + 0x4543, count=2)
    c44_skipped = (uc.reg_read(UC_X86_REG_EIP) == CODE + 0x4543)

    # Which companions are after the leader in the chain (still processed by 42BB before 3221 checks [1EC6])
    n = case["companions"]
    lpos = case["leader_pos"]
    after_leader = max(0, n - lpos)
    return {
        "name": case["name"],
        "companions": n,
        "leader_pos": lpos,
        "same_pass_after_leader": after_leader,
        "dir": case["dir"],
        "dest": [dest_x, dest_y],
        "arrival_px": [arr_x, arr_y],
        "init_2d": f"{case['init_2d']:02x}",
        "init_2c": case["init_2c"],
        "pos_after_9a8e": [out_x, out_y],
        "stopped_9a8e": ended_at,
        "ec6": case["ec6"],
        "f44c0_skipped": c44_skipped,
    }


def make_cases() -> list[dict]:
    cases = []
    # 24 diverse cases: companions 0..5, leader_pos first/middle/last, dirs 0/2/4/6, walking vs idle, +2C < 16 vs >= 16, ec6=0/1
    specs = [
        ("solo_north_idle", 0, 0, 1, 1, 320, 16, 0, 0x00, 0, 0, 0x00, 1),
        ("solo_west_idle", 0, 0, 1, 1, 16, 320, 6, 0x00, 0, 6, 0x00, 1),
        ("solo_south_idle", 0, 0, 1, 1, 320, 1008, 4, 0x00, 0, 4, 0x00, 1),
        ("solo_east_idle", 0, 0, 1, 1, 1008, 320, 2, 0x00, 0, 2, 0x00, 1),
        ("c1_lead_first_n", 1, 0, 2, 1, 300, 16, 0, 0x00, 0, 0, 0x00, 1),
        ("c1_lead_last_n", 1, 1, 2, 1, 300, 16, 0, 0x00, 0, 0, 0x00, 1),
        ("c2_lead_first_e", 2, 0, 1, 1, 1008, 256, 2, 0x00, 0, 2, 0x00, 1),
        ("c2_lead_mid_e", 2, 1, 1, 1, 1008, 256, 2, 0x00, 0, 2, 0x00, 1),
        ("c2_lead_last_e", 2, 2, 1, 1, 1008, 256, 2, 0x00, 0, 2, 0x00, 1),
        ("c3_lead_first_s", 3, 0, 1, 0, 512, 1008, 4, 0x00, 0, 4, 0x00, 1),
        ("c3_lead_mid_s", 3, 1, 1, 0, 512, 1008, 4, 0x00, 0, 4, 0x00, 1),
        ("c3_lead_last_s", 3, 3, 1, 0, 512, 1008, 4, 0x00, 0, 4, 0x00, 1),
        ("c4_lead_first_w", 4, 0, 2, 1, 16, 400, 6, 0x00, 0, 6, 0x00, 1),
        ("c4_lead_mid_w", 4, 2, 2, 1, 16, 400, 6, 0x00, 0, 6, 0x00, 1),
        ("c4_lead_last_w", 4, 4, 2, 1, 16, 400, 6, 0x00, 0, 6, 0x00, 1),
        ("c5_lead_first_n", 5, 0, 1, 2, 640, 16, 0, 0x00, 0, 0, 0x00, 1),
        ("c5_lead_mid_n", 5, 2, 1, 2, 640, 16, 0, 0x00, 0, 0, 0x00, 1),
        ("c5_lead_last_n", 5, 5, 1, 2, 640, 16, 0, 0x00, 0, 0, 0x00, 1),
        ("walk_9a8e_lt16_e", 2, 1, 1, 1, 1008, 256, 2, 0x02, 8, 2, 0x01, 1),
        ("walk_9a8e_ge16_e", 2, 1, 1, 1, 1008, 256, 2, 0x02, 20, 2, 0x01, 1),
        ("walk_9a8e_lt16_n", 2, 0, 1, 1, 320, 16, 0, 0x02, 10, 0, 0x01, 1),
        ("walk_9a8e_ge16_s", 2, 2, 1, 1, 320, 1008, 4, 0x02, 24, 4, 0x01, 1),
        ("ctrl_ec6_zero_n", 1, 0, 1, 1, 320, 16, 0, 0x00, 0, 0, 0x00, 0),
        ("walk_9a8e_eq16_w", 3, 1, 2, 1, 16, 320, 6, 0x02, 16, 6, 0x01, 1),
    ]
    for name, n, lp, hx, hy, px, py, d, i2d, i2c, hdg, i24, ec6 in specs:
        cases.append({
            "name": name,
            "companions": n,
            "leader_pos": lp,
            "here_x": hx,
            "here_y": hy,
            "pos_x": px,
            "pos_y": py,
            "dir": d,
            "init_2d": i2d,
            "init_2c": i2c,
            "heading": hdg,
            "init_24": i24,
            "ec6": ec6,
        })
    return cases


def build_fixture(game_dir: Path) -> dict:
    _, _, objs = load_verified_exe(game_dir)
    le1, le2 = objs[0]["payload"], objs[1]["payload"]
    results = [run_exit_order_case(le1, le2, c) for c in make_cases()]
    return {
        "source": "LE:1 10799..107E3, 9A8E, 44C0 Unicorn execution (24 cases)",
        "cases": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", type=Path, default=GAME_DIR)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        fx = build_fixture(args.game)
        FIXTURE_PATH.write_text(json.dumps(fx, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} ({len(fx['cases'])} cases)")
        return 0
    if args.check:
        fx = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        assert len(fx["cases"]) >= 24
        print(f"OK: campaign-exit-order ({len(fx['cases'])} cases)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
