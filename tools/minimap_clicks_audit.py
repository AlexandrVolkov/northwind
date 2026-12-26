#!/usr/bin/env python3
"""G127: Unicorn comparison of main-map object class (4607..4652) vs minimap 486D (48E7..4923), 32 clicks."""

from __future__ import annotations

import os
import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
from unicorn.x86_const import UC_X86_REG_EDI, UC_X86_REG_ESI

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fs_initialization_audit import load_verified_exe  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "minimap-clicks.json"

CODE = 0x100000
DATA = 0x000000
OBJ = 0x300000
TMPL = 0x310000


def run_class_probe(le1: bytes, le2: bytes, start: int, end: int, dat40: int, owner: int, hostile: bool, player: int = 0, last_slot: int = 7) -> int:
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA, 0x100000)
    uc.mem_map(CODE, 0x100000)
    uc.mem_map(OBJ, 0x10000)
    uc.mem_map(TMPL, 0x10000)
    uc.mem_write(DATA, le2)
    uc.mem_write(CODE, le1)
    uc.mem_write(DATA + 0x1972, bytes([player]))
    uc.mem_write(DATA + 0x1971, bytes([last_slot]))
    if hostile:
        uc.mem_write(DATA + 0x97A + 0xF5 * player + 0x12, struct.pack("<I", 1 << owner))
    rec = bytearray(0x40)
    rec[0x03] = owner
    rec[0x19] = 10
    tmpl = bytearray(0x80)
    struct.pack_into("<I", tmpl, 0x40, dat40)
    uc.mem_write(OBJ, bytes(rec))
    uc.mem_write(TMPL, bytes(tmpl))
    uc.reg_write(UC_X86_REG_ESI, OBJ)
    uc.reg_write(UC_X86_REG_EDI, TMPL)
    uc.emu_start(CODE + start, CODE + end, count=80)
    return uc.mem_read(DATA + 0x0D, 1)[0]


def build_fixture(game_dir: Path) -> dict:
    _, _, objs = load_verified_exe(game_dir)
    le1, le2 = objs[0]["payload"], objs[1]["payload"]
    # 8 DAT[40] masks x 4 owner/relation states = 32 clicks!
    masks = [
        ("unit_00008", 0x00008),
        ("bldg_10008", 0x10008),
        ("mask_20020", 0x20020),
        ("mask_30020", 0x30020),
        ("bit20000_only", 0x20000),
        ("bit00020_only", 0x00020),
        ("item_08000", 0x08000),
        ("nosel_00004", 0x00004),
    ]
    owners = [
        ("own0", 0, False),
        ("peace1", 1, False),
        ("war2", 2, True),
        ("last7", 7, False),
    ]
    clicks = []
    for mname, dat40 in masks:
        for oname, owner, hostile in owners:
            c_mini = run_class_probe(le1, le2, 0x4607, 0x4658, dat40, owner, hostile)
            c_main = run_class_probe(le1, le2, 0x48E7, 0x4929, dat40, owner, hostile)
            clicks.append({
                "case": f"{mname}_{oname}",
                "dat40": f"{dat40:05X}",
                "owner": owner,
                "hostile": hostile,
                "minimap_0d": f"{c_mini:02X}",
                "main_map_0d": f"{c_main:02X}",
                "differs": c_mini != c_main,
            })
    return {
        "source": "LE:1 4607..4658 (minimap 4580) vs 48E7..4929 (main view 486D), 32 Unicorn cases",
        "total_clicks": len(clicks),
        "differs_count": sum(1 for c in clicks if c["differs"]),
        "clicks": clicks,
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
        print(f"Wrote {FIXTURE_PATH} ({fx['total_clicks']} clicks, {fx['differs_count']} differing)")
        return 0
    if args.check:
        fx = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        assert fx["total_clicks"] >= 32
        print(f"OK: minimap-clicks ({fx['total_clicks']} clicks, {fx['differs_count']} differing)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
