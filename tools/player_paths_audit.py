#!/usr/bin/env python3
"""G123: Real x86 Unicorn player pathfinding experiment (24 scenes, up to 600 updates on v16 dumps)."""

from __future__ import annotations

import os
import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESI

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import compare_soak_with_original as csw  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))
MAP1_DUMP = Path(os.environ.get("NORTHWIND_DUMPS", "/tmp/dumps_v16")) / "map1-9000.json"
MAP2_DUMP = Path(os.environ.get("NORTHWIND_DUMPS", "/tmp/dumps_v16")) / "map2-21800.json"
MAP6_DUMP = Path(os.environ.get("NORTHWIND_DUMPS", "/tmp/dumps_v16")) / "map6-20000.json"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "player-paths.json"
DOC_PATH = ROOT / "docs" / "player-paths.md"

MAX_STEPS = 600

# (dump, name, goal_dx, goal_dy, kind)
SCENES = [
    (MAP1_DUMP, "map1_east_8", 8, 0, "short_open"),
    (MAP1_DUMP, "map1_east_16", 16, 0, "medium_open"),
    (MAP1_DUMP, "map1_east_32", 32, 0, "long_east"),
    (MAP1_DUMP, "map1_south_16", 0, 16, "medium_south"),
    (MAP1_DUMP, "map1_south_32", 0, 32, "long_south"),
    (MAP1_DUMP, "map1_diag_20_20", 20, 20, "diag_20"),
    (MAP1_DUMP, "map1_diag_35_35", 35, 35, "diag_35"),
    (MAP1_DUMP, "map1_west_10", -10, 0, "west_edge"),
    (MAP1_DUMP, "map1_north_16", 0, -16, "north_forest"),
    (MAP1_DUMP, "map1_north_28", 0, -28, "north_far"),
    (MAP1_DUMP, "map1_se_45_20", 45, 20, "far_forest_water"),
    (MAP1_DUMP, "map1_se_60_40", 60, 40, "very_far"),
    (MAP2_DUMP, "map2_east_15", 15, 0, "narrow_pass"),
    (MAP2_DUMP, "map2_east_30", 30, 0, "far_east"),
    (MAP2_DUMP, "map2_south_20", 0, 20, "south_buildings"),
    (MAP2_DUMP, "map2_north_20", 0, -20, "north_pass"),
    (MAP2_DUMP, "map2_diag_25_25", 25, 25, "diag_buildings"),
    (MAP2_DUMP, "map2_west_20", -20, 0, "west_gates"),
    (MAP6_DUMP, "map6_east_15", 15, 0, "pocket_east"),
    (MAP6_DUMP, "map6_east_35", 35, 0, "far_east"),
    (MAP6_DUMP, "map6_south_20", 0, 20, "south_water"),
    (MAP6_DUMP, "map6_north_20", 0, -20, "north_forest"),
    (MAP6_DUMP, "map6_diag_24_24", 24, 24, "diag_24"),
    (MAP6_DUMP, "map6_west_20", -20, 0, "west_pass"),
]


_DUMP_CACHE: dict[Path, dict] = {}


def _load_dump(path: Path) -> dict:
    if path not in _DUMP_CACHE:
        _DUMP_CACHE[path] = json.loads(path.read_text(encoding="utf-8"))
    return _DUMP_CACHE[path]


