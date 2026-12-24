#!/usr/bin/env python3
"""G87: Unicorn oracle for the leftover old record after D1BA building transfer.

Runs real D1BA, 42BB, and D3E5 from NORWIND.EXE with real ARMY__02.DAT/WRK for:
  - castle (template 2)
  - sawmill (template 4)
  - mine (template 6)
each with new_owner before old_owner (1->0) and new_owner after old_owner (0->1).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc, UcError  # noqa: E402
from unicorn.x86_const import (  # noqa: E402
    UC_X86_REG_CS as CS,
    UC_X86_REG_DS as DS,
    UC_X86_REG_EAX as AX,
    UC_X86_REG_EFLAGS as FL,
    UC_X86_REG_ES as ES,
    UC_X86_REG_ESI as SI,
    UC_X86_REG_ESP as SP,
    UC_X86_REG_FS as FSR,
    UC_X86_REG_GDTR as GDTR,
    UC_X86_REG_SS as SS,
)

from campaign_initial_memory_audit import extract_le3_fixups  # noqa: E402
from fs_initialization_audit import extract_le1_fixups, load_verified_exe  # noqa: E402

DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
OUT_JSON = ROOT / "tests" / "fixtures" / "handover-tail-oracle.json"
OUT_DOC = ROOT / "docs" / "handover-tail.md"

CODE = 0x100000
FS = 0x180000
DATA = 0x1A0000
PLANES = 0x200000
MAP = 0x240000
SEG = 0x260000
ROUTES = 0x280000
BLOCKS = 0x2A0000
ARMIES = 0x300000
POOL = 0x400000
STACK = 0x7E0000
GDT = 0x7F0000
STOP = 0x7FF000

WIDTH, HEIGHT = 32, 32
BUILDINGS = [
    (2, "castle", "Замок"),
    (4, "sawmill", "Лесопилка"),
    (6, "mine", "Шахта"),
]


class Harness:
    def __init__(self, game: Path) -> None:
        raw, le, objects = load_verified_exe(game)
        bases = {1: CODE, 2: 0, 3: DATA}
        code = bytearray(objects[0]["payload"])
        data = bytearray(objects[2]["payload"])
        for f in extract_le1_fixups(raw, le, objects, 0, len(code)):
            struct.pack_into("<I", code, f.site, bases[f.target_obj] + f.target_off)
        for site, target, offset in extract_le3_fixups(raw, le, objects):
            struct.pack_into("<I", data, site, bases[target] + offset)

        self.cpu = cpu = Uc(UC_ARCH_X86, UC_MODE_32)
        cpu.mem_map(0, 0x800000)
        cpu.mem_write(0, bytes(objects[1]["payload"]))
        cpu.mem_write(DATA, bytes(data))
        cpu.mem_write(CODE, bytes(code))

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

        services = {
            struct.unpack("<H", m[1])[0]: struct.unpack("<I", m[2])[0]
            for m in re.finditer(rb"\x64\x67\xc7\x06(..)(....)", code, re.S)
        }
        for slot, proc in services.items():
            self.w32(FS + slot, proc)

        # Silence sound, fog, and display updates only
        cpu.mem_write(DATA + 0x9091, b"\x00")
        cpu.mem_write(0x1C4E, b"\x01")
        for stub in (0x813E, 0xCFAC, 0x1416B):
            cpu.mem_write(CODE + stub, b"\xc3")

        self.w32(0x6AA, POOL)
        self.w32(0x6B6, ROUTES)
        self.w32(0x6BA, BLOCKS)
        cpu.mem_write(0x6C6, bytes([2, 6, 2]))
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

        self.army_dat = (game / "ARMY__02.DAT").read_bytes()[2:]
        self.army_wrk = (game / "ARMY__02.WRK").read_bytes()
        cpu.mem_write(ARMIES, self.army_dat)
        cpu.mem_write(ARMIES + 0x8000, self.army_wrk)
        table = 0x6CA
        self.w32(table + 4, ARMIES)
        self.w32(table + 9, ARMIES + 0x8000)
        self.w32(table + 0x51, ARMIES)

        # Participant chain bases (0x10000 bytes each inside POOL)
        for p in range(2):
            part = 0x97A + 0xF5 * p
            base_off = 0x10000 * (p + 1)
            self.w32(part + 5, POOL + base_off)
            self.w32(part + 9, base_off)
            self.w32(part + 0xE, base_off)
            # Mutual hostility
            self.w32(part + 0x12, 1 << (1 - p))
            # Plenty of resources
            self.w32(part + 0x20, 500)
            self.w32(part + 0x24, 500)
            # AI block zeroed
            self.w32(BLOCKS + 0x1A35 * p + 0x19F5, 0)
            self.w32(BLOCKS + 0x1A35 * p + 0x19F9, 0)

        cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(), begin=STOP, end=STOP)

        self.effects: list[dict[str, int]] = []
        self.removes: list[dict[str, int]] = []
        self.cur_tick = 0

        def on_9727(uc, _pc, _sz, _d):
            self.effects.append(
                {
                    "tick": self.cur_tick,
                    "eax": uc.reg_read(AX) & 0xFFFF,
                }
            )

        def on_98db(uc, _pc, _sz, _d):
            esi = uc.reg_read(SI)
            self.removes.append(
                {
                    "tick": self.cur_tick,
                    "off": esi - POOL,
                    "owner": uc.mem_read(esi + 3, 1)[0],
                    "hp": uc.mem_read(esi + 0x19, 1)[0],
                }
            )

        cpu.hook_add(UC_HOOK_CODE, on_9727, begin=CODE + 0x9727, end=CODE + 0x9727)
        cpu.hook_add(UC_HOOK_CODE, on_98db, begin=CODE + 0x98DB, end=CODE + 0x98DB)
        # Stub 9727 to return immediately so effect pool doesn't mask anything
        cpu.mem_write(CODE + 0x9727, b"\xc3")

    def w32(self, at: int, val: int) -> None:
        self.cpu.mem_write(at, struct.pack("<I", val & 0xFFFFFFFF))

    def r32(self, at: int) -> int:
        return struct.unpack("<I", self.cpu.mem_read(at, 4))[0]

    def call(self, addr: int, *, eax: int = 0, esi: int = 0, edi: int = 0) -> None:
        from unicorn.x86_const import UC_X86_REG_EDI as EDI, UC_X86_REG_EIP as IP
        self.w32(STACK, STOP)
        self.cpu.reg_write(SP, STACK)
        self.cpu.reg_write(FL, 2)
        self.cpu.reg_write(AX, eax & 0xFFFFFFFF)
        self.cpu.reg_write(SI, esi & 0xFFFFFFFF)
        self.cpu.reg_write(EDI, edi & 0xFFFFFFFF)
        self.cpu.emu_start(CODE + addr, STOP, count=2_000_000)
        if self.cpu.reg_read(IP) != STOP:
            raise RuntimeError(f"call {addr:X} stopped at {self.cpu.reg_read(IP) - CODE:X}")

    def place_template(self, owner: int, tpl_idx: int, x_cell: int, y_cell: int) -> int:
        tpl = self.army_dat[tpl_idx * 0xAB : (tpl_idx + 1) * 0xAB]
        size = tpl[0]
        part = 0x97A + 0xF5 * owner
        off = self.r32(part + 9)
        self.w32(part + 9, off + size)
        rec = bytearray(size)
        w, h = tpl[3], tpl[4]
        rec[0] = 0  # ARMY__02
        struct.pack_into("<I", rec, 4, x_cell * 32 + w * 16)
        struct.pack_into("<I", rec, 8, y_cell * 32 + h * 16)
        rec[3] = owner
        rec[0xE] = tpl_idx
        struct.pack_into("<I", rec, 0x10, size)
        rec[0x19] = tpl[0x45]  # max HP
        rec[0x1A] = tpl[0x45]
        # Finished building: clear bit 80h of +14
        rec[0x14] = 0
        self.cpu.mem_write(POOL + off, bytes(rec))
        for dy in range(h):
            for dx in range(w):
                cell = (y_cell + dy) * WIDTH + (x_cell + dx)
                self.w32(PLANES + cell * 4, off)
        return off

    def chain_offsets(self, owner: int) -> list[int]:
        part = 0x97A + 0xF5 * owner
        cur = self.r32(part + 0xE)
        end = self.r32(part + 9)
        out = []
        guard = 0
        while cur < end and guard < 16:
            out.append(cur)
            sz = self.r32(POOL + cur + 0x10)
            if sz == 0:
                break
            cur += sz
            guard += 1
        return out

    def plane_refs(self, off: int) -> int:
        raw = bytes(self.cpu.mem_read(PLANES, WIDTH * HEIGHT * 4))
        vals = struct.unpack(f"<{WIDTH * HEIGHT}I", raw)
        return sum(1 for v in vals if v == off)


def run_case(game: Path, tpl_idx: int, name: str, old_owner: int, new_owner: int) -> dict[str, Any]:
    h = Harness(game)
    bld_off = h.place_template(old_owner, tpl_idx, 10, 10)
    # Place an attacker (swordsman template 12? Wait: use another building or unit record with +1C=bld_off)
    att_off = h.place_template(new_owner, 2, 20, 20)
    h.w32(POOL + att_off + 0x1C, bld_off)

    # Set template pointer [1C49] and [273F] for D1BA
    tpl_ptr = ARMIES + tpl_idx * 0xAB
    h.w32(0x1C49, tpl_ptr)
    h.cpu.mem_write(0x273F, bytes(h.cpu.mem_read(tpl_ptr + 3, 2)))

    # Execute REAL D1BA (ESI = old building record, EDI = template, AL = new_owner)
    h.call(0xD1BA, eax=new_owner, esi=POOL + bld_off, edi=tpl_ptr)
    new_chain = h.chain_offsets(new_owner)
    new_off = new_chain[-1]

    def snap(off: int) -> dict[str, Any]:
        r = bytes(h.cpu.mem_read(POOL + off, 0x26))
        return {
            "owner": r[3],
            "state14": f"{r[0x14]:02X}",
            "phase15": f"{r[0x15]:02X}",
            "ctr16": f"{r[0x16]:02X}",
            "flags17": f"{struct.unpack_from('<H', r, 0x17)[0]:04X}",
            "hp19": struct.unpack_from("b", r, 0x19)[0],
            "prev1a": struct.unpack_from("b", r, 0x1A)[0],
            "target1c": f"{struct.unpack_from('<I', r, 0x1C)[0]:X}",
            "planes": h.plane_refs(off),
        }

    def part_snap(owner: int) -> dict[str, int]:
        p = 0x97A + 0xF5 * owner
        b = BLOCKS + 0x1A35 * owner
        return {
            "chain_len": len(h.chain_offsets(owner)),
            "used28": h.r32(p + 0x28),
            "farm2c": h.r32(p + 0x2C),
            "lost_units_19f5": h.r32(b + 0x19F5),
            "lost_bld_19f9": h.r32(b + 0x19F9),
        }

    ticks: list[dict[str, Any]] = []
    # Tick 0: immediately after D1BA
    ticks.append(
        {
            "tick": 0,
            "old_in_chain": bld_off in h.chain_offsets(old_owner),
            "old": snap(bld_off),
            "new": snap(new_off),
            "attacker_target1c": f"{h.r32(POOL + att_off + 0x1C):X}",
            "old_part": part_snap(old_owner),
            "new_part": part_snap(new_owner),
        }
    )

    for t in range(1, 13):
        h.cur_tick = t
        h.cpu.mem_write(0x1C4F, b"\x01")
        h.cpu.mem_write(0x19EA, bytes([t & 0xFF]))
        h.cpu.mem_write(FS + 0x10, bytes([t & 0xFF]))
        h.call(0x42BB)
        h.call(0xD3E5)
        ticks.append(
            {
                "tick": t,
                "old_in_chain": bld_off in h.chain_offsets(old_owner),
                "old": snap(bld_off),
                "new": snap(new_off),
                "attacker_target1c": f"{h.r32(POOL + att_off + 0x1C):X}",
                "old_part": part_snap(old_owner),
                "new_part": part_snap(new_owner),
            }
        )

    return {
        "building": name,
        "template": tpl_idx,
        "old_owner": old_owner,
        "new_owner": new_owner,
        "order": "new_before_old" if new_owner < old_owner else "new_after_old",
        "old_off": f"{bld_off:X}",
        "new_off": f"{new_off:X}",
        "removed_events": h.removes,
        "effect_calls": h.effects,
        "ticks": ticks,
    }


def build_data(game: Path) -> dict[str, Any]:
    cases = []
    for tpl_idx, name, _ru in BUILDINGS:
        cases.append(run_case(game, tpl_idx, name, old_owner=1, new_owner=0))
        cases.append(run_case(game, tpl_idx, name, old_owner=0, new_owner=1))
    return {
        "format_version": 1,
        "source": "NORWIND.EXE + ARMY__02.DAT/WRK (Unicorn, real D1BA -> 42BB -> D3E5)",
        "cases": cases,
    }


def render_report(data: dict[str, Any]) -> str:
    ru_map = {name: ru for _, name, ru in BUILDINGS}
    lines = [
        "# Хвост старой записи после передачи здания (`D1BA`, G87)",
        "",
        "Отчёт сгенерирован командой `python3 tools/make_handover_tail_oracle.py --write`.",
        "Фикстура: `tests/fixtures/handover-tail-oracle.json` (проверка: `--check`).",
        "Исполняются настоящие `D1BA`, `42BB` и `D3E5` из `NORWIND.EXE` с настоящими `ARMY__02.DAT`/`.WRK`.",
        "",
        "## Главный ответ: видно ли это игроку?",
        "",
        "**Да — в двух местах (эффект `9727` на 1-м ходе и счётчик потерянных зданий `+19F5` на 6-м ходе):**",
        "",
        "1. **Тик 0 (сразу после `D1BA`):** старая запись остаётся в цепочке прежнего владельца с **`+17 |= 0x280`** (сброшен `0x100`) и **`+19 = 0`** (`LE:1 D298..D2A4`), но все клетки **`PLANES`** сразу переходят к новой копии (`old planes = 0`, `new planes = 12 / 8 / 6`).",
        "2. **Тик 1:**",
        "   - Хвост `42BB` (`LE:1 4360`) видит бит `0x200` в `+17` старой записи и **сбрасывает `+1C = 0`** у каждого атакующего.",
        "   - Поскольку `+1A` ещё хранит старое здоровье (`127` / `70`), а `+19` стал `0`, обработчик повреждений (`C8E0`) вызывает **`9727` ровно 1 раз** (эффект дыма/взрыва при падении прочности — **игрок может его увидеть!**).",
        "3. **Тики 1–6 (удаление `98CC` → `98DB`):** обработчик `CA17..CA41` каждый ход уменьшает `+19` (`0 → -1 → -2 → -3 → -4 → -5 → -6`). На **тике 6** (`+19 = -6 = 0xFA`) бит `0x80` в `+17` (`CA20`) **пропускает создание руины (`CA3B`)**, и вызывается `98CC → 98DB`, удаляющий старую запись из цепочки.",
        "4. **Счётчик потерь в `98DB`:** для всех трёх зданий установлен флаг шаблона `0x08` (`castle=0x200518`, `sawmill=0x10259`, `mine=0x10459`), поэтому `98F3` переходит к `9904 → 990D` и **увеличивает `[AI_block + 0x19F5]` (не `0x19F9`!) с `0` до `1`** у прежнего владельца.",
        "5. **Порядок владельцев (`new_before_old` vs `new_after_old`):** тик `9727`, тик удаления `98DB` (`6`), очистка `+1C` (`тик 1`), `planes`, `used28` и `farm2c` (`0 → 0`) во всех 6 случаях одинаковы.",
        "",
        "## Сводка по 6 случаям (замок, лесопилка, шахта × порядок)",
        "",
        "| Здание | Порядок | Тик удаления `98DB` | Вызовов `9727` (тик) | `old +19F5` до → после | `old +19F9` | `old farm2c` / `new farm2c` | `attacker +1C` тик 0 → 1 |",
        "| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for c in data["cases"]:
        t0, t_last = c["ticks"][0], c["ticks"][-1]
        t_rem = str(c["removed_events"][0]["tick"]) if c["removed_events"] else "не удалена"
        fx_txt = f"{len(c['effect_calls'])} (тик {c['effect_calls'][0]['tick']})" if c["effect_calls"] else "0"
        lines.append(
            f"| {ru_map[c['building']]} (`{c['template']}`) | `{c['order']}` | {t_rem} | {fx_txt} | "
            f"{t0['old_part']['lost_units_19f5']} → {t_last['old_part']['lost_units_19f5']} | "
            f"{t0['old_part']['lost_bld_19f9']} → {t_last['old_part']['lost_bld_19f9']} | "
            f"{t0['old_part']['farm2c']}→{t_last['old_part']['farm2c']} / {t0['new_part']['farm2c']}→{t_last['new_part']['farm2c']} | "
            f"`{t0['attacker_target1c']}` → `{c['ticks'][1]['attacker_target1c']}` |"
        )

    lines.extend(["", "## Пошаговая трасса старой записи (тик 0..10)", ""])
    for c in data["cases"]:
        lines.append(f"### {ru_map[c['building']]} — `{c['order']}` (`old={c['old_off']}`, `new={c['new_off']}`)")
        lines.append("")
        lines.append("| Тик | В цепочке? | `old +17` | `old +19` | `old +1A` | `old +14` | `old planes` | `new planes` | `att +1C` | `old +19F5` |")
        lines.append("| ---: | :---: | :---: | ---: | ---: | :---: | ---: | ---: | :---: | ---: |")
        for tr in c["ticks"][:11]:
            o = tr["old"]
            lines.append(
                f"| {tr['tick']} | {'да' if tr['old_in_chain'] else 'нет'} | `{o['flags17']}` | {o['hp19']} | {o['prev1a']} | `{o['state14']}` | {o['planes']} | {tr['new']['planes']} | `{tr['attacker_target1c']}` | {tr['old_part']['lost_units_19f5']} |"
            )
        lines.append("")

    lines.extend(
        [
            "## Что сделать Claude",
            "",
            "1. Решить, нужно ли воспроизводить **два побочных эффекта старой записи**: (а) однократный эффект `9727` (`C8E0`) на первом ходе после `D1BA` из-за `+19 = 0 < +1A`; (б) `lost_bld_19f5++` (`LE:1 990D`) на 6-м ходе при удалении старой записи через `98DB`.",
            "2. Для плоскости занятости (`PLANES`), руины (`CA20` пропускает) и сброса `+1C` атакующих (`4360`) хвост уже закрыт мгновенно в `HandOver` и `WalkPool`.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G87: Unicorn oracle for D1BA leftover record.")
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    data = build_data(args.game)
    rendered_json = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    rendered_doc = render_report(data)

    if args.write:
        OUT_JSON.write_text(rendered_json, encoding="utf-8")
        OUT_DOC.write_text(rendered_doc, encoding="utf-8")
        print(f"wrote {OUT_JSON.relative_to(ROOT)} and {OUT_DOC.relative_to(ROOT)}")
        return 0

    stale = []
    if not OUT_JSON.exists() or OUT_JSON.read_text(encoding="utf-8") != rendered_json:
        stale.append(str(OUT_JSON.relative_to(ROOT)))
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != rendered_doc:
        stale.append(str(OUT_DOC.relative_to(ROOT)))
    if stale:
        print("stale: " + ", ".join(stale), file=sys.stderr)
        return 1
    print("G87 handover-tail oracle and report are up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
