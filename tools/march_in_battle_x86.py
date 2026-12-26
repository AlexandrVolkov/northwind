#!/usr/bin/env python3
"""G106: Full-pass 42BB x86 Unicorn experiment for march-in-battle (4D50 +14=48h) over war1/war5 dumps."""

from __future__ import annotations

import os
import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_HOOK_MEM_WRITE
from unicorn.x86_const import UC_X86_REG_EIP

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import compare_soak_with_original as csw  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))
WAR1_DUMP = Path(os.environ.get("NORTHWIND_DUMPS", "/tmp/dumps_v16")) / "war1-300.json"
WAR5_DUMP = Path(os.environ.get("NORTHWIND_DUMPS", "/tmp/dumps_v16")) / "war5-300.json"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "march-in-battle-x86.json"
DOC_PATH = ROOT / "docs" / "march-in-battle.md"

STEPS = 300


def set_hostile(world: csw.World, a: int, b: int, hostile: bool) -> None:
    for x, y in ((a, b), (b, a)):
        off = 0x097A + x * 0xF5 + 0x12
        mask = struct.unpack_from("<I", world.read(off, 4), 0)[0]
        mask = (mask | (1 << y)) if hostile else (mask & ~(1 << y))
        world.store(off, mask)


def pick_unit(world: csw.World, owner: int, tmpl: int) -> dict | None:
    for u in world.moving:
        if not u["structure"] and u["record"][3] == owner and world.dump["armies"][u["record"][0]] == "ARMY__02.DAT" and u["record"][0x0E] == tmpl:
            return u
    return None


def pick_enemy(world: csw.World, player: int) -> dict:
    for u in world.moving:
        if not u["structure"] and u["record"][3] != player and world.dump["armies"][u["record"][0]] in ("ARMY__01.DAT", "ARMY__02.DAT") and u["record"][0x0E] in (0, 1):
            return u
    raise RuntimeError("No enemy unit found")


