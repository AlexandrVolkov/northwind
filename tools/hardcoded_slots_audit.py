#!/usr/bin/env python3
"""G74: scan scripts/*.cs for remaining hardcoded slot/team comparisons (0, 3, 4, 6, 7, <8, Team==1)."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DOC = ROOT / "docs" / "hardcoded-slots.md"

RULES: list[dict[str, str]] = [
    {
        "id": "S01",
        "priority": "высокая",
        "file": "scripts/SkirmishAi.cs",
        "pattern": r"team == 4 && Rules\.Fauna \? 7",
        "assumption": "`SlotOfTeam(4)` возвращает жёсткий слот `7`",
        "wrong_maps": "карта 5 (`s7` = маг Кевин, звери в `s8`)",
        "replacement": "`_lastSlot` (из `data/campaign_map_roles.json` `beast_slots[0]`)",
    },
    {
        "id": "S02",
        "priority": "высокая",
        "file": "scripts/SkirmishCampaign.cs",
        "pattern": r"for \(int slot = 0; slot < 8; slot\+\+\)",
        "assumption": "в цикле `CampaignArmyStates` жёстко `8` участников",
        "wrong_maps": "карта 5 (9 слотов — `s8` пропускается)",
        "replacement": "`for (int slot = 0; slot < _participantCount; slot++)`",
    },
    {
        "id": "S03",
        "priority": "высокая",
        "file": "scripts/SkirmishCampaign.cs",
        "pattern": r"Team = owner == Rules\.PlayerSlot \? 0 : 1",
        "assumption": "любой чужой прибывающий объект получает `Team = 1`",
        "wrong_maps": "карты 2, 5, 7, 8, 9, 22 (соперник `s5`/орда `s4`/звери `s6..8`)",
        "replacement": "`Team = TeamOfSlot(owner)`",
    },
    {
        "id": "S04",
        "priority": "высокая",
        "file": "scripts/SkirmishContainers.cs",
        "pattern": r"owner >= 0 && owner < 8",
        "assumption": "в `Other(owner)` жёсткий предел `8` участников",
        "wrong_maps": "карта 5 (9 слотов — `s8` отсекается)",
        "replacement": "`owner < _participantCount`",
    },
    {
        "id": "S05",
        "priority": "высокая",
        "file": "scripts/Skirmish.cs",
        "pattern": r"public int EnemySlot \{ get; set; \} = 3;",
        "assumption": "`EnemySlot` по умолчанию `3`",
        "wrong_maps": "карты 10 и 21 (`s3` пуст); карты 2, 5, 7, 8, 9, 22 (несколько ИИ-поселений)",
        "replacement": "брать из `data/campaign_map_roles.json` `ai_settlement_slots` (первый активный слот ИИ)",
    },
    {
        "id": "S06",
        "priority": "средняя",
        "file": "scripts/SkirmishMain.cs",
        "pattern": r"rules\.HordeSlot = 4;",
        "assumption": "`HordeSlot` жёстко задан как `4`",
        "wrong_maps": "карты 3, 7, 8, 9, 10 (у `s4` Теймур `scn_character = 1`, не `4`)",
        "replacement": "`campaign_map_roles.json` `horde_slots` (`-1`, если орды нет)",
    },
    {
        "id": "S07",
        "priority": "средняя",
        "file": "scripts/SkirmishFauna.cs",
        "pattern": r"slot is 6 or 7 \|\|",
        "assumption": "`IsFaunaSlot` жёстко включает слоты `6` и `7`",
        "wrong_maps": "карта 5 (`s6` Магус, `s7` Кевин — оба маги, звери только в `s8`)",
        "replacement": "разделить `mage_slots` и `beast_slots` по `campaign_map_roles.json` (или `char == 2` / `char == 6`)",
    },
    {
        "id": "S08",
        "priority": "средняя",
        "file": "scripts/Skirmish.cs",
        "pattern": r'Actors\.FirstOrDefault\(a => a\.Team == 1 && a\.Source\.TemplateName == "Замок"\)',
        "assumption": "`Objective` ищет замок только в `Team == 1`",
        "wrong_maps": "карты 2, 5, 7, 8, 9, 22 (`Team == 2` игнорируется); 10 и 21 (замков нет)",
        "replacement": "ориентироваться на `castles` из `campaign_map_roles.json` и выход карты 10 (`ARMY__00:24`)",
    },
    {
        "id": "S09",
        "priority": "средняя",
        "file": "scripts/Skirmish.cs",
        "pattern": r'LocalVictory && !Rules\.TestMode.*a\.Team == 1',
        "assumption": "проверочная `LocalVictory` учитывает только `Team == 1`",
        "wrong_maps": "карты 2, 5, 7, 8, 9, 22 (при включённом `LocalVictory` игнорируется `Team == 2`)",
        "replacement": "оставить только для проверочного режима или проверять все ИИ-поселения (`Team is 1 or 2`)",
    },
    {
        "id": "S10",
        "priority": "низкая",
        "file": "scripts/SkirmishCaptives.cs",
        "pattern": r"Team = 4, Scenery = true",
        "assumption": "сюжетные объекты получают жёсткую команду `4` (и `SlotOfTeam(4)=7`)",
        "wrong_maps": "карта 5 (`s7` = маг Кевин; на остальных картах безопасно как нейтральная группа)",
        "replacement": "`Team = TeamOfSlot(objOwner)` (владелец из `+3` записи сценария)",
    },
    {
        "id": "S11",
        "priority": "низкая",
        "file": "scripts/SkirmishFauna.cs",
        "pattern": r"SpecOf\(FaunaFile, template, parameters\), Team = 4",
        "assumption": "дикие животные получают жёсткую команду `4`",
        "wrong_maps": "карта 5 (сценарий ставит зверей в `s8`, `TeamOfSlot(4)` вернёт `7`)",
        "replacement": "`Team = TeamOfSlot(slot.SlotIndex)`",
    },
    {
        "id": "S12",
        "priority": "низкая",
        "file": "scripts/SkirmishGroundItems.cs",
        "pattern": r"Team = 4, Scenery = true, PoolRecord = offset",
        "assumption": "предметы на земле получают жёсткую команду `4`",
        "wrong_maps": "карта 5 (владелец предмета в `s6`/`s7` отличается от `s8`)",
        "replacement": "`Team = TeamOfSlot(owner)`",
    },
]

PRIORITY_ORDER = {"высокая": 0, "средняя": 1, "низкая": 2}


def scan_findings(root: Path = ROOT) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for rule in RULES:
        path = root / rule["file"]
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        rx = re.compile(rule["pattern"])
        for lineno, line in enumerate(lines, 1):
            if rx.search(line):
                findings.append({**rule, "line": lineno, "code": line.strip()})
                break
    findings.sort(key=lambda r: (PRIORITY_ORDER[r["priority"]], r["id"]))
    return findings


def render_report(findings: list[dict[str, Any]]) -> str:
    by_prio = {k: sum(1 for f in findings if f["priority"] == k) for k in PRIORITY_ORDER}
    lines = [
        "# Оставшиеся жёсткие сравнения слотов в `scripts/` (G74)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/hardcoded_slots_audit.py --write`.",
        "",
        "> **Уточнение 22.12:** B04 закрыт в `#973` — роли поселений берутся из сценария (`Skirmish.ScenarioRivalSlot`, режим `campaign-settlements`). Ниже перечислены только **оставшиеся** жёсткие сравнения с номерами слотов `0, 3, 4, 6, 7`, границей `< 8` и `Team == 1/4` в `scripts/*.cs`.",
        "",
        "## Итог",
        "",
        f"- Найдено оставшихся мест: **{len(findings)}** (`высокая`: **{by_prio['высокая']}**, `средняя`: **{by_prio['средняя']}**, `низкая`: **{by_prio['низкая']}**).",
        "",
        "## Таблица по важности",
        "",
        "| ID | Важность | `файл:строка` | Что предполагает | На каких картах неверно | Чем заменить |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for f in findings:
        lines.append(
            f"| {f['id']} | **{f['priority']}** | `{f['file']}:{f['line']}` | {f['assumption']} | {f['wrong_maps']} | {f['replacement']} |"
        )

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. **Первым делом (карта 5, 9 слотов):** закрыть **S01** (`SkirmishAi.cs`), **S02** (`SkirmishCampaign.cs` `< 8`) и **S04** (`SkirmishContainers.cs` `< 8`), чтобы `s8` (звери) не подменялся на `s7` (маг Кевин) и не обрезался.",
            "2. **Прибытие и роли:** закрыть **S03** (`Team = TeamOfSlot(owner)` в `SkirmishCampaign.cs`), затем **S05–S08** через `data/campaign_map_roles.json` (G69).",
            "3. **Проверка:** после правок прогнать `python3 tools/hardcoded_slots_audit.py --check` и `tests/test_hardcoded_slots.py`.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit G74 remaining hardcoded slot comparisons.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    rendered = render_report(scan_findings())
    if args.write:
        OUT_DOC.write_text(rendered, encoding="utf-8")
        print(f"wrote {OUT_DOC.relative_to(ROOT)} ({len(rendered)} chars)")
        return 0
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != rendered:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale", file=sys.stderr)
        return 1
    print("G74 docs/hardcoded-slots.md is up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
