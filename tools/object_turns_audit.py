#!/usr/bin/env python3
"""G93: audit AH=1 (and AH=0,2,4,8) script wiring for every template across all 12 maps."""

from __future__ import annotations

import os
import argparse
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DOC = ROOT / "docs" / "object-turns.md"
GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
DISASM = Path(os.environ.get("NORTHWIND_DISASM", "/tmp/disasm"))   # the listings of tools/dump_disassembly.py

SCEN_FILES = [
    (1, ROOT / "assets" / "imported" / "scenario.json"),
    *[(n, ROOT / "assets" / "imported" / "maps" / f"{n:02d}" / "scenario.json") for n in (2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22)],
]

# Explicit mapping from (army_file, template_index) -> (dispatch_path, cs_file, required_needle_for_ah1, ah_notes)
# Derived from Skirmish.WalkPool / UpdateObject / StepScenery / StepBuilding / StepMage / UpdateUnit.
PORT_DISPATCH: dict[tuple[str, int], tuple[str, str, str]] = {
    # ARMY__00 (items / traps / exit / phantom jug)
    ("ARMY__00.DAT", 15): ("предмет на земле: `InitializeStoryObjects` → `StepGroundItem` → `OriginalObjectScripts.GroundItem`", "scripts/SkirmishGroundItems.cs", "OriginalObjectScripts.GroundItem(_groundItemWorld, item.Record, 1"),
    ("ARMY__00.DAT", 24): ("`StepScenery` → `RunRockfall` → `Exit`", "scripts/SkirmishRockfall.cs", "OriginalObjectScripts.Exit(world, record, ah)"),
    ("ARMY__00.DAT", 28): ("предмет на земле: `InitializeStoryObjects` → `StepGroundItem` → `OriginalObjectScripts.GroundItem`", "scripts/SkirmishGroundItems.cs", "OriginalObjectScripts.GroundItem(_groundItemWorld, item.Record, 1"),
    ("ARMY__00.DAT", 29): ("`StepScenery` → `StepCaptive` → `Captive`", "scripts/SkirmishCaptives.cs", "OriginalObjectScripts."),
    # ARMY__01 (horde units, buildings, captives)
    ("ARMY__01.DAT", 1): ("`UpdateUnit` (скрипт юнита / 8227)", "scripts/SkirmishActionWorld.cs", "OriginalBrainUpdate"),
    ("ARMY__01.DAT", 2): ("`UpdateUnit` (скрипт юнита / 8227)", "scripts/SkirmishActionWorld.cs", "OriginalBrainUpdate"),
    ("ARMY__01.DAT", 3): ("`StepBuilding` → `StepBuildingScript` (`OriginalBuildingScripts`)", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__01.DAT", 4): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__01.DAT", 6): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__01.DAT", 7): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__01.DAT", 8): ("`StepBuilding` → `StepLineScript` → `Fence`", "scripts/SkirmishBuildingScripts.cs", "OriginalObjectScripts.Fence("),
    ("ARMY__01.DAT", 9): ("`StepBuilding` → `StepLineScript` → `Fence`", "scripts/SkirmishBuildingScripts.cs", "OriginalObjectScripts.Fence("),
    ("ARMY__01.DAT", 10): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__01.DAT", 12): ("`UpdateUnit` (скрипт юнита / 8227)", "scripts/SkirmishActionWorld.cs", "OriginalBrainUpdate"),
    ("ARMY__01.DAT", 13): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__01.DAT", 15): ("`UpdateUnit` (рабочий орды A77)", "scripts/SkirmishActionWorld.cs", "OriginalBrainUpdate"),
    ("ARMY__01.DAT", 18): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__01.DAT", 20): ("`StepScenery` → `StepCaptive`", "scripts/SkirmishCaptives.cs", "OriginalObjectScripts."),
    ("ARMY__01.DAT", 21): ("`StepScenery` → `StepCaptive`", "scripts/SkirmishCaptives.cs", "OriginalObjectScripts."),
    # ARMY__02 (principality units & buildings)
    ("ARMY__02.DAT", 1): ("`UpdateUnit` (8227)", "scripts/SkirmishActionWorld.cs", "OriginalBrainUpdate"),
    ("ARMY__02.DAT", 2): ("`StepBuilding` → `StepBuildingScript` (замок 0FE)", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__02.DAT", 3): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__02.DAT", 4): ("`StepBuilding` → `StepBuildingScript` (лесопилка 354)", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__02.DAT", 5): ("`StepBuilding` → `StepLineScript` → `Fence`", "scripts/SkirmishBuildingScripts.cs", "OriginalObjectScripts.Fence("),
    ("ARMY__02.DAT", 6): ("`StepBuilding` → `StepBuildingScript` (шахта 524)", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__02.DAT", 7): ("`StepBuilding` → `StepLineScript` → `Fence`", "scripts/SkirmishBuildingScripts.cs", "OriginalObjectScripts.Fence("),
    ("ARMY__02.DAT", 9): ("`UpdateUnit` (рабочий 756/7F5)", "scripts/SkirmishActionWorld.cs", "OriginalBrainUpdate"),
    ("ARMY__02.DAT", 10): ("`UpdateUnit` (носильщик 7F5)", "scripts/SkirmishActionWorld.cs", "OriginalBrainUpdate"),
    ("ARMY__02.DAT", 12): ("`StepBuilding` → `StepBuildingScript` (лаборатория ACE)", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__02.DAT", 13): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__02.DAT", 14): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__02.DAT", 15): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__02.DAT", 16): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__02.DAT", 20): ("`UpdateUnit` (предводитель 10F1)", "scripts/SkirmishActionWorld.cs", "OriginalBrainUpdate"),
    ("ARMY__02.DAT", 21): ("`UpdateUnit` (юнит 11B4)", "scripts/SkirmishActionWorld.cs", "OriginalBrainUpdate"),
    ("ARMY__02.DAT", 22): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__02.DAT", 23): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__02.DAT", 24): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    ("ARMY__02.DAT", 26): ("`StepBuilding` → `StepBuildingScript`", "scripts/SkirmishBuildingScripts.cs", "StepBuildingScript("),
    # ARMY__03 (story objects, traps, mages, manuscripts, containers, birds)
    ("ARMY__03.DAT", 2): ("`StepScenery` → `RunRockfall` → `Rockfall`", "scripts/SkirmishRockfall.cs", "OriginalObjectScripts.Rockfall(world, record, ah)"),
    ("ARMY__03.DAT", 3): ("`StepMage` (фантом Олега 212)", "scripts/SkirmishRufin.cs", "internal void StepMage("),
    ("ARMY__03.DAT", 4): ("`StepScenery` → `RunRockfall` → `Face`", "scripts/SkirmishRockfall.cs", "OriginalObjectScripts.Face(world, record, ah)"),
    ("ARMY__03.DAT", 5): ("`StepScenery` → `RunRockfall` → `Wall`", "scripts/SkirmishRockfall.cs", "OriginalObjectScripts.Wall(world, record, ah)"),
    ("ARMY__03.DAT", 7): ("`StepScenery` → `RunRockfall` → `Tree`", "scripts/SkirmishRockfall.cs", "OriginalObjectScripts.Tree(world, record, ah)"),
    ("ARMY__03.DAT", 8): ("`UpdateUnit` → `BirdHandlers` (`IsRaven`)", "scripts/SkirmishBirds.cs", "BirdHandlers"),
    ("ARMY__03.DAT", 9): ("`StepScenery` → `StepContainer`", "scripts/SkirmishContainers.cs", "private void StepContainer("),
    ("ARMY__03.DAT", 10): ("`StepScenery` → `StepContainer`", "scripts/SkirmishContainers.cs", "private void StepContainer("),
    ("ARMY__03.DAT", 11): ("`StepScenery` → `StepContainer`", "scripts/SkirmishContainers.cs", "private void StepContainer("),
    ("ARMY__03.DAT", 12): ("`StepScenery` → `StepPit`", "scripts/SkirmishPits.cs", "private void StepPit("),
    ("ARMY__03.DAT", 24): ("`StepScenery` → `StepManuscript` → `Manuscript(..., 1, ...)`", "scripts/SkirmishGroundItems.cs", "OriginalObjectScripts.Manuscript(_groundItemWorld, page.Record, 1"),
    ("ARMY__03.DAT", 25): ("`StepScenery` → `StepManuscript` → `Manuscript(..., 1, ...)`", "scripts/SkirmishGroundItems.cs", "OriginalObjectScripts.Manuscript(_groundItemWorld, page.Record, 1"),
    ("ARMY__03.DAT", 26): ("`StepScenery` → `StepManuscript` → `Manuscript(..., 1, ...)`", "scripts/SkirmishGroundItems.cs", "OriginalObjectScripts.Manuscript(_groundItemWorld, page.Record, 1"),
    ("ARMY__03.DAT", 27): ("`StepScenery` → `RunRockfall` → `Dragon`", "scripts/SkirmishRockfall.cs", "OriginalObjectScripts.Dragon(world, record, ah)"),
    ("ARMY__03.DAT", 28): ("`SkirmishBirds` (генератор птиц 29F1)", "scripts/SkirmishBirds.cs", "AddGenerator("),
    ("ARMY__03.DAT", 29): ("`StepScenery` → `RunRockfall` → `Chest`", "scripts/SkirmishRockfall.cs", "OriginalObjectScripts.Chest(world, record, ah)"),
    ("ARMY__03.DAT", 30): ("`StepScenery` → `StepContainer`", "scripts/SkirmishContainers.cs", "private void StepContainer("),
    ("ARMY__03.DAT", 31): ("`StepScenery` → `StepPit` (или ловушка)", "scripts/SkirmishPits.cs", "private void StepPit("),
    ("ARMY__03.DAT", 33): ("`StepScenery` → `StepContainer` (`JugPhantom`)", "scripts/SkirmishContainers.cs", "JugPhantom"),
    ("ARMY__03.DAT", 34): ("`StepScenery` → `RunRockfall` → `Talking`", "scripts/SkirmishRockfall.cs", "OriginalObjectScripts.Talking(world, record, ah)"),
    # ARMY__05 (fauna & generators)
    ("ARMY__05.DAT", 1): ("`SkirmishBirds` (`AddGenerator`, генератор зверей 70)", "scripts/SkirmishBirds.cs", "AddGenerator(obj, false)"),
    ("ARMY__05.DAT", 2): ("`UpdateUnit` (`InitializeFauna`)", "scripts/SkirmishFauna.cs", "InitializeFauna"),
    ("ARMY__05.DAT", 3): ("`UpdateUnit` (`InitializeFauna`)", "scripts/SkirmishFauna.cs", "InitializeFauna"),
    ("ARMY__05.DAT", 4): ("`UpdateUnit` (`InitializeFauna`)", "scripts/SkirmishFauna.cs", "InitializeFauna"),
}
for _m in range(13, 22):
    PORT_DISPATCH[("ARMY__03.DAT", _m)] = ("`StepMage` (маг/отшельник)", "scripts/SkirmishRufin.cs", "internal void StepMage(")
PORT_DISPATCH[("ARMY__00.DAT", 0)] = ("`SkirmishHorde` (лагерь орды)", "scripts/SkirmishHorde.cs", "Camp")


def _collect_templates() -> dict[tuple[str, int], list[int]]:
    tpls: dict[tuple[str, int], set[int]] = {}
    for m, sf in SCEN_FILES:
        d = json.loads(sf.read_text(encoding="utf-8"))
        for s in d["slots"]:
            for o in s["objects"]:
                tpls.setdefault((o["template_file"], int(o["template_index"])), set()).add(m)
    return {k: sorted(v) for k, v in sorted(tpls.items())}


def _wrk_ah_modes(tf: str, script_off: int) -> list[int]:
    if script_off == 0:
        return []
    asm_path = DISASM / tf.replace(".DAT", ".WRK.asm")
    if not asm_path.exists():
        return [1]
    lines = asm_path.read_text(encoding="utf-8").splitlines()
    # Scan up to 90 instructions starting at script_off for ah dispatch checks
    found: set[int] = set()
    started = False
    count = 0
    for l in lines:
        s = l.strip()
        if not s or s.startswith(";"):
            continue
        tok = s.split()[0]
        try:
            a = int(tok, 16)
        except ValueError:
            continue
        if a == script_off:
            started = True
        if not started:
            continue
        count += 1
        if count > 45:
            break
        if "test ah, ah" in s:
            found.add(0)
        m = re.search(r"cmp ah,\s*(?:0x)?([0-9a-f]+)", s)
        if m:
            v = int(m.group(1), 16)
            if v in (0, 1, 2, 4, 8):
                found.add(v)
    return sorted(found)


def audit(sources: dict[str, str] | None = None) -> list[dict[str, Any]]:
    tpls = _collect_templates()
    cache: dict[str, str] = {}

    def read_cs(rel: str) -> str:
        if sources is not None and rel in sources:
            return sources[rel]
        if rel not in cache:
            p = ROOT / rel
            cache[rel] = p.read_text(encoding="utf-8") if p.exists() else ""
        return cache[rel]

    rows: list[dict[str, Any]] = []
    for (tf, ti), maps in tpls.items():
        dat = (GAME / tf).read_bytes()[2:] if (GAME / tf).exists() else b""
        scr = struct.unpack_from("<I", dat, ti * 0xAB + 0x3B)[0] if len(dat) >= (ti + 1) * 0xAB else 0
        modes = _wrk_ah_modes(tf, scr)
        has_ah1 = 1 in modes
        if scr == 0:
            status = "без скрипта"
            path_desc = "нет (`WRK = 0`)"
        elif (tf, ti) in PORT_DISPATCH:
            path_desc, rel_cs, needle = PORT_DISPATCH[(tf, ti)]
            ok = needle in read_cs(rel_cs)
            status = "подключён" if ok else "ХОДА НЕТ"
        else:
            path_desc = "не найден в таблице `WalkPool`"
            status = "ХОДА НЕТ" if has_ah1 else "нет AH=1 в прологе"
        rows.append(
            {
                "tf": tf,
                "ti": ti,
                "script": f"{scr:X}" if scr else "0",
                "maps": maps,
                "modes": modes,
                "has_ah1": has_ah1,
                "path": path_desc,
                "status": status,
            }
        )
    return rows


def render_report(sources: dict[str, str] | None = None) -> str:
    rows = audit(sources)
    missing = [r for r in rows if r["status"] == "ХОДА НЕТ"]
    connected = [r for r in rows if r["status"] == "подключён"]
    no_script = [r for r in rows if r["status"] == "без скрипта"]

    lines = [
        "# У каких объектов карт есть ход `AH = 1` (G93)",
        "",
        "Отчёт сгенерирован командой `python3 tools/object_turns_audit.py --write`.",
        f"Проверены все **{len(rows)}** уникальных пар `(армия, шаблон)` из сценариев 12 карт:",
        f"- подключён ход в `Skirmish.WalkPool`: **{len(connected)}**",
        f"- без скрипта (`WRK = 0`): **{len(no_script)}**",
        f"- **ХОДА НЕТ / не подключён:** **{len(missing)}**",
        "",
        "## Список «хода нет» / не найден вызов",
        "",
    ]
    if missing:
        for r in missing:
            lines.append(f"- **`{r['tf']}:{r['ti']}`** (`WRK {r['script']}`, карты `{r['maps']}`): {r['path']}.")
    else:
        lines.append("- Все шаблоны со скриптом `AH = 1` на 12 картах имеют путь вызова от `Skirmish.WalkPool`.")

    lines.extend(
        [
            "",
            "## Отдельно: запросы `AH = 0, 2, 4, 8`",
            "",
            "| `AH` | Кто зовёт в оригинале | Кто зовёт в порте |",
            "| :---: | --- | --- |",
            "| `0` | Создание объекта (`A758` / `2627` / `9727`) | `StartBuildingScripts` (`SkirmishBuildingScripts.cs`), `ArrivalInit` (`SkirmishCampaign.cs`), `OriginalEffectPool.Create` (`SkirmishEffects.cs`), `CampInit` (`SkirmishHorde.cs`) |",
            "| `1` | Обход `42BB` (каждый объект в пуле) | `Skirmish.WalkPool` → `UpdateObject` → `StepScenery` / `StepBuilding` / `StepMage` / `UpdateUnit` |",
            "| `2` | Запрос действия / взаимодействия (шахта, кузница, предметы) | `StepBuildingScript` (шахта/продюсер), `OriginalItemRules` (`1243A`) |",
            "| `4` | Вход / событие здания (`CB21` / `CAEE`) | `SkirmishBuildingScripts.cs` / `OriginalBuildingScripts` |",
            "| `8` | Осмотр / подбор объекта юнитом (`12406`, `902F`) | `SkirmishActionWorld.cs` (`case 0x12406`), `SkirmishContainers.cs`, `SkirmishGroundItems.cs` (`#1000`) |",
            "",
            "## Полная таблица шаблонов 12 карт",
            "",
            "| Файл | Шаблон | `WRK` | `AH` в прологе | Карты | Путь от `WalkPool` | Статус |",
            "| --- | ---: | :---: | :---: | --- | --- | --- |",
        ]
    )
    for r in rows:
        ah_str = ",".join(str(x) for x in r["modes"]) if r["modes"] else "—"
        lines.append(
            f"| `{r['tf']}` | {r['ti']} | `{r['script']}` | `{ah_str}` | `{r['maps']}` | {r['path']} | **{r['status']}** |"
        )

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. Проверить позиции из раздела «хода нет» (если непустой); при каждом новом объекте сценария запускать `python3 tools/object_turns_audit.py --check` и `tests/test_object_turns.py`.",
            "2. Для `ARMY__00.DAT:15` (Болезнь) и `ARMY__00.DAT:28` (Шар прозрения) держать в силе проверки `B07` — убедиться, что `StepScenery` вызывает их `AH = 1` в сцене, а не только в unit-тесте.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G93: audit AH=1 turns for all 12 maps.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    rendered = render_report()
    if args.write:
        OUT_DOC.write_text(rendered, encoding="utf-8")
        print(f"wrote {OUT_DOC.relative_to(ROOT)} ({len(rendered)} chars)")
        return 0
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != rendered:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale", file=sys.stderr)
        return 1
    print("G93 docs/object-turns.md is up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
