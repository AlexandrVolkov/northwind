#!/usr/bin/env python3
"""G62: audit campaign playability blockers across port code, scenarios, and docs."""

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

SEVERITY_ORDER = {"не пройти": 0, "неудобно": 1, "мелочь": 2}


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


def _check_live_flags() -> dict[str, bool]:
    return {
        "hardcoded_map1": _has_pattern("scripts/SkirmishMain.cs", r"GameSession\.NewGame\)\s*\{\s*MapAssets\.Current\s*=\s*1;"),
        "default_player_slot_0": _has_pattern("scripts/Skirmish.cs", r"public int PlayerSlot \{ get; set; \}"),
        "default_enemy_slot_3": _has_pattern("scripts/Skirmish.cs", r"public int EnemySlot \{ get; set; \} = 3;"),
        "hardcoded_horde_4": _has_pattern("scripts/SkirmishMain.cs", r"rules\.HordeSlot\s*=\s*4;"),
        "rival_map1_copy": _has_pattern("scripts/SkirmishMain.cs", r"rules\.RivalSlot\s*=\s*MapAssets\.Current\s*==\s*1\b[^?;]*\?\s*1"),
        "travel_calls_restart": _has_pattern("scripts/SkirmishMain.cs", r"MapAssets\.Current\s*=\s*next;.*Restart\(\);"),
        "skirmish_victory_blocks_exit": _has_pattern("scripts/Skirmish.cs", r'Outcome\s*=\s*"Победа — вражеское поселение разбито"'),
        "border_blocked_on_outcome": _has_pattern("scripts/SkirmishMain.cs", r'Battle\.Outcome\s*!=\s*""\)\s*return false;'),
        "objective_castle_hardcoded": _has_pattern("scripts/Skirmish.cs", r'TemplateName\s*==\s*"Замок"\)\s*\?\?\s*SkirmishActor\.Nobody'),
        "militia_seed_fallback": _has_pattern("scripts/SkirmishPopulation.cs", r"_militiaSeed\s*=\s*all\.FirstOrDefault"),
        "synthetic_empty_bin": _has_pattern("scripts/SkirmishCampaign.cs", r"data\\\\empty\.bin"),
        "send_adapter_9a8e": _has_pattern("scripts/SkirmishCampaign.cs", r"9A8E/43B0"),
        "arrive_adapter_a758": _has_pattern("scripts/SkirmishCampaign.cs", r"A758"),
        "pits_ignore_slot8": _has_pattern("scripts/SkirmishPits.cs", r"s\.SlotIndex is 6 or 7"),
        "rockfall_ignores_slot8": _has_pattern("scripts/SkirmishRockfall.cs", r"s\.SlotIndex is 6 or 7"),
        "boost_20_10": _has_pattern("scripts/SkirmishMain.cs", r"rules\.PlayerStartBoost\s*=\s*20;\s*rules\.AiStartBoost\s*=\s*10;"),
        "exit_loaded_in_rockfall": _has_pattern("scripts/SkirmishRockfall.cs", r"ExitTemplate"),
        "item_use_stub": _has_pattern("scripts/SkirmishContainers.cs", r"ADAPTER: the use of items"),
        "fog_plain_overlay": _has_pattern("scripts/SkirmishMain.cs", r"private bool _showFog;"),
        "leader_rotation_disabled": _has_pattern("scripts/Skirmish.cs", r"no rotation of the participants in the port"),
        "defeat_audio_missing": _has_pattern("docs/campaign-loop.md", r"EDD5\(0Eh\).*не воспроизводится"),
    }


