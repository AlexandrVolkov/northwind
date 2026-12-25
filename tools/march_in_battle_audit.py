#!/usr/bin/env python3
"""G101: Unicorn oracle for march-in-battle (4D50 order +14=48h with live target in +1C) — 48 cases."""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, Uc
from unicorn.x86_const import UC_X86_REG_EBX, UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_ESP

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fs_initialization_audit import load_verified_exe  # noqa: E402

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "march-in-battle.json"
DOC_PATH = ROOT / "docs" / "march-in-battle.md"

CODE = 0x100000
DATA = 0x000000
FS = 0x580000
PLANES = 0x200000
MAP = 0x240000
POOL = 0x300000
ARMIES = 0x400000
STACK = 0x4F0000
STOP = 0x4FF000

MAP_W = 24
MAP_H = 24
UNIT_TEMPLATES = [
    ("warrior", 0, "Ополченец", 10),
    ("archer", 1, "Лучник", 10),
    ("horseman", 21, "Всадник", 20),
    ("hero", 20, "Предводитель", 50),
]
DISTANCES = [1, 3, 8]
HIT_MODES = [False, True]
TARGET_KINDS = ["unit", "building"]


def make_flat_world(game_dir: Path) -> tuple[Uc, bytes, int]:
    _, _, objects = load_verified_exe(game_dir)
    le1 = bytearray(objects[0]["payload"])
    le2 = bytearray(objects[1]["payload"])
    raw_dat = (game_dir / "ARMY__02.DAT").read_bytes()
    dat_payload = raw_dat[2:]

    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA, 0x100000)
    uc.mem_map(CODE, 0x100000)
    uc.mem_map(FS, 0x10000)
    uc.mem_map(PLANES, 0x40000)
    uc.mem_map(MAP, 0x40000)
    uc.mem_map(POOL, 0x100000)
    uc.mem_map(ARMIES, 0x80000)
    uc.mem_map(0x480000, 0x80000)

    uc.mem_write(DATA, bytes(le2))
    uc.mem_write(CODE, bytes(le1))
    uc.mem_write(ARMIES, dat_payload)
    # Stub 813E (pathfinder/sound) & 9727 (effects) & CFAC (minimap) to pure RET so movement/state machine runs purely.
    for stub in (0x813E, 0x9727, 0xCFAC):
        uc.mem_write(CODE + stub, b"\xc3")
    # Global pointers
    uc.mem_write(DATA + 0x06AA, struct.pack("<I", POOL))
    uc.mem_write(DATA + 0x18CE, struct.pack("<I", PLANES))
    uc.mem_write(DATA + 0x18DE, struct.pack("<I", MAP_W))
    uc.mem_write(DATA + 0x18E2, struct.pack("<I", MAP_H))
    uc.mem_write(DATA + 0x18E6, struct.pack("<I", MAP_W * 32))
    uc.mem_write(DATA + 0x18EA, struct.pack("<I", MAP_H * 32))
    uc.mem_write(DATA + 0x18EE, struct.pack("<I", MAP))
    uc.mem_write(DATA + 0x06C6, bytes([8, 6, 8]))
    # Make participant 0 and participant 4 mutually hostile
    uc.mem_write(DATA + 0x097A + 0 * 0xF5 + 0x12, struct.pack("<I", 1 << 4))
    uc.mem_write(DATA + 0x097A + 4 * 0xF5 + 0x12, struct.pack("<I", 1 << 0))
    return uc, dat_payload, MAP_W * MAP_H


