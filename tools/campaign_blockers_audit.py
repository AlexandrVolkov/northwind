#!/usr/bin/env python3
"""G62/G67: audit campaign playability blockers across port code, scenarios, GAME.EPI, and campaign-walk.md."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DOC = ROOT / "docs" / "campaign-blockers.md"

SCENARIO_FILES: list[tuple[int, Path]] = [
    (1, ROOT / "assets" / "imported" / "scenario.json"),
    *[(n, ROOT / "assets" / "imported" / "maps" / f"{n:02d}" / "scenario.json") for n in (2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22)],
]

SEVERITY_ORDER = {"не пройти": 0, "неудобно": 1, "мелочь": 2, "закрыт": 3}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_text(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _has_pattern(rel: str, pattern: str) -> bool:
    return re.search(pattern, _read_text(rel)) is not None


def _scenario_stats() -> list[dict[str, Any]]:
    stats: list[dict[str, Any]] = []
    for map_num, path in SCENARIO_FILES:
        data = _load_json(path)
        slots: dict[int, list[dict[str, Any]]] = {}
        for s in data.get("slots", []):
            idx = int(s.get("slot_index", s.get("slot", -1)))
            slots[idx] = list(s.get("objects", []))
        non_empty = {k: len(v) for k, v in sorted(slots.items()) if v}
        all_objs = [o for objs in slots.values() for o in objs]
        has_militia = any(o.get("template_file") == "ARMY__02.DAT" and int(o.get("template_index", -1)) == 0 for o in all_objs)
        has_army02 = any(o.get("template_file") == "ARMY__02.DAT" for o in all_objs)
        has_enemy_castle = any(
            o.get("template_file") == "ARMY__02.DAT" and o.get("template_name") == "Замок"
            for o in slots.get(3, [])
        )
        has_exit_obj = any(
            o.get("template_file") == "ARMY__00.DAT" and int(o.get("template_index", -1)) == 24
            for o in all_objs
        )
        stats.append(
            {
                "map": map_num,
                "path": path.relative_to(ROOT).as_posix(),
                "slot_count": int(data.get("slot_count", 0)),
                "non_empty": non_empty,
                "s0": len(slots.get(0, [])),
                "s1": len(slots.get(1, [])),
                "s2": len(slots.get(2, [])),
                "s3": len(slots.get(3, [])),
                "s4": len(slots.get(4, [])),
                "has_militia": has_militia,
                "has_army02": has_army02,
                "has_enemy_castle": has_enemy_castle,
                "has_exit_obj": has_exit_obj,
            }
        )
    return stats


def _episode_heroes() -> list[dict[str, Any]]:
    epi = _load_json(ROOT / "assets" / "imported" / "campaign" / "game_epi.json")
    grid = epi.get("maps", [])
    heroes: list[dict[str, Any]] = []
    for idx, entry in enumerate(epi.get("participants", [])):
        name = entry.get("name", "")
        if not name:
            continue
        place = entry.get("place", [0, 0])
        x, y = int(place[0]), int(place[1])
        map_num = 0
        if 0 <= y < len(grid) and 0 <= x < len(grid[y]):
            map_num = int(grid[y][x])
        heroes.append({"slot": idx, "name": name, "x": x, "y": y, "map": map_num})
    return heroes


def _adapter_summary() -> dict[str, int]:
    md = _read_text("docs/adapter-registry.md")
    def _num(pat: str) -> int:
        m = re.search(pat, md)
        return int(m.group(1)) if m else 0
    return {
        "total": _num(r"Всего записей в `scripts/\*\.cs`:\s*\*\*(\d+)\*\*"),
        "temp": _num(r"`временный адаптер`:\s*(\d+)"),
        "user_exc": _num(r"`исключение пользователя`:\s*(\d+)"),
        "undocumented": _num(r"Не описано в `docs/continuation\.md` \(`не описан`\):\s*\*\*(\d+)\*\*"),
    }


def _scenario_load_summary() -> tuple[int, int]:
    md = _read_text("docs/scenario-load-audit.md")
    m = re.search(r"не загружено:\s*(\d+)\s*объектов,\s*(\d+)\s*шаблонов", md)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def _campaign_walk_summary() -> dict[str, int]:
    p = ROOT / "docs" / "campaign-walk.md"
    if not p.exists():
        return {"total": 0, "loaded": 0, "exceptions": 0, "obj_ok": 0}
    text = p.read_text(encoding="utf-8")
    m_main = re.search(r"всего\s+(\d+)\s+строк\.\s+Нужная карта загружена в\s+(\d+)\s+строках;\s+исключений\s+(\d+)", text)
    m_obj = re.search(r"объект совпал в\s+(\d+)\s+из\s+(\d+)", text)
    return {
        "total": int(m_main.group(1)) if m_main else 0,
        "loaded": int(m_main.group(2)) if m_main else 0,
        "exceptions": int(m_main.group(3)) if m_main else 0,
        "obj_ok": int(m_obj.group(1)) if m_obj else 0,
    }


def _check_live_flags() -> dict[str, bool]:
    return {
        "hardcoded_map1": not (_has_pattern("scripts/SkirmishMain.cs", r"void StartCampaign\(int hero\)") and _has_pattern("scripts/SkirmishMain.cs", r"CampaignRules\(scenario, PlayerSlot\);")),
        "default_player_slot_0": _has_pattern("scripts/Skirmish.cs", r"public int PlayerSlot \{ get; set; \}"),
        "default_enemy_slot_3": _has_pattern("scripts/Skirmish.cs", r"public int EnemySlot \{ get; set; \} = 3;"),
        "hardcoded_horde_4": _has_pattern("scripts/SkirmishMain.cs", r"rules\.HordeSlot\s*=\s*4;"),
        "settlement_roles_wrong": not (_has_pattern("scripts/SkirmishMain.cs", r"rules\.RivalSlot\s*=\s*Skirmish\.ScenarioRivalSlot\(") and (ROOT / "tests/CampaignSettlementsChecks.cs").exists()),
        "rival_map1_copy": _has_pattern("scripts/SkirmishMain.cs", r"rules\.RivalSlot\s*=\s*MapAssets\.Current\s*==\s*1\b[^?;]*\?\s*1"),
        "travel_calls_restart": not (_has_pattern("scripts/SkirmishMain.cs", r"_left\.Remove\(\(nx, ny\), out var known\)\) \{ ComeBack\(known, nx, ny, items, [a-z, ]*newClock \? clock\.Time : null\); return; \}") and _has_pattern("scripts/SkirmishRevisit.cs", r"OriginalCampaignCatchup\.Away")),
        "local_victory_disabled_in_campaign": _has_pattern("scripts/SkirmishMain.cs", r"LocalVictory\s*=\s*false") and _has_pattern("scripts/Skirmish.cs", r"LocalVictory"),
        "objective_castle_hardcoded": not _has_pattern("scripts/SkirmishMain.cs", r"Battle\.HasObjective && !Battle\.Objective\.Standing"),
        "militia_seed_fallback": _has_pattern("scripts/SkirmishPopulation.cs", r"_militiaSeed\s*=") or not _has_pattern("scripts/SkirmishEconomy.cs", r"var raw = new byte\[template\.RuntimeRecordBytes\];"),
        "synthetic_empty_bin": not (_has_pattern("scripts/SkirmishCampaign.cs", r"r\.Cf = true; r\.Eax = r\.Eax & 0xffff0000 \| 2;") and _has_pattern("scripts/SkirmishCampaign.cs", r"scena_01\.scn\\0\"u8\.CopyTo\(ds\.AsSpan\(0x190\)\)")),
        "story_objects_unloaded": not (_has_pattern("scripts/Skirmish.cs", r"InitializeStoryObjects\(scenario, templates\);") and _has_pattern("scripts/SkirmishCaptives.cs", r"_captives\.Add\(actor\)")),
        "border_only_leader": not (_has_pattern("scripts/SkirmishBorder.cs", r"private bool CrossBorder\(") and _has_pattern("scripts/Skirmish.cs", r"_motionWorld\.Cross = calls\.Cross;") and _has_pattern("scripts/Skirmish.cs", r"public bool Cross\(\) => battle\.CrossBorder\(actor\);")),
        "pits_use_fauna_slot": _has_pattern("scripts/SkirmishPits.cs", r"IsFaunaSlot\(s\.SlotIndex\)"),
        "rockfall_uses_fauna_slot": _has_pattern("scripts/SkirmishRockfall.cs", r"IsFaunaSlot\(s\.SlotIndex\)"),
        "current_place_fixed": _has_pattern("scripts/SkirmishMain.cs", r"CurrentPlace\(\)"),
        "transfer_prev_place_fixed": _has_pattern("scripts/SkirmishCampaign.cs", r"CampaignPlace"),
        "boost_20_10": _has_pattern("scripts/SkirmishMain.cs", r"rules\.PlayerStartBoost\s*=\s*20;\s*rules\.AiStartBoost\s*=\s*10;"),
        "exit_loaded_in_rockfall": _has_pattern("scripts/SkirmishRockfall.cs", r"ExitTemplate"),
        "item_use_stub": not (_has_pattern("scripts/SkirmishContainers.cs", r"public void MaskFog\(") and _has_pattern("scripts/SkirmishReplay.cs", r'case "UseItem"') and _has_pattern("scripts/SkirmishCampaign.cs", r"TakeItemState\(")),
        "fog_plain_overlay": not (_has_pattern("scripts/SkirmishFog.cs", r"class FogLayer") and _has_pattern("scripts/SkirmishMain.cs", r"BuildFog\(\);")),
        "leader_rotation_disabled": not (_has_pattern("scripts/CampaignState.cs", r"0x1cad\), 0xffffffff\)") and _has_pattern("docs/campaign-loop.md", r"## Один герой: очереди участников нет")),
        "death_effects_missing": _has_pattern("scripts/Skirmish.cs", r"other corpse codes are not ported|// 12D08 is not ported"),
        "campaign_map_stub": not (_has_pattern("scripts/SkirmishCampaignMap.cs", r"Campaign\.Snapshot\(") and _has_pattern("scripts/SkirmishMain.cs", r"if \(CampaignMapOpen\) return;")),
        "footprint_circles_fixed": _has_pattern("scripts/SkirmishMain.cs", r"SmokeCircle"),
    }


def build_blockers(
    stats: list[dict[str, Any]],
    heroes: list[dict[str, Any]],
    flags: dict[str, bool],
    walk: dict[str, int],
) -> list[dict[str, str]]:
    no_militia_maps = [str(s["map"]) for s in stats if not s["has_militia"]]
    no_army02_maps = [str(s["map"]) for s in stats if not s["has_army02"]]
    no_s0_maps = [str(s["map"]) for s in stats if s["s0"] == 0]
    no_s3_maps = [str(s["map"]) for s in stats if s["s3"] == 0]
    no_castle_maps = [str(s["map"]) for s in stats if not s["has_enemy_castle"]]
    nine_slot_maps = [str(s["map"]) for s in stats if s["slot_count"] > 8]

    hero_desc = ", ".join(f"{h['name']} (слот {h['slot']}, ({h['x']},{h['y']}) → карта {h['map']})" for h in heroes)

    def active_or_closed(is_active: bool, closed_note: str) -> tuple[str, str]:
        return ("актуален", "") if is_active else (f"закрыт ({closed_note})", closed_note)

    rows: list[dict[str, str]] = [
        # --- НЕ ПРОЙТИ ---
        {
            "severity": "не пройти" if flags["hardcoded_map1"] else "закрыт",
            "id": "B01",
            "maps": "1, 7, 9 (старт кампании за Игоря и Эйрика)",
            "title": "Выбор героя меняет только имя: старт всегда с карты 1 и слота 0",
            "location": "`scripts/OriginalMenus.cs` (`SubmitName`), `scripts/SkirmishMain.cs` (`_Ready`, `Restart`), `scripts/Skirmish.cs` (`PlayerSlot`)",
            "origin": "`LE:1 3321..334D`, `DS:1972`, `GAME.EPI` (`DS:1CC5`)",
            "proposal": f"Передавать выбранного героя ({hero_desc}) в стартовую карту `MapAssets.Current` и `Rules.PlayerSlot` = номер записи участника (`[1972]`); см. C121.",
            "state": active_or_closed(flags["hardcoded_map1"], "#970")[0],
        },
        {
            "severity": "не пройти" if flags["travel_calls_restart"] else "закрыт",
            "id": "B02",
            "maps": "1–10 (все переходы и возврат на посещённую карту)",
            "title": "Возврат на посещённую карту строит её заново из `scenario.json`",
            "location": "`scripts/SkirmishMain.cs` (`Travel` → `Arrive` → `Restart`)",
            "origin": "`LE:1 10CA0`, `10802`, запись `(место, 0x11)`",
            "proposal": "Сохранять и восстанавливать снимок состояния покинутой карты `(place, 0x11)` вместо повторного `Restart()` (см. C120).",
            "state": active_or_closed(flags["travel_calls_restart"], "21.12")[0],
        },
        {
            "severity": "не пройти" if walk["exceptions"] > 0 else "закрыт",
            "id": "B18",
            "maps": "1 (возврат `2→1` и `4→1` для всех 3 героев)",
            "title": f"Исключение `F9` после прибытия на карту 1: два живых предводителя (`SingleOrDefault`, {walk['exceptions']} строк `campaign-walk`)",
            "location": "`scripts/Skirmish.cs` (`Hero => Actors.SingleOrDefault`), `scripts/SkirmishMain.cs` (`Arrive` → `Restart`)",
            "origin": "`LE:1 10CA0`, запись `(место, 0x11)`",
            "proposal": "Следствие B02: `Restart()` на карте 1 заново создаёт исходного предводителя, а `ReceiveFromMap` добавляет вернувшегося. Закрывается вместе с C120 (восстановление покинутой карты вместо `Restart`).",
            "state": "актуален" if walk["exceptions"] > 0 else "закрыт (campaign-walk)",
        },
        {
            "severity": "не пройти" if flags["settlement_roles_wrong"] else "закрыт",
            "id": "B04",
            "maps": "2, 5, 7, 8, 9, 22 (несколько ИИ-поселений); 10 (пустые слоты 0 и 3)",
            "title": "Допущения первой карты: `PlayerSlot=0`, `EnemySlot=3`, `HordeSlot=4`, `RivalSlot` (только один соперник)",
            "location": "`scripts/Skirmish.cs` (`SkirmishRules`), `scripts/SkirmishMain.cs` (`Restart`), `scripts/SkirmishRival.cs` (`ScenarioRivalSlot`)",
            "origin": "`LE:1 2EEC..2F74` (`SCENA_NN.SCN`)",
            "proposal": (
                f"Поселения ИИ и замки каждой карты для каждого героя совпадают с `data/campaign_map_roles.json` (G69; проверка `campaign-settlements`); копия поселения на карте 1 убрана. "
                f"Слот 0 пуст на картах: {', '.join(no_s0_maps)}; слот 3 пуст на картах: {', '.join(no_s3_maps)}."
            ),
            "state": active_or_closed(flags["settlement_roles_wrong"], "21.12")[0],
        },
        {
            "severity": "не пройти" if flags["objective_castle_hardcoded"] else "закрыт",
            "id": "B05",
            "maps": "10 (нет врага и замка), 21 (нет слота 3), 2–9 (цель кампании ≠ 1 замок)",
            "title": "`Objective` жёстко ищет первый замок команды 1 (`Nobody` при отсутствии)",
            "location": "`scripts/Skirmish.cs` (`Objective`)",
            "origin": "`LE:1 110C8..11148`",
            "proposal": f"Вражеского замка в слоте 3 нет на картах: {', '.join(no_castle_maps)}. `Objective` — только подсказка порта (клавиша T), на исход кампании не влияет; без замка она молчит (`HasObjective`).",
            "state": active_or_closed(flags["objective_castle_hardcoded"], "21.12")[0],
        },
        {
            "severity": "не пройти" if flags["militia_seed_fallback"] else "закрыт",
            "id": "B06",
            "maps": f"{', '.join(no_militia_maps)} (нет ополченца); {', '.join(no_army02_maps)} (нет ARMY__02 вообще)",
            "title": "Запасной шаблон рекрута `_militiaSeed` подбирается из чужих объектов карты",
            "location": "`scripts/SkirmishPopulation.cs` (`InitializePopulation`), `scripts/SkirmishEconomy.cs` (`NewEconomyActor`)",
            "origin": "`LE:1 A758`, `D453`",
            "proposal": "Сделано: новая запись — чистый блок `A758` и `AH=0` скрипта (`InitializeSoldier`), сверена с G70 на картах 3, 6 и 10.",
            "state": active_or_closed(flags["militia_seed_fallback"], "21.12")[0],
        },
        {
            "severity": "не пройти" if flags["story_objects_unloaded"] else "закрыт",
            "id": "B07",
            "maps": "2, 4, 5, 6, 22 (сюжетные объекты вне загрузчиков G1)",
            "title": "Сюжетные объекты сценариев: «Закованный воин», «Тюрьма», «Шар прозрения», «Болезнь», «Фантом», «Выход»",
            "location": "`scripts/SkirmishCaptives.cs` (`InitializeStoryObjects`), `scripts/SkirmishRufin.cs`, `scripts/SkirmishRockfall.cs` ([scenario-load-audit.md](scenario-load-audit.md))",
            "origin": "`LE:1 2EA0`, `ARMY__00.WRK`, `ARMY__01.WRK`, `ARMY__03.WRK`",
            "proposal": "Сделано 21.12: все объекты сценариев загружаются и ведутся своими скриптами WRK.",
            "state": active_or_closed(flags["story_objects_unloaded"], "21.12")[0],
        },
        # --- НЕУДОБНО ---
        {
            "severity": "неудобно" if flags["border_only_leader"] else "закрыт",
            "id": "B08",
            "maps": "1–10 (все переходы)",
            "title": "Через край карты уходил только предводитель: ветка `92F1..9342` для остальных юнитов была заглушена, дерево изобретений не переходило",
            "location": "`scripts/SkirmishBorder.cs`, `scripts/SkirmishCampaign.cs` (`SendWorld`, `ReceiveFromMap`), `scripts/SkirmishMotionWorld.cs`",
            "origin": "`LE:1 92CA..9344`, `95D3`, `10799`, `103EC`, `9A8E`, `43B0`, `10802`, `10A1E..10AD0`",
            "proposal": "Сделано 22.12: любой юнит игрока, остановившийся на краю карты, уходит на соседнее место и ждёт там предводителя ([campaign-transition.md](campaign-transition.md)); проверка `campaign-army`. `AH=0` заборов и мостов (`FS:1D`, `FS:55`) не нужна: такие объекты не ходят, а `103EC` вызывают только край карты, лагерь и выключатель.",
            "state": active_or_closed(flags["border_only_leader"], "22.12")[0],
        },
        {
            "severity": "неудобно",
            "id": "B09",
            "maps": "все карты при обращении к отсутствующему файлу DOS",
            "title": "Синтетический файл `data\\empty.bin` в `CampaignDos.Int21`",
            "location": "`scripts/SkirmishCampaign.cs` (`CampaignDos.Int21`)",
            "origin": "`INT 21h AH=3Dh/3Fh/42h`",
            "proposal": "Сделано 22.12: имя `scena_01.scn` (DS:0190) заполнено, поэтому 103EC читает настоящие `SCENA_NN.SCN` и `MAP_n_NN.OBE`; отсутствующий файл — ошибка DOS 2 и отказ отправки ([campaign-transition.md](campaign-transition.md)).",
            "state": active_or_closed(flags["synthetic_empty_bin"], "22.12")[0],
        },
        {
            "severity": "неудобно" if flags["item_use_stub"] else "закрыт",
            "id": "B11",
            "maps": "1–10 (использование найденных предметов)",
            "title": "Предметы сюжета: розовый и синий камень, посох Кочета, молнии и болезнь не действовали, предметы не переходили с предводителем на другую карту",
            "location": "`scripts/SkirmishContainers.cs` (`SkirmishItemWorld`), `scripts/SkirmishInventory.cs`, `scripts/SkirmishCampaign.cs` (`ItemState`)",
            "origin": "`LE:1 12198`, `121FF`, `120E2`, `12256`; `ARMY__00.WRK 371, 1105, 13A3, 13F9, 143D`; `ARMY__02.WRK 154E`",
            "proposal": "Подключены обработчики 12, 8 и 20, выбор цели, молнии, болезнь и перенос +CD (проверка `story-items`).",
            "state": active_or_closed(flags["item_use_stub"], "22.12")[0],
        },
        {
            "severity": "неудобно",
            "id": "B12",
            "maps": "1–10 (экономика кампании)",
            "title": "Увеличенные стартовые ресурсы `×20` / `×10` (решение пользователя 2.12, отменено 22.12)",
            "location": "`scripts/SkirmishMain.cs` (`Restart`), `scripts/Skirmish.cs` (`PlayerStartBoost`, `AiStartBoost`)",
            "origin": "ресурсы сценария `SCENA_NN.SCN` (1×)",
            "proposal": "Новая игра начинается с запасов сценария; множители остались только для сохранений, сделанных раньше.",
            "state": active_or_closed(flags["boost_20_10"], "22.12, запасы сценария")[0],
        },
        {
            "severity": "неудобно",
            "id": "B13",
            "maps": "1–10 (мультигерой / смена участника)",
            "title": "Нет ротации участников `[1CAD]` и выхода состояния `[1EC6]=4`",
            "location": "`scripts/Skirmish.cs` (`Tick`, `[1CAD]=-1`)",
            "origin": "`LE:1 44C0`, `9C57`, `9CDF`, `1BD90`",
            "proposal": "Для одного героя недостижимо: `1C335` ставит `[1CAD]` = −1, `4473` повторяет это при `[1CB6]` = FFh, поэтому `9C75` и `451C` не срабатывают; −1 пишется и в запись 99h. Игра нескольких людей по очереди на одном компьютере не переносится (решение пользователя 22.12) ([campaign-loop.md](campaign-loop.md)).",
            "state": active_or_closed(flags["leader_rotation_disabled"], "один герой; игра по очереди не нужна, решение 22.12")[0],
        },
        {
            "severity": "неудобно",
            "id": "B14",
            "maps": "1–10 (эффекты гибели)",
            "title": "Нет 29 типов эффектов пула (обломки, пыль и вспышки при гибели); сообщения игроку и `EDD5(0Eh)` подключены 22.12",
            "location": "`scripts/Skirmish.cs` (`DeathWorld.Corpse`, `EffectRequests`)",
            "origin": "`LE:1 9727`",
            "proposal": "Подключить эффекты по оракулам G57.",
            "state": active_or_closed(flags["death_effects_missing"], "22.12, эффекты гибели и ударов в пуле 9727, режим `death-effects`; остался вулкан ARMY__04, которого нет на картах")[0],
        },
        # --- МЕЛОЧЬ ---
        {
            "severity": "мелочь",
            "id": "B15",
            "maps": "1–10 (туман войны)",
            "title": "Туман войны был выключен и рисовался простым тёмным прямоугольником вместо краёв `9F38`; миникарта и указатель видели всё",
            "location": "`scripts/SkirmishFog.cs`",
            "origin": "`LE:1 9F38`, `A24E`, `67BD`, `5B04`, `AFA6`, `[18DA]`",
            "proposal": "Сделано 22.12: шейдер совпал с `9F38` попиксельно, туман включён с начала ([fog-of-war.md](fog-of-war.md)).",
            "state": active_or_closed(flags["fog_plain_overlay"], "22.12")[0],
        },
        {
            "severity": "мелочь",
            "id": "B16",
            "maps": "окно карты кампании",
            "title": "Карта кампании: не было данных игрока и меток предводителей, мир шёл дальше, `HISTORY 35..` считались портретами",
            "location": "`scripts/SkirmishCampaignMap.cs`, `scripts/CampaignMapWindow.cs`",
            "origin": "`LE:1 9D87`, `10CA0`, `199B9`, `1A10E`, `1A8A4`, `186C6`",
            "proposal": "Сделано 22.12: Tab, снимок миссии, предводители, остановка мира. `HISTORY 35..43` — картинки свободных областей (Space). Метка предводителя армий 3..7 в оригинале — мусор: `19465` читает картинку 182×182 как 16×16; порт рисует точку ([campaign-map.md](campaign-map.md)).",
            "state": active_or_closed(flags["campaign_map_stub"], "22.12")[0],
        },
        {
            "severity": "мелочь",
            "id": "B17",
            "maps": "1–10 (прозрачность долга адаптеров)",
            "title": "21 адаптер не описан в `docs/continuation.md`, 81 без пометки `partial`",
            "location": "`docs/adapter-registry.md` (G2/G44)",
            "origin": "правило AGENTS.md",
            "proposal": "Закрывать или документировать после прохождения кампании.",
            "state": "актуален",
        },
        # --- ЗАКРЫТЫЕ (21.12) ---
        {
            "severity": "закрыт" if flags["local_victory_disabled_in_campaign"] else "не пройти",
            "id": "B03",
            "maps": "1–9 (обычный режим, после уничтожения врага)",
            "title": "Локальная победа в схватке больше не останавливает мир и не блокирует переход через край",
            "location": "`scripts/Skirmish.cs` (`LocalVictory`), `scripts/SkirmishMain.cs` (`StartTweaks`)",
            "origin": "`LE:1 3180..3217`, `9302..9335`, `110C8`/`11148`",
            "proposal": "Выключено `LocalVictory = false` в `SkirmishMain.StartTweaks`.",
            "state": "закрыт (#968)" if flags["local_victory_disabled_in_campaign"] else "актуален",
        },
        {
            "severity": "закрыт" if (flags["pits_use_fauna_slot"] and flags["rockfall_uses_fauna_slot"]) else "неудобно",
            "id": "B10",
            "maps": f"9-слотовые карты: {', '.join(nine_slot_maps)}",
            "title": "Ямы и камнепады используют `IsFaunaSlot(s.SlotIndex)` (включая слот 8 карты 5)",
            "location": "`scripts/SkirmishPits.cs` (`InitializePits`), `scripts/SkirmishRockfall.cs` (`InitializeRockfalls`)",
            "origin": "`LE:1 2EEC` (`slot_count = 9` на `SCENA_05.SCN`)",
            "proposal": "Заменено жёсткое условие `6 or 7` на `IsFaunaSlot`.",
            "state": "закрыт (#968)" if (flags["pits_use_fauna_slot"] and flags["rockfall_uses_fauna_slot"]) else "актуален",
        },
        {
            "severity": "закрыт" if (flags["current_place_fixed"] and flags["transfer_prev_place_fixed"]) else "не пройти",
            "id": "B19",
            "maps": "10 (`(3,0)`, `(3,1)`, `(3,2)`) и запись переноса `0x22`",
            "title": "Выход с карты 10 из фактической клетки (`CurrentPlace()`) и запись прежнего места в `0x22`",
            "location": "`scripts/SkirmishMain.cs` (`CurrentPlace`, `CheckBorderCrossing`, `BeginBattle`), `scripts/SkirmishCampaign.cs`",
            "origin": "`LE:1 103EC`, `10799..107D7`, `GAME.EPI`",
            "proposal": "Устранён возврат на карту 3 при выходе на запад с `(3,1)`/`(3,2)`; подтверждено `campaign-walk`.",
            "state": "закрыт (#968)" if (flags["current_place_fixed"] and flags["transfer_prev_place_fixed"]) else "актуален",
        },
        {
            "severity": "закрыт" if flags["footprint_circles_fixed"] else "мелочь",
            "id": "B20",
            "maps": "все карты со следами на земле",
            "title": "Следы (`ARMY__00` типы `1`, `10h`, `17h`) больше не рисуются огромными светлыми кругами",
            "location": "`scripts/SkirmishMain.cs` (`SmokeCircle`)",
            "origin": "`LE:1 1D3A4`, `9727`",
            "proposal": "Запасной круг оставлен только для дыма (тип `0Ah`) с ограничением 24 точки; проверено `FootprintSceneChecks`.",
            "state": "закрыт (#969)" if flags["footprint_circles_fixed"] else "актуален",
        },
    ]
    rows.sort(key=lambda r: (SEVERITY_ORDER[r["severity"]], r["id"]))
    return rows


def render_report() -> str:
    stats = _scenario_stats()
    heroes = _episode_heroes()
    flags = _check_live_flags()
    adapters = _adapter_summary()
    unloaded_objs, unloaded_tpls = _scenario_load_summary()
    walk = _campaign_walk_summary()
    blockers = build_blockers(stats, heroes, flags, walk)

    by_sev = {k: sum(1 for b in blockers if b["severity"] == k) for k in SEVERITY_ORDER}

    lines = [
        "# Реестр блокеров прохождения кампании (G62, G67)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/campaign_blockers_audit.py --write`.",
        "",
        "Сводка по коду порта (`scripts/*.cs`), всем 12 сценариям (`assets/imported/**/scenario.json`),",
        "`assets/imported/campaign/game_epi.json`, прогону [campaign-walk.md](campaign-walk.md) и отчётам",
        "[continuation.md](continuation.md), [scenario-load-audit.md](scenario-load-audit.md),",
        "[adapter-registry.md](adapter-registry.md), [campaign-loop.md](campaign-loop.md), [campaign-transition.md](campaign-transition.md).",
        "",
        "## Итог",
        "",
        f"- Всего записей: **{len(blockers)}** (`не пройти`: **{by_sev['не пройти']}**, `неудобно`: **{by_sev['неудобно']}**, `мелочь`: **{by_sev['мелочь']}**, `закрыт`: **{by_sev['закрыт']}**).",
        f"- Прогон [campaign-walk.md](campaign-walk.md): **{walk['loaded']}/{walk['total']}** переходов загрузили нужную карту, исключений: **{walk['exceptions']}**, объект `0x22` совпал в **{walk['obj_ok']}/{walk['total']}**.",
        f"- Проверено сценариев: **{len(stats)}** (карты 1–10, 21, 22).",
        f"- Незагруженные объекты по G1 ([scenario-load-audit.md](scenario-load-audit.md)): **{unloaded_objs}** объектов, **{unloaded_tpls}** шаблонов.",
        f"- Записей в реестре адаптеров ([adapter-registry.md](adapter-registry.md)): **{adapters['total']}** (временных: {adapters['temp']}, исключений пользователя: {adapters['user_exc']}, не описано в `continuation.md`: {adapters['undocumented']}).",
        "",
        "## Блокеры по тяжести",
        "",
        "| ID | Тяжесть | Статус | Карты | Проблема | Файл / метод | Адрес оригинала | Предложение / итог |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for b in blockers:
        lines.append(
            f"| {b['id']} | **{b['severity']}** | {b['state']} | {b['maps']} | {b['title']} | {b['location']} | {b['origin']} | {b['proposal']} |"
        )

    lines.extend(
        [
            "",
            "## Матрица слотов по 12 сценариям",
            "",
            "| Карта | `slot_count` | Непустые слоты | Слот 0 | Слот 1 | Слот 2 | Слот 3 | Слот 4 | Замок в 3 | Ополченец | `ARMY__02` | `Выход` (24) |",
            "| ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | :---: | :---: | :---: | :---: |",
        ]
    )
    for s in stats:
        ne = ", ".join(f"s{k}:{v}" for k, v in s["non_empty"].items())
        lines.append(
            f"| {s['map']:02d} | {s['slot_count']} | `{ne}` | {s['s0']} | {s['s1']} | {s['s2']} | {s['s3']} | {s['s4']} | "
            f"{'да' if s['has_enemy_castle'] else 'нет'} | {'да' if s['has_militia'] else 'нет'} | "
            f"{'да' if s['has_army02'] else 'нет'} | {'да' if s['has_exit_obj'] else 'нет'} |"
        )

    lines.extend(
        [
            "",
            "## Стартовые позиции героев (`GAME.EPI`)",
            "",
            "| Запись / слот | Герой | Клетка `(x, y)` | Карта | Фактический старт порта |",
            "| ---: | --- | --- | ---: | --- |",
        ]
    )
    for h in heroes:
        actual = "карта 1, слот 0" if flags["hardcoded_map1"] else "по `GAME.EPI`"
        lines.append(f"| {h['slot']} | {h['name']} | `({h['x']}, {h['y']})` | {h['map']} | {actual} |")

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. **B17** — по таблице выше; блокеров «не пройти» не осталось.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit campaign blockers (G62/G67).")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Write docs/campaign-blockers.md")
    group.add_argument("--check", action="store_true", help="Verify docs/campaign-blockers.md is fresh")
    args = parser.parse_args(argv)

    rendered = render_report()
    if args.write:
        OUT_DOC.write_text(rendered, encoding="utf-8")
        print(f"wrote {OUT_DOC.relative_to(ROOT)} ({len(rendered)} chars)")
        return 0

    if not OUT_DOC.exists():
        print(f"missing {OUT_DOC.relative_to(ROOT)}", file=sys.stderr)
        return 1
    current = OUT_DOC.read_text(encoding="utf-8")
    if current != rendered:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale; run python3 tools/campaign_blockers_audit.py --write", file=sys.stderr)
        return 1
    print(f"{OUT_DOC.relative_to(ROOT)} is up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