def run_scene(dump_path: Path, name: str, dx: int, dy: int, kind: str) -> dict:
    dump = _load_dump(dump_path)
    world = csw.World(GAME_DIR, dump)
    # Pick a live mobile unit (player slot if available, else first mobile ARMY__02 unit)
    u = next(
        (x for x in world.moving if not x["structure"] and x["record"][3] == dump["player"] and x["record"][0x19] > 0),
        next(x for x in world.moving if not x["structure"] and x["record"][0x19] > 0),
    )
    u_ptr = csw.POOL + world.at[u["id"]]
    sx, sy = struct.unpack_from("<II", world.read(u_ptr + 4, 8), 0)
    scx, scy = sx >> 5, sy >> 5
    gx = max(2, min(dump["width"] - 3, scx + dx))
    gy = max(2, min(dump["height"] - 3, scy + dy))

    rec = bytearray(world.read(u_ptr, 0x40))
    rec[0x14] = 0x48
    rec[0x15] = 0x00
    rec[0x22] = gx
    rec[0x23] = gy
    struct.pack_into("<I", rec, 0x1C, 0)
    world.write(u_ptr, bytes(rec))

    hits = {"43b0": 0, "73f5": 0, "7ff0": 0, "7c63": 0}
    hooks = []
    for key, rel_addr in [("43b0", 0x43B0), ("73f5", 0x73F5), ("7ff0", 0x7FF0), ("7c63", 0x7C63)]:
        def make_cb(k: str):
            def cb(_uc, _addr, _size, _):
                hits[k] += 1
            return cb
        hooks.append(world.cpu.hook_add(UC_HOOK_CODE, make_cb(key), begin=csw.CODE + rel_addr, end=csw.CODE + rel_addr))
    err: str | None = None
    reached_t: int | None = None
    stopped_t: int | None = None
    last_cell = (scx, scy)
    stall_ticks = 0

    try:
        for t in range(MAX_STEPS):
            counter = (dump["frames"][0]["counter"] + t) & 0xFF
            world.step(counter, [], {}, {})
            wb = world.read(u_ptr, 0x30)
            cx, cy = struct.unpack_from("<II", wb, 4)
            cell = (cx >> 5, cy >> 5)
            if cell == (gx, gy) and reached_t is None:
                reached_t = t
                break
            if cell == last_cell:
                stall_ticks += 1
            else:
                stall_ticks = 0
                last_cell = cell
            if t >= 5 and (wb[0x14] & 7) == 0 and stopped_t is None:
                stopped_t = t
                break
    except RuntimeError as exc:
        err = str(exc)
    finally:
        for h in hooks:
            world.cpu.hook_del(h)

    wb = world.read(u_ptr, 0x30)
    fx, fy = struct.unpack_from("<II", wb, 4)
    fcell = [fx >> 5, fy >> 5]
    return {
        "name": name,
        "dump": dump_path.name,
        "kind": kind,
        "unit_id": f"{u['id']:X}",
        "unit_tmpl": u["record"][0x0E],
        "start_cell": [scx, scy],
        "goal_cell": [gx, gy],
        "final_cell": fcell,
        "reached": reached_t is not None,
        "reached_tick": reached_t,
        "stopped_tick": stopped_t,
        "final_14": f"{wb[0x14]:02x}",
        "dist_left": abs(fcell[0] - gx) + abs(fcell[1] - gy),
        "hits": hits,
        "error": err,
    }


def build_fixture() -> dict:
    scenes = [run_scene(dp, name, dx, dy, kind) for dp, name, dx, dy, kind in SCENES]
    return {
        "source": "LE:1 42BB + 73F5/7FF0/7C63/43B0 on v16 dumps (map1, map2, map6)",
        "max_steps": MAX_STEPS,
        "scenes": scenes,
    }


def render_doc(fx: dict) -> str:
    reached_cnt = sum(1 for s in fx["scenes"] if s["reached"])
    lines = [
        "# Путь юнитов игрока на x86 (G123)",
        "",
        f"Оракул Unicorn (полный проход `LE:1 42BB` до {fx['max_steps']} обновлений на v16 дампах `map1`, `map2`, `map6`): [`tools/player_paths_audit.py`](../tools/player_paths_audit.py) → [`tests/fixtures/player-paths.json`](../tests/fixtures/player-paths.json).",
        "",
        f"- Проверено сцен: **{len(fx['scenes'])}** (дошли до цели: **{reached_cnt}**).",
        "- Адаптер `SearchPath` порта не менялся и замена не предлагается (решение пользователя, [flow.md](flow.md)).",
        "",
        "| Сцена | Дамп | Тип | Старт → Цель | Финал (ост. кл.) | Дошёл? | Обн. | Финал `+14` | Вызовы `43B0/73F5/7FF0/7C63` | Ошибка |",
        "| --- | --- | --- | --- | --- | --- | ---: | --- | --- | --- |",
    ]
    for s in fx["scenes"]:
        h = s["hits"]
        tick = s["reached_tick"] if s["reached_tick"] is not None else (s["stopped_tick"] if s["stopped_tick"] is not None else fx["max_steps"])
        lines.append(
            f"| `{s['name']}` | `{s['dump']}` | `{s['kind']}` | `{s['start_cell']}`→`{s['goal_cell']}` | `{s['final_cell']}` ({s['dist_left']}) | {'да' if s['reached'] else 'нет'} | {tick} | `{s['final_14']}` | `{h['43b0']}/{h['73f5']}/{h['7ff0']}/{h['7c63']}` | {s['error'] or 'нет'} |"
        )
    lines.extend([
        "",
        "> Снимки карт 2 и 6 в ветке `game-files` заменялись 25.12 в 18:57: числа сняты с итоговых (`48d1d10b`).",
        "",
        "## Что сделать Claude",
        "",
        "1. Использовать таблицу выше как ориентир дальности и отказов `73F5`/`7FF0`/`7C63` при настройке `SearchPath` (`flow.md`).",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        fx = build_fixture()
        FIXTURE_PATH.write_text(json.dumps(fx, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_doc(fx), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} ({len(fx['scenes'])} scenes) and {DOC_PATH}")
        return 0
    if args.check:
        fx = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        assert len(fx["scenes"]) >= 24
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(fx):
            print("ERROR: docs/player-paths.md out of date", file=sys.stderr)
            return 1
        print(f"OK: player-paths ({len(fx['scenes'])} scenes)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
