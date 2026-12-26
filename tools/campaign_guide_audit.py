#!/usr/bin/env python3
"""G79: generate docs/campaign-guide.md for players verifying the campaign map-by-map
from verified repository data (scenario.json, campaign_roles.json, campaign_map_roles.json, GAME.EPI)."""

from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DOC = ROOT / "docs" / "campaign-guide.md"

SCENARIO_FILES: dict[int, Path] = {
    1: ROOT / "assets" / "imported" / "scenario.json",
    **{n: ROOT / "assets" / "imported" / "maps" / f"{n:02d}" / "scenario.json" for n in (2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22)},
}

# Exact story/item/key templates with verified WRK/data references
STORY_TEMPLATES: dict[tuple[str, int], str] = {
    ("ARMY__00.DAT", 15): "Болезнь (`WRK 29B`, G68)",
    ("ARMY__00.DAT", 24): "Выход (`WRK 3A9`, `[1EC6]=3`, маска `7`)",
    ("ARMY__00.DAT", 28): "Шар прозрения (`WRK 488`, G68)",
    ("ARMY__00.DAT", 29): "Кувшин фантома (`SkirmishCaptives`)",
    ("ARMY__01.DAT", 20): "Закованный воин (`WRK F64`, освобождает Заговоренного `+31=8`)",
    ("ARMY__01.DAT", 21): "Тюрьма (`WRK FD1`, освобождает Заговоренного `+31=14h`)",
    ("ARMY__02.DAT", 2): "Замок",
    ("ARMY__02.DAT", 20): "Предводитель",
    ("ARMY__03.DAT", 3): "Фантом Олега (`WRK 212`, жизнь `7Fh×8`)",
    ("ARMY__03.DAT", 4): "Каменное лицо (`WRK 2B9`)",
    ("ARMY__03.DAT", 5): "Каменная стена (`WRK 3F8`)",
    ("ARMY__03.DAT", 7): "Живая елка (`WRK 624`)",
    ("ARMY__03.DAT", 9): "Сундук+сирен.",
    ("ARMY__03.DAT", 10): "Сундук+розов.",
    ("ARMY__03.DAT", 11): "Сундук+шар",
    ("ARMY__03.DAT", 13): "Маг Руфин",
    ("ARMY__03.DAT", 14): "Маг Онис",
    ("ARMY__03.DAT", 15): "Маг Ирвил",
    ("ARMY__03.DAT", 16): "Маг Мирон",
    ("ARMY__03.DAT", 17): "Маг Магус",
    ("ARMY__03.DAT", 18): "Маг Кевин",
    ("ARMY__03.DAT", 19): "Маг Гарик",
    ("ARMY__03.DAT", 20): "Маг Эфил",
    ("ARMY__03.DAT", 21): "Маг Кочет",
    ("ARMY__03.DAT", 22): "Маг Фарих",
    ("ARMY__03.DAT", 23): "Маг Закир",
    ("ARMY__03.DAT", 24): "Рукопись 1 (`DrawManuscript`)",
    ("ARMY__03.DAT", 25): "Рукопись 2 (`DrawManuscript`)",
    ("ARMY__03.DAT", 26): "Рукопись 3 (`DrawManuscript`)",
    ("ARMY__03.DAT", 27): "Дракон",
    ("ARMY__03.DAT", 29): "Сундук+птицы (`WRK 2A6B`)",
    ("ARMY__03.DAT", 30): "Кувшин+золото",
    ("ARMY__03.DAT", 33): "Кувшин+фантом (`WRK 2C6D`)",
    ("ARMY__03.DAT", 34): "Говорящий объект (`WRK 2D08`)",
}

# Verified natural BFS order from hero start to map 10 (GAME.EPI 4x3)
HERO_ROUTES: list[tuple[int, str, list[int]]] = [
    (0, "Олег", [1, 2, 3, 10]),
    (1, "Игорь", [7, 8, 9, 10]),
    (2, "Эйрик", [9, 10]),
]


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _map_story_objects(map_num: int) -> list[dict[str, Any]]:
    scen = _load_json(SCENARIO_FILES[map_num])
    out: list[dict[str, Any]] = []
    for s in scen["slots"]:
        slot = int(s["slot_index"])
        for o in s["objects"]:
            key = (o["template_file"], int(o["template_index"]))
            if key in STORY_TEMPLATES:
                out.append(
                    {
                        "slot": slot,
                        "label": STORY_TEMPLATES[key],
                        "tf": key[0],
                        "ti": key[1],
                        "x": int(o["raw_x"]) >> 5,
                        "y": int(o["raw_y"]) >> 5,
                    }
                )
    out.sort(key=lambda r: (r["slot"], r["label"], r["x"], r["y"]))
    return out


