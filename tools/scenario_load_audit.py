#!/usr/bin/env python3
"""Audit which scenario objects on imported maps are loaded by Skirmish.

Usage:
  python3 tools/scenario_load_audit.py            # print markdown report to stdout
  python3 tools/scenario_load_audit.py --write    # write docs/scenario-load-audit.md
  python3 tools/scenario_load_audit.py --objects  # print every object across all maps
"""

from __future__ import annotations

import argparse
import sys
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIRMISH_RULES_PATH = ROOT / "data" / "skirmish.json"
REPORT_PATH = ROOT / "docs" / "scenario-load-audit.md"

# SkirmishScenery.cs:9-14 (SceneryTemplates)
SCENERY_TEMPLATES: frozenset[tuple[str, int]] = frozenset(
    {
        ("ARMY__03.DAT", 1),
        ("ARMY__03.DAT", 4),
        ("ARMY__03.DAT", 5),
        ("ARMY__03.DAT", 7),
        ("ARMY__03.DAT", 9),
        ("ARMY__03.DAT", 10),
        ("ARMY__03.DAT", 11),
        ("ARMY__03.DAT", 13),
        ("ARMY__03.DAT", 14),
        ("ARMY__03.DAT", 15),
        ("ARMY__03.DAT", 16),
        ("ARMY__03.DAT", 17),
        ("ARMY__03.DAT", 18),
        ("ARMY__03.DAT", 19),
        ("ARMY__03.DAT", 20),
        ("ARMY__03.DAT", 21),
        ("ARMY__03.DAT", 24),
        ("ARMY__03.DAT", 25),
        ("ARMY__03.DAT", 26),
        ("ARMY__03.DAT", 27),
        ("ARMY__03.DAT", 29),
        ("ARMY__03.DAT", 30),
        ("ARMY__03.DAT", 33),
        ("ARMY__00.DAT", 29),
    }
)

HORDE_MAGE_TEMPLATES: frozenset[int] = frozenset({0, 22, 23})
FAUNA_ANIMAL_TEMPLATES: frozenset[int] = frozenset({2, 3, 4})
BIRD_TEMPLATES: frozenset[int] = frozenset({0, 1})
RAVEN_TEMPLATES: frozenset[int] = frozenset({8, 28})
PIT_TEMPLATES: frozenset[int] = frozenset({12, 31})
ROCKFALL_TEMPLATES: frozenset[int] = frozenset({2, 4, 5, 7, 27, 29, 34, 36})
PHANTOM_TEMPLATES: frozenset[int] = frozenset({3, 32})
EXIT_TEMPLATE = 24
# Skirmish.InitializeStoryObjects: the captives of ARMY__01 and the items of ARMY__00 that lie on the maps from the start
STORY_TEMPLATES = frozenset({("ARMY__01.DAT", 20), ("ARMY__01.DAT", 21), ("ARMY__00.DAT", 15), ("ARMY__00.DAT", 28), ("ARMY__00.DAT", 29)})

# Defaults applied in SkirmishMain.Restart (scripts/SkirmishMain.cs:215-225)
DEFAULT_HORDE_SLOT = 4
DEFAULT_FAUNA_ENABLED = True
DEFAULT_PITS_ENABLED = True

REASON_SLOT_NOT_LOADED = "слот не грузится"
REASON_UNKNOWN_TEMPLATE = "шаблон не известен схватке"


@dataclass(frozen=True)
class LoaderRule:
    rule_id: str
    source: str
    summary: str


