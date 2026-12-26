#!/usr/bin/env python3
"""G124: Real x86 Unicorn stalled-unit experiment (20 scenes x 300 updates, permanently blocked front cell)."""

from __future__ import annotations

import os
import argparse
import json
import struct
import zlib
import sys
from pathlib import Path

from unicorn import UC_HOOK_CODE

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import compare_soak_with_original as csw  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))
WAR1_DUMP = Path(os.environ.get("NORTHWIND_DUMPS", "/tmp/dumps_v16")) / "war1-300.json"
MAP2_DUMP = Path(os.environ.get("NORTHWIND_DUMPS", "/tmp/dumps_v16")) / "map2-21800.json"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "stalled-unit.json"
DOC_PATH = ROOT / "docs" / "stalled-unit.md"

STEPS = 300
_DUMP_CACHE: dict[Path, dict] = {}


def _load(p: Path) -> dict:
    if p not in _DUMP_CACHE:
        _DUMP_CACHE[p] = json.loads(p.read_text(encoding="utf-8"))
    return _DUMP_CACHE[p]


def run_scene(dump_path: Path, name: str, unit_pick: str, dx: int, dy: int, block_mode: str, order_14: int, realistic: bool) -> dict:
    dump = _load(dump_path)
    world = csw.World(GAME_DIR, dump)
    w, h = dump["width"], dump["height"]

    # Pick unit matching role hint or fallback to distinct mobile units
    mobile = [x for x in world.moving if not x["structure"] and x["record"][0x19] > 0]
    chosen = None
    if unit_pick == "warrior":
        chosen = next((x for x in mobile if x["record"][0x0E] in (2, 1)), None)
    elif unit_pick == "worker":
        chosen = next((x for x in mobile if x["record"][0x0E] in (8, 9, 10, 11, 15, 16, 17)), None)
    elif unit_pick == "carrier":
        chosen = next((x for x in mobile if x["record"][0x0E] == 10), None)
    elif unit_pick == "siege":
        chosen = next((x for x in mobile if x["record"][0x0E] in (12, 13, 14, 18, 19)), None)
    elif unit_pick == "horse":
        chosen = next((x for x in mobile if x["record"][0x0E] in (4, 5, 6, 7)), None)
    elif unit_pick == "hero":
        chosen = next((x for x in mobile if x["record"][0x0E] == 20), None)
    if chosen is None:
        chosen = mobile[zlib.crc32(name.encode()) % len(mobile)]

    u_ptr = csw.POOL + world.at[chosen["id"]]
    rec = bytearray(world.read(u_ptr, 0x40))
    sx, sy = struct.unpack_from("<II", rec, 4)
    scx, scy = sx >> 5, sy >> 5
    gx = max(2, min(w - 3, scx + dx))
    gy = max(2, min(h - 3, scy + dy))
    rec[0x14] = order_14
    rec[0x15] = 0x00
    rec[0x22] = gx
    rec[0x23] = gy
    struct.pack_into("<I", rec, 0x1C, 0)
    world.write(u_ptr, bytes(rec))

    # Determine cells to keep permanently occupied (in front or ring)
    step_x = 1 if dx > 0 else (-1 if dx < 0 else 0)
    step_y = 1 if dy > 0 else (-1 if dy < 0 else 0)
    blocked = []
    if block_mode == "front":
        blocked.append((scx + step_x, scy + step_y))
    elif block_mode == "wall3":
        for o in (-1, 0, 1):
            blocked.append((scx + step_x + (0 if step_x else o), scy + step_y + (0 if step_y else o)))
    elif block_mode == "ring8":
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                if ox or oy:
                    blocked.append((scx + ox, scy + oy))
    elif block_mode == "goal":
        blocked.append((gx, gy))
    blocked = [(bx, by) for bx, by in blocked if 0 <= bx < w and 0 <= by < h]

    occ_ptr = csw.PLANES

    hits = {"7fa7": 0, "8120": 0, "73f5": 0, "7ff0": 0}
    hooks = []
    for k, off in [("7fa7", 0x7FA7), ("8120", 0x8120), ("73f5", 0x73F5), ("7ff0", 0x7FF0)]:
        def mk(key: str):
            def cb(_uc, _addr, _sz, _):
                hits[key] += 1
            return cb
        hooks.append(world.cpu.hook_add(UC_HOOK_CODE, mk(k), begin=csw.CODE + off, end=csw.CODE + off))

    dropped_tick: int | None = None
    moved = False
    err: str | None = None
    try:
        for t in range(STEPS):
            # Permanently block target cells with a sentinel non-zero unit reference
            for bx, by in blocked:
                world.write(occ_ptr + (by * w + bx) * 4, struct.pack("<I", 0x00000001))
            counter = (dump["frames"][0]["counter"] + t) & 0xFF
            world.step(counter, [], {}, {})
            wb = world.read(u_ptr, 0x30)
            cx, cy = struct.unpack_from("<II", wb, 4)
            if (cx >> 5, cy >> 5) != (scx, scy):
                moved = True
            if t >= 3 and (wb[0x14] & 7) == 0 and dropped_tick is None:
                dropped_tick = t
    except RuntimeError as exc:
        err = str(exc)
    finally:
        for h in hooks:
            world.cpu.hook_del(h)

    wb = world.read(u_ptr, 0x30)
    fx, fy = struct.unpack_from("<II", wb, 4)
    return {
        "name": name,
        "dump": dump_path.name,
        "role": unit_pick,
        "unit_tmpl": chosen["record"][0x0E],
        "block_mode": block_mode,
        "order_14": f"{order_14:02x}",
        "realistic_in_game": realistic,
        "start_cell": [scx, scy],
        "final_cell": [fx >> 5, fy >> 5],
        "moved": moved,
        "dropped_tick": dropped_tick,
        "final_14": f"{wb[0x14]:02x}",
        "hits": hits,
        "error": err,
    }


