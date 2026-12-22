#!/usr/bin/env python3
"""G64: audit campaign texts and dialogs by map and campaign window against data/strings.json."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DOC = ROOT / "docs" / "campaign-texts.md"

SCENARIO_FILES: list[tuple[int, Path]] = [
    (1, ROOT / "assets" / "imported" / "scenario.json"),
    *[(n, ROOT / "assets" / "imported" / "maps" / f"{n:02d}" / "scenario.json") for n in (2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22)],
]

# Interesting interactive/narrative templates per map (mages, chests, jugs, manuscripts, talking objects, exit, special items)
SPECIAL_TEMPLATES: dict[tuple[str, int], str] = {
    ("ARMY__00.DAT", 15): "Болезнь",
    ("ARMY__00.DAT", 24): "Выход",
    ("ARMY__00.DAT", 28): "Шар прозрения",
    ("ARMY__00.DAT", 29): "Кувш. фантома",
    ("ARMY__01.DAT", 20): "Закованный воин",
    ("ARMY__01.DAT", 21): "Тюрьма",
    ("ARMY__03.DAT", 1): "Кувшин",
    ("ARMY__03.DAT", 3): "Фантом",
    ("ARMY__03.DAT", 4): "Каменное лицо",
    ("ARMY__03.DAT", 9): "Сундук+сирен.",
    ("ARMY__03.DAT", 10): "Сундук+розов.",
    ("ARMY__03.DAT", 11): "Сундук+шар",
    ("ARMY__03.DAT", 13): "Руфин",
    ("ARMY__03.DAT", 14): "Онис",
    ("ARMY__03.DAT", 15): "Ирвил",
    ("ARMY__03.DAT", 16): "Мирон",
    ("ARMY__03.DAT", 17): "Магус",
    ("ARMY__03.DAT", 18): "Кевин",
    ("ARMY__03.DAT", 19): "Гарик",
    ("ARMY__03.DAT", 24): "Рукопись 1",
    ("ARMY__03.DAT", 25): "Рукопись 2",
    ("ARMY__03.DAT", 26): "Рукопись 3",
    ("ARMY__03.DAT", 27): "Дракон",
    ("ARMY__03.DAT", 30): "Кувшин+золото",
    ("ARMY__03.DAT", 33): "Кувшин+фантом",
    ("ARMY__03.DAT", 34): "Говорящий объект",
}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_text(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _load_strings() -> list[dict[str, Any]]:
    return _load_json(ROOT / "data" / "strings.json")["strings"]


def _count_range(rows: list[dict[str, Any]], source: str, lo: int, hi: int) -> int:
    return sum(1 for r in rows if r["source"] == source and lo <= int(r["offset"]) <= hi)


def _port_wiring_flags() -> dict[str, bool]:
    menus = _read_text("scripts/OriginalMenus.cs")
    cmap = _read_text("scripts/CampaignMapWindow.cs")
    skirmish_main = _read_text("scripts/SkirmishMain.cs")
    containers = _read_text("scripts/SkirmishContainers.cs")
    return {
        "victory_scroll_wired": "data/original_victory_scroll.json" in menus,
        "campaign_summary_hex": "8da0e1a5aba5ada8a5203a20ff" in cmap,
        "messages_15501_wired": "FadeOut(Arrive, CrossingMessages)" in skirmish_main and "[0x4b, 0x4d] : [0x4b]" in skirmish_main,
        "hero_lookup_wired": "GAME.EPI" in menus and "SubmitName" in menus,
        "diplomacy_ui_wired": any(
            tok in _read_text(p)
            for p in ("scripts/SkirmishMain.cs", "scripts/OriginalMenus.cs", "scripts/OriginalHud.cs")
            for tok in ("Выберите народ", "Послать ответ")
        ),
        "item_use_wired": "ADAPTER: the use of items" not in containers,
    }


def _window_rows(rows: list[dict[str, Any]], victory: dict[str, Any], flags: dict[str, bool]) -> list[dict[str, str]]:
    dip_count = _count_range(rows, "LE:3", 0x1A56, 0x3B27)
    dip_hdr = _count_range(rows, "LE:3", 0x3B4E, 0x3BF3)
    items_count = _count_range(rows, "LE:3", 0x4515, 0x4670)
    slots_count = _count_range(rows, "LE:3", 0x9FE5, 0xA012)
    hotseat_count = _count_range(rows, "LE:3", 0xB673, 0xB702)
    summary_count = _count_range(rows, "LE:3", 0xC953, 0xC9C4)
    hero_le3_count = _count_range(rows, "LE:3", 0xC9FD, 0xCA08)
    vic_offsets = {int(r["text_le3"]) for r in victory["records"]}
    vic_count = len(victory["records"])
    history_count = sum(
        1 for r in rows if r["source"] == "LE:3" and 0xD062 <= int(r["offset"]) < min(vic_offsets)
    )
    sound_diag_count = _count_range(rows, "LE:3", 0x6A49, 0x6A69)
    army_dat_count = sum(1 for r in rows if r["source"].startswith("ARMY__") and r["source"].endswith(".DAT"))

    return [
        {
            "window": "Предыстория (History)",
            "source": f"`LE:3 0xD062..0x{min(vic_offsets)-1:04X}`",
            "count": str(history_count),
            "caller": "`LE:1 19D0D`, `19C6E` (прокрутка при запуске)",
            "port": "`OriginalMenus.cs` (`Screen.History`)",
            "status": "частично / свой экран",
        },
        {
            "window": "Меню слотов / имя героя",
            "source": "`LE:3 0x9FE5..0xA012`, `0xC9FD..0xCA08`, `GAME.EPI`",
            "count": f"{slots_count} + {hero_le3_count} + 3",
            "caller": "`LE:1 18741`, `1BAA7`, `19799`, `1BDE1`",
            "port": "`OriginalMenus.cs` (`SubmitName`, `HeroRecord`)" if flags["hero_lookup_wired"] else "не подключено",
            "status": "подключено (без выбора стартовой карты, см. B01)",
        },
        {
            "window": "Выбор игроков / лимит времени (hotseat)",
            "source": "`LE:3 0xB673..0xB702`, `0x04B7`, `0xB8BB`",
            "count": f"{hotseat_count} + 2",
            "caller": "`LE:1 1886D`, `19C2D` (`Ваш ход`), `19CD5`",
            "port": "нет (режим одного игрока)",
            "status": "не подключено",
        },
        {
            "window": "Окно карты кампании и итогов",
            "source": "`LE:3 0xC953..0xC9C4`, `0xC9FD..0xCA08`",
            "count": f"{summary_count} + {hero_le3_count}",
            "caller": "`LE:1 1CC83`, `1CCA6`, `1A0DD`, `186C6`",
            "port": "`CampaignMapWindow.cs` (встроенные hex-байты строк)" if flags["campaign_summary_hex"] else "`CampaignMapWindow.cs`",
            "status": "подключено (hex-копия в коде)",
        },
        {
            "window": "Финальная прокрутка победы",
            "source": f"`LE:3` (`data/original_victory_scroll.json`)",
            "count": str(vic_count),
            "caller": "`LE:1 1CE9A`, `1CFEF(0)`",
            "port": "`OriginalMenus.cs` (`Screen.Victory`)" if flags["victory_scroll_wired"] else "не подключено",
            "status": "подключено",
        },
        {
            "window": "Дипломатия (фразы + заголовки)",
            "source": "`LE:3 0x1A56..0x3B27` и `0x3B4E..0x3BF3`",
            "count": f"{dip_count} + {dip_hdr}",
            "caller": "`LE:1 1A0CC` (`0xB8E5`), обработчик дипломатии (см. G55)",
            "port": "подключено" if flags["diplomacy_ui_wired"] else "нет окна дипломатии",
            "status": "подключено" if flags["diplomacy_ui_wired"] else "**не подключено**",
        },
        {
            "window": "Названия предметов (инвентарь / находки)",
            "source": "`LE:3 0x4515..0x465C`",
            "count": str(items_count),
            "caller": "`LE:1` таблица предметов (`DAT[77]`, G55)",
            "port": "`SkirmishContainers.cs` (адаптер `Give` без режима прицеливания)" if not flags["item_use_wired"] else "`SkirmishContainers.cs`",
            "status": "подключено (B11 закрыт 22.12)" if flags["item_use_wired"] else "частично (см. B11)",
        },
        {
            "window": "Переходы и события `MESSAGES.TXT`",
            "source": "внешний `MESSAGES.TXT` (не в `strings.json`)",
            "count": "индексы `AL` (напр. `0x4B`, `0x0E`)",
            "caller": "`LE:1 15501(AL)`, `EDD5(0Eh)`",
            "port": "`SkirmishMain.cs` (`FadeOut(Arrive, CrossingMessages)`)" if flags["messages_15501_wired"] else "нет",
            "status": "частично (`0x4B` и `0x4D` есть, `EDD5(0Eh)` нет)",
        },
        {
            "window": "Имена и подсказки шаблонов армий",
            "source": "`ARMY__00..05.DAT` (через `data/strings.json`)",
            "count": str(army_dat_count),
            "caller": "`LE:1 3593`, `7028` (команды HUD)",
            "port": "`assets/imported/templates.json` → `OriginalHud.cs`",
            "status": "подключено",
        },
        {
            "window": "Диагностика звука (настройка)",
            "source": "`LE:3 0x6A49..0x6A69`",
            "count": str(sound_diag_count),
            "caller": "`LE:1 12F30..12F6F → 13AFA → 1553E`",
            "port": "не нужно (DOS Sound Blaster)",
            "status": "вне области порта",
        },
    ]


def _per_map_rows() -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    for map_num, path in SCENARIO_FILES:
        scen = _load_json(path)
        specials: dict[str, int] = {}
        leaders: list[str] = []
        for s in scen.get("slots", []):
            idx = int(s.get("slot_index", s.get("slot", -1)))
            objs = s.get("objects", [])
            if objs:
                leaders.append(f"s{idx} ({len(objs)})")
            for o in objs:
                key = (o.get("template_file", ""), int(o.get("template_index", -1)))
                if key in SPECIAL_TEMPLATES:
                    name = SPECIAL_TEMPLATES[key]
                    specials[name] = specials.get(name, 0) + 1
        spec_str = ", ".join(f"{k}×{v}" if v > 1 else k for k, v in sorted(specials.items())) or "—"
        port_note = "интерактив частично (`SkirmishContainers`, `SkirmishRufin`, `SkirmishRockfall`)"
        if map_num == 10:
            port_note = "`ARMY__00 24` («Выход») → `[1EC6]=3`; диалоги дракона не подключены"
        elif map_num in (21, 22):
            port_note = "демо-карты (`DEMO.EPI`/`DEMO2.EPI`), вне основной кампании"
        result.append(
            {
                "map": f"{map_num:02d}",
                "slots": ", ".join(leaders),
                "specials": spec_str,
                "port": port_note,
            }
        )
    return result


def render_report() -> str:
    rows = _load_strings()
    victory = _load_json(ROOT / "data" / "original_victory_scroll.json")
    flags = _port_wiring_flags()
    win_rows = _window_rows(rows, victory, flags)
    map_rows = _per_map_rows()

    lines = [
        "# Тексты и диалоги кампании по картам и окнам (G64)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/campaign_texts_audit.py --write`.",
        "",
        "Источники: `data/strings.json` (всего **"
        + str(len(rows))
        + "** адресных записей), `data/original_victory_scroll.json` (**"
        + str(len(victory["records"]))
        + "** строк прокрутки финала), все 12 `assets/imported/**/scenario.json`,",
        "[strings.md](strings.md), [campaign-index.md](campaign-index.md), [campaign-loop.md](campaign-loop.md).",
        "",
        "> Примечание: сырой текст внешнего файла `MESSAGES.TXT` в репозиторий не копируется — указываются только числовые индексы `AL` вызовов `LE:1 15501(AL)` / `EDD5(AL)`.",
        "",
        "## Окна похода и общие наборы текстов",
        "",
        "| Окно / набор | Источник (`data/strings.json`) | Записей | Кто вызывает (оригинал) | Порт | Статус |",
        "| --- | --- | ---: | --- | --- | --- |",
    ]
    for w in win_rows:
        lines.append(
            f"| {w['window']} | {w['source']} | {w['count']} | {w['caller']} | {w['port']} | {w['status']} |"
        )

    lines.extend(
        [
            "",
            "## Карты кампании: слоты и текстовые/сюжетные объекты",
            "",
            "| Карта | Непустые слоты | Сюжетные объекты / носители текстов и предметов (`ARMY__00/01/03`) | Вывод в порте |",
            "| ---: | --- | --- | --- |",
        ]
    )
    for m in map_rows:
        lines.append(f"| {m['map']} | `{m['slots']}` | {m['specials']} | {m['port']} |")

    lines.extend(
        [
            "",
            "## Связь предметов `LE:3 0x4515..0x465C` со списком индекса",
            "",
            "| Смещение `LE:3` | Название |",
            "| --- | --- |",
        ]
    )
    for r in rows:
        if r["source"] == "LE:3" and 0x4515 <= int(r["offset"]) <= 0x4670:
            lines.append(f"| `0x{int(r['offset']):04X}` | {r['text']} |")

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. **Окно дипломатии** — `scripts/OriginalHud.cs` / `scripts/SkirmishMain.cs`: подключить **176** реплик `LE:3 0x1A56..0x3B27` и 4 заголовка `0x3B4E..0x3BF3` из `data/strings.json` при переговорах ИИ/игрока. Проверить: тест выбора варианта ответа и подстановки `%n`/`%n1`.",
            "2. **Строки окна карты кампании** — `scripts/CampaignMapWindow.cs` (`Strings`): заменить встроенный hex-литерал строк `0xC953..0xCA08` на чтение из `data/strings.json` (единый источник истины). Проверить: визуальный тест окна карты кампании.",
            "3. **Реплики/уведомления `MESSAGES.TXT`** — `scripts/SkirmishMain.cs` (`CampaignLeaderLost`, `FadeOut`): подключить вывод `EDD5(0Eh)` при гибели предводителя и сверить `15501(0x4B)` при переходе между картами. Проверить: тест `BorderCrossingSceneChecks`.",
            "4. **Сюжетные объекты на картах 1–10** — подключить тексты и активацию «Закованного воина» (2, 22), «Тюрьмы» (6), «Болезни» (4), «Шара прозрения» (5) и «Говорящего объекта» (см. G1 и G62 **B07**). Проверить: `python3 tools/campaign_texts_audit.py --check`.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit campaign texts and dialogs (G64).")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Write docs/campaign-texts.md")
    group.add_argument("--check", action="store_true", help="Verify docs/campaign-texts.md is fresh")
    args = parser.parse_args(argv)

    rendered = render_report()
    if args.write:
        OUT_DOC.write_text(rendered, encoding="utf-8")
        print(f"wrote {OUT_DOC.relative_to(ROOT)} ({len(rendered)} chars)")
        return 0

    if not OUT_DOC.exists():
        print(f"missing {OUT_DOC.relative_to(ROOT)}", file=sys.stderr)
        return 1
    if OUT_DOC.read_text(encoding="utf-8") != rendered:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale; run python3 tools/campaign_texts_audit.py --write", file=sys.stderr)
        return 1
    print(f"{OUT_DOC.relative_to(ROOT)} is up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
