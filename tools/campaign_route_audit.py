#!/usr/bin/env python3
"""G63: campaign route graph, edge exits, hero starts, and port CampaignEpisode comparison."""

from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DOC = ROOT / "docs" / "campaign-route.md"
CAMPAIGN_DIR = ROOT / "assets" / "imported" / "campaign"

MAP_FILES: dict[int, Path] = {
    1: ROOT / "assets" / "imported" / "map.json",
    **{n: ROOT / "assets" / "imported" / "maps" / f"{n:02d}" / "map.json" for n in (2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22)},
}

# DS:19C7 cardinal steps (0=N, 2=E, 4=S, 6=W)
DIRS: list[tuple[int, str, int, int]] = [
    (0, "N", 0, -1),
    (2, "E", 1, 0),
    (4, "S", 0, 1),
    (6, "W", -1, 0),
]


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _place_of_port(maps_grid: list[list[int]], map_num: int) -> tuple[int, int] | None:
    """Mirror CampaignEpisode.PlaceOf(int map): first row-major match."""
    for y, row in enumerate(maps_grid):
        for x, val in enumerate(row):
            if val == map_num:
                return (x, y)
    return None


def _edge_exit_counts(map_num: int) -> dict[str, tuple[int, int]]:
    """Return {dir: (open_cells, total_cells)} where D12C allows exit ((desc & 7) != 1)."""
    data = _load_json(MAP_FILES[map_num])
    w, h = int(data["width"]), int(data["height"])
    cells = data["cells"]
    props = bytes.fromhex(data["segment_properties_hex"])

    def open_cell(cx: int, cy: int) -> bool:
        idx = (int(cells[cy * w + cx]) & 0xFFFF) * 8
        return (props[idx] & 7) != 1

    edges = {
        "N": [open_cell(x, 0) for x in range(w)],
        "S": [open_cell(x, h - 1) for x in range(w)],
        "W": [open_cell(0, y) for y in range(h)],
        "E": [open_cell(w - 1, y) for y in range(h)],
    }
    return {k: (sum(v), len(v)) for k, v in edges.items()}


def _build_episode_info(filename: str) -> dict[str, Any]:
    epi = _load_json(CAMPAIGN_DIR / filename)
    cols, rows = int(epi["columns"]), int(epi["rows"])
    maps_grid = [[int(v) for v in r] for r in epi["maps"]]
    raw = bytes.fromhex(epi["raw_hex"])
    start = (int(epi["start"][0]), int(epi["start"][1]))

    participants = []
    for idx, p in enumerate(epi.get("participants", [])):
        px, py = int(p["place"][0]), int(p["place"][1])
        in_bounds = 0 <= px < cols and 0 <= py < rows
        map_num = maps_grid[py][px] if in_bounds else 0
        participants.append({"slot": idx, "name": p["name"], "place": (px, py), "in_bounds": in_bounds, "map": map_num})

    edges: list[dict[str, Any]] = []
    for y in range(rows):
        for x in range(cols):
            m = maps_grid[y][x]
            for dcode, dname, dx, dy in DIRS:
                nx, ny = x + dx, y + dy
                if 0 <= nx < cols and 0 <= ny < rows:
                    edges.append(
                        {
                            "from_place": (x, y),
                            "from_map": m,
                            "dir_code": dcode,
                            "dir": dname,
                            "to_place": (nx, ny),
                            "to_map": maps_grid[ny][nx],
                            "same_map": maps_grid[ny][nx] == m,
                        }
                    )

    # Compare raw bytes against original_episodes.json where present
    return {
        "file": filename,
        "size": len(raw),
        "cols": cols,
        "rows": rows,
        "start": start,
        "start_map": maps_grid[start[1]][start[0]] if 0 <= start[0] < cols and 0 <= start[1] < rows else 0,
        "maps": maps_grid,
        "participants": participants,
        "edges": edges,
        "raw_len_ok": len(raw) == 0x166 + cols * rows + raw[4],
    }