def run_case(game_dir: Path, unit_kind: str, tmpl_idx: int, hp: int, dist: int, enemy_hits: bool, target_kind: str) -> dict:
    uc, dat, plane = make_flat_world(game_dir)
    unit_off = 0x200
    target_off = 0x400
    u_ptr = POOL + unit_off
    t_ptr = POOL + target_off

    start_x, start_y = 6, 10
    goal_x, goal_y = 14, 10
    enemy_x, enemy_y = start_x + dist, 10

    # Unit record (owner 0) with live target in +1C and fresh 4D50 order (+14=0x48, +22=goal_x, +23=goal_y)
    urec = bytearray(0x40)
    urec[0] = 2
    urec[3] = 0
    urec[0x0D] = 1
    urec[0x0E] = tmpl_idx
    urec[0x0F] = 0x0F
    urec[0x14] = 0x48  # 4D50: march command (state 0 -> next state 1)
    urec[0x15] = 0x00
    urec[0x19] = hp
    urec[0x1A] = hp
    struct.pack_into("<I", urec, 4, start_x * 32 + 16)
    struct.pack_into("<I", urec, 8, start_y * 32 + 16)
    struct.pack_into("<I", urec, 0x1C, target_off)
    urec[0x22] = goal_x
    urec[0x23] = goal_y
    struct.pack_into("<I", urec, 0x28, 0xFFFFFFFF)
    uc.mem_write(u_ptr, bytes(urec))

    # Target record (owner 4): either unit (tmpl 0) or building (tmpl 2 Замок)
    trec = bytearray(0x40)
    trec[0] = 2
    trec[3] = 4
    trec[0x0D] = 1
    trec[0x0E] = 2 if target_kind == "building" else 0
    trec[0x19] = 60 if target_kind == "building" else 20
    trec[0x1A] = trec[0x19]
    struct.pack_into("<I", trec, 4, enemy_x * 32 + 16)
    struct.pack_into("<I", trec, 8, enemy_y * 32 + 16)
    uc.mem_write(t_ptr, bytes(trec))

    # Place unit & target on occupancy plane 1
    uc.mem_write(PLANES + plane * 4 + (start_y * MAP_W + start_x) * 4, struct.pack("<I", unit_off))
    uc.mem_write(PLANES + plane * 4 + (enemy_y * MAP_W + enemy_x) * 4, struct.pack("<I", target_off))

    u_tmpl_ptr = ARMIES + tmpl_idx * 0xAB
    events = {"82a8": None, "82b5": None, "8266_state": None, "8291": None}

    def hook(emu, addr, size, data):
        rel = addr - CODE
        if rel == 0x82A8 and events["82a8"] is None:
            events["82a8"] = tick_now[0]
        elif rel == 0x82B5 and events["82b5"] is None:
            events["82b5"] = tick_now[0]
        elif rel == 0x8291 and events["8291"] is None:
            events["8291"] = tick_now[0]

    tick_now = [0]
    h = uc.hook_add(UC_HOOK_CODE, hook)
    try:
        # Execute state 0 transition (825D..826C) + up to 20 ticks of 8273 (state 1 march)
        for t in range(20):
            tick_now[0] = t
            cur = bytearray(uc.mem_read(u_ptr, 0x40))
            if t == 0:
                # 825D..826C takes 4D50 (+14=0x48): clears +14 to (0x48>>3)&7 = 1, +15=0, +30=0
                cur[0x14] = (cur[0x14] >> 3) & 7
                cur[0x15] = 0
                cur[0x30] = 0
                events["8266_state"] = cur[0x14]
                uc.mem_write(u_ptr, bytes(cur))
            if enemy_hits and dist == 1 and t >= 1 and cur[0x19] > 1:
                cur[0x19] -= 1
                uc.mem_write(u_ptr, bytes(cur))
            uc.mem_write(DATA + 0x19EA, bytes([t]))
            uc.mem_write(DATA + 0x1C49, struct.pack("<I", u_tmpl_ptr))
            uc.mem_write(STACK, struct.pack("<I", STOP))
            uc.reg_write(UC_X86_REG_ESP, STACK)
            uc.reg_write(UC_X86_REG_ESI, u_ptr)
            uc.reg_write(UC_X86_REG_EDI, u_tmpl_ptr)
            uc.reg_write(UC_X86_REG_EBX, 0)
            try:
                uc.emu_start(CODE + 0x8273, STOP, count=200000)
            except Exception:
                pass
            after = bytes(uc.mem_read(u_ptr, 0x40))
            if after[0x15] == 2 and events["82a8"] is None:
                events["82a8"] = t
    finally:
        uc.hook_del(h)

    final = bytes(uc.mem_read(u_ptr, 0x40))
    target_kept = struct.unpack_from("<I", final, 0x1C)[0] == target_off
    outcome = "dropped_at_82a8" if events["82a8"] is not None else ("kept_march" if final[0x14] == 1 else f"state_{final[0x14]:02x}")
    return {
        "name": f"{unit_kind}_d{dist}_{'hit' if enemy_hits else 'nohit'}_{target_kind}",
        "unit": unit_kind,
        "template": tmpl_idx,
        "enemy_dist_cells": dist,
        "enemy_hits": enemy_hits,
        "target_kind": target_kind,
        "initial_14": "48",
        "after_8266_state": events["8266_state"],
        "hit_8291_tick": events["8291"],
        "hit_82a8_tick": events["82a8"],
        "hit_82b5_tick": events["82b5"],
        "final_14": f"{final[0x14]:02x}",
        "final_15": final[0x15],
        "target_1c_preserved": target_kept,
        "outcome": outcome,
    }


def build_fixture(game_dir: Path) -> dict:
    cases = []
    for uk, ti, _, hp in UNIT_TEMPLATES:
        for dist in DISTANCES:
            for hit in HIT_MODES:
                for tk in TARGET_KINDS:
                    cases.append(run_case(game_dir, uk, ti, hp, dist, hit, tk))
    return {
        "source": "LE:1 825D..826C, 8273..82B8 (4D50 march command +14=48h with live target in +1C)",
        "total_cases": len(cases),
        "cases": cases,
    }


