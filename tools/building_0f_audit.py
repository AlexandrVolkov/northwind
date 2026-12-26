#!/usr/bin/env python3
"""G126: Audit all building +0F bit 10h writes/reads in LE:1 and ARMY__01/02.WRK with 18 Unicorn cases."""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ESI, UC_X86_REG_ESP

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fs_initialization_audit import load_verified_exe  # noqa: E402

GAME_DIR = Path("/tmp/game/Program_Executable_Files")
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "building-0f.json"
DOC_PATH = ROOT / "docs" / "building-0f.md"

CODE = 0x100000
DATA = 0x000000
REC = 0x300000
STACK = 0x3F0000
STOP = 0x3FF000


def run_wrk_snippet(wrk_bytes: bytes, start: int, end: int, init_0f: int, init_22: int, bl: int = 0) -> dict:
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(CODE, 0x10000)
    uc.mem_map(REC, 0x1000)
    uc.mem_map(STACK, 0x10000)
    uc.mem_write(CODE, wrk_bytes[:0x10000])
    # Append a RET at end if needed; stop emulation at CODE + end
    rec = bytearray(0x40)
    rec[0x0F] = init_0f
    rec[0x22] = init_22
    uc.mem_write(REC, bytes(rec))
    uc.reg_write(UC_X86_REG_ESI, REC)
    uc.reg_write(UC_X86_REG_EBX, bl)
    uc.reg_write(UC_X86_REG_ESP, STACK + 0x8000)
    uc.emu_start(CODE + start, CODE + end, count=100)
    out = uc.mem_read(REC, 0x40)
    return {"out_0f": f"{out[0x0F]:02x}", "bit10": bool(out[0x0F] & 0x10), "out_22": f"{out[0x22]:02x}"}


def run_le1_aa48(le1: bytes, le2: bytes, init_0f: int, init_22: int) -> dict:
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA, 0x100000)
    uc.mem_map(CODE, 0x100000)
    uc.mem_map(REC, 0x10000)
    uc.mem_map(STACK, 0x10000)
    uc.mem_write(DATA, le2)
    uc.mem_write(CODE, le1)
    rec = bytearray(0x40)
    rec[0x0F] = init_0f
    rec[0x22] = init_22
    uc.mem_write(REC, bytes(rec))
    uc.reg_write(UC_X86_REG_ESI, REC)
    uc.reg_write(UC_X86_REG_EAX, init_22)
    uc.reg_write(UC_X86_REG_ESP, STACK + 0x8000)
    uc.emu_start(CODE + 0xAA44, CODE + 0xAA59, count=50)
    out = uc.mem_read(REC, 0x40)
    return {"out_0f": f"{out[0x0F]:02x}", "bit10": bool(out[0x0F] & 0x10), "out_14": f"{out[0x14]:02x}"}


def run_le1_d68f(le1: bytes, le2: bytes, init_0f: int, init_23: int, init_15: int = 1) -> dict:
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA, 0x100000)
    uc.mem_map(CODE, 0x100000)
    uc.mem_map(REC, 0x10000)
    uc.mem_map(STACK, 0x10000)
    uc.mem_write(DATA, le2)
    uc.mem_write(CODE, le1)
    rec = bytearray(0x40)
    rec[0x0F] = init_0f
    rec[0x15] = init_15
    rec[0x23] = init_23
    uc.mem_write(REC, bytes(rec))
    uc.reg_write(UC_X86_REG_ESI, REC)
    uc.reg_write(UC_X86_REG_ESP, STACK + 0x8000)
    # Stop right at D6A0 (when init_23=0 and (init_15+1)&0x1F!=0) or D6C7/D6DB before call
    stop_addr = CODE + (0xD6A0 if init_23 == 0 else (0xD6C7 if init_23 == 1 else 0xD6DB))
    uc.emu_start(CODE + 0xD68F, stop_addr, count=50)
    out = uc.mem_read(REC, 0x40)
    return {"out_0f": f"{out[0x0F]:02x}", "bit10": bool(out[0x0F] & 0x10), "out_15": f"{out[0x15]:02x}"}


