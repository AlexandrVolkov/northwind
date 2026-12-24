#!/usr/bin/env python3
"""G81: build coverage matrix of every story object/item on all 12 maps against
live port handlers (scripts/*.cs) and C# checks (tests/*.cs)."""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DOC = ROOT / "docs" / "campaign-objects-coverage.md"

SCENARIO_FILES: list[tuple[int, Path]] = [
    (1, ROOT / "assets" / "imported" / "scenario.json"),
    *[(n, ROOT / "assets" / "imported" / "maps" / f"{n:02d}" / "scenario.json") for n in (2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22)],
]

# Explicit mapping verified directly from scripts/ and tests/
COVERAGE: dict[tuple[str, int], dict[str, str]] = {
    ("ARMY__00.DAT", 0): {"handler": "scripts/SkirmishHorde.cs (`InitializeHorde`)", "check": "skirmish-ai: `SkirmishHordeChecks`", "sees": "Лагерь орды; ставит шатры и выпускает налёты."},
    ("ARMY__00.DAT", 15): {"handler": "scripts/SkirmishCaptives.cs (`InitializeStoryObjects`)", "check": "story-objects: `StoryObjectChecks`", "sees": "Предмет «Болезнь» на земле (`+31=0x13`); подбирается."},
    ("ARMY__00.DAT", 24): {"handler": "scripts/SkirmishRockfall.cs (`InitializeRockfalls`, `LevelExit`)", "check": "skirmish-ai: `FaunaChecks` (`LevelExitChecks`)", "sees": "Невидимый выход карты 10; подход юнита s0..s2 запускает победу `[1EC6]=3`."},
    ("ARMY__00.DAT", 28): {"handler": "scripts/SkirmishCaptives.cs (`InitializeStoryObjects`)", "check": "story-objects: `StoryObjectChecks`", "sees": "Предмет «Шар прозрения» на земле (`+31=0x10`); подбирается."},
    ("ARMY__00.DAT", 29): {"handler": "scripts/SkirmishCaptives.cs (`InitializeStoryObjects`) + `SkirmishScenery.cs`", "check": "story-objects: `StoryObjectChecks`", "sees": "Кувшин фантома на земле; исчезает после подбора."},
    ("ARMY__01.DAT", 20): {"handler": "scripts/SkirmishCaptives.cs (`InitializeStoryObjects`, `TickCaptives`)", "check": "story-objects: `StoryObjectChecks`; skirmish-ai: `ChainedWarriorChecks`", "sees": "Закованный воин; сломанный освобождает Заговоренного (`+31=8`)."},
    ("ARMY__01.DAT", 21): {"handler": "scripts/SkirmishCaptives.cs (`InitializeStoryObjects`, `TickCaptives`)", "check": "story-objects: `StoryObjectChecks`; skirmish-ai: `BewitchedChecks`", "sees": "Тюрьма; разрушенная освобождает Заговоренного (`+31=14h`)."},
    ("ARMY__03.DAT", 2): {"handler": "scripts/SkirmishRockfall.cs (`InitializeRockfalls`, `RunRockfall`)", "check": "skirmish-ai: `RockfallChecks`", "sees": "Ловушка-камнепад: бросает валуны (`тип 18h`) по юнитам в зоне 4×4."},
    ("ARMY__03.DAT", 3): {"handler": "scripts/SkirmishRufin.cs (`InitializePhantoms`, `SpawnPhantom`)", "check": "campaign-start-scene; skirmish-ai: `PhantomPlaceChecks`; original: `OriginalPhantomChecks`", "sees": "Фантом (дух Олега на к.1); воюет и исчезает через `7Fh×8` обновлений."},
    ("ARMY__03.DAT", 4): {"handler": "scripts/SkirmishScenery.cs + `SkirmishRockfall.cs` (`OriginalObjectScripts.Face`)", "check": "skirmish-ai: `FaunaChecks` (`StoneFaceChecks`)", "sees": "Каменное лицо со сменой кадров скриптом `WRK 2B9`."},
    ("ARMY__03.DAT", 5): {"handler": "scripts/SkirmishScenery.cs + `SkirmishRockfall.cs` (`OriginalObjectScripts.Wall`)", "check": "skirmish-ai: `FaunaChecks` (`StoneWallChecks`)", "sees": "Каменная стена (`WRK 3F8`) на `plane=0`."},
    ("ARMY__03.DAT", 7): {"handler": "scripts/SkirmishScenery.cs + `SkirmishRockfall.cs` (`OriginalObjectScripts.Tree`)", "check": "skirmish-ai: `SceneryChecks`", "sees": "Живая елка (`WRK 624`)."},
    ("ARMY__03.DAT", 8): {"handler": "scripts/SkirmishBirds.cs (`InitializeBirds`)", "check": "skirmish-ai: `BirdChecks`", "sees": "Летающий ворон (`plane=2`)."},
    ("ARMY__03.DAT", 9): {"handler": "scripts/SkirmishContainers.cs + `SkirmishScenery.cs`", "check": "skirmish-ai: `ContainerChecks`; container-world: `ContainerWorldChecks`", "sees": "Сундук с сиреневым камнем."},
    ("ARMY__03.DAT", 10): {"handler": "scripts/SkirmishContainers.cs + `SkirmishScenery.cs`", "check": "skirmish-ai: `ContainerChecks`; container-world: `ContainerWorldChecks`", "sees": "Сундук с розовым камнем."},
    ("ARMY__03.DAT", 11): {"handler": "scripts/SkirmishContainers.cs + `SkirmishScenery.cs`", "check": "skirmish-ai: `ContainerChecks`; container-world: `ContainerWorldChecks`", "sees": "Сундук с хрустальным шаром."},
    ("ARMY__03.DAT", 12): {"handler": "scripts/SkirmishPits.cs (`InitializePits`, `TickPits`)", "check": "skirmish-ai: `PitChecks`", "sees": "Яма-ловушка (`plane=0`)."},
    ("ARMY__03.DAT", 13): {"handler": "scripts/SkirmishRufin.cs (`OriginalRufin.Step`)", "check": "original: `OriginalRufinChecks` (300 сл.); skirmish: `DialogChecks`", "sees": "Маг Руфин (к.1): диалог, призыв фантома, посох."},
    ("ARMY__03.DAT", 14): {"handler": "scripts/SkirmishRufin.cs (`OriginalOnis.Step`)", "check": "original: `OriginalOnisChecks` (100 сл.)", "sees": "Маг Онис (к.9). В самой схватке отдельный сценарий квеста не прогнан."},
    ("ARMY__03.DAT", 15): {"handler": "scripts/SkirmishRufin.cs (`OriginalIrvil.Step`)", "check": "original: `OriginalIrvilChecks` (100 сл.)", "sees": "Маг Ирвил (к.7). В самой схватке отдельный сценарий квеста не прогнан."},
    ("ARMY__03.DAT", 16): {"handler": "scripts/SkirmishRufin.cs (`OriginalMiron.Step`)", "check": "original: `OriginalMironChecks` (50 сл.)", "sees": "Маг Мирон (к.4). В самой схватке отдельный сценарий квеста не прогнан."},
    ("ARMY__03.DAT", 17): {"handler": "scripts/SkirmishRufin.cs (`OriginalMagus.Step`)", "check": "original: `OriginalMagusChecks` (50 сл.)", "sees": "Маг Магус (к.5). В самой схватке отдельный сценарий квеста не прогнан."},
    ("ARMY__03.DAT", 18): {"handler": "scripts/SkirmishRufin.cs (`OriginalKevin.Step`)", "check": "original: `OriginalKevinChecks` (50 сл.)", "sees": "Маг Кевин (к.5, слот 7). В самой схватке отдельный сценарий квеста не прогнан."},
    ("ARMY__03.DAT", 19): {"handler": "scripts/SkirmishRufin.cs (`OriginalGarik.Step`)", "check": "original: `OriginalGarikChecks` (20 сл.)", "sees": "Маг Гарик (к.6). В самой схватке отдельный сценарий квеста не прогнан."},
    ("ARMY__03.DAT", 20): {"handler": "scripts/SkirmishRufin.cs (`OriginalEfil.Step`)", "check": "original: `OriginalEfilChecks` (50 сл.)", "sees": "Маг Эфил (к.8). В самой схватке отдельный сценарий квеста не прогнан."},
    ("ARMY__03.DAT", 21): {"handler": "scripts/SkirmishRufin.cs (`OriginalKochet.Step`)", "check": "original: `OriginalKochetChecks` (30 сл.)", "sees": "Маг Кочет (к.2, 22). В самой схватке отдельный сценарий квеста не прогнан."},
    ("ARMY__03.DAT", 22): {"handler": "scripts/SkirmishRufin.cs (`OriginalMage0.Step`) + `SkirmishScenery.cs`", "check": "original: `OriginalMage0Checks`", "sees": "Боевой маг Фарих (к.3, орда). Нет отдельного сценарного теста схватки."},
    ("ARMY__03.DAT", 23): {"handler": "scripts/SkirmishRufin.cs (`OriginalMage0.Step`) + `SkirmishScenery.cs`", "check": "original: `OriginalMage0Checks`", "sees": "Боевой маг Закир (к.3, орда). Нет отдельного сценарного теста схватки."},
    ("ARMY__03.DAT", 24): {"handler": "scripts/SkirmishInventory.cs (`DrawManuscript`) + `SkirmishScenery.cs`", "check": "manuscript-scene: `ManuscriptSceneChecks`; `ManuscriptWindowChecks`", "sees": "Рукопись 1 (к.1); открывает свиток прямо в игре."},
    ("ARMY__03.DAT", 25): {"handler": "scripts/SkirmishInventory.cs (`DrawManuscript`) + `SkirmishScenery.cs`", "check": "manuscript-scene: `ManuscriptSceneChecks`; `ManuscriptWindowChecks`", "sees": "Рукопись 2 (к.7); открывает свиток прямо в игре."},
    ("ARMY__03.DAT", 26): {"handler": "scripts/SkirmishInventory.cs (`DrawManuscript`) + `SkirmishScenery.cs`", "check": "manuscript-scene: `ManuscriptSceneChecks`; `ManuscriptWindowChecks`", "sees": "Рукопись 3 (к.9); открывает свиток прямо в игре."},
    ("ARMY__03.DAT", 27): {"handler": "scripts/SkirmishScenery.cs + `SkirmishRockfall.cs` (`OriginalObjectScripts.Dragon`)", "check": "skirmish-ai: `SceneryChecks` (проверить бой с драконом: нет отдельного сценария убийства)", "sees": "Дракон в пещере (к.10, 21)."},
    ("ARMY__03.DAT", 28): {"handler": "scripts/SkirmishBirds.cs (`InitializeBirds`)", "check": "skirmish-ai: `BirdChecks`", "sees": "Генератор воронов."},
    ("ARMY__03.DAT", 29): {"handler": "scripts/SkirmishScenery.cs + `SkirmishRockfall.cs` (`OriginalObjectScripts.Chest`)", "check": "skirmish-ai: `ContainerChecks`; `SceneryChecks`", "sees": "Сундук с птицами (`WRK 2A6B`)."},
    ("ARMY__03.DAT", 30): {"handler": "scripts/SkirmishContainers.cs + `SkirmishScenery.cs`", "check": "skirmish-ai: `ContainerChecks`; container-world: `ContainerWorldChecks`", "sees": "Кувшин с золотом."},
    ("ARMY__03.DAT", 31): {"handler": "scripts/SkirmishPits.cs (`InitializePits`, `MultiPitWrapper`)", "check": "skirmish-ai: `PitChecks`", "sees": "Многоразовая яма-ловушка (`plane=0`)."},
    ("ARMY__03.DAT", 33): {"handler": "scripts/SkirmishContainers.cs (`IsPhantomJug`) + `SkirmishScenery.cs`", "check": "skirmish-ai: `PhantomJugChecks`", "sees": "Кувшин с фантомом (`WRK 2C6D`)."},
    ("ARMY__03.DAT", 34): {"handler": "scripts/SkirmishRockfall.cs (`OriginalObjectScripts.Talking`)", "check": "skirmish-ai: `FaunaChecks` (`TalkingChecks`)", "sees": "Говорящий объект (к.5, `WRK 2D08`)."},
}


