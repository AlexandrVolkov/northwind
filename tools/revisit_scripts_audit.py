#!/usr/bin/env python3
"""G120: Audit AH=0 script calls on 11h revisit (FC63) and 10E19 catch-up across ARMY__00..05 templates."""

from __future__ import annotations

import os
import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc, UcError
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDI,
    UC_X86_REG_EDX,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
    UC_X86_REG_FS,
)

ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_PATH = ROOT / "assets" / "imported" / "templates.json"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "revisit-scripts.json"
DOC_PATH = ROOT / "docs" / "revisit-scripts.md"
GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))

CODE = 0x100000
FS_BASE = 0x180000
STUB_BASE = 0x190000
REC = 0x200000
TMPL = 0x210000
STACK = 0x3F0000
STOP = 0x3FF000


def _pick_templates(templates_data: dict) -> list[dict]:
    keywords = ("забор", "стен", "мост", "ворот", "яма", "ловуш", "маг", "отшель", "заколд", "фантом", "замок", "казарм", "конюш", "рабоч", "башн", "волк", "медвед", "дракон", "ворон", "рукоп")
    chosen = []
    seen = set()
    all_t = []
    for dat_name in sorted(templates_data["armies"].keys()):
        for t in templates_data["armies"][dat_name]["templates"]:
            all_t.append((dat_name, t))
    # First pick keyword matches (fences, bridges, traps, mages, enchanted, castles, etc.)
    for dat_name, t in all_t:
        nm = t["name"].lower()
        key = (dat_name, t["template_index"])
        if any(k in nm for k in keywords) and key not in seen:
            chosen.append({"army": dat_name, "index": t["template_index"], "name": t["name"], "wrk_off": t["wrk_entry_offset"]})
            seen.add(key)
    # Ensure at least 28 templates across all 6 armies
    for dat_name, t in all_t:
        if len(chosen) >= 30:
            break
        key = (dat_name, t["template_index"])
        if key not in seen:
            chosen.append({"army": dat_name, "index": t["template_index"], "name": t["name"], "wrk_off": t["wrk_entry_offset"]})
            seen.add(key)
    return chosen


def run_ah0_in_unicorn(wrk_bytes: bytes, wrk_off: int) -> dict:
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(CODE, 0x10000)
    uc.mem_map(FS_BASE, 0x1000)
    uc.mem_map(STUB_BASE, 0x10000)
    uc.mem_map(REC, 0x1000)
    uc.mem_map(TMPL, 0x1000)
    uc.mem_map(STACK, 0x10000)
    # Place GDT selector 1 -> base FS_BASE so real fs:[xx] reads work!
    gdt_base = 0x3E0000
    uc.mem_map(gdt_base, 0x1000)
    # 32-bit flat data descriptor at index 1 (selector 0x08)
    desc_fs = struct.pack("<HHBBBB", 0xFFFF, FS_BASE & 0xFFFF, (FS_BASE >> 16) & 0xFF, 0x93, 0x40, (FS_BASE >> 24) & 0xFF)
    uc.mem_write(gdt_base + 8, desc_fs)
    from unicorn.x86_const import UC_X86_REG_GDTR
    uc.reg_write(UC_X86_REG_GDTR, (0, gdt_base, 0xFF, 0))
    uc.reg_write(UC_X86_REG_FS, 0x08)

    uc.mem_map(0x000000, 0x10000)
    # Fill FS service table with unique RET stubs at 1-mod-4 offsets (FS:01, 05, 09, ..., 4D, 109, ...)
    fs_tbl = bytearray(0x200)
    for off in range(1, 0x1FC, 4):
        uc.mem_write(STUB_BASE + off * 4, b"\xC3")
        struct.pack_into("<I", fs_tbl, off, STUB_BASE + off * 4)
    uc.mem_write(FS_BASE, bytes(fs_tbl))

    fs_calls = []

    def on_stub(_uc, addr, _size, _):
        slot = (addr - STUB_BASE) // 4
        fs_calls.append(f"FS:{slot:02X}")

    h = uc.hook_add(UC_HOOK_CODE, on_stub, begin=STUB_BASE, end=STUB_BASE + 0x1000)
    uc.mem_write(gdt_base + 0x800, b"\x8E\xE0\x90")  # mov fs, ax; nop
    uc.reg_write(UC_X86_REG_EAX, 0x08)
    uc.emu_start(gdt_base + 0x800, gdt_base + 0x802, count=2)

    uc.mem_write(CODE, wrk_bytes[:0x10000])
    rec0 = bytearray(0x40)
    rec0[0x19] = 10
    struct.pack_into("<I", rec0, 4, 320)
    struct.pack_into("<I", rec0, 8, 320)
    uc.mem_write(REC, bytes(rec0))
    uc.mem_write(TMPL, bytes(0xB0))
    uc.mem_write(0x8000, struct.pack("<I", STOP))
    uc.reg_write(UC_X86_REG_ESP, 0x8000)
    uc.reg_write(UC_X86_REG_ESI, REC)
    uc.reg_write(UC_X86_REG_EDI, REC)
    from unicorn.x86_const import UC_X86_REG_EBP
    uc.reg_write(UC_X86_REG_EBP, TMPL)
    uc.reg_write(UC_X86_REG_EAX, 0x0000)  # AH = 0
    uc.reg_write(UC_X86_REG_EBX, 0)
    uc.reg_write(UC_X86_REG_ECX, 0)
    uc.reg_write(UC_X86_REG_EDX, 0)

    err = None
    try:
        uc.emu_start(CODE + wrk_off, STOP, count=2000)
    except UcError as exc:
        err = f"{type(exc).__name__}:{exc}"
    finally:
        uc.hook_del(h)

    rec1 = bytes(uc.mem_read(REC, 0x40))
    changed = [f"+{i:02X}={rec1[i]:02x}" for i in range(0x40) if rec1[i] != rec0[i]]
    return {
        "changed_bytes": changed,
        "fs_calls": sorted(set(fs_calls)),
        "error": err,
    }