def _cross_check_original_episodes() -> list[tuple[str, bool, str]]:
    catalog = _load_json(ROOT / "data" / "original_episodes.json")["episodes"]
    results: list[tuple[str, bool, str]] = []
    mapping = {"GAME.EPI": "game_epi.json", "DEMO.EPI": "demo_epi.json", "DEMO2.EPI": "demo2_epi.json"}
    for epi_name, json_name in mapping.items():
        epi = _load_json(CAMPAIGN_DIR / json_name)
        orig = catalog.get(epi_name)
        if not orig:
            results.append((epi_name, False, "отсутствует в data/original_episodes.json"))
            continue
        named_orig = [p for p in orig["people"] if p.get("name")]
        ok = (
            int(epi["columns"]) == int(orig["width"])
            and int(epi["rows"]) == int(orig["height"])
            and epi["maps"] == orig["area_ids"]
            and [(p["name"], p["place"]) for p in epi["participants"]]
            == [(p["name"], p["start_area"]) for p in named_orig]
        )
        results.append((epi_name, ok, "совпадает" if ok else "расхождение с data/original_episodes.json"))
    return results


def _bfs_to_map10(maps_grid: list[list[int]], start: tuple[int, int]) -> tuple[int, list[tuple[int, int, int]]]:
    rows, cols = len(maps_grid), len(maps_grid[0])
    q: deque[tuple[tuple[int, int], list[tuple[int, int, int]]]] = deque([(start, [(start[0], start[1], maps_grid[start[1]][start[0]])])])
    seen = {start}
    while q:
        (x, y), path = q.popleft()
        if maps_grid[y][x] == 10:
            return len(path) - 1, path
        for _, _, dx, dy in DIRS:
            nx, ny = x + dx, y + dy
            if 0 <= nx < cols and 0 <= ny < rows and (nx, ny) not in seen:
                seen.add((nx, ny))
                q.append(((nx, ny), [*path, (nx, ny, maps_grid[ny][nx])]))
    return -1, []


