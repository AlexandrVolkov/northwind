#!/usr/bin/env python3
"""G128: Unicorn audit of LE:1 4E40 (attack order) with own units, buildings, squads, and items (16 cases)."""

from __future__ import annotations

import os
import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
from unicorn.x86_const import UC_X86_REG_ECX, UC_X86_REG_EIP, UC_X86_REG_ESP

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fs_initialization_audit import load_verified_exe  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "own-target.json"
DOC_PATH = ROOT / "docs" / "own-target.md"

CODE = 0x100000
DATA = 0x000000
POOL = 0x300000
STACK = 0x3F0000
STOP = 0x3FF000


def run_4e40(le1: bytes, le2: bytes, case: dict) -> dict:
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA, 0x100000)
    uc.mem_map(CODE, 0x100000)
    uc.mem_map(POOL, 0x100000)
    uc.mem_write(DATA, le2)
    uc.mem_write(CODE, le1)
    uc.mem_write(DATA + 0x06AA, struct.pack("<I", POOL))
    uc.mem_write(DATA + 0x1972, bytes([0]))       # player = 0
    uc.mem_write(DATA + 0x19C0, bytes([0x50]))    # attack command
    uc.mem_write(DATA + 0x04, bytes([0x09]))      # bit0=in_map, bit3=clicked
    uc.mem_write(DATA + 0x0D, bytes([case["cls_0d"]]))
    uc.mem_write(DATA + 0x1969, struct.pack("<I", POOL + 0x100))  # selected actor
    uc.mem_write(DATA + 0x1C89, bytes([case["squad_mode"]]))
    uc.mem_write(DATA + 0x1C87, bytes([case["sel_squad"]]))

    tgt_ptr = 0 if case["no_target"] else (POOL + case["target_off"])
    uc.mem_write(DATA + 0x05, struct.pack("<I", tgt_ptr))
    uc.mem_write(DATA + 0x0E, struct.pack("<I", POOL + case["warned_off"]))

    tgt_rec = bytearray(0x40)
    tgt_rec[0x03] = case["tgt_owner"]
    tgt_rec[0x1B] = case["tgt_squad"]
    tgt_rec[0x19] = 10
    if tgt_ptr:
        uc.mem_write(tgt_ptr, bytes(tgt_rec))

    # Stop at 4F46 (accepted attack!), 4F12 (peaceful 1st-click warning 0x93), 4F30 (peaceful 2nd-click war 0x05), or 4FB2 (rejected)
    uc.mem_write(STACK, struct.pack("<I", STOP))
    uc.reg_write(UC_X86_REG_ESP, STACK)
    # Stub A4A9 (click sound) with RET
    uc.mem_write(CODE + 0xA4A9, b"\xC3")

    # Run from 4E40; stop at decision points
    decision = "unknown"
    stops = {CODE + 0x4F46: "accept_attack", CODE + 0x4F12: "warn_peace_93", CODE + 0x4F30: "declare_war_05", CODE + 0x4FB2: "reject"}
    # Replace target decision instructions? Simpler: hook_add code on those 4 addresses and emu_stop!
    from unicorn import UC_HOOK_CODE
    def cb(_uc, addr, _sz, _):
        nonlocal decision
        decision = stops[addr]
        _uc.emu_stop()
    hooks = [uc.hook_add(UC_HOOK_CODE, cb, begin=a, end=a) for a in stops]
    uc.emu_start(CODE + 0x4E40, STOP, count=200)
    for h in hooks:
        uc.hook_del(h)

    return {
        "case": case["name"],
        "squad_mode": case["squad_mode"],
        "cls_0d": f"{case['cls_0d']:02X}",
        "tgt_owner": case["tgt_owner"],
        "tgt_squad": case["tgt_squad"],
        "decision": decision,
        "cursor_1946": f"{struct.unpack('<I', uc.mem_read(DATA + 0x1946, 4))[0]:08X}",
        "rel_changed": decision == "declare_war_05",
    }


