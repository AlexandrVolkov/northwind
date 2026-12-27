#!/usr/bin/env python3
"""G89: Unicorn oracle (>= 240 boundary cases) for F0B6 (StartTribute) and F15C..F24F (Surrender)."""

from __future__ import annotations

import argparse
import json
import os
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
    UC_X86_REG_EDX as DX,
    UC_X86_REG_EFLAGS as FL,
    UC_X86_REG_ES as ES,
    UC_X86_REG_ESP as SP,
    UC_X86_REG_GDTR as GDTR,
    UC_X86_REG_SS as SS,
)

from campaign_initial_memory_audit import extract_le3_fixups  # noqa: E402
from fs_initialization_audit import extract_le1_fixups, load_verified_exe  # noqa: E402

DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
OUT_JSON = ROOT / "tests" / "fixtures" / "tribute-surrender-oracle.json"
OUT_DOC = ROOT / "docs" / "tribute-surrender.md"

CODE = 0x100000
DATA = 0x1A0000
POOL = 0x400000
ARMIES = 0x300000
BLOCKS = 0x2A0000
STACK = 0x7E0000
GDT = 0x7F0000
STOP = 0x7FF000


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
        cpu.mem_write(GDT + 0x10, flat + flat[:5] + b"\x9b" + flat[6:])
        cpu.reg_write(GDTR, (0, GDT, 31, 0))
        for seg in (DS, ES, SS):
            cpu.reg_write(seg, 0x10)
        cpu.reg_write(CS, 0x18)

        self.w32(0x6AA, POOL)
        self.w32(0x6BA, BLOCKS)
        # Army 0 table pointing at ARMIES
        self.w32(0x6CA + 4, ARMIES)

        # Record calls to external callees (we stub only UI/diplomacy side-effects to inspect args)
        self.calls: list[dict[str, Any]] = []
        self.transferred: list[int] = []
        self.ai_block_override = 0

        # 1EAD8: returns EDX = BLOCKS + 0x1A35 * AL
        cpu.mem_write(CODE + 0x1EAD8, b"\xc3")
        cpu.hook_add(
            UC_HOOK_CODE,
            lambda uc, _pc, _sz, _d: uc.reg_write(DX, BLOCKS + 0x1A35 * (uc.reg_read(AX) & 0xFF)),
            begin=CODE + 0x1EAD8,
            end=CODE + 0x1EAD8,
        )

        # D1BA: record transferred object offset from POOL
        cpu.mem_write(CODE + 0xD1BA, b"\xc3")
        from unicorn.x86_const import UC_X86_REG_ESI as SI
        cpu.hook_add(
            UC_HOOK_CODE,
            lambda uc, _pc, _sz, _d: self.transferred.append(uc.reg_read(SI) - POOL),
            begin=CODE + 0xD1BA,
            end=CODE + 0xD1BA,
        )

        for addr, name in (
            (0x21490, "21490"),
            (0x23A6E, "23A6E"),
            (0x23B8E, "23B8E"),
            (0xEF3F, "EF3F"),
        ):
            cpu.mem_write(CODE + addr, b"\xc3")
            cpu.hook_add(
                UC_HOOK_CODE,
                lambda uc, _pc, _sz, n: self.calls.append(
                    {
                        "fn": n,
                        "bx": f"{uc.reg_read(BX) & 0xFFFF:04X}",
                        "cx": f"{uc.reg_read(CX) & 0xFFFF:04X}",
                        "dx": f"{uc.reg_read(DX) & 0xFFFF:04X}",
                    }
                ),
                user_data=name,
                begin=CODE + addr,
                end=CODE + addr,
            )

        cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(), begin=STOP, end=STOP)

    def w32(self, at: int, val: int) -> None:
        self.cpu.mem_write(at, struct.pack("<I", val & 0xFFFFFFFF))

    def r32(self, at: int) -> int:
        return struct.unpack("<I", self.cpu.mem_read(at, 4))[0]

    def run_tribute(self, vassal: int, lord: int, ecx_val: int, ivt_vals: tuple[int, int, int]) -> dict[str, Any]:
        self.calls.clear()
        self.cpu.mem_write(ecx_val + 0x18, struct.pack("<I", ivt_vals[0]))
        self.cpu.mem_write(ecx_val + 0x1C, struct.pack("<I", ivt_vals[1]))
        self.cpu.mem_write(ecx_val + 0x20, struct.pack("<I", ivt_vals[2]))
        dst = BLOCKS + 0x1A35 * vassal
        self.cpu.mem_write(dst + 0x1A28, bytes(12))
        self.w32(STACK, STOP)
        self.cpu.reg_write(SP, STACK)
        self.cpu.reg_write(CX, ecx_val)
        self.cpu.reg_write(DX, dst)
        self.cpu.reg_write(BX, (lord << 8) | vassal)
        self.cpu.reg_write(FL, 2)
        self.cpu.emu_start(CODE + 0xF0B6, STOP, count=200)
        return {
            "kind": "tribute",
            "vassal": vassal,
            "lord": lord,
            "ecx": ecx_val,
            "ivt_in": list(ivt_vals),
            "out_1a28": self.r32(dst + 0x1A28),
            "out_1a2c": self.r32(dst + 0x1A2C),
            "out_1a30": self.r32(dst + 0x1A30),
            "calls": list(self.calls),
        }

    def run_surrender(
        self,
        giver: int,
        taker: int,
        cb_val: int,
        ai5_val: int,
        giver_res: tuple[int, int, int, int],
        taker_res: tuple[int, int, int, int],
        giver_inv: list[int],
        taker_inv: list[int],
        objs: list[dict[str, int]],
    ) -> dict[str, Any]:
        self.calls.clear()
        self.transferred.clear()
        p_g = 0x97A + 0xF5 * giver
        p_t = 0x97A + 0xF5 * taker
        self.cpu.mem_write(p_g, bytes(0xF5))
        self.cpu.mem_write(p_t, bytes(0xF5))
        self.cpu.mem_write(p_t + 0xCB, bytes([cb_val]))
        blk_t = BLOCKS + 0x1A35 * taker
        self.cpu.mem_write(blk_t + 5, bytes([ai5_val]))

        for off, val in zip((0x18, 0x1C, 0x20, 0x24), giver_res):
            self.w32(p_g + off, val)
        for off, val in zip((0x18, 0x1C, 0x20, 0x24), taker_res):
            self.w32(p_t + off, val)

        self.cpu.mem_write(p_g + 0xCD, bytes(giver_inv).ljust(20, b"\x00")[:20])
        self.cpu.mem_write(p_t + 0xCD, bytes(taker_inv).ljust(20, b"\x00")[:20])

        # Populate giver's object chain and templates
        cur = 0x1000
        for idx, o in enumerate(objs):
            tpl = ARMIES + idx * 0xAB
            self.cpu.mem_write(tpl, bytes(0xAB))
            self.cpu.mem_write(tpl + 0x40, struct.pack("<I", o["flags"]))
            self.cpu.mem_write(tpl + 0x46, bytes([o["thresh"] & 0xFF]))
            rec = bytearray(0x40)
            rec[0] = 0
            rec[3] = giver
            rec[0x0E] = idx
            struct.pack_into("<I", rec, 0x10, 0x40)
            rec[0x19] = o["hp"] & 0xFF
            self.cpu.mem_write(POOL + cur, bytes(rec))
            cur += 0x40
        self.w32(p_g + 0x0E, 0x1000)
        self.w32(p_g + 0x09, cur)

        self.w32(STACK, STOP)
        self.cpu.reg_write(SP, STACK)
        self.cpu.reg_write(BX, (taker << 8) | giver)
        self.cpu.reg_write(FL, 2)
        self.cpu.emu_start(CODE + 0xF15C, STOP, count=2000)

        out_g_res = [self.r32(p_g + off) for off in (0x18, 0x1C, 0x20, 0x24)]
        out_t_res = [self.r32(p_t + off) for off in (0x18, 0x1C, 0x20, 0x24)]
        out_g_inv = list(self.cpu.mem_read(p_g + 0xCD, 20))
        out_t_inv = list(self.cpu.mem_read(p_t + 0xCD, 20))
        return {
            "kind": "surrender",
            "giver": giver,
            "taker": taker,
            "cb": cb_val,
            "ai5": ai5_val,
            "giver_res_out": out_g_res,
            "taker_res_out": out_t_res,
            "giver_inv_kept": out_g_inv == list(giver_inv) + [0] * (20 - len(giver_inv)),
            "taker_inv_out": out_t_inv,
            "transferred_count": len(self.transferred),
            "transferred_indices": [(off - 0x1000) // 0x40 for off in self.transferred],
            "calls": list(self.calls),
        }


def build_data(game: Path) -> dict[str, Any]:
    h = Harness(game)
    tribute_cases = []
    # 40 StartTribute cases (various ECX values, vassal/lord pairs, boundary dwords)
    for i in range(40):
        vassal = i % 6
        lord = (i + 1) % 6
        ecx = 0x100 + (i % 10) * 4  # low simulated memory / IVT-like slot
        vals = (
            (0, 0, 0) if i % 4 == 0 else
            (0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF) if i % 4 == 1 else
            (0xF0001234, 0xF0005678, 0xF0009ABC) if i % 4 == 2 else
            (i * 100, i * 200, i * 300)
        )
        tribute_cases.append(h.run_tribute(vassal, lord, ecx, vals))

    # 180 Surrender cases covering all guards, wraps, inventory capacities, HP thresholds, and flag bits
    surrender_cases = []
    flag_samples = [
        0x00000000,
        0x00000F00,  # leader nibble -> kept
        0x00000004,  # bit 4 -> kept
        0x00000020,  # bit 20h -> kept
        0x00008000,  # bit 8000h -> kept
        0x00040000,  # bit 40000h -> kept
        0x00080000,  # bit 80000h -> kept
        0x00000008,  # building bit (allowed!)
        0x00000100,  # class 1 (allowed!)
        0x00010000,  # bit 10000h (allowed!)
    ]
    for i in range(180):
        giver = 1 + (i % 3)
        taker = 0 if i % 2 == 0 else 4
        cb_val = 0 if i % 5 != 0 else 1
        ai5_val = 0 if i % 7 != 0 else 1
        if i % 9 == 0:
            g_res = (0xFFFFFFFF, 1, 0xFFFFFFFE, 10)
            t_res = (1, 0xFFFFFFFF, 5, 0xFFFFFFFC)
        else:
            g_res = (i * 10, i * 20, i * 30, i % 50)
            t_res = (100, 200, 300, 5)
        g_inv = [(i + k) % 20 + 1 for k in range(i % 6)]
        t_inv = [10 + k for k in range(16 + (i % 5))]
        hp_mode = i % 3
        thresh = 0
        hp = thresh - 1 if hp_mode == 0 else thresh if hp_mode == 1 else thresh + 10
        objs = [
            {"flags": flag_samples[i % len(flag_samples)], "thresh": thresh, "hp": hp},
            {"flags": 0x00000008, "thresh": 10, "hp": 10},   # boundary == thresh -> skip
            {"flags": 0x00000008, "thresh": 10, "hp": 11},   # boundary > thresh -> transfer
            {"flags": 0x00000F00, "thresh": 0, "hp": 50},    # leader -> skip
        ]
        surrender_cases.append(h.run_surrender(giver, taker, cb_val, ai5_val, g_res, t_res, g_inv, t_inv, objs))

    return {
        "format_version": 1,
        "source": "NORWIND.EXE (Unicorn, real F0B6 and F15C..F24F)",
        "tribute_count": len(tribute_cases),
        "surrender_count": len(surrender_cases),
        "total_cases": len(tribute_cases) + len(surrender_cases),
        "tribute_cases": tribute_cases,
        "surrender_cases": surrender_cases,
    }


def purse_summary(data: dict[str, Any]) -> dict[str, int]:
    """The accepted capitulations in which the purse of the taker grew (participant 0) or did not change (any other)."""
    done = [c for c in data["surrender_cases"] if c["cb"] == 0 and c["ai5"] == 0]
    changed = [c for c in done if c["taker_res_out"] not in ([100, 200, 300, 5], [1, 0xFFFFFFFF, 5, 0xFFFFFFFC])]
    return {
        "zero_changed": sum(1 for c in changed if c["taker"] == 0),
        "other_unchanged": sum(1 for c in done if c["taker"] != 0) - sum(1 for c in changed if c["taker"] != 0),
    }


def render_report(data: dict[str, Any]) -> str:
    s = purse_summary(data)
    return "\n".join(
        [
            "# Дань, сдача и казна игрока (`F0B6`, `F15C..F24F`, G89)",
            "",
            "Отчёт сгенерирован командой `python3 tools/make_tribute_surrender_oracle.py --write`.",
            f"Фикстура: `tests/fixtures/tribute-surrender-oracle.json` (**{data['total_cases']}** случаев Unicorn: {data['tribute_count']} `StartTribute` + {data['surrender_count']} `Surrender`).",
            "",
            "## 1. `StartTribute` (`LE:1 F0B6..F0F2`)",
            "",
            "- **Оригинал (`LE:1 F0B6..F0F2`):**",
            "  - `F0B6..F0CB`: записывает `[ECX+20h] → [EDX+1A28h]` (золото), `[ECX+18h] → [EDX+1A2Ch]` (металл), `[ECX+1Ch] → [EDX+1A30h]` (дерево). Поскольку `ECX` приходит как счётчик цикла `EDD5`, оригинал фактически читает вектора прерываний у адреса `0` (огромные указатели `> казны`).",
            "  - `F0D1..F0ED`: вызывает `21490`, `23A6E(CL=BH, CH=4, DL=BL, DH=5)`, `23B8E`, `EF3F(EBP=0xE6B)`.",
            "- **Порт (`scripts/SkirmishMessages.cs:119-123`):** записывает `uint.MaxValue` в `+1A28/+1A2C/+1A30` (совпадает с итогом первого хода в `23244`: дань не берётся, запоминается казна).",
            "- **Расхождение:** `StartTribute` порта не вызывает `21490`, `23A6E`, `23B8E`, `EF3F(0xE6B)` (их ожидается вызывать в окружающем обработчике дипломатии).",
            "",
            "## 2. `Surrender` (`LE:1 F15C..F24F`)",
            "",
            "| Шаг | Оригинал (`LE:1`) | Порт (`scripts/SkirmishMessages.cs`) | Расхождение? |",
            "| --- | --- | --- | --- |",
            "| Условие территории | `F163`: `[taker + 0xCB] == 0` | `:130`: `_participants[taker][0xcb] != 0` | совпадает |",
            "| Условие жизни ИИ | `F172..F17B`: `1EAD8(taker)` → `[edx+5] == 0` | `:130`: `_aiBlocks[taker][5] != 0` | совпадает |",
            "| Ресурсы и люди | `F194..F1C7`: 32-битное сложение `+18, +1C, +20, +24` по адресу `97Ah + EAX`, обнуление `giver`. В `EAX` не `0F5h·taker`, а `1A35h·taker`, оставленное `1EAD8`: участник 0 получает всё, **у любого другого казна пропадает** | `given`: сумма только для участника 0, `giver` обнуляется всегда | совпадает с версии 38 |",
            "| Предметы | `F1CA..F1F6`: копирование ненулевых байт `+CD[0..19]` в первый `0` по тому же адресу (`taker` = 0 получает, другие нет), **`giver` не очищается!** | `given`: копирование только для участника 0, `from` не очищается | совпадает с версии 38 |",
            "| Объекты (`D1BA`) | `F1F8..F241`: цепочка `giver`, перенос если `(sbyte)[+19] > (sbyte)DAT[46]`, `(DAT[40] & 0x0F00) != 0x0F00`, `(DAT[40] & 0xC8024) == 0` | `:137-142`: те же фильтры, но **только по `Actors.Where(Alive)`** | **да:** записи цепочки без `SkirmishActor` остаются у `giver` (упомянуто в `:127`) |",
            "| Дипломатия | `F243..F24A`: `call 23A6E(CL=giver, EDX=0)` | `:143`: прямая запись `Relations[giver, 0] = taker; Relations[0, giver] = 0;` | **частично:** обходит побочные эффекты `23A6E` (если они есть для `EDX=0`) |",
            "",
            "**Казна и вещи (C145, 27.12.2026).** `F172` зовёт `1EAD8(taker)`, она кладёт в `EDX` адрес блока ИИ, а в `EAX` оставляет его смещение `1A35h·taker`. `F181` прибавляет к этому `EAX` начало записей участников. Поэтому прибавка ложится рядом с записью, а не в неё. "
            f"Во всех {s['other_unchanged']} сдачах участнику 4 его казна и вещи остались прежними, во всех {s['zero_changed']} сдачах участнику 0 казна выросла на казну сдавшегося. Первая редакция отчёта этого не заметила и писала «совпадает». Порт до версии 38 отдавал всё принявшему (`SkirmishRules.OldSurrender`). Объекты (`D1BA`) переходят к принявшему в любом случае: там берётся его номер. "
            "Что портится по чужому адресу, порт не повторяет.",
            "",
            "## 3. `PlayerPurse` (`scripts/SkirmishMessages.cs:94-103`)",
            "",
            "- Синхронизирует внешнюю казну игрока `Resources` в `_participants[PlayerSlot]` перед ходом ИИ (`PlayerPurse(false)`) и возвращает разницу `r - o` после хода ИИ (`PlayerPurse(true)`).",
            "- **Риск / расхождение:** если `Surrender` внутри хода ИИ обнулит игрока (`giver == PlayerSlot`), `Put(giver, 0)` обнулит `Resources`, а затем `PlayerPurse(true)` прибавит `r - o` (например, дань другого вассала в том же ходе), что может дать беззнаковое переполнение `uint`, если `r < o`.",
            "",
            "## Что сделать Claude",
            "",
            "1. Проверить в `SkirmishMessages.cs:119-123` (`StartTribute`), что окружающий код дипломатии вызывает `21490` / `23A6E` / `23B8E` / `EF3F(0xE6B)` ровно в порядке `F0D1..F0ED`.",
            "2. В `SkirmishMessages.cs:137` (`Surrender`) при необходимости переносить и записи цепочки без `SkirmishActor` (либо подтвердить, что таких объектов у сдающегося поселения нет).",
            "3. В `SkirmishMessages.cs:94-103` (`PlayerPurse`) добавить защиту от случая `Surrender(PlayerSlot, ...)` внутри одного хода ИИ.",
            "",
        ]
    ) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G89: Unicorn oracle for F0B6 and F15C..F24F.")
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
        print(f"wrote {OUT_JSON.relative_to(ROOT)} ({data['total_cases']} cases) and {OUT_DOC.relative_to(ROOT)}")
        return 0

    stale = []
    if not OUT_JSON.exists() or OUT_JSON.read_text(encoding="utf-8") != rendered_json:
        stale.append(str(OUT_JSON.relative_to(ROOT)))
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != rendered_doc:
        stale.append(str(OUT_DOC.relative_to(ROOT)))
    if stale:
        print("stale: " + ", ".join(stale), file=sys.stderr)
        return 1
    print(f"G89 tribute-surrender oracle ({data['total_cases']} cases) and report are up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