def _relations_summary(raw_map_roles: dict[str, Any], player_slot: int) -> tuple[str, str, str]:
    allies: list[str] = []
    enemies: list[str] = []
    neutrals: list[str] = []
    player_p = next((p for p in raw_map_roles["participants"] if p["slot"] == player_slot), None)
    if not player_p:
        return "—", "—", "—"
    for p in raw_map_roles["participants"]:
        sl = int(p["slot"])
        if sl == player_slot:
            continue
        name = p["name"] or "Звери"
        rel = int(player_p["relations"][sl])
        p_war = bool(int(player_p["war_mask"]) & (1 << sl))
        t_war = bool(int(p["war_mask"]) & (1 << player_slot))
        tag = f"s{sl} {name}"
        if p_war or t_war:
            enemies.append(tag)
        elif rel in (3, 4):
            allies.append(tag)
        else:
            neutrals.append(tag)
    return (
        ", ".join(allies) or "нет (по SCN)",
        ", ".join(enemies) or "нет в стартовой маске SCN",
        ", ".join(neutrals) or "нет",
    )


def render_report() -> str:
    epi = _load_json(ROOT / "assets" / "imported" / "campaign" / "game_epi.json")
    raw_roles = {int(s["map"]): s for s in _load_json(ROOT / "data" / "campaign_roles.json")["scenarios"]}
    map_roles = {int(m["map"]): m for m in _load_json(ROOT / "data" / "campaign_map_roles.json")["maps"]}
    story_by_map = {m: _map_story_objects(m) for m in sorted(SCENARIO_FILES)}

    lines = [
        "# Путеводитель по кампании для проверки игроком (G79)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/campaign_guide_audit.py --write`.",
        "Все факты взяты **только из проверенных данных репозитория**: `assets/imported/**/scenario.json`,",
        "`assets/imported/campaign/game_epi.json`, `data/campaign_roles.json`, `data/campaign_map_roles.json`,",
        "[b07-story-packs.md](b07-story-packs.md), [campaign-route.md](campaign-route.md),",
        "[campaign-texts.md](campaign-texts.md), [campaign-exit.md](campaign-exit.md).",
        "Неизвестные сюжетные связки помечены **«не доказано»** (без догадок и внешних описаний).",
        "",
        "## Как понять, что карта / кампания пройдена",
        "",
        "- **Промежуточные карты (1–9):** обязательного триггера «карта пройдена» с остановкой мира в оригинале **нет** (`LocalVictory = false`, `#968`). Карту можно покинуть через любой проходимый край сетки `GAME.EPI` (`D12C`: `(desc & 7) != 1`), чтобы перейти в соседний регион (`LE:1 10799..107D7`, [campaign-route.md](campaign-route.md)).",
        "- **Финальная победа (2 пути, `[1EC6] = 3`, запись `66h`):**",
        "  1. На **карте 10** (`SCENA_10.SCN`) подойти любым живым юнитом слотов `0..2` к выходу **`ARMY__00:24`** в клетках **`(18, 18)`** или **`(32, 38)`** (`WRK 3A9`, зона `sub ecx, 0x707; mov edx, 0xe0e` → `FS:14B`, раз в 64 тика; [campaign-exit.md](campaign-exit.md)).",
        "  2. Контроль регионов (`LE:1 110C8/11148`): **≥ 7** активных свободных регионов (нет вражеской армии с `+17h > 0x7CF` и `+59h == 0`) **и** 3-й регион (`(2, 0)` = **карта 3**) активен с `+17h <= 0x7CF`.",
        "- **Сюжетная последовательность обязательных квестов внутри карт 1–9:** **не доказано** (код `110C8` и `3A9` проверяет только регионы и выход карты 10).",
        "",
        "## Маршруты трёх героев (`GAME.EPI`, сетка `4×3`)",
        "",
        "Ниже приведён кратчайший путь от старта каждого героя до карты 10 (через любые соседние клетки можно также посещать остальные карты 1–9; возврат сохраняет мир покинутой карты, `#971`).",
        "",
        "**Путь без охраняемых проходов** (пройден ботом до победы, [campaign-finish.md](campaign-finish.md)): Олег 1 → 4 → 7 → 8 → 9 → 10, Игорь 7 → 8 → 9 → 10, Эйрик 9 → 10. Короткий путь Олега через карты 2 и 3 закрывают ямы и каменные стены отшельников.",
        "",
    ]

    for ps, hero_name, route in HERO_ROUTES:
        pinfo = epi["participants"][ps]
        lines.extend(
            [
                f"### {hero_name} (слот `{ps}`, старт `{pinfo['place']}` → карта {route[0]})",
                "",
                f"- **Кратчайший путь до пещеры дракона:** {' → '.join(f'**{m}**' for m in route)} ({len(route) - 1} перехода).",
                "",
                "| Карта | Союзники (по SCN) | Враги (по `war_mask` SCN) | Нейтральные на старте | Ключевые объекты и клетки `(x, y)` | Что ожидать / проверка |",
                "| ---: | --- | --- | --- | --- | --- |",
            ]
        )
        for m in route:
            allies, enemies, neutrals = _relations_summary(raw_roles[m], ps)
            objs = story_by_map[m]
            obj_txt = "; ".join(f"s{o['slot']} {o['label']} `({o['x']},{o['y']})`" for o in objs) or "—"
            if m == 10:
                expect = "Выход `ARMY__00:24` у `(18,18)`/`(32,38)` → `[1EC6]=3`, экран победы (`MENU.FX 4`)."
            elif m == 1:
                expect = "Фантом Олега у `(13,29)` живёт `7Fh×8` тиков; сундуки/кувшины/рукопись 1; выход E→2, S→4."
            elif m == 2:
                expect = "Закованный воин (`ARMY__01:20`) освобождает Заговоренного; два поселения ИИ; выход W→1, E→3, S→5."
            elif m == 3:
                expect = "3-й регион в `110C8` (должен быть свободен для победы по регионам); выход W→2, S→6, E→10."
            elif m == 7:
                expect = "Старт Игоря (`s1`); поселения ИИ `s3, s5`; выход N→4, E→8."
            elif m == 8:
                expect = "Поселения ИИ `s3, s5`; маг Эфил; выход W→7, N→5, E→9."
            elif m == 9:
                expect = "Старт Эйрика (`s2`); поселения ИИ `s3, s5`; маг Онис; выход W→8, N→6, E→10."
            else:
                expect = "Проверить переходы по краям и поведение объектов (точный квест: не доказано)."
            lines.append(f"| {m:02d} | {allies} | {enemies} | {neutrals} | {obj_txt} | {expect} |")
        lines.append("")

    lines.extend(
        [
            "## Остальные карты основной кампании (`4, 5, 6`)",
            "",
            "| Карта | Поселения ИИ (`ARMY__02`) | Маги / Орда / Звери | Ключевые объекты и клетки `(x, y)` | Соседи в `GAME.EPI` |",
            "| ---: | --- | --- | --- | --- |",
        ]
    )
    for m in (4, 5, 6):
        mr = map_roles[m]
        ai = ", ".join(f"s{x}" for x in mr["ai_settlement_slots_base"]) or "—"
        other = f"маги {mr['mage_slots']}, орда {mr['horde_slots']}, звери {mr['beast_slots']}"
        objs = "; ".join(f"s{o['slot']} {o['label']} `({o['x']},{o['y']})`" for o in story_by_map[m])
        nb = {4: "N→1, E→5, S→7", 5: "N→2, W→4, E→6, S→8", 6: "N→3, W→5, S→9, E→10"}[m]
        lines.append(f"| {m:02d} | {ai} | `{other}` | {objs} | {nb} |")

    lines.extend(
        [
            "",
            "## Актуальное состояние (`#998–#1008`, G90)",
            "",
            "- **Общий проход `42BB` (`Skirmish.WalkPool`):** маги, фантомы (`#998`), подбор предметов/кувшинов (`#1000`), темп смерти (`90EF → 95D3`, `8227` для мёртвых) и передача захваченного здания (`D1BA`) идут в одном порядке пула с оригиналом.",
            "- **Рабочие игрока и улучшенного ИИ (`#1001`, `#1003`, `#1004`):** ведутся записью юнита (`8227`), добавлено рытьё ямы-ловушки (`68h`).",
            "- **Как отличить ошибку порта от поведения оригинала** (кольцо рабочих у лесопилки на карте 6, затор рабочих на карте 2, лучники на карте 3, карман на карте 6 `#1007`) — см. таблицу в [player-guide.md](player-guide.md#как-отличить-ошибку-порта-от-поведения-оригинала) и [campaign-soak.md](campaign-soak.md).",
            "- **Сюжетные объекты без `AH=1` на карте** (`ARMY__00:15` Болезнь, `ARMY__00:28` Шар прозрения) перечислены в [object-turns.md](object-turns.md) (G93).",
            "- **Быстрая загрузка сохранений (`#1009`, `#1020`, G104):** в сохранении лежит образ мира, и он читается за доли секунды, в том числе после обновления игры; если новая версия хранит мир иначе, первая загрузка один раз повторяет партию по журналу ([world-image-versions.md](world-image-versions.md)).",
            "- **Предложения отшельников (`#1015`, G99):** пощада при HP ≤ 60 — Руфин (`38h`), Онис/Мирон/Эфил (`4Fh`, TTL `2048`); синий кристалл `14h` — Магус и Кочет (`80h`, бессрочно) ([mage-offers.md](mage-offers.md)).",
            "- **Земля отшельника, ямы, быстрая загрузка, птицы (`#1009–#1022`, G132):** земля отшельника и туман убитого до первого хода — `scripts/SkirmishReplay.cs:148, 239` ([hermit-land.md](hermit-land.md)); v16 (`#1019`: выстрел по погибшей во время замаха `SkirmishActionWorld.cs:216`, открытая яма `SkirmishPits.cs:35`, общий пул и `fs:[10]`, птицы `OldBirdFlow`) и v17 (`#1022`: дальний приказ без кругов `OldCircles`) — `scripts/SkirmishReplay.cs:149-150, 239`; ямы рабочего (`ARMY__02:19`) — `scripts/SkirmishWorkerPit.cs:10-27`; образ мира (`#1009`, `#1020`) — `scripts/SkirmishReplay.cs:142, 158, 196`; птицы (`BirdBrain`) — `scripts/SkirmishReplay.cs:137`.",
            "- **Выводы G96–G131 для игрока:** правая кнопка по вражескому зданию с захватом и «Атаковать» (`#1012`) — `scripts/SkirmishMain.cs:682, 868` ([player-clicks.md](player-clicks.md)); удар по своим закрыт в `scripts/Skirmish.cs:850` ([own-target.md](own-target.md)); поход в бою срывается `LE:1 8266` ([march-in-battle.md](march-in-battle.md)); чужая шахта не выдаёт руды (`LE:1 86D5..86E0`) ([foreign-mine.md](foreign-mine.md)); круги мини-карты видны сквозь туман, а `486D` не проверяет `20020h` ([minimap-dots.md](minimap-dots.md), [player-clicks.md](player-clicks.md)); у `10BD4` и `110C8` **0 вызовов** в `NORWIND.EXE` (G122, [campaign-endings.md](campaign-endings.md)); условия победы/поражения проверены в `tools/mission_conditions_audit.py` (`SkirmishMessages.cs:36, 42`, `SkirmishRockfall.cs:251`, `SkirmishBorder.cs:19`, [mission-conditions-check.md](mission-conditions-check.md)).",
            "- **Открытые точки для кампании:** `scripts/SkirmishMessages.cs:53` (карта `05`, `slots=9`, Кевин в слоте `7` вместо леса в `8`, G125), `scripts/SkirmishRevisit.cs:102` (заглушка `CatchUpWorld.System`, G121), `scripts/SkirmishMain.cs:835` (бит `10h` поля `+0F` только у замка при постройке, G126).",
            "",
            "## Что пока **не доказано**",
            "",
            "- Обязательность конкретных диалогов магов/рукописей для допуска на карту 10 (в `LE:1 3321`/`10799` проверки квестов не найдены — переход открыт через границу сетки).",
            "- Все 82 строки `MESSAGES.TXT` проверены в G83 ([first-map-messages.md](first-map-messages.md)): обучающих/сюжетных подсказок там нет, только системные/загрузочные/ошибочные сообщения (из них `SkirmishMain.LoadingMessage` выводит `[4B]` и `[4D]`).",
            "- Влияние всех 9 участников карты 5 на дипломатию во время долгой партии (проверяется прогонами `campaign-soak`, `#991`).",
            "",
            "## Что сделать Claude",
            "",
            "1. Сверяя игровые отчёты пользователей с таблицей выше, дополнять графу «Что ожидать» после подтверждённых прохождений карт `4, 5, 6`.",
            "2. Проверить актуальность после правок сценариев командой `python3 tools/campaign_guide_audit.py --check`.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate/check G79 docs/campaign-guide.md.")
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
    print("G79 docs/campaign-guide.md is up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