def build_fixture(game_dir: Path) -> dict:
    templates_data = json.loads(TEMPLATES_PATH.read_text(encoding="utf-8"))
    picked = _pick_templates(templates_data)
    wrk_cache = {f"ARMY__0{i}.DAT": (game_dir / f"ARMY__0{i}.WRK").read_bytes() for i in range(6)}
    rows = []
    for p in picked:
        res = run_ah0_in_unicorn(wrk_cache[p["army"]], p["wrk_off"])
        rows.append({
            **p,
            "wrk_off_hex": f"{p['wrk_off']:04X}",
            "called_on_11h": False,
            "called_on_10e19": False,
            **res,
        })
    return {
        "source": "LE:1 FC63/2D9E/10E19/11087 analysis + Unicorn AH=0 probes on ARMY__00..05.WRK",
        "templates": rows,
    }


def render_doc(fx: dict) -> str:
    lines = [
        "# Скрипты `AH = 0` при возвращении на карту (G120)",
        "",
        "Оракул Unicorn: [`tools/revisit_scripts_audit.py`](../tools/revisit_scripts_audit.py) → [`tests/fixtures/revisit-scripts.json`](../tests/fixtures/revisit-scripts.json).",
        "",
        "## 1. Вызывает ли оригинал `AH = 0` при возврате на карту?",
        "",
        "**Нет — ни для одного шаблона `ARMY__00..05`:**",
        "",
        "- **`LE:1 FC63` (`21043..21170`, загрузка записи `11h`):** вызывает `2D9E` (`FCC1`), которая запускает только `420D` (DPMI-буфер плоскостей), `1E4F0` (ИИ) и `2480` (пересчёт) — **не `AH = 0`**. Затем `FC63` целиком перезаписывает участников (`FDA2..FDCE`), плоскости карты/тумана/занятости (`FE02..FE35`), пул объектов (`FE3A..FE4A`), пул эффектов (`FE4F..FE65`), маршруты (`FE6A..FE7E`), блоки ИИ (`FE83..FE99`) и таблицы армий (`FE9E..FEBA`) байтами из записи `11h`.",
        "- **`LE:1 10E19` (`22344..22389`, догоняющие шаги):** вызывает только `10FDE`, `1E6C2`, `1E740(player, 1)` и `11087(800h)` (`42BB`, `96CD`, `D3E5`, `1E7EA`, `9BF9`). В `11087` (`22515..22531`) вызывается только тик (`AH = 1` внутри `42BB`), **`AH = 0` не вызывается**.",
        "- **Сравнение с портом:** [`scripts/SkirmishRevisit.cs`](../scripts/SkirmishRevisit.cs) (`Return` строки `59-66`, `CatchUp` строки `72-87`, `RunSteps` строки `105-111`) хранит живой объект схватки в памяти и прогоняет только шаги мира (`Tick`/`SingleStep`), поэтому `AH = 0` повторно тоже **не зовётся** — это **совпадает с оригиналом**.",
        "",
        f"## 2. Фикстура Unicorn ({len(fx['templates'])} шаблонов `ARMY__00..05`)",
        "",
        "Таблица показывает, что изменилось бы в записи объекта и какие службы `FS` позвал бы `AH = 0` (включая заборы, ворота, мосты, ямы/ловушки, магов, башни, замки, казармы, рабочих, зверей), если бы он был вызван повторно:",
        "",
        "| Армия:шаблон | Имя | Вход `WRK` | Зовётся при `11h`/`10E19`? | Изменил бы байты записи (`AH=0`) | Службы `FS` (`AH=0`) | Ошибка Unicorn |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for t in fx["templates"]:
        ch = ", ".join(f"`{x}`" for x in t["changed_bytes"][:8]) + (" …" if len(t["changed_bytes"]) > 8 else "") if t["changed_bytes"] else "нет"
        fs = ", ".join(f"`{x}`" for x in t["fs_calls"][:6]) + (" …" if len(t["fs_calls"]) > 6 else "") if t["fs_calls"] else "нет"
        err = t["error"] or "нет"
        lines.append(f"| `{t['army']}:{t['index']}` | {t['name']} | `{t['wrk_off_hex']}` | нет / нет | {ch} | {fs} | {err} |")
    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "1. Менять `SkirmishRevisit.cs` не нужно: по коду ни загрузка `11h` (`FC63`), ни догоняющие шаги `10E19` не зовут `AH = 0`. Вывод сделан чтением вызовов (`FC63` → `2D9E` → `36A2`, `2DF8`, `37F5`, `14771`, `3B23`, `420D`, `1E4F0`, `2480`), исполнением не доказан — задача G136.",
        "2. Единственная разница возврата на карту остаётся та, что найдена в G121 (`CatchUpWorld.System` — характер ИИ `1` для поселения отсутствующего игрока).",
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
        print(f"Wrote {FIXTURE_PATH} ({len(fx['templates'])} templates) and {DOC_PATH}")
        return 0
    if args.check:
        fx = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        assert len(fx["templates"]) >= 20
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(fx):
            print("ERROR: docs/revisit-scripts.md out of date", file=sys.stderr)
            return 1
        print(f"OK: revisit-scripts ({len(fx['templates'])} templates)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