CASES = [
    {"name": "single_self", "squad_mode": 0, "sel_squad": 0, "cls_0d": 0x01, "target_off": 0x100, "tgt_owner": 0, "tgt_squad": 0, "warned_off": 0, "no_target": False},
    {"name": "single_own_unit", "squad_mode": 0, "sel_squad": 0, "cls_0d": 0x01, "target_off": 0x200, "tgt_owner": 0, "tgt_squad": 0, "warned_off": 0, "no_target": False},
    {"name": "single_own_bldg", "squad_mode": 0, "sel_squad": 0, "cls_0d": 0x11, "target_off": 0x200, "tgt_owner": 0, "tgt_squad": 0, "warned_off": 0, "no_target": False},
    {"name": "single_own_tower", "squad_mode": 0, "sel_squad": 0, "cls_0d": 0x11, "target_off": 0x300, "tgt_owner": 0, "tgt_squad": 0, "warned_off": 0, "no_target": False},
    {"name": "single_own_mine", "squad_mode": 0, "sel_squad": 0, "cls_0d": 0x11, "target_off": 0x400, "tgt_owner": 0, "tgt_squad": 0, "warned_off": 0, "no_target": False},
    {"name": "single_peace_1st", "squad_mode": 0, "sel_squad": 0, "cls_0d": 0x02, "target_off": 0x200, "tgt_owner": 1, "tgt_squad": 0, "warned_off": 0, "no_target": False},
    {"name": "single_peace_2nd", "squad_mode": 0, "sel_squad": 0, "cls_0d": 0x02, "target_off": 0x200, "tgt_owner": 1, "tgt_squad": 0, "warned_off": 0x200, "no_target": False},
    {"name": "single_enemy_unit", "squad_mode": 0, "sel_squad": 0, "cls_0d": 0x03, "target_off": 0x200, "tgt_owner": 2, "tgt_squad": 0, "warned_off": 0, "no_target": False},
    {"name": "single_item_mask8", "squad_mode": 0, "sel_squad": 0, "cls_0d": 0x0A, "target_off": 0x200, "tgt_owner": 4, "tgt_squad": 0, "warned_off": 0, "no_target": False},
    {"name": "single_no_target", "squad_mode": 0, "sel_squad": 0, "cls_0d": 0x00, "target_off": 0x200, "tgt_owner": 0, "tgt_squad": 0, "warned_off": 0, "no_target": True},
    {"name": "squad_same_member", "squad_mode": 1, "sel_squad": 3, "cls_0d": 0x01, "target_off": 0x200, "tgt_owner": 0, "tgt_squad": 3, "warned_off": 0, "no_target": False},
    {"name": "squad_other_own_sq", "squad_mode": 1, "sel_squad": 3, "cls_0d": 0x01, "target_off": 0x200, "tgt_owner": 0, "tgt_squad": 5, "warned_off": 0, "no_target": False},
    {"name": "squad_own_bldg", "squad_mode": 1, "sel_squad": 3, "cls_0d": 0x11, "target_off": 0x200, "tgt_owner": 0, "tgt_squad": 0, "warned_off": 0, "no_target": False},
    {"name": "squad_own_tower", "squad_mode": 1, "sel_squad": 3, "cls_0d": 0x11, "target_off": 0x300, "tgt_owner": 0, "tgt_squad": 0, "warned_off": 0, "no_target": False},
    {"name": "squad_peace_1st", "squad_mode": 1, "sel_squad": 3, "cls_0d": 0x02, "target_off": 0x200, "tgt_owner": 1, "tgt_squad": 0, "warned_off": 0, "no_target": False},
    {"name": "squad_enemy_bldg", "squad_mode": 1, "sel_squad": 3, "cls_0d": 0x13, "target_off": 0x200, "tgt_owner": 2, "tgt_squad": 0, "warned_off": 0, "no_target": False},
]


def build_fixture(game_dir: Path) -> dict:
    _, _, objs = load_verified_exe(game_dir)
    le1, le2 = objs[0]["payload"], objs[1]["payload"]
    results = [run_4e40(le1, le2, c) for c in CASES]
    return {"source": "LE:1 4E40..4F46 Unicorn execution (16 cases)", "cases": results}


def render_doc(fx: dict) -> str:
    lines = [
        "# Удар по своим (`LE:1 4E40`, G128)",
        "",
        "Оракул Unicorn: [`tools/own_target_audit.py`](../tools/own_target_audit.py) → [`tests/fixtures/own-target.json`](../tests/fixtures/own-target.json) (**16 случаев**).",
        "",
        "## 1. Правило оригинала (`LE:1 4E40..4F46`)",
        "",
        "1. **`4E74`:** отвергает объекты с `[0D] & 8` (предметы / неатакуемые).",
        "2. **`4E7C`:** отвергает щелчок по **тому же самому** одиночному объекту (`esi == [1969]`).",
        "3. **`4E88..4EA5`:** при выделенном **отряде** (`[1C89] != 0`) отвергает только члена **того же отряда** (`+3 == [1972] && +1B == [1C87]`).",
        "4. **Любой другой свой юнит, другой свой отряд, своё здание, своя башня или своя шахта принимаются** (`4F46`, приказ `50h`, курсор `00810078h`).",
        "5. **Отношения не меняются:** ветка `4EF9..4F40` (`0x93` предупреждение / `0x05` война) срабатывает только при `([0D] & 3) == 2` (мирный чужой).",
        "",
        "## 2. Фикстура Unicorn (16 случаев)",
        "",
        "| Случай | Отряд? | `[0D]` | Владелец цели | Отряд цели | Решение `4E40` | Курсор `[1946]` | Война? |",
        "| --- | ---: | :---: | ---: | ---: | --- | :---: | --- |",
    ]
    for c in fx["cases"]:
        lines.append(f"| `{c['case']}` | {c['squad_mode']} | `{c['cls_0d']}` | {c['tgt_owner']} | {c['tgt_squad']} | `{c['decision']}` | `{c['cursor_1946']}` | {'да' if c['rel_changed'] else 'нет'} |")
    lines.extend([
        "",
        "## 3. Отличие порта",
        "",
        "- `Skirmish.Attackable`: `Attackable(foe) => foe.Team != 0 && (PlayerObjectClass(foe) & 8) == 0` запрещает любую атаку по своим (`Team == 0`), а правая кнопка по своему в `SkirmishMain.cs` превращается в «Идти» (адаптер).",
        "",
        "## Что сделать Claude",
        "",
        "1. Решить, оставлять ли запрет удара по своим как удобный адаптер (подтвердить в памятке) или открыть атаку по своим для кнопки «Атаковать» (`4E40`: запретить только `esi == [1969]` и тот же отряд `[1C87]`, отношения не менять).",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", type=Path, default=GAME_DIR)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        fx = build_fixture(args.game)
        FIXTURE_PATH.write_text(json.dumps(fx, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_doc(fx), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} ({len(fx['cases'])} cases) and {DOC_PATH}")
        return 0
    if args.check:
        fx = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        assert len(fx["cases"]) >= 16
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(fx):
            print("ERROR: docs/own-target.md out of date", file=sys.stderr)
            return 1
        print(f"OK: own-target ({len(fx['cases'])} cases)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