def run_scene(
    dump_path: Path,
    name: str,
    *,
    unit_tmpl: int,
    goal_dx: int,
    goal_dy: int,
    enemy_hits: bool,
    enemy_dist: int,
) -> dict:
    dump = json.loads(dump_path.read_text(encoding="utf-8"))
    world = csw.World(GAME_DIR, dump)
    player = dump["player"]
    u = pick_unit(world, player, unit_tmpl)
    if u is None:
        # Take any player mobile unit and set its template index & DAT-backed HP so full pass 42BB runs its real script
        u = next(x for x in world.moving if not x["structure"] and x["record"][3] == player)
        u_ptr = csw.POOL + world.at[u["id"]]
        rec = bytearray(world.read(u_ptr, 0x40))
        rec[0x0E] = unit_tmpl
        rec[0x19] = 50 if unit_tmpl == 20 else (20 if unit_tmpl == 21 else 10)
        rec[0x1A] = rec[0x19]
        world.write(u_ptr, bytes(rec))
    u_ptr = csw.POOL + world.at[u["id"]]

    enemy = pick_enemy(world, player)
    e_off = world.at[enemy["id"]]
    e_ptr = csw.POOL + e_off
    e_owner = enemy["record"][3]

    # Put enemy at exact distance near the unit's start cell, with war on or off
    ux, uy = struct.unpack_from("<II", world.read(u_ptr + 4, 8), 0)
    scx, scy = ux >> 5, uy >> 5
    gx = max(2, min(dump["width"] - 3, scx + goal_dx))
    gy = max(2, min(dump["height"] - 3, scy + goal_dy))
    ex = max(2, min(dump["width"] - 3, scx + enemy_dist))
    ey = scy

    set_hostile(world, player, e_owner, enemy_hits)

    # Clear old cell and set enemy near unit if requested (keep real map planes intact where possible)
    erec = bytearray(world.read(e_ptr, 0x40))
    old_ex, old_ey = struct.unpack_from("<II", erec, 4)
    struct.pack_into("<I", erec, 4, ex * 32 + 16)
    struct.pack_into("<I", erec, 8, ey * 32 + 16)
    erec[0x19] = 20
    erec[0x1A] = 20
    if enemy_hits:
        struct.pack_into("<I", erec, 0x1C, world.at[u["id"]])
        erec[0x14] = 0x50  # attack unit
        erec[0x15] = 0
    else:
        struct.pack_into("<I", erec, 0x1C, 0)
        erec[0x14] = 0x00
        erec[0x15] = 0
    world.write(e_ptr, bytes(erec))

    # Give unit the 4D50 march command (+14=0x48, +22=gx, +23=gy) while keeping live enemy target in +1C
    urec = bytearray(world.read(u_ptr, 0x40))
    urec[0x14] = 0x48
    urec[0x15] = 0x00
    urec[0x22] = gx
    urec[0x23] = gy
    struct.pack_into("<I", urec, 0x1C, e_off)
    world.write(u_ptr, bytes(urec))

    events_14: list[dict] = []
    events_1c: list[dict] = []
    tick_now = [0]

    def hook(uc, access, addr, size, val, _):
        if not (u_ptr <= addr < u_ptr + 0x36):
            return
        off = addr - u_ptr
        eip = uc.reg_read(UC_X86_REG_EIP)
        rel = eip - csw.CODE if csw.CODE <= eip < csw.CODE + 0x100000 else eip
        if off == 0x14:
            events_14.append({"t": tick_now[0], "val": f"{val:02x}", "eip": f"{rel:X}"})
        elif off == 0x1C:
            events_1c.append({"t": tick_now[0], "val": f"{val:X}", "eip": f"{rel:X}"})

    h = world.cpu.hook_add(UC_HOOK_MEM_WRITE, hook)
    error_msg: str | None = None
    trace: list[dict] = []
    reached_tick: int | None = None
    left_march: dict | None = None

    try:
        for t in range(STEPS):
            tick_now[0] = t
            counter = (dump["frames"][0]["counter"] + t) & 0xFF
            world.step(counter, [], {}, {})
            wb = world.read(u_ptr, 0x30)
            cx, cy = struct.unpack_from("<II", wb, 4)
            cx, cy = cx >> 5, cy >> 5
            st14 = wb[0x14]
            if reached_tick is None and (cx, cy) == (gx, gy):
                reached_tick = t
            if t >= 1 and left_march is None and (st14 & 7) != 1:
                ev = next((e for e in reversed(events_14) if e["t"] == t), None)
                left_march = {"t": t, "new_14": f"{st14:02x}", "eip": ev["eip"] if ev else "unknown"}
            if t in (0, 1, 5, 15, 30, 60, 120, 200, 299):
                trace.append({
                    "t": t,
                    "cell": [cx, cy],
                    "hp": wb[0x19],
                    "s14": f"{st14:02x}",
                    "s15": wb[0x15],
                    "t1c": f"{struct.unpack_from('<I', wb, 0x1C)[0]:X}",
                    "s2d": f"{wb[0x2D]:02x}",
                })
    except RuntimeError as exc:
        error_msg = str(exc)
    finally:
        world.cpu.hook_del(h)

    wb = world.read(u_ptr, 0x30)
    fx, fy = struct.unpack_from("<II", wb, 4)
    return {
        "name": name,
        "dump": dump_path.name,
        "unit_id": f"{u['id']:X}",
        "unit_tmpl": unit_tmpl,
        "start_cell": [scx, scy],
        "goal_cell": [gx, gy],
        "enemy_dist": enemy_dist,
        "enemy_hits": enemy_hits,
        "enemy_owner": e_owner,
        "error": error_msg,
        "reached_tick": reached_tick,
        "left_march": left_march,
        "final_cell": [fx >> 5, fy >> 5],
        "final_hp": wb[0x19],
        "final_14": f"{wb[0x14]:02x}",
        "writes_14_count": len(events_14),
        "writes_1c": events_1c[:10],
        "writes_14_head": events_14[:8],
        "trace": trace,
    }


SCENES = [
    (WAR1_DUMP, "war1_warrior_close_hit", 0, 3, 0, True, 1),
    (WAR1_DUMP, "war1_warrior_far_hit", 0, 12, 0, True, 1),
    (WAR1_DUMP, "war1_warrior_far_peace", 0, 12, 0, False, 3),
    (WAR1_DUMP, "war1_archer_close_hit", 1, 3, 0, True, 1),
    (WAR1_DUMP, "war1_archer_far_hit", 1, 12, 0, True, 2),
    (WAR1_DUMP, "war1_archer_far_peace", 1, 12, 0, False, 4),
    (WAR1_DUMP, "war1_horseman_far_hit", 21, 14, 0, True, 1),
    (WAR1_DUMP, "war1_horseman_far_peace", 21, 14, 0, False, 3),
    (WAR1_DUMP, "war1_leader_close_hit", 20, 3, 0, True, 1),
    (WAR1_DUMP, "war1_leader_far_hit", 20, 12, 0, True, 1),
    (WAR5_DUMP, "war5_archer_far_hit", 1, 12, 0, True, 1),
    (WAR5_DUMP, "war5_archer_far_peace", 1, 12, 0, False, 3),
]


def build_fixture() -> dict:
    results = [
        run_scene(dp, name, unit_tmpl=t, goal_dx=dx, goal_dy=dy, enemy_hits=hit, enemy_dist=ed)
        for dp, name, t, dx, dy, hit, ed in SCENES
    ]
    return {
        "source": "Full-pass LE:1 42BB + 96CD (tools/compare_soak_with_original.World) on war1-300 / war5-300",
        "steps_per_scene": STEPS,
        "scenes": results,
    }