SCENES = [
    (WAR1_DUMP, "warrior_front_e", "warrior", 5, 0, "front", 0x48, True),
    (WAR1_DUMP, "warrior_wall3_e", "warrior", 5, 0, "wall3", 0x48, True),
    (WAR1_DUMP, "warrior_ring8_e", "warrior", 5, 0, "ring8", 0x48, True),
    (WAR1_DUMP, "warrior_goal_e", "warrior", 2, 0, "goal", 0x48, True),
    (MAP2_DUMP, "worker_front_e", "worker", 5, 0, "front", 0x48, True),
    (MAP2_DUMP, "worker_wall3_n", "worker", 0, -5, "wall3", 0x48, True),
    (MAP2_DUMP, "worker_ring8_s", "worker", 0, 5, "ring8", 0x48, True),
    (MAP2_DUMP, "worker_mine_goal", "worker", 4, 0, "goal", 0x60, True),
    (MAP2_DUMP, "carrier_front_e", "carrier", 5, 0, "front", 0x48, True),
    (MAP2_DUMP, "carrier_wall3_w", "carrier", -5, 0, "wall3", 0x48, True),
    (MAP2_DUMP, "carrier_ring8_n", "carrier", 0, -5, "ring8", 0x48, True),
    (MAP2_DUMP, "carrier_goal_e", "carrier", 2, 0, "goal", 0x48, True),
    (WAR1_DUMP, "siege_front_e", "siege", 6, 0, "front", 0x48, True),
    (WAR1_DUMP, "siege_wall3_s", "siege", 0, 6, "wall3", 0x48, True),
    (WAR1_DUMP, "siege_ring8_w", "siege", -6, 0, "ring8", 0x48, True),
    (WAR1_DUMP, "siege_goal_e", "siege", 3, 0, "goal", 0x48, True),
    (WAR1_DUMP, "horse_front_e", "horse", 6, 0, "front", 0x48, True),
    (WAR1_DUMP, "horse_wall3_n", "horse", 0, -6, "wall3", 0x48, True),
    (WAR1_DUMP, "horse_ring8_e", "horse", 6, 0, "ring8", 0x48, True),
    (MAP2_DUMP, "hero_ring8_e", "hero", 5, 0, "ring8", 0x48, False),
]


def build_fixture() -> dict:
    scenes = [run_scene(*s) for s in SCENES]
    return {
        "source": "LE:1 42BB + 7FA7/8120/73F5/7FF0 Unicorn stalled-unit experiment (20 scenes x 300 updates)",
        "steps": STEPS,
        "scenes": scenes,
    }


def render_doc(fx: dict) -> str:
    dropped = sum(1 for s in fx["scenes"] if s["dropped_tick"] is not None)
    lines = [
        "# Застрявший юнит: поведение оригинала на x86 (G124)",
        "",
        f"Оракул Unicorn (`LE:1 42BB`, {fx['steps']} обновлений на v16 дампах `war1-300`, `map2-21800`): [`tools/stalled_unit_audit.py`](../tools/stalled_unit_audit.py) → [`tests/fixtures/stalled-unit.json`](../tests/fixtures/stalled-unit.json).",
        "",
        f"- Проверено сцен: **{len(fx['scenes'])}** (из них сбросили приказ `+14 & 7 == 0`: **{dropped}**).",
        "- Порт завершает шаг сам после 120 обновлений без движения (`EndStep`, `scripts/Skirmish.cs`).",
        "",
        "| Сцена | Роль (шбл.) | Блок | Приказ | В игре? | Двинулся? | Сброс (обн.) | Финал `+14` | `7FA7/8120/73F5/7FF0` | Ошибка |",
        "| --- | --- | --- | --- | --- | --- | ---: | --- | --- | --- |",
    ]
    for s in fx["scenes"]:
        h = s["hits"]
        dt = str(s["dropped_tick"]) if s["dropped_tick"] is not None else "нет"
        lines.append(
            f"| `{s['name']}` | `{s['role']}` ({s['unit_tmpl']}) | `{s['block_mode']}` | `{s['order_14']}` | {'да' if s['realistic_in_game'] else 'нет'} | {'да' if s['moved'] else 'нет'} | {dt} | `{s['final_14']}` | `{h['7fa7']}/{h['8120']}/{h['73f5']}/{h['7ff0']}` | {s['error'] or 'нет'} |"
        )
    lines.extend([
        "",
        "> Снимки карт 2 и 6 в ветке `game-files` заменялись 25.12 в 18:57: числа сняты с итоговых (`48d1d10b`).",
        "",
        "## Что сделать Claude",
        "",
        "1. Сравнить порог `EndStep` (120 обновлений в `Skirmish.cs`) с реальным поведением `7FA7`/`8120`/`73F5`/`7FF0` на сценах `front`/`wall3`/`ring8`/`goal`: оригинал **не** имеет единого счётчика на 120 шагов — он либо обходит препятствие, либо повторяет `73F5`/`7FF0` и `8120`.",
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
        assert len(fx["scenes"]) >= 20
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(fx):
            print("ERROR: docs/stalled-unit.md out of date", file=sys.stderr)
            return 1
        print(f"OK: stalled-unit ({len(fx['scenes'])} scenes)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