LOADER_RULES: tuple[LoaderRule, ...] = (
    LoaderRule(
        rule_id="settlement-actors",
        source="scripts/Skirmish.cs:395-408 (Skirmish ctor); scripts/SkirmishRival.cs:13-21 (HasSettlement, ScenarioRivalSlot); scripts/SkirmishHorde.cs:22-28 (SpecOf)",
        summary=(
            "Слоты PlayerSlot (0), EnemySlot (3), ScenarioRivalSlot (если HasSettlement) "
            "и HordeSlot (4): для Player/Enemy — имена из data/skirmish.json units; "
            "для ScenarioRival — ARMY__02.DAT с именем из units; "
            "для HordeSlot — любой ARMY__01.DAT (SpecOf) или ARMY__02.DAT с именем из units."
        ),
    ),
    LoaderRule(
        rule_id="horde-camps",
        source="scripts/SkirmishHorde.cs:30-38 (InitializeHorde)",
        summary="Слот HordeSlot (4): ARMY__00.DAT с именем «Лагерь» → _camps.",
    ),
    LoaderRule(
        rule_id="fauna-animals",
        source="scripts/SkirmishFauna.cs:14-34 (IsFaunaSlot, InitializeFauna); scripts/Skirmish.cs:678-679 (_lastSlot)",
        summary="Слоты IsFaunaSlot (6, 7 и последний слот при slot_count > 8): ARMY__05.DAT шаблоны 2, 3, 4 → Actors/_fauna.",
    ),
    LoaderRule(
        rule_id="fauna-birds",
        source="scripts/SkirmishBirds.cs:27-34 (InitializeBirds); scripts/SkirmishFauna.cs:14 (IsFaunaSlot)",
        summary="Слоты IsFaunaSlot: ARMY__05.DAT шаблоны 0 (птица → Actors/_birds) и 1 (генератор → _generators).",
    ),
    LoaderRule(
        rule_id="ravens",
        source="scripts/SkirmishBirds.cs:35-39 (InitializeBirds); scripts/SkirmishFauna.cs:18-20 (IsMapObjectSlot, IsSettlementSlot)",
        summary="Слоты IsMapObjectSlot (IsFaunaSlot + HordeSlot) и IsSettlementSlot (Player, Enemy, ScenarioRival): ARMY__03.DAT шаблоны 8 (ворон) и 28 (генератор).",
    ),
    LoaderRule(
        rule_id="scenery-and-mages",
        source="scripts/SkirmishScenery.cs:9-14,26-42 (SceneryTemplates, InitializeScenery); scripts/SkirmishFauna.cs:14 (IsFaunaSlot)",
        summary=(
            "Слоты IsFaunaSlot: шаблоны SceneryTemplates (ARMY__03: 1,4,5,7,9..11,13..21,24..27,29,30,33; ARMY__00: 29). "
            "Слот HordeSlot: ARMY__03 шаблоны 0, 22, 23 (маги орды)."
        ),
    ),
    LoaderRule(
        rule_id="pits",
        source="scripts/SkirmishPits.cs:16-28 (InitializePits)",
        summary="Слоты 6, 7 и HordeSlot (4) (без _lastSlot > 7): ARMY__03.DAT шаблоны 12 и 31 → _pits.",
    ),
    LoaderRule(
        rule_id="rockfalls",
        source="scripts/SkirmishRockfall.cs:17-29 (InitializeRockfalls)",
        summary="Только слоты 6 и 7 (без _lastSlot > 7 и без HordeSlot): ARMY__03.DAT шаблоны 2, 4, 5, 7, 27, 29, 34, 36 → _rockfalls.",
    ),
    LoaderRule(
        rule_id="phantoms",
        source="scripts/SkirmishRufin.cs (InitializePhantoms)",
        summary="Любой слот: ARMY__03.DAT шаблоны 3 и 32 → Actors/_phantoms (карта 1, фантом Олега).",
    ),
    LoaderRule(
        rule_id="exits",
        source="scripts/SkirmishRockfall.cs (InitializeRockfalls)",
        summary="Слоты IsFaunaSlot: ARMY__00.DAT шаблон 24 (выход карты 10) → _rockfalls.",
    ),
    LoaderRule(
        rule_id="story-objects",
        source="scripts/SkirmishCaptives.cs (InitializeStoryObjects)",
        summary="Слоты IsFaunaSlot: ARMY__01.DAT шаблоны 20 и 21 → _captives; ARMY__00.DAT шаблоны 15, 28 и 29 (предметы на земле) → _groundItems.",
    ),
)