def render_doc(fixture: dict) -> str:
    lines = [
        "# Приказ «идти» (`4D50`, `+14 = 48h`) посреди боя (G101, G106)",
        "",
        f"Оракул Unicorn (полный проход `LE:1 42BB` + `96CD`, без заглушек движения и боя, {fixture['steps_per_scene']} обновлений на сцену): [`tools/march_in_battle_x86.py`](../tools/march_in_battle_x86.py) → [`tests/fixtures/march-in-battle-x86.json`](../tests/fixtures/march-in-battle-x86.json).",
        "",
        "> Примечание: прежняя синтетическая таблица G101 (`tests/fixtures/march-in-battle.json`) заменена на настоящий прогон всего прохода `42BB` по дампам `war1-300` и `war5-300` без подавления исключений.",
        "",
        "> **Принято частично (Claude, 26.12).** `8266` — общая запись следующего состояния (`01 → 00`), а не причина. Сцена переставляет врага, не меняя план занятости. У строк `t=1: 48 (unknown)` приказ не начал исполняться, и род этих юнитов («лучник», «всадник») не подтверждён. Поведение порта пользователь считает верным.",
        "",
        "## 1. Результаты 12 сцен на настоящем x86 (`42BB`, 300 обновлений)",
        "",
        "| Сцена | Дамп | Юнит (`+0E`) | Цель (dx,dy) | Враг (дист., бьёт?) | Дошёл? | Бросил поход (`+14 != 1`) | Записи в `+1C` | Финал (`+14`, HP, кл.) | Ошибка |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for s in fixture["scenes"]:
        lm = f"t={s['left_march']['t']}: `{s['left_march']['new_14']}` (`{s['left_march']['eip']}`)" if s["left_march"] else "—"
        rc = f"да (t={s['reached_tick']})" if s["reached_tick"] is not None else "нет"
        w1c = ", ".join(f"t={e['t']}:`{e['val']}`(`{e['eip']}`)" for e in s["writes_1c"][:2]) or "нет"
        err = s["error"] or "нет"
        lines.append(
            f"| `{s['name']}` | `{s['dump']}` | `{s['unit_tmpl']}` (`{s['unit_id']}`) | `{s['start_cell']}`→`{s['goal_cell']}` | d={s['enemy_dist']}, {'да' if s['enemy_hits'] else 'нет'} | {rc} | {lm} | {w1c} | `{s['final_14']}`, HP={s['final_hp']}, `{s['final_cell']}` | {err} |"
        )
    lines.extend([
        "",
        "## 2. Трассы `+14/+15/+1C/+2D` (первые 4 сцены)",
        "",
    ])
    for s in fixture["scenes"][:4]:
        lines.append(f"### `{s['name']}`")
        lines.append("| t | Клетка | HP | `+14` | `+15` | `+1C` | `+2D` |")
        lines.append("| ---: | --- | ---: | --- | ---: | --- | --- |")
        for row in s["trace"]:
            lines.append(f"| {row['t']} | `{row['cell']}` | {row['hp']} | `{row['s14']}` | {row['s15']} | `{row['t1c']}` | `{row['s2d']}` |")
        lines.append("")
    lines.extend([
        "## 3. Что видно в оригинале и сравнение с портом",
        "",
        "- Полный проход `42BB` (`8227, 9210, 7FA7, 9727, 96CD`) показывает точную инструкцию смены `+14` с `1` на другое значение (`left_march` в таблице выше) и каждую запись в `+1C`.",
        "- В порте связь `actor.Target` и `actor.Record[0x1C]` ведётся через `MirroredTarget` ([`scripts/SkirmishActionWorld.cs:199,218`](../scripts/SkirmishActionWorld.cs)), а команда `4D50` пишет `0x48` в [`scripts/Skirmish.cs:756`](../scripts/Skirmish.cs).",
        "",
        "## Что сделать Claude",
        "",
        "1. Сверить адреса `left_march` и `writes_1c` из таблицы выше с переходами `SkirmishActionWorld.cs`: в оригинале именно они определяют, возвращается ли отряд или предводитель к бою после приказа «идти» (`4D50`).",
        "2. Обратить внимание на любые строки со столбцом «Ошибка» (если Unicorn остановился — это не подавлено и явно записано в фикстуре).",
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
        assert len(fx["scenes"]) >= 12
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(fx):
            print("ERROR: docs/march-in-battle.md out of date", file=sys.stderr)
            return 1
        print(f"OK: march-in-battle-x86 ({len(fx['scenes'])} scenes)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