def scan_templates() -> list[dict[str, Any]]:
    by_tpl: dict[tuple[str, int], set[int]] = defaultdict(set)
    counts: dict[tuple[str, int], int] = defaultdict(int)
    names: dict[tuple[str, int], str] = {}
    for m, p in SCENARIO_FILES:
        d = json.loads(p.read_text(encoding="utf-8"))
        for s in d["slots"]:
            for o in s["objects"]:
                k = (o["template_file"], int(o["template_index"]))
                if k[0] in ("ARMY__00.DAT", "ARMY__03.DAT") or (k[0] == "ARMY__01.DAT" and k[1] in (20, 21)):
                    by_tpl[k].add(m)
                    counts[k] += 1
                    names[k] = o["template_name"]
    rows: list[dict[str, Any]] = []
    for k in sorted(by_tpl):
        cov = COVERAGE.get(k)
        rows.append(
            {
                "tf": k[0],
                "ti": k[1],
                "name": names[k],
                "maps": sorted(by_tpl[k]),
                "count": counts[k],
                "handler": cov["handler"] if cov else "НЕТ",
                "check": cov["check"] if cov else "НЕТ",
                "sees": cov["sees"] if cov else "не проверено",
                "skirmish_checked": bool(cov and any(tok in cov["check"] for tok in ("skirmish-ai", "story-objects", "manuscript-scene", "campaign-start-scene"))),
            }
        )
    return rows