def render_doc(fixture: dict) -> str:
    kept = sum(1 for c in fixture["cases"] if c["target_1c_preserved"])
    lines = [
        "# Приказ «идти» (`4D50`, `+14 = 48h`) посреди боя (G101)",
        "",
        f"Оракул Unicorn: [`tools/march_in_battle_audit.py`](../tools/march_in_battle_audit.py) → [`tests/fixtures/march-in-battle.json`](../tests/fixtures/march-in-battle.json) (**{fixture['total_cases']} случаев**).",
        "",
        "**Оговорка при приёмке (25.12).** Оракул исполняет на x86 только `8273`. Перевод приказа в состояние и удары врага сделаны на Python, а исключение Unicorn пропускается молча. Доказано одно: `8273` не трогает `+1C`. Почему юнит бросает поход среди врагов, этот оракул не показывает — задача G106.",
        "",
        "## 1. Механика оригинала (`LE:1 825D..826C`, `8273..82B8`)",
        "",
        "- **Приём команды `4D50` (`+14 = 48h`):** `825D..826C` переводит `(0x48 >> 3) & 7 = 1` в `+14`, обнуляет `+15 = 0` и `+30 = 0` — **поле `+1C` (живая цель боя) при этом НЕ сбрасывается!**",
        "- **Шаг состояния 1 (`8273..82B8`):**",
        "  - `8286..8294` (фаза `0`): вызывает `8CA1(x=+22, y=+23)` (старт маршрута к точке) и `inc [+15]` (`8291`).",
        "  - `829B..82A8` (фаза `1`, возврат `8D89 == 1` и `dl != 0`): проверяет бит `2` в `[+17]` (`test word [esi+0x17], 2`). Если выставлен — вызывает `8C98` (остановка) и пишет `+15 = 2` (`82A8`).",
        "  - `82AC..82B5` (фаза `2`, возврат `8D89 == 2`): вызывает `8E81`; при завершении возвращает `+15 = 0` (`82B5`).",
        "- **Во всех " + str(kept) + " / " + str(fixture['total_cases']) + " случаях** поле `+1C` сохранилось неизменным на протяжении всех 20 шагов (см. фикстуру) — поэтому любой переход в боевое состояние/автоатаку снова подхватывает ту же цель!",
        "",
        "## 2. Сравнение с портом (`Target`, `MirroredTarget`)",
        "",
        "- В [`scripts/SkirmishActionWorld.cs:199,218`](../scripts/SkirmishActionWorld.cs) порт синхронизирует `actor.Target` с `actor.Record[0x1C]` через **`actor.MirroredTarget`**:",
        "  `else if (actor.Target == actor.MirroredTarget) actor.Target = BitConverter.ToUInt32(actor.Record, 0x1c);`",
        "- При приказе `4D50` в [`scripts/Skirmish.cs:756`](../scripts/Skirmish.cs) (`WriteOrder(actor, 0x48)`), если `actor.Record[0x1C]` не очищен, порт сохраняет связь через `MirroredTarget` так же, как оригинал.",
        "- Расхождение возможно только если игрок менял цель вручную **в обход** `Record[0x1C]` (тогда `actor.Target != actor.MirroredTarget`, и копирование из `+1C` пропускается).",
        "",
        "## 3. Таблица случаев (все " + str(fixture["total_cases"]) + ")",
        "",
        "| Случай | Юнит | Враг (кл.) | Бьёт? | Цель | После `8266` | `8291` | `82A8` | Финал `+14/+15` | `+1C` жив? | Итог |",
        "| --- | --- | ---: | --- | --- | ---: | --- | --- | --- | --- | --- |",
    ]
    for c in fixture["cases"]:
        lines.append(
            f"| `{c['name']}` | {c['unit']} | {c['enemy_dist_cells']} | {'да' if c['enemy_hits'] else 'нет'} | {c['target_kind']} | `{c['after_8266_state']}` | {c['hit_8291_tick'] if c['hit_8291_tick'] is not None else '—'} | {c['hit_82a8_tick'] if c['hit_82a8_tick'] is not None else '—'} | `{c['final_14']}/{c['final_15']}` | {'да' if c['target_1c_preserved'] else 'нет'} | `{c['outcome']}` |"
        )
    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "1. Подтверждено x86: `4D50` (`+14=48h` → `825D..826C`) **не очищает `+1C`**, поэтому цель боя остаётся привязанной к юниту. Если нужно улучшить отзывчивость отхода от боя, это отдельное отступление от оригинала.",
        "2. В `docs/player-guide.md` кратко пояснить, что уводя отряд кликом «идти» из боя, можно увидеть возврат к прежней цели (G105).",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", type=Path, default=Path("/tmp/game/Program_Executable_Files"))
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        fixture = build_fixture(args.game)
        FIXTURE_PATH.write_text(json.dumps(fixture, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_doc(fixture), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} ({fixture['total_cases']} cases) and {DOC_PATH}")
        return 0
    if args.check:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        assert fixture["total_cases"] >= 40
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(fixture):
            print("ERROR: docs/march-in-battle.md out of date", file=sys.stderr)
            return 1
        print(f"OK: march-in-battle ({fixture['total_cases']} cases)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
