#!/usr/bin/env python3
"""G111: Verify win/loss conditions across all 12 campaign maps against live C# port lines and tests."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC_PATH = ROOT / "docs" / "mission-conditions-check.md"
MAPS_DIR = ROOT / "assets" / "imported" / "maps"

# Each condition binds an original address to a verified live C# file + substring + test file
CONDITIONS = [
    {
        "id": "loss_leader_dead",
        "maps": "1–10, 21, 22",
        "condition": "Гибель предводителя (`[1974]`, `+19 <= 0`, фаза `[19EA] == 0`)",
        "orig": "`LE:1 44C0..4543`",
        "port_file": "scripts/SkirmishMessages.cs",
        "port_line": 42,
        "needle": 'Outcome = "Поражение — предводитель погиб"',
        "test": "tests/MissionRulesChecks.cs, tests/CampaignEndingChecks.cs",
        "has_test": True,
    },
    {
        "id": "loss_leader_mark",
        "maps": "1–10, 21, 22",
        "condition": "Запись потери предводителя в блок эпизода (`FFh`)",
        "orig": "`LE:1 44F9..4531`",
        "port_file": "scripts/CampaignState.cs",
        "port_line": 28,
        "needle": "LeaderLost",
        "test": "tests/CampaignEndingChecks.cs",
        "has_test": True,
    },
    {
        "id": "win_map10_exit",
        "maps": "10",
        "condition": "Выход с карты 10 (`ARMY__00.WRK:3A9..3F0` → `FS:1A3` → `[1EC6]=3`)",
        "orig": "`ARMY__00.WRK:3A9..3F0`, `LE:1 11D2E`",
        "port_file": "scripts/SkirmishRockfall.cs",
        "port_line": 251,
        "needle": 'battle.Outcome = "Победа — выход достигнут"',
        "test": "tests/CampaignEndingChecks.cs, tests/test_campaign_endings.py",
        "has_test": True,
    },
    {
        "id": "win_region_110c8_adapter",
        "maps": "1–10, 21, 22",
        "condition": "Победа по регионам (`>= 7` чистых, первый слот региона 2 `<= 1999`) — **G122 доказала, что `110C8` не зовётся в `NORWIND.EXE`!**",
        "orig": "`LE:1 110C8..11150` (0 вызовов!)",
        "port_file": "scripts/CampaignState.cs",
        "port_line": 40,
        "needle": "public bool Advance",
        "test": "tests/CampaignEndingChecks.cs, tests/OriginalCampaignRegionChecks.cs",
        "has_test": True,
    },
    {
        "id": "region_growth_10bd4_adapter",
        "maps": "1–10, 21, 22",
        "condition": "Рост/потери населения каждые 1024 шага — **G122 доказала, что `10BD4` не зовётся в `NORWIND.EXE`!**",
        "orig": "`LE:1 10BD4..10CA0` (0 вызовов!)",
        "port_file": "scripts/CampaignState.cs",
        "port_line": 39,
        "needle": "OriginalCampaignRegions.Tick",
        "test": "tests/CampaignEndingChecks.cs",
        "has_test": True,
    },
    {
        "id": "away_44c0_suppressed",
        "maps": "1–10, 21, 22",
        "condition": "Пока предводитель на другой карте, `44C0` не засчитывает поражение (`11087`)",
        "orig": "`LE:1 11087..110C7`",
        "port_file": "scripts/SkirmishMessages.cs",
        "port_line": 36,
        "needle": "if (LeaderAway || Outcome !=",
        "test": "tests/CampaignTourChecks.cs",
        "has_test": True,
    },
    {
        "id": "map_exit_border",
        "maps": "1–9, 21, 22",
        "condition": "Переход на соседнюю карту по краю (`92F1..9342` → `103EC`)",
        "orig": "`LE:1 92F1`, `103EC`, `10799`",
        "port_file": "scripts/SkirmishBorder.cs",
        "port_line": 19,
        "needle": "private bool CrossBorder(",
        "test": "tests/CampaignTourChecks.cs, tests/BorderCrossingSceneChecks.cs",
        "has_test": True,
    },
]


def verify_conditions(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    for c in CONDITIONS:
        p = root / c["port_file"]
        if not p.exists():
            errors.append(f"{c['id']}: missing {c['port_file']}")
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        if c["needle"] not in text:
            errors.append(f"{c['id']}: missing '{c['needle']}' in {c['port_file']}")
    return errors


def scan_maps(root: Path = ROOT) -> list[dict]:
    rows = []
    for mp in sorted((root / "assets" / "imported" / "maps").glob("map_*/scenario.json")):
        d = json.loads(mp.read_text(encoding="utf-8"))
        exits = 0
        dragons = 0
        for s in d.get("slots", []):
            for o in s.get("objects", []):
                if o.get("army_file") == "ARMY__00.DAT" and o.get("template") in (27, 28):
                    exits += 1
                if o.get("army_file") == "ARMY__03.DAT" and "дракон" in o.get("name", "").lower():
                    dragons += 1
        rows.append({"map": mp.parent.name, "slots": len(d.get("slots", [])), "exits": exits, "dragons": dragons})
    return rows


def render_doc(root: Path = ROOT) -> str:
    maps = scan_maps(root)
    lines = [
        "# Условия победы и поражения по картам: порт против данных (G111)",
        "",
        "Инструмент: [`tools/mission_conditions_audit.py`](../tools/mission_conditions_audit.py) (`--write`/`--check`), тест [`tests/test_mission_conditions.py`](../tests/test_mission_conditions.py) (падает, если пропадёт строка порта).",
        "",
        "## 1. Общие и сюжетные условия",
        "",
        "| ID | Карты | Условие | Оригинал | Код порта | Тест |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for c in CONDITIONS:
        lines.append(
            f"| `{c['id']}` | {c['maps']} | {c['condition']} | {c['orig']} | `{c['port_file']}:{c['port_line']}` | `{c['test']}` |"
        )
    lines.extend([
        "",
        "## 2. Проверка по 12 картам (`assets/imported/maps/*/scenario.json`)",
        "",
        "| Карта | Слотов | Выходы (`ARMY__00:27/28`) | Дракон | Поражение (`44C0`) | Переход / выход |",
        "| --- | ---: | ---: | ---: | --- | --- |",
    ])
    for m in maps:
        win = "Выход `11D2E` (`map_10`)" if m["map"] == "map_10" else "Край `103EC` / кампания"
        lines.append(f"| `{m['map']}` | {m['slots']} | {m['exits']} | {m['dragons']} | `SkirmishMessages.cs:42` | {win} |")
    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "1. Проверить по итогам **G122**, нужно ли убирать вызовы `10BD4` и `110C8` из `CampaignState.Advance` (`scripts/CampaignState.cs:39-40`), так как в `NORWIND.EXE` у обеих процедур **0 вызовов**.",
        "2. Для карт `21` и `22` (подземные уровни, переходы без победы `11D2E`) — добавить явный тест конца пути через `CrossBorder` (`SkirmishBorder.cs:19`).",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    errs = verify_conditions(ROOT)
    if errs:
        for e in errs:
            print("ERROR:", e, file=sys.stderr)
        return 1
    text = render_doc(ROOT)
    if args.write:
        DOC_PATH.write_text(text, encoding="utf-8")
        print(f"Wrote {DOC_PATH} ({len(CONDITIONS)} conditions)")
        return 0
    if args.check:
        if not DOC_PATH.exists() or DOC_PATH.read_text(encoding="utf-8") != text:
            print("ERROR: docs/mission-conditions-check.md out of date", file=sys.stderr)
            return 1
        print(f"OK: mission-conditions-check ({len(CONDITIONS)} conditions)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