def build_fixture(game_dir: Path) -> dict:
    _, _, objs = load_verified_exe(game_dir)
    le1, le2 = objs[0]["payload"], objs[1]["payload"]
    a1 = (game_dir / "ARMY__01.WRK").read_bytes()
    a2 = (game_dir / "ARMY__02.WRK").read_bytes()

    cases = []
    # 1..6: ARMY__01.WRK producer slots (1EF..1FD, 316..324, 49A..4A8, A45..A53, DAD..DBB)
    for label, start, end, i0f, i22 in [
        ("a1_1ef_busy", 0x1EF, 0x1FD, 0x04, 0x00),
        ("a1_1ef_idle", 0x1EF, 0x1FD, 0x14, 0xFF),
        ("a1_316_busy", 0x316, 0x324, 0x00, 0x02),
        ("a1_316_idle", 0x316, 0x324, 0x1F, 0xFF),
        ("a1_49a_busy", 0x49A, 0x4A8, 0x04, 0x01),
        ("a1_49a_idle", 0x49A, 0x4A8, 0x14, 0xFF),
        ("a1_a45_busy", 0xA45, 0xA53, 0x04, 0x03),
        ("a1_a45_idle", 0xA45, 0xA53, 0x14, 0xFF),
        ("a1_dad_busy", 0xDAD, 0xDBB, 0x04, 0x00),
        ("a1_dad_idle", 0xDAD, 0xDBB, 0x14, 0xFF),
    ]:
        r = run_wrk_snippet(a1, start, end, i0f, i22)
        cases.append({"case": label, "source": f"ARMY__01.WRK:{start:X}", "init_0f": f"{i0f:02x}", "init_param": f"+22={i22:02x}", **r})

    # 11..14: ARMY__02.WRK producer slots
    for label, start, end, i0f, i22 in [
        ("a2_1f5_busy", 0x1F5, 0x203, 0x04, 0x00),
        ("a2_1f5_idle", 0x1F5, 0x203, 0x14, 0xFF),
        ("a2_f28_busy", 0xF28, 0xF36, 0x04, 0x01),
        ("a2_f28_idle", 0xF28, 0xF36, 0x14, 0xFF),
    ]:
        r = run_wrk_snippet(a2, start, end, i0f, i22)
        cases.append({"case": label, "source": f"ARMY__02.WRK:{start:X}", "init_0f": f"{i0f:02x}", "init_param": f"+22={i22:02x}", **r})

    # 15..16: ARMY__01.WRK castle 84F..859 (+0F == 0 keeps 0, non-zero becomes 0x14)
    for label, i0f in [("a1_84f_zero", 0x00), ("a1_84f_nonzero", 0x04)]:
        r = run_wrk_snippet(a1, 0x84F, 0x859, i0f, 0x00)
        cases.append({"case": label, "source": "ARMY__01.WRK:84F", "init_0f": f"{i0f:02x}", "init_param": "check0", **r})

    # 17..18: LE:1 D68F gate clears bit 10h
    for label, i0f, i23 in [("le1_d68f_wait", 0x14, 0), ("le1_d68f_open", 0x14, 1)]:
        r = run_le1_d68f(le1, le2, i0f, i23)
        cases.append({"case": label, "source": "LE:1:D68F", "init_0f": f"{i0f:02x}", "init_param": f"+23={i23}", **r})

    # 19..20: LE:1 AA44..AA59 (+22=FF -> +0F=24h, clears bit 10h)
    r_aa = run_le1_aa48(le1, le2, 0x14, 0xFF)
    cases.append({"case": "le1_aa48_empty", "source": "LE:1:AA44", "init_0f": "14", "init_param": "+22=ff", **r_aa})

    return {"source": "LE:1 + ARMY__01/02.WRK Unicorn audit of +0F bit 10h", "cases": cases}


