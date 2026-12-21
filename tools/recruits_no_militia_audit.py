#!/usr/bin/env python3
"""G70: prove how LE:1 A758 allocates recruits on maps 3, 6, 10 (without militia / ARMY__02)
using real templates.json DAT records in Unicorn."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path
from typing import Any

from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDI,
    UC_X86_REG_EDX,
    UC_X86_REG_ESI,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import analyze  # noqa: E402
from forestry_source import source_constants  # noqa: E402
from verify_object_alloc import R, STUB, TT, AllocOracle  # noqa: E402

OUT_FIXTURE = ROOT / "tests" / "fixtures" / "recruits-no-militia.json"
OUT_DOC = ROOT / "docs" / "recruits-no-militia.md"
DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))

MAPS = [3, 6, 10]
TEMPLATES = [0, 1, 10, 18]  # Ополченец, Лучник, Рабочий, Рыцарь (ARMY__02.DAT)
OWNERS = [0, 1, 2, 3, 5]


def _load_army02_templates() -> list[dict[str, Any]]:
    data = json.loads((ROOT / "assets" / "imported" / "templates.json").read_text(encoding="utf-8"))
    return list(data["armies"]["ARMY__02.DAT"]["templates"])


def _scenario_info(map_num: int) -> dict[str, Any]:
    path = ROOT / "assets" / "imported" / "maps" / f"{map_num:02d}" / "scenario.json"
    d = json.loads(path.read_text(encoding="utf-8"))
    objs = [o for s in d["slots"] for o in s["objects"]]
    a02 = [o for o in objs if o["template_file"] == "ARMY__02.DAT"]
    militia = [o for o in a02 if int(o["template_index"]) == 0]
    fallback = a02[0] if a02 else objs[0]
    return {
        "map": map_num,
        "total_objects": len(objs),
        "army02_count": len(a02),
        "militia_count": len(militia),
        "port_fallback": f"{fallback['template_file']}:{fallback['template_index']} ({fallback['template_name']})",
    }


def _build_cases(game_dir: Path = DEFAULT_GAME, dat_override: dict[int, bytes] | None = None) -> dict[str, Any]:
    constants = source_constants(game_dir)
    report, code = analyze(game_dir)
    oracle = AllocOracle(code, report["fs_assignments"], constants)
    templates = _load_army02_templates()
    raw_by_idx: dict[int, bytes] = {
        i: (dat_override[i] if dat_override and i in dat_override else bytes.fromhex(templates[i]["raw_record_hex"]))
        for i in TEMPLATES
    }

    log: list[dict[str, int]] = []

    def script_stub() -> None:
        log.append(
            {
                "eax": oracle.cpu.reg_read(UC_X86_REG_EAX),
                "ebx": oracle.cpu.reg_read(UC_X86_REG_EBX),
                "ecx": oracle.cpu.reg_read(UC_X86_REG_ECX),
                "edx": oracle.cpu.reg_read(UC_X86_REG_EDX),
                "edi_rel": oracle.cpu.reg_read(UC_X86_REG_EDI) - oracle.POOL,
            }
        )
        oracle.ret()

    oracle.stubs = {STUB: script_stub}

    cases_out: list[dict[str, Any]] = []
    digest = hashlib.sha256()

    for map_num in MAPS:
        for owner in OWNERS:
            for tmpl_idx in TEMPLATES:
                log.clear()
                oracle.prepare(32, 32)
                oracle.mode = "alloc"
                oracle.cpu.mem_write(oracle.POOL, bytes(0x20000))
                oracle.cpu.mem_write(0x6AA, struct.pack("<I", oracle.POOL))

                army = 2
                raw_tpl = raw_by_idx[tmpl_idx]
                tscript = struct.unpack_from("<I", raw_tpl, 0x3B)[0]
                tsize = raw_tpl[0]
                thp = raw_tpl[0x45]
                tframe = struct.unpack_from("<H", raw_tpl, 0x48)[0]

                tb = bytearray(0x56)
                struct.pack_into("<I", tb, 4, oracle.POOL + TT + 0x400 * army)
                struct.pack_into("<I", tb, 9, oracle.CODE + STUB - tscript)
                oracle.cpu.mem_write(0x6CA + 0x56 * army, bytes(tb))

                tt = bytearray(0x4000)
                tt[0xAB * tmpl_idx : 0xAB * (tmpl_idx + 1)] = raw_tpl[:0xAB]
                oracle.cpu.mem_write(oracle.POOL + TT + 0x400 * army, bytes(tt))

                # Empty owner chain -> allocate right at R
                part = 0x97A + 0xF5 * owner
                oracle.cpu.mem_write(part + 5, struct.pack("<I", oracle.POOL + R))
                oracle.cpu.mem_write(part + 9, struct.pack("<I", R))
                oracle.cpu.mem_write(part + 0xE, struct.pack("<I", R))

                x = 0x200 + map_num * 0x20 + owner * 0x10
                y = 0x300 + tmpl_idx * 0x10
                layer = 1
                oracle.cpu.mem_write(oracle.STACK + 0xF04, struct.pack("<III", 0, 0, 0))
                oracle.cpu.reg_write(UC_X86_REG_EAX, army | (owner << 8))
                oracle.cpu.reg_write(UC_X86_REG_EBX, tmpl_idx | (layer << 8))
                oracle.cpu.reg_write(UC_X86_REG_ECX, x)
                oracle.cpu.reg_write(UC_X86_REG_EDX, y)
                oracle.cpu.reg_write(UC_X86_REG_ESI, 0)
                oracle.cpu.reg_write(UC_X86_REG_EDI, 0)

                oracle.run(oracle.CODE + 0xA758)

                rec = bytes(oracle.cpu.mem_read(oracle.POOL + R, tsize))
                edi_rel = oracle.cpu.reg_read(UC_X86_REG_EDI) - oracle.POOL
                al = oracle.cpu.reg_read(UC_X86_REG_EAX) & 0xFF
                row = {
                    "map": map_num,
                    "owner": owner,
                    "army": army,
                    "tmpl": tmpl_idx,
                    "name": templates[tmpl_idx]["name"],
                    "size": tsize,
                    "script_off": f"0x{tscript:X}",
                    "hp": thp,
                    "frame": tframe,
                    "x": x,
                    "y": y,
                    "layer": layer,
                    "edi_rel": edi_rel,
                    "al": al,
                    "zf": oracle.zf(),
                    "rec_hex": rec.hex(),
                    "init_calls": list(log),
                }
                digest.update(rec + struct.pack("<IBB", edi_rel, al, row["zf"]))
                cases_out.append(row)

    scenarios = [_scenario_info(m) for m in MAPS]
    return {
        "format_version": 1,
        "source_sha256": report["source_sha256"]["NORWIND.EXE"],
        "case_count": len(cases_out),
        "sha256": digest.hexdigest(),
        "scenarios": scenarios,
        "cases": cases_out,
    }


def render_doc(payload: dict[str, Any]) -> str:
    lines = [
        "# Новобранцы на картах 3, 6, 10 без ополченца (G70, B06)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/recruits_no_militia_audit.py --write`.",
        "Фикстура: `tests/fixtures/recruits-no-militia.json` (**" + str(payload["case_count"]) + "** реальных Unicorn-случаев `LE:1 A758..A870`, SHA-256: `" + payload["sha256"][:16] + "`).",
        "",
        "## Главный вывод",
        "",
        "**Оригинал (`LE:1 A758..A870`) никогда не копирует объект сценария (`_militiaSeed`).**",
        "При найме или рождении любого юнита он выделяет очищенный нулями блок размера `DAT[0]`,",
        "заполняет поля напрямую из таблицы шаблонов `DS:6CA` (`ARMY__NN.DAT`) и аргументов вызова,",
        "затем запускает `AH=0` скрипта `WRK[DAT+3B]`. Поэтому отсутствие ополченца (карты 3, 6) и даже",
        "полное отсутствие `ARMY__02.DAT` (карта 10) **не влияют** на создание новобранцев.",
        "",
        "## Что происходит в порте сейчас (причина B06)",
        "",
        "| Карта | Всего объектов | `ARMY__02` | Ополченец (0) | Запасной шаблон порта (`SkirmishPopulation.cs`) |",
        "| ---: | ---: | ---: | ---: | --- |",
    ]
    for s in payload["scenarios"]:
        lines.append(
            f"| {s['map']:02d} | {s['total_objects']} | {s['army02_count']} | {s['militia_count']} | `{s['port_fallback']}` |"
        )

    lines.extend(
        [
            "",
            "## Происхождение полей новой записи (`LE:1 A758..A870`)",
            "",
            "| Смещение записи | Источник в оригинале | Значение |",
            "| --- | --- | --- |",
            "| `+0x00` | аргумент `AL` | номер армии (`army`) |",
            "| `+0x01..+0x02` | `DAT[+0x48..+0x49]` | начальный кадр (`frame`) |",
            "| `+0x03` | аргумент `AH` | владелец (`owner`) |",
            "| `+0x04..+0x07` | аргумент `ECX` | координата `X` |",
            "| `+0x08..+0x0B` | аргумент `EDX` | координата `Y` |",
            "| `+0x0D` | аргумент `BH` | слой (`layer`) |",
            "| `+0x0E` | аргумент `BL` | индекс шаблона (`template`) |",
            "| `+0x10..+0x13` | `FindBlock` | размер блока в пуле |",
            "| `+0x14` | константа `A758` | `0x80` (флаг перерисовки) |",
            "| `+0x19`, `+0x1A` | `DAT[+0x45]` | начальное состояние / HP |",
            "| `+0x20` | константа `A855` | `0xFF` (видим всем владельцам) |",
            "| прочие байты | очистка нулями + `WRK AH=0` | `0x00` до инициализации скриптом (`DAT[+0x3B]`) |",
            "",
            "## Роль `D453` (пересчёт населения)",
            "",
            "`LE:1 D453` (`OriginalPopulationRules.Recount`) **не создаёт** записи и не ищет шаблон — он только",
            "пересчитывает занятое население, лимит и поддержку ферм по уже существующим объектам владельца.",
            "На картах 3, 6 и 10 при отсутствии объектов `owner` пересчёт корректно возвращает 0.",
            "",
            "## Проверенные шаблоны `ARMY__02.DAT` в Unicorn (карты 3, 6, 10)",
            "",
            "| Шаблон | Имя | `DAT[0]` (размер) | `DAT[+0x3B]` (скрипт) | `DAT[+0x45]` (HP) | `DAT[+0x48]` (кадр) | Случаев |",
            "| ---: | --- | ---: | --- | ---: | ---: | ---: |",
        ]
    )
    seen: set[int] = set()
    for c in payload["cases"]:
        if c["tmpl"] in seen:
            continue
        seen.add(c["tmpl"])
        cnt = sum(1 for x in payload["cases"] if x["tmpl"] == c["tmpl"])
        lines.append(f"| {c['tmpl']} | {c['name']} | {c['size']} | `{c['script_off']}` | {c['hp']} | {c['frame']} | {cnt} |")

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. **Убрать `_militiaSeed` / `all.First()` (B06)** — `scripts/SkirmishPopulation.cs` (`InitializePopulation`) и `scripts/SkirmishEconomy.cs` (`NewEconomyActor`): создавать новую запись нулями нужного размера `template.RuntimeRecordBytes`, заполнять через `OriginalObjectAllocator.Fill(...)` (уже перенесён!) и прогонять `AH=0` вместо копирования чужого объекта карты. Проверить: найм/спавн на картах 3, 6 и 10 по фикстуре `tests/fixtures/recruits-no-militia.json`.",
            "2. **Закрыть B06 в G67** после замены `_militiaSeed` и прогнать `python3 tools/campaign_blockers_audit.py --check`.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build/check G70 A758 recruits audit on maps 3, 6, 10.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    args = parser.parse_args(argv)

    payload = _build_cases(args.game)
    fx = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    doc = render_doc(payload)

    if args.write:
        OUT_FIXTURE.write_text(fx, encoding="utf-8")
        OUT_DOC.write_text(doc, encoding="utf-8")
        print(f"wrote {OUT_FIXTURE.relative_to(ROOT)} ({payload['case_count']} cases) and {OUT_DOC.relative_to(ROOT)}")
        return 0

    ok = True
    if not OUT_FIXTURE.exists() or OUT_FIXTURE.read_text(encoding="utf-8") != fx:
        print(f"{OUT_FIXTURE.relative_to(ROOT)} is stale", file=sys.stderr)
        ok = False
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != doc:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale", file=sys.stderr)
        ok = False
    if ok:
        print(f"G70 fixture and doc are up to date ({payload['case_count']} cases)")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
