#!/usr/bin/env python3
"""G71: audit all campaign victory paths (110C8/11148 regions & ARMY__00:24 exit on map 10)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DOC = ROOT / "docs" / "campaign-exit.md"


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_text(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _exits_on_map10() -> list[dict[str, Any]]:
    scen = _load_json(ROOT / "assets" / "imported" / "maps" / "10" / "scenario.json")
    exits: list[dict[str, Any]] = []
    for s in scen["slots"]:
        for o in s["objects"]:
            if o["template_file"] == "ARMY__00.DAT" and int(o["template_index"]) == 24:
                raw = bytes.fromhex(o["raw_record_hex"])
                mask = int.from_bytes(raw[0x22:0x26], "little") if len(raw) >= 0x26 else 0
                exits.append(
                    {
                        "slot": int(s["slot_index"]),
                        "x_px": int(o["raw_x"]),
                        "y_px": int(o["raw_y"]),
                        "cell_x": int(o["raw_x"]) >> 5,
                        "cell_y": int(o["raw_y"]) >> 5,
                        "mask_22": mask,
                    }
                )
    return exits


def _live_checks() -> dict[str, bool]:
    rockfall = _read_text("scripts/SkirmishRockfall.cs")
    main_cs = _read_text("scripts/SkirmishMain.cs")
    regions = _read_text("scripts/OriginalCampaignRegions.cs")
    fauna = _read_text("tests/FaunaChecks.cs")
    skirmish = _read_text("scripts/Skirmish.cs")
    return {
        "exit_loaded": "ExitTemplate" in rockfall and "IsFaunaSlot(s.SlotIndex)" in rockfall,
        "exit_sets_loop3": "battle.LoopState = mode" in rockfall and "Campaign.State = 3; CampaignWon();" in main_cs,
        "exit_tested_in_fauna": "LevelExitChecks" in fauna and "exits.Count == 2" in fauna,
        "regions_110c8_ported": "if ((byte)free < 7) return state;" in regions and "int third = 2 * Region;" in regions,
        "campaign_won_writes_66h": "CampaignState.WriteVictory(dos)" in main_cs,
        "local_victory_off": "LocalVictory = false" in main_cs,
        "hero_start_fixed": "GameSession.NewGame) { MapAssets.Current = 1;" not in main_cs,
        "revisit_restores_0x11": "MapAssets.Current = next; Campaign.PlaceX = (byte)nx; Campaign.PlaceY = (byte)ny; LoadMapTextures(); Restart();" not in main_cs,
        "map10_current_place_fixed": "CurrentPlace()" in main_cs,
        "player_slot_hardcoded": "public int PlayerSlot { get; set; }" in skirmish,
    }


def _third_region_map() -> tuple[int, int, int]:
    epi = _load_json(ROOT / "assets" / "imported" / "campaign" / "game_epi.json")
    cols = int(epi["columns"])
    idx = 2  # third region (0-based index 2 in OriginalCampaignRegions.cs:132)
    x, y = idx % cols, idx // cols
    return x, y, int(epi["maps"][y][x])


def _hero_rows(flags: dict[str, bool]) -> list[dict[str, str]]:
    epi = _load_json(ROOT / "assets" / "imported" / "campaign" / "game_epi.json")
    rows: list[dict[str, str]] = []
    for i, p in enumerate(epi["participants"]):
        px, py = int(p["place"][0]), int(p["place"][1])
        m = int(epi["maps"][py][px])
        rows.append(
            {
                "hero": p["name"],
                "slot": str(i),
                "mask_bit": f"`1 << {i}` (`{(1 << i)}`)",
                "start": f"`({px}, {py})` → карта **{m}**",
                "port_start": "карта 1, слот 0 (B01)" if not flags["hero_start_fixed"] else f"карта {m}, слот {i}",
                "can_trigger_exit": "да (маска `7 = 0b111` покрывает слоты 0, 1, 2)" if (7 & (1 << i)) else "нет",
            }
        )
    return rows


def render_report() -> str:
    exits = _exits_on_map10()
    flags = _live_checks()
    tx, ty, tmap = _third_region_map()
    heroes = _hero_rows(flags)

    paths = [
        {
            "path": "Выход на карте 10 (`ARMY__00:24`, `WRK 3A9`, `FS:1A3 → [1EC6]=3`)",
            "done": "Оба объекта выхода грузятся в `SkirmishRockfall.cs:30` (маска `+22 = 7`); `LevelExit` ставит `LoopState = 3`; `SkirmishMain.cs` вызывает `CampaignWon()` (запись `66h`, `99h`, `Ending = 3`). Проверено в `tests/FaunaChecks.cs` (`LevelExitChecks`). Выход из фактической клетки карты 10 (`CurrentPlace()`) и `LocalVictory = false` исправлены в `#968`.",
            "left": "В обычном режиме за Игоря/Эйрика старт пока с карты 1/слота 0 (B01); возврат на посещённую карту (B02/B18) пересобирает её из `scenario.json`. Также нет полноценной проверки прохода игрока пешком до `(32,38)`/`(18,18)` с боем против дракона.",
        },
        {
            "path": "Контроль регионов (`LE:1 110C8/11148`: ≥ 7 свободных регионов и 3-й регион пуст)",
            "done": f"Логика перенесена в `OriginalCampaignRegions.End` (0-based индекс `2` = `({tx},{ty})`, **карта {tmap}**): прежний `CampaignState.Advance` каждые 1024 такта проверял (убрано 26.12: в оригинале `110C8` никто не зовёт) число свободных регионов (`+17h <= 0x7CF` или `+59h != 0` или союзник/игрок) и первую запись 3-го региона (`+17h <= 0x7CF`). При успехе `CampaignWon()` пишет запись `66h`.",
            "left": "Состояние регионов `10CA0` обновляется только при уходе через край карты; возврат на карту не восстанавливает `(place, 0x11)` (B02). Выбор `player` должен идти из реального `[1972]` (B01), а не жёсткого `PlayerSlot = 0`.",
        },
        {
            "path": "Отказ от локальной победы в кампании (B03)",
            "done": "В `SkirmishMain.StartTweaks` выставлено `LocalVictory = false` (`#968`): уничтожение вражеского замка не останавливает мир и не блокирует переход к карте 10.",
            "left": "Проверить полным прохождением в обычном режиме после закрытия B01/B02/B04–B07.",
        },
        {
            "path": "Экран победы (`SCREENS 13`, `MENU.FX 4`, `data/original_victory_scroll.json`)",
            "done": "`OriginalMenus.cs` (`Screen.Victory`) и `OriginalMenuMusic.Track(Victory) = 4` подключены; `CampaignWon()` сохраняет `66h`, `99h` и `VictoryTotals`.",
            "left": "Перечитывание 19h+200h байт записи `99h` в `DS:1CC5` и перенос `1CCA6`/`18E05` (см. [campaign-audio.md](campaign-audio.md)).",
        },
    ]

    lines = [
        "# Выход кампании и победа на карте 10 (G71)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/campaign_exit_audit.py --write`.",
        "",
        "Источники: `assets/imported/maps/10/scenario.json`, `assets/imported/campaign/game_epi.json`,",
        "`scripts/OriginalCampaignRegions.cs`, `scripts/SkirmishRockfall.cs`, `scripts/SkirmishMain.cs`,",
        "`scripts/CampaignState.cs`, `tests/FaunaChecks.cs` (`LevelExitChecks`).",
        "",
        "## Таблица «путь победы → что сделано → что осталось»",
        "",
        "| Путь победы | Что сделано в порте | Что осталось |",
        "| --- | --- | --- |",
    ]
    for p in paths:
        lines.append(f"| **{p['path']}** | {p['done']} | {p['left']} |")

    lines.extend(
        [
            "",
            "## Объекты выхода `ARMY__00:24` на карте 10 (`SCENA_10.SCN`)",
            "",
            "| # | Слот | Пиксели `(x, y)` | Клетка `(x, y)` | Маска `+0x22` | Зона проверки (`WRK 3A9`) |",
            "| ---: | ---: | --- | --- | ---: | --- |",
        ]
    )
    for i, e in enumerate(exits, 1):
        lines.append(
            f"| {i} | {e['slot']} | `({e['x_px']}, {e['y_px']})` | `({e['cell_x']}, {e['cell_y']})` | `{e['mask_22']}` (`0b{e['mask_22']:03b}`) | `sub ecx, 0x707; mov edx, 0xe0e` → `FS:14B` (раз в 64 тика) |"
        )

    lines.extend(
        [
            "",
            "## Условия победы для каждого героя (`GAME.EPI`)",
            "",
            "| Герой | Слот `[1972]` | Бит в маске выхода | Старт в `GAME.EPI` | Фактический старт порта | Покрыт маской выхода `7`? |",
            "| --- | ---: | --- | --- | --- | --- |",
        ]
    )
    for h in heroes:
        lines.append(f"| {h['hero']} | {h['slot']} | {h['mask_bit']} | {h['start']} | {h['port_start']} | {h['can_trigger_exit']} |")

    lines.extend(
        [
            "",
            f"## Роль регионов в `110C8`/`11148`",
            "",
            f"- Всего регионов в `GAME.EPI`: **12** (сетка `4×3`).",
            f"- Для победы через `OriginalCampaignRegions.End` требуется **≥ 7** активных свободных регионов (нет вражеской армии с `+17h > 0x7CF` и `+59h == 0`, не являющейся союзником/игроком).",
            f"- Дополнительно проверяется **3-й регион** (индекс `2`, `({tx}, {ty})` = **карта {tmap}** `SCENA_{tmap:02d}.SCN`): он должен быть активен и его первая запись иметь `+17h <= 0x7CF` (≤ 1999).",
            "",
            "## Что сделать Claude",
            "",
            "1. **Закрыть B01 и B02/B18** — чтобы Игорь (`slot 1`) и Эйрик (`slot 2`) реально стартовали со своих карт и доходили до карты 10 (`ARMY__00:24`) с корректным `[1972]`. Проверить: расширенный тест `campaign-walk` и `FaunaChecks` (`LevelExitChecks`).",
            "2. *(снято 26.12)* Победы через `110C8` в оригинале нет: процедуру никто не зовёт ([campaign-endings.md](campaign-endings.md)).",
            "3. **Уточнить комментарий `15×15` vs `14×14`** в `tests/FaunaChecks.cs:481` по реальному `ARMY__00.WRK 3D2..3DD` (`sub ecx, 0x707; mov edx, 0xe0e`).",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit G71 campaign exit and victory paths.")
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
    print("G71 docs/campaign-exit.md is up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