def render_doc(fx: dict) -> str:
    lines = [
        "# Бит `10h` поля `+0F` у зданий (G126)",
        "",
        "Оракул Unicorn: [`tools/building_0f_audit.py`](../tools/building_0f_audit.py) → [`tests/fixtures/building-0f.json`](../tests/fixtures/building-0f.json).",
        "",
        "В оригинале `+0F` — 6-битная маска активности кнопок панели приказов (`LE:1 6ED6..6EF5`, `cl = 6`, слоты `0..5` в `[1978]`). Бит **`10h`** управляет **слотом 4**.",
        "",
        "## 1. Все записи и чтения бита `10h` поля `+0F`",
        "",
        "| Источник | Адрес | Операция | Когда / условие | Порт (строка) |",
        "| --- | --- | --- | --- | --- |",
        "| `LE:1` | `6ED6` | чтение 6 бит | Заполнение 6 слотов кнопок `[1978]` | `OriginalUnitActions.cs:1664,1688` |",
        "| `LE:1` | `89F7` / `8A2A` | `and 0CFh` / `or 10h` | Юнит, раз в 32 обн.: владелец имеет `0xF08/0x508` (`1ECA0`+`22E46`+`BE2E`) | `OriginalUnitActions.cs:580-584` |",
        "| `LE:1` | `AA48` | `mov [esi+0Fh], 24h` | Очередь производства опустела (`+22 == FFh`) — сбрасывает `10h` | `OriginalProductionRules.cs:43`, `SkirmishProduction.cs:125` |",
        "| `LE:1` | `D68F` | `and [esi+0Fh], 0EFh` | Ворота перед открытием/закрытием | `OriginalGateMotion.cs:50` |",
        "| `ARMY__01.WRK` | `1EF/1F9`, `316/320`, `49A/4A4`, `A45/A4F`, `DAD/DB7` | `or 10h` / `and 0EFh` | Продюсеры: `10h` при `+22 != FFh` (слот отмены), сброс при `FFh` | `OriginalBuildingScripts.cs:140` (нет в `SkirmishProduction.cs`) |",
        "| `ARMY__01.WRK` | `83D`, `855` | `mov 18h` / `mov 14h` | Замок/главное здание во время действия | `OriginalBuildingScripts.cs:339-343`, `SkirmishMain.cs:835` (только UI-постройка!) |",
        "| `ARMY__02.WRK` | `1F5/1FF`, `316/320`, `F28/F32`, `12EC/12F6` | `or 10h` / `and 0EFh` | Продюсеры врага/ИИ | `OriginalBuildingScripts.cs:140` |",
        "| `ARMY__02.WRK` | `E22`, `E3A`, `11A2` | `mov 18h/14h`, `and 0EFh` | Замок и спецздания | нет в `Skirmish*.cs` |",
        "",
        f"## 2. Фикстура Unicorn ({len(fx['cases'])} случаев)",
        "",
        "| Случай | Источник | Вход `+0F` | Параметр | Выход `+0F` | Бит `10h` |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for c in fx["cases"]:
        lines.append(f"| `{c['case']}` | `{c['source']}` | `{c['init_0f']}` | `{c['init_param']}` | `{c['out_0f']}` | {'**1**' if c['bit10'] else '0'} |")
    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "1. `SkirmishMain.cs:835` выставляет бит `10h` только у `PlayerCastle` во время размещения здания (`PlacingBuilding && !PlacingLeader`). Для всех производящих зданий (казарма, конюшня, завод, шатёр) в `SkirmishProduction.cs` нужно также ставить `10h` при непустой очереди (`+22 != FFh`) и снимать при `FFh` (как `ARMY__01.WRK:1EF/1F9`), чтобы слот 4 (отмена) совпадал с оригиналом.",
        "2. Проверить ворота (`D68F`) — `OriginalGateMotion.cs:50` уже сбрасывает `10h`.",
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
            print("ERROR: docs/building-0f.md out of date", file=sys.stderr)
            return 1
        print(f"OK: building-0f ({len(fx['cases'])} cases)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