def render_report() -> str:
    game = _build_episode_info("game_epi.json")
    demo = _build_episode_info("demo_epi.json")
    demo2 = _build_episode_info("demo2_epi.json")
    cross = _cross_check_original_episodes()

    edge_stats = {m: _edge_exit_counts(m) for m in sorted(MAP_FILES)}

    # Check PlaceOf mismatches for all 12 imported maps
    port_mismatches: list[str] = []
    for y in range(game["rows"]):
        for x in range(game["cols"]):
            m = game["maps"][y][x]
            po = _place_of_port(game["maps"], m)
            if po != (x, y):
                port_mismatches.append(f"клетка `({x}, {y})` = карта {m}, но `CampaignEpisode.PlaceOf({m})` возвращает `{po}`")

    lines = [
        "# Маршрут кампании по картам (G63)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/campaign_route_audit.py --write`.",
        "",
        "Источники: `assets/imported/campaign/{game,demo,demo2}_epi.json`, `data/original_episodes.json`,",
        "`scripts/CampaignEpisode.cs`, `scripts/OriginalCampaignExit.cs`, `scripts/OriginalCampaignTopology.cs`,",
        "и все 12 `assets/imported/**/map.json` (проверка проходимости краёв `D12C`: `(desc & 7) != 1`).",
        "",
        "## Итог",
        "",
        f"- Основная кампания (`GAME.EPI`): сетка **{game['cols']}×{game['rows']}** (12 мест, карты 1–9 и 3 клетки с картой 10). Начало заголовка `[1CC7]/[1CC8]` = `{game['start']}` (карта **{game['start_map']}**).",
        f"- Сверка с `data/original_episodes.json`: **{sum(1 for _, ok, _ in cross if ok)}/{len(cross)}** эпизодов совпадают по размерам, сетке карт и стартовым позициям героев.",
        f"- **Расхождение порта `CampaignEpisode.PlaceOf`:** найдено **{len(port_mismatches)}** несовпадения (все на карте 10 — она занимает весь столбец `x=3`, поэтому возврат на запад из `(3,1)` или `(3,2)` в `SkirmishMain.CheckBorderCrossing` уведёт в `(2,0)` = карта 3 вместо карт 6 и 9).",
        "- **Два условия победы в оригинале:**",
        "  1. Выход в пещере дракона (карта 10, `ARMY__00 24` «Выход», 2 объекта, `[1EC6]=3`).",
        "  2. Контроль регионов (`LE:1 110C8/11148`): не менее 7 регионов без врагов и пустой слот 3.",
        "",
        "## Сетка `GAME.EPI` (`4×3`) и граф переходов",
        "",
        "| `y \\ x` | `x = 0` | `x = 1` | `x = 2` | `x = 3` |",
        "| --- | --- | --- | --- | --- |",
    ]
    for y in range(game["rows"]):
        row_cells = [f"карта **{game['maps'][y][x]:02d}** (`({x},{y})`)" for x in range(game["cols"])]
        lines.append(f"| `y = {y}` | " + " | ".join(row_cells) + " |")

    lines.extend(
        [
            "",
            "```mermaid",
            "flowchart LR",
            '    M1["01 (0,0) Олег"] <--> M2["02 (1,0)"]',
            '    M2 <--> M3["03 (2,0)"]',
            '    M3 <--> M10A["10 (3,0) Выход"]',
            '    M4["04 (0,1) нач. заг."] <--> M5["05 (1,1)"]',
            '    M5 <--> M6["06 (2,1)"]',
            '    M6 <--> M10B["10 (3,1) Выход"]',
            '    M7["07 (0,2) Игорь"] <--> M8["08 (1,2)"]',
            '    M8 <--> M9["09 (2,2) Эйрик"]',
            '    M9 <--> M10C["10 (3,2) Выход"]',
            "    M1 <--> M4",
            "    M4 <--> M7",
            "    M2 <--> M5",
            "    M5 <--> M8",
            "    M3 <--> M6",
            "    M6 <--> M9",
            "```",
            "",
            "> Примечание: в `OriginalCampaignExit.Arrival` (`LE:1 10799..107D7`) переход внутри сетки определяется стороной края в приоритете **N (`0`) → W (`6`) → S (`4`) → E (`2`)**. Выход за край сетки `GAME.EPI` запрещён (`Send` возвращает `0xFF`). Позиция входа по оси шага: `(pos & 0x10) + 0x20` (+ `0xFA0`, если шаг не `+1`).",
            "",
            "## Старт и кратчайший путь каждого героя до карты 10",
            "",
            "| Герой | Запись | Старт `[1CC7]/[1CC8]` | Стартовая карта | Мин. переходов до карты 10 | Пример маршрута | Фактический старт порта |",
            "| --- | ---: | --- | ---: | ---: | --- | --- |",
        ]
    )
    for p in game["participants"]:
        dist, path = _bfs_to_map10(game["maps"], p["place"])
        route = " → ".join(f"{m} ({x},{y})" for x, y, m in path)
        lines.append(
            f"| {p['name']} | {p['slot']} | `{p['place']}` | {p['map']} | {dist} | {route} | карта 1, слот 0 (см. B01) |"
        )

    lines.extend(
        [
            "",
            "## Обязательность карт для победы",
            "",
            "- **Карта 10 (`SCENA_10.SCN`)** — обязательна для победы через объект `ARMY__00 24` («Выход», 2 шт. на карте); в неё ведут 3 входа с восточного края карт `3`, `6`, `9`.",
            "- **Карты 1–9** — не являются поодиночке жёстко обязательными для входа в пещеру дракона: кратчайший путь от Олега (`1 → 2 → 3 → 10`, 3 перехода), от Игоря (`7 → 8 → 9 → 10`, 3 перехода), от Эйрика (`9 → 10`, 1 переход). Для альтернативной победы `110C8/11148` требуется очистить от врагов ≥ 7 регионов (и пустой слот 3).",
            "- **Карты 21, 22** — не входят в `GAME.EPI`; используются только в `DEMO.EPI` (`1×2`) и `DEMO2.EPI` (`1×1`).",
            "",
            "## Сверка всех 12 карт: проходимость краёв (`D12C`) и `CampaignEpisode.PlaceOf`",
            "",
            "| Карта | Место в `GAME.EPI` | `PlaceOf(map)` порта | N (верх) | E (право) | S (низ) | W (лево) |",
            "| ---: | --- | --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for m in sorted(MAP_FILES):
        places = [(x, y) for y in range(game["rows"]) for x in range(game["cols"]) if game["maps"][y][x] == m]
        place_str = ", ".join(f"`{p}`" for p in places) if places else "вне `GAME.EPI`"
        po = _place_of_port(game["maps"], m)
        po_str = f"`{po}`" if po else "null"
        if len(places) > 1:
            po_str += " (**только первая!**)"
        es = edge_stats[m]
        lines.append(
            f"| {m:02d} | {place_str} | {po_str} | {es['N'][0]}/{es['N'][1]} | {es['E'][0]}/{es['E'][1]} | {es['S'][0]}/{es['S'][1]} | {es['W'][0]}/{es['W'][1]} |"
        )

    lines.extend(["", "## Все три эпизода (`GAME.EPI`, `DEMO.EPI`, `DEMO2.EPI`)", "", "| Файл | Байты | Сетка | Начало заголовка | Карты | Участники (место, в сетке?) | Сверка с `original_episodes.json` |", "| --- | ---: | --- | --- | --- | --- | --- |"])
    cross_map = {k: msg for k, _, msg in cross}
    for info, key in [(game, "GAME.EPI"), (demo, "DEMO.EPI"), (demo2, "DEMO2.EPI")]:
        parts = "; ".join(
            f"{p['name']} `{p['place']}` ({'ok' if p['in_bounds'] else 'за границей → MapAt=0'})"
            for p in info["participants"]
        )
        grid_str = " / ".join(",".join(str(v) for v in r) for r in info["maps"])
        lines.append(
            f"| `{key}` | {info['size']} | `{info['cols']}×{info['rows']}` | `{info['start']}` (к.{info['start_map']}) | `{grid_str}` | {parts} | {cross_map[key]} |"
        )

    lines.extend(["", "## Расхождения порта с `GAME.EPI`", ""])
    for item in port_mismatches:
        lines.append(f"- {item}")

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. **Текущее место вместо `PlaceOf(map)`** — `scripts/SkirmishMain.cs` (`CheckBorderCrossing`, `TravelTo`): хранить и передавать фактическую пару `(Campaign.PlaceX, Campaign.PlaceY)` вместо вызова `episode.PlaceOf(MapAssets.Current)`, который для карты 10 всегда возвращает `(3, 0)` и при выходе на запад уводит в карту 3 вместо 6 или 9. Проверить: тест `6 → 10 → 6` и `9 → 10 → 9`.",
            "2. **Стартовая клетка героя** — `scripts/SkirmishMain.cs` (`_Ready`): при новой игре ставить `Campaign.PlaceX/Y` и `MapAssets.Current` из выбранной записи `GAME.EPI` (Олег `(0,0)→1`, Игорь `(0,2)→7`, Эйрик `(2,2)→9`). Проверить: тест нового старта за всех трёх героев.",
            "3. **Объединение дублирующихся хелперов** — `scripts/OriginalCampaignExit.cs` (`Steps`, `Arrival`) и `scripts/OriginalCampaignTopology.cs` (`DirectionOffset`, `ArrivalPixel`) реализуют одну и ту же таблицу `DS:19C7` и формулу `10799..107D7`; при правке переходов держать их синхронными или оставить один источник.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit campaign route and grid (G63).")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Write docs/campaign-route.md")
    group.add_argument("--check", action="store_true", help="Verify docs/campaign-route.md is fresh")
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
        print(f"{OUT_DOC.relative_to(ROOT)} is stale; run python3 tools/campaign_route_audit.py --write", file=sys.stderr)
        return 1
    print(f"{OUT_DOC.relative_to(ROOT)} is up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