def build_blockers(
    stats: list[dict[str, Any]],
    heroes: list[dict[str, Any]],
    flags: dict[str, bool],
) -> list[dict[str, str]]:
    no_militia_maps = [str(s["map"]) for s in stats if not s["has_militia"]]
    no_army02_maps = [str(s["map"]) for s in stats if not s["has_army02"]]
    no_s0_maps = [str(s["map"]) for s in stats if s["s0"] == 0]
    no_s3_maps = [str(s["map"]) for s in stats if s["s3"] == 0]
    no_castle_maps = [str(s["map"]) for s in stats if not s["has_enemy_castle"]]
    nine_slot_maps = [str(s["map"]) for s in stats if s["slot_count"] > 8]

    hero_desc = ", ".join(f"{h['name']} (слот {h['slot']}, ({h['x']},{h['y']}) → карта {h['map']})" for h in heroes)

    def status(flag: bool) -> str:
        return "актуален" if flag else "снят (проверить)"

    rows: list[dict[str, str]] = [
        # --- НЕ ПРОЙТИ ---
        {
            "severity": "не пройти",
            "id": "B01",
            "maps": "1, 7, 9 (старт кампании за Игоря и Эйрика)",
            "title": "Выбор героя меняет только имя: старт всегда с карты 1 и слота 0",
            "location": "`scripts/OriginalMenus.cs` (`SubmitName`), `scripts/SkirmishMain.cs` (`_Ready`, `Restart`), `scripts/Skirmish.cs` (`PlayerSlot`)",
            "origin": "`LE:1 3321..334D`, `DS:1972`, `GAME.EPI` (`DS:1CC5`)",
            "proposal": f"Передавать выбранного героя ({hero_desc}) в стартовую карту `MapAssets.Current` и `Rules.PlayerSlot` = номер записи участника (`[1972]`); перенести начальную память кампании (см. `#965`/C121).",
            "state": status(flags["hardcoded_map1"] and flags["default_player_slot_0"]),
        },
        {
            "severity": "не пройти",
            "id": "B02",
            "maps": "1–10 (все переходы и возврат на посещённую карту)",
            "title": "Возврат на посещённую карту строит её заново из `scenario.json`",
            "location": "`scripts/SkirmishMain.cs` (`Travel` → `Arrive` → `Restart`)",
            "origin": "`LE:1 10CA0`, `10802`, запись `(место, 0x11)`",
            "proposal": "Сохранять и восстанавливать снимок состояния покинутой карты `(place, 0x11)` вместо повторного `Restart()` из чистого `scenario.json` (см. `#965`/C120).",
            "state": status(flags["travel_calls_restart"]),
        },
        {
            "severity": "не пройти",
            "id": "B03",
            "maps": "1–9 (обычный режим, после уничтожения врага)",
            "title": "Локальная победа в схватке останавливает мир и блокирует переход через край карты",
            "location": "`scripts/Skirmish.cs` (`Tick`, `Outcome`), `scripts/SkirmishMain.cs` (`CheckBorderCrossing`)",
            "origin": "`LE:1 3180..3217`, `9302..9335`, `110C8`/`11148`",
            "proposal": "В оригинале уничтожение одного вражеского поселения не ставит `[1EC6]=3` и не останавливает цикл: выход с карты должен оставаться открытым, а победа кампании наступать только по `110C8`/`11148` (≥7 регионов без врагов и пустой 3-й) или выходу карты 10 (`ARMY__00 24`).",
            "state": status(flags["skirmish_victory_blocks_exit"] and flags["border_blocked_on_outcome"]),
        },
        {
            "severity": "не пройти",
            "id": "B04",
            "maps": "2, 5, 7, 8, 9, 22 (несколько ИИ-поселений); 10 (пустые слоты 0 и 3)",
            "title": "Допущения первой карты: `PlayerSlot=0`, `EnemySlot=3`, `HordeSlot=4`, `RivalSlot` (только один соперник)",
            "location": "`scripts/Skirmish.cs` (`SkirmishRules`), `scripts/SkirmishMain.cs` (`Restart`), `scripts/SkirmishRival.cs` (`ScenarioRivalSlot`)",
            "origin": "`LE:1 2EEC..2F74` (`SCENA_NN.SCN`)",
            "proposal": (
                f"Убрать жёсткие значения `PlayerSlot=0`/`EnemySlot=3`/`HordeSlot=4` и копию слота 1 на карте 1. "
                f"Слот 0 пуст на картах: {', '.join(no_s0_maps)}; слот 3 пуст на картах: {', '.join(no_s3_maps)}. "
                f"Создавать все поселения сценария по записям участников `SCENA_NN.SCN` (G50/G58), не ограничиваясь одним `RivalSlot`."
            ),
            "state": status(flags["default_enemy_slot_3"] and flags["hardcoded_horde_4"] and flags["rival_map1_copy"]),
        },
        {
            "severity": "не пройти",
            "id": "B05",
            "maps": "10 (нет врага и замка), 21 (нет слота 3), 2–9 (цель кампании ≠ 1 замок)",
            "title": "`Objective` жёстко ищет первый замок команды 1 (`Nobody` при отсутствии)",
            "location": "`scripts/Skirmish.cs` (`Objective`)",
            "origin": "`LE:1 110C8..11148`",
            "proposal": f"Вражеского замка в слоте 3 нет на картах: {', '.join(no_castle_maps)}. Определять цель по состоянию регионов кампании и событиям карт (например, `ARMY__00 24` «Выход» на карте 10), а не по `Team == 1 && TemplateName == \"Замок\"`.",
            "state": status(flags["objective_castle_hardcoded"]),
        },
        {
            "severity": "не пройти",
            "id": "B06",
            "maps": f"{', '.join(no_militia_maps)} (нет ополченца); {', '.join(no_army02_maps)} (нет ARMY__02 вообще)",
            "title": "Запасной шаблон рекрута `_militiaSeed` подбирается из чужих объектов карты",
            "location": "`scripts/SkirmishPopulation.cs` (`InitializePopulation`), `scripts/SkirmishEconomy.cs` (`NewEconomyActor`)",
            "origin": "`LE:1 A758`, `D453`",
            "proposal": "На картах без ополченца (`ARMY__02 0`) и особенно без `ARMY__02` (карта 10) инициализировать новые записи из `templates.json` и `A758`, а не копированием случайного объекта сценария `all.First()`.",
            "state": status(flags["militia_seed_fallback"]),
        },
        {
            "severity": "не пройти",
            "id": "B07",
            "maps": "1–10 (сюжетные объекты вне списка загрузчиков G1)",
            "title": "Сюжетные объекты сценариев не загружаются: «Закованный воин», «Тюрьма», «Шар прозрения», «Болезнь», «Фантом»",
            "location": "`scripts/Skirmish.cs`, `scripts/SkirmishHorde.cs`, `scripts/SkirmishScenery.cs` (отчёт [scenario-load-audit.md](scenario-load-audit.md))",
            "origin": "`LE:1 2EA0`, `ARMY__00.WRK`, `ARMY__01.WRK`, `ARMY__03.WRK`",
            "proposal": "Подключить загрузку `ARMY__01 20/21` в слоте 6 (карты 2, 6, 22), `ARMY__00 15` (карта 4), `ARMY__00 28` (карта 5) и `ARMY__03 3` (карта 1). Примечание: `ARMY__00 24` («Выход», карта 10) уже подхватывается отдельно в `SkirmishRockfall.cs`, но отсутствует в правилах G1.",
            "state": status(flags["exit_loaded_in_rockfall"]),
        },
        # --- НЕУДОБНО ---
        {
            "severity": "неудобно",
            "id": "B08",
            "maps": "1–10, 21–22 (все переходы и события переноса)",
            "title": "Заглушки переноса `9A8E/43B0` (`SendWorld`) и `A758` (`ArriveWorld`), неполный `ArrivalInit`",
            "location": "`scripts/SkirmishCampaign.cs` (`SendToMap`, `ReceiveFromMap`, `ArriveWorld.Allocate`, `ArrivalInit`)",
            "origin": "`LE:1 9A8E`, `43B0`, `A758`, `103EC`, `10802`",
            "proposal": "Подключить реальные снятие/постановку отпечатка `43B0`, `9A8E` и инициацию `AH=0` для заборов/мостов (`FS:1D`, `FS:55`), сейчас увеличивающих `ArrivalsWithoutInit`.",
            "state": status(flags["send_adapter_9a8e"] and flags["arrive_adapter_a758"]),
        },
        {
            "severity": "неудобно",
            "id": "B09",
            "maps": "все карты при обращении к отсутствующему файлу DOS",
            "title": "Синтетический файл `data\\empty.bin` в `CampaignDos.Int21`",
            "location": "`scripts/SkirmishCampaign.cs` (`CampaignDos.Int21`)",
            "origin": "`INT 21h AH=3Dh/3Fh/42h`",
            "proposal": "Все 12 `SCENA_XX.SCN` и `MAP_*.OBE` уже лежат в `assets/imported/campaign/`; для прочих имён (например, пустых или неописанных файлов) возвращать реальные байты или явную ошибку DOS вместо тихой подстановки 1 КБ `data\\empty.bin`.",
            "state": status(flags["synthetic_empty_bin"]),
        },
        {
            "severity": "неудобно",
            "id": "B10",
            "maps": f"9-слотовые карты: {', '.join(nine_slot_maps)}",
            "title": "Ямы и камнепады игнорируют 9-й слот (`slot 8`) на карте 5",
            "location": "`scripts/SkirmishPits.cs` (`InitializePits`), `scripts/SkirmishRockfall.cs` (`InitializeRockfalls`)",
            "origin": "`LE:1 2EEC` (`slot_count = 9` на `SCENA_05.SCN`)",
            "proposal": "Заменить жёсткое условие `s.SlotIndex is 6 or 7` на `IsFaunaSlot(s.SlotIndex)` (включая `_lastSlot` при `slot_count > 8`), чтобы ловушки и камнепады последнего участника тоже загружались.",
            "state": status(flags["pits_ignore_slot8"] and flags["rockfall_ignores_slot8"]),
        },
        {
            "severity": "неудобно",
            "id": "B11",
            "maps": "1–10 (использование найденных предметов)",
            "title": "Использование предметов из кувшинов/сундуков не имеет режима прицеливания",
            "location": "`scripts/SkirmishContainers.cs` (`Give`)",
            "origin": "`LE:1 AC63`, `DAT[77]`",
            "proposal": "Реализовать режим выбора цели при использовании предметов из окна инвентаря (сейчас адаптер выдаёт предмет без полноценного прицеливания).",
            "state": status(flags["item_use_stub"]),
        },
        {
            "severity": "неудобно",
            "id": "B12",
            "maps": "1–10 (экономика кампании)",
            "title": "Увеличенные стартовые ресурсы `×20` / `×10` (решение пользователя 2.12)",
            "location": "`scripts/SkirmishMain.cs` (`Restart`), `scripts/Skirmish.cs` (`PlayerStartBoost`, `AiStartBoost`)",
            "origin": "ресурсы сценария `SCENA_NN.SCN` (1×)",
            "proposal": "Для честного прохождения кампании добавить переключатель/режим `1×` (или вернуть `1×` по умолчанию в обычном режиме, оставив ускорение только как опцию).",
            "state": status(flags["boost_20_10"]),
        },
        {
            "severity": "неудобно",
            "id": "B13",
            "maps": "1–10 (мультигерой / смена участника)",
            "title": "Нет ротации участников `[1CAD]` и выхода состояния `[1EC6]=4`",
            "location": "`scripts/Skirmish.cs` (`Tick`, `[1CAD]=-1`)",
            "origin": "`LE:1 44C0`, `9C57`, `9CDF`, `1BD90`",
            "proposal": "При прохождении за одного героя ротация не нужна; для полной совместимости с оригиналом (см. [campaign-loop.md](campaign-loop.md)) подключить `F44C0` и смену участника при нескольких живых героях.",
            "state": status(flags["leader_rotation_disabled"]),
        },
        {
            "severity": "неудобно",
            "id": "B14",
            "maps": "1–10 (окна и события поражения/победы)",
            "title": "Нет 29 типов эффектов пула и нет звука/сообщения `EDD5(0Eh)` при гибели предводителя",
            "location": "`scripts/Skirmish.cs` (`EffectRequests`), `scripts/SkirmishMain.cs` (`CampaignLeaderLost`, `CampaignWon`)",
            "origin": "`LE:1 9727`, `EDD5(0Eh)`, `3C61`",
            "proposal": "Подключить 29 недостающих типов эффектов по оракулам G57 ([missing-pool-effects-oracles.md](missing-pool-effects-oracles.md)) и реплики/звуки по [campaign-audio.md](campaign-audio.md).",
            "state": status(flags["defeat_audio_missing"]),
        },
        # --- МЕЛОЧЬ ---
        {
            "severity": "мелочь",
            "id": "B15",
            "maps": "1–10 (туман войны)",
            "title": "Туман войны рисуется простым тёмным прямоугольником вместо краёв `9F38`",
            "location": "`scripts/SkirmishMain.cs` (`_showFog`, `DrawBody`)",
            "origin": "`LE:1 9F38`, `[18DA]`",
            "proposal": "Подключить сглаженные края тумана `9F38` и проверить начальное открытие карты в обычном режиме.",
            "state": status(flags["fog_plain_overlay"]),
        },
        {
            "severity": "мелочь",
            "id": "B16",
            "maps": "окно карты кампании",
            "title": "Большие портретные метки лидеров `HISTORY 35..` рисуются жёлтой точкой",
            "location": "`scripts/CampaignMapWindow.cs` (`Sprite`)",
            "origin": "`LE:1 186C6`",
            "proposal": "Импортировать недостающие спрайты `HISTORY 35..` и заменить временную жёлтую точку.",
            "state": "актуален",
        },
        {
            "severity": "мелочь",
            "id": "B17",
            "maps": "1–10 (прозрачность долга адаптеров)",
            "title": "21 адаптер не описан в `docs/continuation.md`, 81 без пометки `partial`",
            "location": "`docs/adapter-registry.md` (G2/G44)",
            "origin": "правило AGENTS.md",
            "proposal": "Постепенно закрывать или документировать оставшиеся записи реестра адаптеров (приоритет — после прохождения кампании).",
            "state": "актуален",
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
    blockers = build_blockers(stats, heroes, flags)

    by_sev = {k: sum(1 for b in blockers if b["severity"] == k) for k in SEVERITY_ORDER}

    lines = [
        "# Реестр блокеров прохождения кампании (G62)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/campaign_blockers_audit.py --write`.",
        "",
        "Сводка по коду порта (`scripts/*.cs`), всем 12 сценариям (`assets/imported/**/scenario.json`),",
        "`assets/imported/campaign/game_epi.json` и отчётам [continuation.md](continuation.md),",
        "[scenario-load-audit.md](scenario-load-audit.md), [adapter-registry.md](adapter-registry.md),",
        "[campaign-loop.md](campaign-loop.md), [campaign-transition.md](campaign-transition.md).",
        "",
        "## Итог",
        "",
        f"- Всего блокеров: **{len(blockers)}** (`не пройти`: **{by_sev['не пройти']}**, `неудобно`: **{by_sev['неудобно']}**, `мелочь`: **{by_sev['мелочь']}**).",
        f"- Проверено сценариев: **{len(stats)}** (карты 1–10, 21, 22).",
        f"- Незагруженные объекты по G1 ([scenario-load-audit.md](scenario-load-audit.md)): **{unloaded_objs}** объектов, **{unloaded_tpls}** шаблонов.",
        f"- Записей в реестре адаптеров ([adapter-registry.md](adapter-registry.md)): **{adapters['total']}** (временных: {adapters['temp']}, исключений пользователя: {adapters['user_exc']}, не описано в `continuation.md`: {adapters['undocumented']}).",
        "",
        "## Блокеры по тяжести",
        "",
        "| ID | Тяжесть | Статус | Карты | Проблема | Файл / метод | Адрес оригинала | Предложение |",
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
            "1. **B01** — `scripts/SkirmishMain.cs` (`_Ready`, `Restart`) и `scripts/OriginalMenus.cs` (`SubmitName`): при новой игре брать стартовую карту и `PlayerSlot` из `GameSession.HeroRecord` и `GAME.EPI` (Олег → 1/0, Игорь → 7/1, Эйрик → 9/2). Проверить: тест нового старта за каждого из трёх героев.",
            "2. **B02** — `scripts/SkirmishMain.cs` (`Travel`, `Arrive`): сохранять состояние покидаемой карты `(place, 0x11)` и восстанавливать при возврате вместо `Restart()`. Проверить: переход `1 → 2 → 1` сохраняет изменения карты 1.",
            "3. **B03** — `scripts/Skirmish.cs` (`Tick`) и `scripts/SkirmishMain.cs` (`CheckBorderCrossing`): не останавливать цикл миссии и не блокировать выход через край карты при уничтожении одного вражеского замка; победу кампании ставить только по `110C8`/`11148` или выходу карты 10 (`ARMY__00 24`). Проверить: сквозной тест `campaign-walk`.",
            "4. **B04–B06** — `scripts/Skirmish.cs` (`SkirmishRules`, `Objective`), `scripts/SkirmishRival.cs` (`ScenarioRivalSlot`), `scripts/SkirmishPopulation.cs` (`InitializePopulation`): убрать жёсткие допущения карты 1 (`EnemySlot=3`, `HordeSlot=4`, `RivalSlot`, `Objective` = замок, `_militiaSeed`). Проверить: загрузка всех 12 карт включая 9-слотовую карту 5 и карту 10 без `ARMY__02`.",
            "5. **B07, B10** — `scripts/SkirmishPits.cs` (`InitializePits`), `scripts/SkirmishRockfall.cs` (`InitializeRockfalls`), `scripts/SkirmishHorde.cs`/`SkirmishScenery.cs`: включить `slot 8` на карте 5 через `IsFaunaSlot` и подключить недостающие сюжетные объекты из G1 (`ARMY__01 20/21`, `ARMY__00 15/28`, `ARMY__03 3`). Проверить: `python3 tools/scenario_load_audit.py --check` после обновления правил.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit campaign blockers (G62).")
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