SLOT_HELPERS: tuple[tuple[str, str], ...] = (
    ("SkirmishMain.Restart", "scripts/SkirmishMain.cs:215-225 — PlayerSlot=0, EnemySlot=3 (data/skirmish.json), HordeSlot=4, Fauna=true, Pits=true, RivalSlot=(map==1 ? 1 : ScenarioRivalSlot)"),
    ("Skirmish.InitializeDiplomacy", "scripts/Skirmish.cs:678-679 — _lastSlot = Math.Max(8, scenario.SlotCount) - 1"),
    ("Skirmish.ScenarioRivalSlot", "scripts/SkirmishRival.cs:13-21 — первый слот с ARMY__02.DAT, кроме Player, Enemy, Horde, 6, 7 и (_lastSlot > 7 ? _lastSlot)"),
    ("Skirmish.IsFaunaSlot", "scripts/SkirmishFauna.cs:14 — slot is 6 or 7 || (_lastSlot > 7 && slot == _lastSlot)"),
    ("Skirmish.IsMapObjectSlot", "scripts/SkirmishFauna.cs:18 — IsFaunaSlot(slot) || (HordeSlot >= 0 && slot == HordeSlot)"),
    ("Skirmish.IsSettlementSlot", "scripts/SkirmishFauna.cs:20 — PlayerSlot, EnemySlot или (ScenarioRival && RivalSlot)"),
)


@dataclass(frozen=True)
class AuditedObject:
    map_num: int
    slot_index: int
    leader_name: str
    template_file: str
    template_index: int
    template_name: str
    owner_byte: int
    raw_x: int
    raw_y: int
    loaders: tuple[str, ...]
    unloaded_reason: str | None
    reason_detail: str

    @property
    def loaded(self) -> bool:
        return bool(self.loaders)


@dataclass(frozen=True)
class MapAudit:
    map_num: int
    scenario_path: str
    slot_count: int
    rival_slot: int
    scenario_rival: bool
    last_slot: int
    objects: tuple[AuditedObject, ...]

    @property
    def total_count(self) -> int:
        return len(self.objects)

    @property
    def loaded_count(self) -> int:
        return sum(1 for o in self.objects if o.loaded)

    @property
    def unloaded_objects(self) -> tuple[AuditedObject, ...]:
        return tuple(o for o in self.objects if not o.loaded)