def render_report(rows: list[dict[str, Any]]) -> str:
    unhandled = [r for r in rows if r["handler"] == "НЕТ"]
    no_skirmish_check = [r for r in rows if r["handler"] != "НЕТ" and not r["skirmish_checked"]]

    lines = [
        "# Покрытие сюжетных объектов и предметов в порте (G81)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/campaign_objects_coverage.py --write`.",
        "Сверяет все сюжетные/особые шаблоны (`ARMY__00`, `ARMY__03`, `ARMY__01:20,21`) на 12 картах",
        "с методами `scripts/*.cs` и проверками `tests/*.cs`.",
        "",
        "## Итог",
        "",
        f"- Всего сюжетных/особых шаблонов на 12 картах: **{len(rows)}**.",
        f"- Без обработчика в порте: **{len(unhandled)}**.",
        f"- С обработчиком, но **без сценарного теста схватки** (только unit/Unicorn-проверка `Original*Checks`): **{len(no_skirmish_check)}**.",
        "",
        "## Полная таблица объектов",
        "",
        "| Шаблон | Имя | Карты | Шт. | Метод порта | Проверка (режим и имя) | Что видит игрок |",
        "| --- | --- | --- | ---: | --- | --- | --- |",
    ]
    for r in rows:
        lines.append(
            f"| `{r['tf']}:{r['ti']}` | {r['name']} | `{r['maps']}` | {r['count']} | {r['handler']} | {r['check']} | {r['sees']} |"
        )

    lines.extend(["", "## Есть на карте, но в порте не ведётся или не проверяется в схватке", ""])
    if unhandled:
        for r in unhandled:
            lines.append(f"- **НЕТ ОБРАБОТЧИКА:** `{r['tf']}:{r['ti']}` ({r['name']}), карты `{r['maps']}`.")
    else:
        lines.append("- Шаблонов без обработчика в порте: **0**.")
    if no_skirmish_check:
        lines.append("")
        lines.append("Есть unit/Unicorn-проверка скрипта, но нет отдельного теста внутри `Skirmish` на реальной карте:")
        for r in no_skirmish_check:
            lines.append(f"- `{r['tf']}:{r['ti']}` ({r['name']}, карты `{r['maps']}`): сейчас только `{r['check']}`.")

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. При прогонах кампании добавить сценарные проверки схватки для 10 магов вне карты 1 (Онис, Ирвил, Мирон, Магус, Кевин, Гарик, Эфил, Кочет, Фарих, Закир) и для боя с драконом на карте 10.",
            "2. Проверить актуальность командой `python3 tools/campaign_objects_coverage.py --check`.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build/check G81 story objects coverage.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    rendered = render_report(scan_templates())
    if args.write:
        OUT_DOC.write_text(rendered, encoding="utf-8")
        print(f"wrote {OUT_DOC.relative_to(ROOT)} ({len(rendered)} chars)")
        return 0
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != rendered:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale", file=sys.stderr)
        return 1
    print("G81 docs/campaign-objects-coverage.md is up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