def load_skirmish_rules(path: Path = SKIRMISH_RULES_PATH) -> tuple[int, int, frozenset[str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return int(data["player_slot"]), int(data["enemy_slot"]), frozenset(data["units"].keys())


def discover_maps(root: Path = ROOT) -> list[tuple[int, Path]]:
    found: list[tuple[int, Path]] = []
    map1 = root / "assets" / "imported" / "scenario.json"
    if map1.exists():
        found.append((1, map1))
    maps_dir = root / "assets" / "imported" / "maps"
    if maps_dir.exists():
        for p in sorted(maps_dir.glob("*/scenario.json")):
            if p.parent.name.isdigit():
                found.append((int(p.parent.name), p))
    found.sort(key=lambda item: item[0])
    return found


def has_settlement(scenario: dict, slot_index: int) -> bool:
    """scripts/SkirmishRival.cs:13 — HasSettlement."""
    for slot in scenario["slots"]:
        if slot["slot_index"] == slot_index:
            return any(obj["template_file"] == "ARMY__02.DAT" for obj in slot["objects"])
    return False


def scenario_rival_slot(scenario: dict, player_slot: int, enemy_slot: int, horde_slot: int) -> int:
    """scripts/SkirmishRival.cs:15-21 — ScenarioRivalSlot."""
    last = max(8, int(scenario["slot_count"])) - 1
    for slot in sorted(scenario["slots"], key=lambda s: s["slot_index"]):
        si = int(slot["slot_index"])
        if si in (player_slot, enemy_slot, horde_slot, 6, 7):
            continue
        if last > 7 and si == last:
            continue
        if has_settlement(scenario, si):
            return si
    return -1


def template_known_in_any_slot(
    template_file: str,
    template_index: int,
    template_name: str,
    unit_names: frozenset[str],
) -> list[str]:
    """Return loader IDs that could load this template if it stood in a supported slot."""
    possible: list[str] = []
    if template_file == "ARMY__01.DAT":
        possible.append("settlement-actors (HordeSlot)")
    elif template_name in unit_names:
        possible.append("settlement-actors")
    if template_file == "ARMY__00.DAT" and template_name == "Лагерь":
        possible.append("horde-camps (HordeSlot)")
    if template_file == "ARMY__05.DAT" and template_index in FAUNA_ANIMAL_TEMPLATES:
        possible.append("fauna-animals (IsFaunaSlot)")
    if template_file == "ARMY__05.DAT" and template_index in BIRD_TEMPLATES:
        possible.append("fauna-birds (IsFaunaSlot)")
    if template_file == "ARMY__03.DAT" and template_index in RAVEN_TEMPLATES:
        possible.append("ravens (IsMapObjectSlot|IsSettlementSlot)")
    if (template_file, template_index) in SCENERY_TEMPLATES:
        possible.append("scenery-and-mages (IsFaunaSlot)")
    if template_file == "ARMY__03.DAT" and template_index in HORDE_MAGE_TEMPLATES:
        possible.append("scenery-and-mages (HordeSlot)")
    if template_file == "ARMY__03.DAT" and template_index in PIT_TEMPLATES:
        possible.append("pits (slots 6,7,HordeSlot)")
    if template_file == "ARMY__03.DAT" and template_index in ROCKFALL_TEMPLATES:
        possible.append("rockfalls (slots 6,7)")
    if template_file == "ARMY__03.DAT" and template_index in PHANTOM_TEMPLATES:
        possible.append("phantoms (any slot)")
    if template_file == "ARMY__00.DAT" and template_index == EXIT_TEMPLATE:
        possible.append("exits (IsFaunaSlot)")
    return possible


def audit_scenario(
    map_num: int,
    scenario: dict,
    scenario_rel_path: str,
    player_slot: int,
    enemy_slot: int,
    unit_names: frozenset[str],
    horde_slot: int = DEFAULT_HORDE_SLOT,
    fauna_enabled: bool = DEFAULT_FAUNA_ENABLED,
    pits_enabled: bool = DEFAULT_PITS_ENABLED,
) -> MapAudit:
    slot_count = int(scenario["slot_count"])
    last_slot = max(8, slot_count) - 1
    rival_slot = 1 if map_num == 1 else scenario_rival_slot(scenario, player_slot, enemy_slot, horde_slot)
    scenario_rival = rival_slot >= 0 and has_settlement(scenario, rival_slot)

    def is_fauna_slot(si: int) -> bool:
        return si in (6, 7) or (last_slot > 7 and si == last_slot)

    def is_map_object_slot(si: int) -> bool:
        return is_fauna_slot(si) or (horde_slot >= 0 and si == horde_slot)

    def is_settlement_slot(si: int) -> bool:
        return si == player_slot or si == enemy_slot or (scenario_rival and si == rival_slot)

    audited: list[AuditedObject] = []
    for slot in sorted(scenario["slots"], key=lambda s: s["slot_index"]):
        si = int(slot["slot_index"])
        leader = str(slot.get("leader_name", ""))
        for obj in slot["objects"]:
            tf = str(obj["template_file"])
            ti = int(obj["template_index"])
            tn = str(obj["template_name"])
            owner = int(obj["raw_byte_3"])
            raw_x = int(obj["raw_x"])
            raw_y = int(obj["raw_y"])

            loaders: list[str] = []

            # 1. Skirmish ctor (scripts/Skirmish.cs:395-408)
            if is_settlement_slot(si) or (horde_slot >= 0 and si == horde_slot):
                horde = horde_slot >= 0 and si == horde_slot
                ok = True
                if horde:
                    if tf not in ("ARMY__01.DAT", "ARMY__02.DAT"):
                        ok = False
                else:
                    if tn not in unit_names:
                        ok = False
                if ok and si == rival_slot and tf != "ARMY__02.DAT":
                    ok = False
                if ok and (not horde or tf == "ARMY__02.DAT") and tn not in unit_names:
                    ok = False
                if ok:
                    loaders.append("settlement-actors")

            # 2. InitializeHorde (scripts/SkirmishHorde.cs:30-38)
            if horde_slot >= 0 and si == horde_slot and tf == "ARMY__00.DAT" and tn == "Лагерь":
                loaders.append("horde-camps")

            # 3. InitializeFauna (scripts/SkirmishFauna.cs:22-34)
            if fauna_enabled and is_fauna_slot(si) and tf == "ARMY__05.DAT" and ti in FAUNA_ANIMAL_TEMPLATES:
                loaders.append("fauna-animals")

            # 4. InitializeBirds ARMY__05 (scripts/SkirmishBirds.cs:27-34)
            if fauna_enabled and is_fauna_slot(si) and tf == "ARMY__05.DAT" and ti in BIRD_TEMPLATES:
                loaders.append("fauna-birds")

            # 5. InitializeBirds Raven (scripts/SkirmishBirds.cs:35-39)
            if (
                fauna_enabled
                and (is_map_object_slot(si) or is_settlement_slot(si))
                and tf == "ARMY__03.DAT"
                and ti in RAVEN_TEMPLATES
            ):
                loaders.append("ravens")

            # 6. InitializeScenery (scripts/SkirmishScenery.cs:26-42)
            if fauna_enabled and (
                (is_fauna_slot(si) and (tf, ti) in SCENERY_TEMPLATES)
                or (horde_slot >= 0 and si == horde_slot and tf == "ARMY__03.DAT" and ti in HORDE_MAGE_TEMPLATES)
            ):
                loaders.append("scenery-and-mages")

            # 7. InitializePits (scripts/SkirmishPits.cs:16-28)
            if (
                pits_enabled
                and (si in (6, 7) or (horde_slot >= 0 and si == horde_slot))
                and tf == "ARMY__03.DAT"
                and ti in PIT_TEMPLATES
            ):
                loaders.append("pits")

            # 8. InitializeRockfalls (scripts/SkirmishRockfall.cs:17-29)
            if pits_enabled and si in (6, 7) and tf == "ARMY__03.DAT" and ti in ROCKFALL_TEMPLATES:
                loaders.append("rockfalls")

            # 9. InitializePhantoms (scripts/SkirmishRufin.cs)
            if tf == "ARMY__03.DAT" and ti in PHANTOM_TEMPLATES:
                loaders.append("phantoms")

            # 10. The exits of the map 10 (scripts/SkirmishRockfall.cs, InitializeRockfalls)
            if pits_enabled and is_fauna_slot(si) and tf == "ARMY__00.DAT" and ti == EXIT_TEMPLATE:
                loaders.append("exits")

            # 11. InitializeStoryObjects (scripts/SkirmishCaptives.cs)
            if fauna_enabled and is_fauna_slot(si) and (tf, ti) in STORY_TEMPLATES:
                loaders.append("story-objects")

            if loaders:
                reason = None
                detail = ""
            else:
                possible = template_known_in_any_slot(tf, ti, tn, unit_names)
                if possible:
                    reason = REASON_SLOT_NOT_LOADED
                    detail = f"шаблон поддерживается только в {', '.join(possible)}; в слоте {si} не грузится"
                else:
                    reason = REASON_UNKNOWN_TEMPLATE
                    detail = "ни один загрузчик Skirmish не обрабатывает эту пару (файл армии, шаблон)"

            audited.append(
                AuditedObject(
                    map_num=map_num,
                    slot_index=si,
                    leader_name=leader,
                    template_file=tf,
                    template_index=ti,
                    template_name=tn,
                    owner_byte=owner,
                    raw_x=raw_x,
                    raw_y=raw_y,
                    loaders=tuple(loaders),
                    unloaded_reason=reason,
                    reason_detail=detail,
                )
            )

    return MapAudit(
        map_num=map_num,
        scenario_path=scenario_rel_path,
        slot_count=slot_count,
        rival_slot=rival_slot,
        scenario_rival=scenario_rival,
        last_slot=last_slot,
        objects=tuple(audited),
    )


def audit_all_maps(root: Path = ROOT) -> list[MapAudit]:
    player_slot, enemy_slot, unit_names = load_skirmish_rules(root / "data" / "skirmish.json")
    results: list[MapAudit] = []
    for map_num, path in discover_maps(root):
        scenario = json.loads(path.read_text(encoding="utf-8"))
        rel = path.relative_to(root).as_posix()
        results.append(audit_scenario(map_num, scenario, rel, player_slot, enemy_slot, unit_names))
    return results


def render_objects_tsv(audits: list[MapAudit]) -> str:
    lines = ["map\tslot\tarmy_file\ttemplate_index\ttemplate_name\towner_b3\tx\ty\tloaded\tloaders_or_reason"]
    for ma in audits:
        for o in ma.objects:
            status = "yes" if o.loaded else "no"
            info = ",".join(o.loaders) if o.loaded else f"{o.unloaded_reason}: {o.reason_detail}"
            lines.append(
                f"{ma.map_num:02d}\t{o.slot_index}\t{o.template_file}\t{o.template_index}\t"
                f"{o.template_name}\t{o.owner_byte}\t{o.raw_x}\t{o.raw_y}\t{status}\t{info}"
            )
    return "\n".join(lines) + "\n"


def render_markdown(audits: list[MapAudit]) -> str:
    all_objects = [o for ma in audits for o in ma.objects]
    unloaded = [o for o in all_objects if not o.loaded]
    unloaded_templates = {(o.template_file, o.template_index) for o in unloaded}

    by_reason: dict[str, list[AuditedObject]] = {
        REASON_SLOT_NOT_LOADED: [],
        REASON_UNKNOWN_TEMPLATE: [],
    }
    for o in unloaded:
        assert o.unloaded_reason is not None
        by_reason[o.unloaded_reason].append(o)

    lines: list[str] = [
        "# Аудит загрузки сценариев схватки (G1)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/scenario_load_audit.py --write`.",
        "Пообъектная таблица по всем объектам доступна через `python3 tools/scenario_load_audit.py --objects`.",
        "",
        "## Итог",
        "",
        f"- Проверено карт: {len(audits)} (карта 01 в `assets/imported/scenario.json` и карты в `assets/imported/maps/*/scenario.json`).",
        f"- Всего объектов в сценариях: {len(all_objects)} (загружено: {len(all_objects) - len(unloaded)}).",
        f"- **не загружено: {len(unloaded)} объектов, {len(unloaded_templates)} шаблонов**.",
        f"  - `{REASON_SLOT_NOT_LOADED}`: {len(by_reason[REASON_SLOT_NOT_LOADED])} объектов, "
        f"{len({(o.template_file, o.template_index) for o in by_reason[REASON_SLOT_NOT_LOADED]})} шаблонов.",
        f"  - `{REASON_UNKNOWN_TEMPLATE}`: {len(by_reason[REASON_UNKNOWN_TEMPLATE])} объектов, "
        f"{len({(o.template_file, o.template_index) for o in by_reason[REASON_UNKNOWN_TEMPLATE]})} шаблонов.",
        "",
        "> Примечание: `Skirmish.BuildObjectPool` (`scripts/Skirmish.cs:353-380`) помещает все записи сценария в пассивный пул адресов `ObjectPool`, "
        "а `OriginalOccupancySnapshot.Build` (`scripts/Skirmish.cs:388`) строит начальную занятость клеток. "
        "Данный аудит проверяет **игровые загрузчики**, создающие активные сущности (`Actors`, `_camps`, `_fauna`, `_birds`, `_generators`, `_ravenGenerators`, `_scenery`, `_pits`, `_rockfalls`).",
        "",
        "## Правила загрузки (из кода C#)",
        "",
        "### Выбор слотов",
        "",
    ]
    for name, desc in SLOT_HELPERS:
        lines.append(f"- `{name}`: {desc}.")

    lines.extend(
        [
            "",
            "### Загрузчики объектов",
            "",
            "| Правило | Источник в коде | Что загружает |",
            "| --- | --- | --- |",
        ]
    )
    for r in LOADER_RULES:
        lines.append(f"| `{r.rule_id}` | `{r.source}` | {r.summary} |")

    lines.extend(
        [
            "",
            "## Таблица по картам",
            "",
            "| Карта | Файл | Слотов | `RivalSlot` (`ScenarioRival`) | `_lastSlot` | Всего | Загружено | Не загружено |",
            "| ---: | --- | ---: | --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for ma in audits:
        rival_str = f"{ma.rival_slot} ({'да' if ma.scenario_rival else 'нет'})" if ma.rival_slot >= 0 else "—"
        lines.append(
            f"| {ma.map_num:02d} | `{ma.scenario_path}` | {ma.slot_count} | {rival_str} | "
            f"{ma.last_slot} | {ma.total_count} | {ma.loaded_count} | {len(ma.unloaded_objects)} |"
        )

    lines.extend(["", "## Незагруженные объекты по причинам", ""])
    for reason in (REASON_SLOT_NOT_LOADED, REASON_UNKNOWN_TEMPLATE):
        group = by_reason[reason]
        unique_tpls = len({(o.template_file, o.template_index) for o in group})
        lines.append(f"### {reason} ({len(group)} объектов, {unique_tpls} шаблонов)")
        lines.append("")
        if not group:
            lines.append("Нет объектов.")
            lines.append("")
            continue
        lines.extend(
            [
                "| Карта | Слот (лидер) | Файл армии | Шаблон | Владелец (+3) | Координаты (x, y) | Пояснение |",
                "| ---: | --- | --- | --- | ---: | --- | --- |",
            ]
        )
        for o in group:
            slot_label = f"{o.slot_index} ({o.leader_name})" if o.leader_name else str(o.slot_index)
            lines.append(
                f"| {ma_num(o.map_num)} | {slot_label} | `{o.template_file}` | "
                f"`{o.template_index}` ({o.template_name}) | {o.owner_byte} | "
                f"({o.raw_x}, {o.raw_y}) | {o.reason_detail} |"
            )
        lines.append("")

    lines.extend(
        [
            "## Сводка по картам и слотам",
            "",
            "| Карта | Слот (лидер) | Файл армии | Шаблон | Кол-во | Владелец (+3) | Статус | Загрузчики / причина |",
            "| ---: | --- | --- | --- | ---: | --- | --- | --- |",
        ]
    )
    for ma in audits:
        grouped: dict[tuple[int, str, str, int, str], list[AuditedObject]] = defaultdict(list)
        for o in ma.objects:
            grouped[(o.slot_index, o.leader_name, o.template_file, o.template_index, o.template_name)].append(o)
        for (si, leader, tf, ti, tn), items in sorted(grouped.items()):
            owners = sorted({x.owner_byte for x in items})
            owner_str = ",".join(str(v) for v in owners)
            sample = items[0]
            status = "да" if sample.loaded else "**нет**"
            info = ", ".join(f"`{x}`" for x in sample.loaders) if sample.loaded else f"{sample.unloaded_reason}"
            slot_label = f"{si} ({leader})" if leader else str(si)
            lines.append(
                f"| {ma.map_num:02d} | {slot_label} | `{tf}` | `{ti}` ({tn}) | {len(items)} | {owner_str} | {status} | {info} |"
            )

    lines.append("")
    return "\n".join(lines)


def ma_num(n: int) -> str:
    return f"{n:02d}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit Skirmish scenario object loading across imported maps.")
    parser.add_argument("--write", action="store_true", help="Write report to docs/scenario-load-audit.md")
    parser.add_argument("--check", action="store_true", help="Verify docs/scenario-load-audit.md matches byte-for-byte")
    parser.add_argument("--objects", action="store_true", help="Print every scenario object as TSV")
    args = parser.parse_args()

    audits = audit_all_maps(ROOT)
    if args.objects:
        print(render_objects_tsv(audits), end="")
        return 0

    report = render_markdown(audits)
    if args.check:
        actual = REPORT_PATH.read_text(encoding="utf-8") if REPORT_PATH.is_file() else ""
        if actual != report:
            print(f"OUT OF DATE: {REPORT_PATH.relative_to(ROOT)} (re-run with --write)", file=sys.stderr)
            return 1
        print(f"OK: {REPORT_PATH.relative_to(ROOT)} is up to date")
        return 0
    if args.write:
        REPORT_PATH.write_text(report, encoding="utf-8")
        print(f"Wrote {REPORT_PATH.relative_to(ROOT)}")
    else:
        print(report, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
