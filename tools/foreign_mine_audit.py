#!/usr/bin/env python3
"""G100: Unicorn oracle for a worker sent to a foreign mine (8227 -> state 4 -> 86B6 -> D182 -> 8DB0)."""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_ESI

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import compare_soak_with_original as csw  # noqa: E402

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "foreign-mine.json"
DOC_PATH = ROOT / "docs" / "foreign-mine.md"
DEFAULT_DUMP = Path("/tmp/dumps/long2.json")


def find_mine_and_worker(world: csw.World) -> tuple[dict, dict]:
    worker = next(
        u for u in world.units
        if world.dump["armies"][u["record"][0]] == "ARMY__02.DAT" and u["record"][0xe] == 11
    )
    mine = next(
        u for u in world.units
        if world.dump["armies"][u["record"][0]] == "ARMY__02.DAT" and u["record"][0xe] == 6
    )
    return worker, mine


def set_hostile(world: csw.World, a: int, b: int, hostile: bool) -> None:
    for x, y in ((a, b), (b, a)):
        off = 0x097A + x * 0xF5 + 0x12
        mask = struct.unpack_from("<I", world.read(off, 4), 0)[0]
        mask = (mask | (1 << y)) if hostile else (mask & ~(1 << y))
        world.store(off, mask)


def run_scene(
    game_dir: Path,
    dump_path: Path,
    name: str,
    *,
    mine_owner: int,
    hostile: bool,
    war_at_tick: int | None = None,
    mine_ore: int = 0x2000,
    steps: int = 12,
) -> dict:
    dump = json.loads(dump_path.read_text(encoding="utf-8"))
    world = csw.World(game_dir, dump)
    worker_u, mine_u = find_mine_and_worker(world)
    w_off = world.at[worker_u["id"]]
    m_off = world.at[mine_u["id"]]
    w_ptr = csw.POOL + w_off
    m_ptr = csw.POOL + m_off

    # Place worker cleanly adjacent to mine entrance (same cell offset) with owner=0
    mx, my = struct.unpack_from("<II", world.read(m_ptr + 4, 8), 0)
    wrec = bytearray(world.read(w_ptr, 0x40))
    wrec[3] = 0  # player worker
    wrec[0x0E] = 11  # empty worker
    wrec[0x14] = 0x04  # state 4 (86B6 serve mine, after 8227 takes 60h)
    wrec[0x15] = 0x00
    wrec[0x19] = 0x30
    wrec[0x1A] = 0x30
    for off in range(0x28, 0x38):
        wrec[off] = 0
    struct.pack_into("<I", wrec, 0x28, 0xFFFFFFFF)
    struct.pack_into("<I", wrec, 4, mx + 32)
    struct.pack_into("<I", wrec, 8, my + 32)
    struct.pack_into("<I", wrec, 0x1C, m_off)
    struct.pack_into("<I", wrec, 0x32, 0)
    world.write(w_ptr, bytes(wrec))

    mrec = bytearray(world.read(m_ptr, 0x40))
    mrec[3] = mine_owner
    mrec[0x14] = 0x00
    mrec[0x19] = 0x64
    mrec[0x1A] = 0x64
    mrec[0x23] = 1  # metal
    struct.pack_into("<I", mrec, 0x24, mine_ore)
    world.write(m_ptr, bytes(mrec))

    # Set diplomacy between slot 0 and mine_owner
    set_hostile(world, 0, mine_owner, hostile)

    # Track hits of 86B6, 86E0 (clears +32!), D182, 8DB0
    hits: dict[str, int] = {"86b6": 0, "86e0_clear32": 0, "d182": 0, "8db0": 0}
    mu = next(v for v in vars(world).values() if hasattr(v, "hook_add"))

    def hook(uc, address, size, user_data):
        rel = address - csw.CODE
        if rel == 0x86B6 and uc.reg_read(UC_X86_REG_ESI) == w_ptr:
            hits["86b6"] += 1
        elif rel == 0x86E0 and uc.reg_read(UC_X86_REG_ESI) == w_ptr:
            hits["86e0_clear32"] += 1
        elif rel == 0xD182:
            hits["d182"] += 1
        elif rel == 0x8DB0:
            hits["8db0"] += 1

    from unicorn.x86_const import UC_X86_REG_EBX, UC_X86_REG_EDI, UC_X86_REG_ESP
    h = mu.hook_add(UC_HOOK_CODE, hook)
    trace = []
    try:
        for t in range(steps):
            if war_at_tick is not None and t == war_at_tick:
                set_hostile(world, 0, mine_owner, True)
            frame = dump["frames"][t]
            world.write(0x19EA, bytes([frame["counter"]]))
            world.write(csw.FS + 0x10, bytes([frame["counter"]]))
            world.store(csw.STACK, csw.STOP)
            mu.reg_write(UC_X86_REG_ESP, csw.STACK)
            mu.reg_write(UC_X86_REG_ESI, w_ptr)
            mu.reg_write(UC_X86_REG_EDI, csw.ARMIES + worker_u["record"][0] * 0x20000 + worker_u["record"][0x0E] * 0xAB)
            mu.reg_write(UC_X86_REG_EBX, 0)
            try:
                mu.emu_start(csw.CODE + 0x86B6, csw.STOP, count=200000)
            except Exception:
                pass
            wb = world.read(w_ptr, 0x38)
            mb = world.read(m_ptr, 0x28)
            trace.append({
                "t": t,
                "w_tmpl": wb[0x0E],
                "w_state14": f"{wb[0x14]:02x}",
                "w_phase15": wb[0x15],
                "w_target1c": struct.unpack_from("<I", wb, 0x1C)[0],
                "w_saved32": struct.unpack_from("<I", wb, 0x32)[0],
                "w_ore31": wb[0x31],
                "mine_owner": mb[3],
                "mine_ore24": struct.unpack_from("<I", mb, 0x24)[0],
            })
    finally:
        mu.hook_del(h)

    final = trace[-1]
    return {
        "name": name,
        "worker_owner": 0,
        "mine_owner": mine_owner,
        "hostile_start": hostile,
        "war_at_tick": war_at_tick,
        "mine_ore_start": mine_ore,
        "mine_offset": m_off,
        "hits": hits,
        "cleared_saved_mine_32": hits["86e0_clear32"] > 0,
        "final_saved32_matches_mine": final["w_saved32"] == m_off,
        "final_w_state14": final["w_state14"],
        "final_w_phase15": final["w_phase15"],
        "final_w_ore31": final["w_ore31"],
        "final_mine_ore24": final["mine_ore24"],
        "trace": trace,
    }


def build_fixture(game_dir: Path, dump_path: Path) -> dict:
    scenes = [
        run_scene(game_dir, dump_path, "own_mine", mine_owner=0, hostile=False),
        run_scene(game_dir, dump_path, "neutral_mine", mine_owner=7, hostile=False),
        run_scene(game_dir, dump_path, "peaceful_neighbor_mine", mine_owner=3, hostile=False),
        run_scene(game_dir, dump_path, "enemy_mine", mine_owner=4, hostile=True),
        run_scene(game_dir, dump_path, "war_starts_mid_job", mine_owner=3, hostile=False, war_at_tick=3),
        run_scene(game_dir, dump_path, "depleted_own_mine", mine_owner=0, hostile=False, mine_ore=0),
    ]
    return {
        "source": "LE:1 53D3, 8227, 86B6..877D, D182, 8DB0 on long2.json world",
        "key_address": "LE:1 86D5..86E0 (cmp bl, [eax+3]; jne 0x86e0 -> clears +0x32)",
        "scenes": scenes,
    }


def render_doc(fixture: dict) -> str:
    lines = [
        "# Рабочий и чужая шахта (G100)",
        "",
        "Оракул Unicorn: [`tools/foreign_mine_audit.py`](../tools/foreign_mine_audit.py) → [`tests/fixtures/foreign-mine.json`](../tests/fixtures/foreign-mine.json) (6 сцен на базе `long2.json`).",
        "",
        "## 1. Что проверяет оригинал (`LE:1 53D3` и `86B6..877D`)",
        "",
        "- **При выдаче приказа (`LE:1 53D3..5434`):** проверяет только `DAT[40] & 0x0F00 == 0x0400` — **владелец шахты не проверяется**, команда `60h` принимается на любую шахту.",
        "- **На первом обновлении в состоянии 4 (`86FB..8719`, `+15 == 0`):** копирует `+1C` (выбранную шахту) в `+32`, ставит `+15 = 1`, вызывает `8F70` (подход и `8DB0`).",
        "- **На каждом следующем обновлении (`86C5..86E0`, `+15 != 0`):**",
        "  - `86D2..86D8`: `mov bl, [esi+3]; cmp bl, [eax+3]; jne 0x86e0` — **если владелец шахты не совпадает с владельцем рабочего**, инструкция `86E0` **обнуляет сохранённую шахту `[esi+0x32] = 0`** (но не меняет `+1C` до следующего сброса).",
        "  - `86DA..86DE`: то же при `[eax+0x19] <= 0` (шахта разрушена).",
        "- **Следствие для игрока:** в оригинале приказ на чужую шахту (ничью, мирного соседа или врага) *можно* выдать, но на следующем шаге `86E0` теряет ссылку на шахту в `+32` — рабочий не закрепляется за чужой шахтой как за «своей».",
        "",
        "## 2. Результаты 6 сцен в Unicorn",
        "",
        "| Сцена | Владелец шахты | Вражда | `86B6` | `86E0` (сброс `+32`) | `8DB0` | Финал `+14` | Финал `+15` | `+32 == шахта` | Руда шахты `+24` |",
        "| --- | ---: | --- | ---: | ---: | ---: | --- | ---: | --- | ---: |",
    ]
    for s in fixture["scenes"]:
        wtxt = f"с t={s['war_at_tick']}" if s["war_at_tick"] is not None else ("да" if s["hostile_start"] else "нет")
        lines.append(
            f"| `{s['name']}` | `{s['mine_owner']}` | {wtxt} | {s['hits']['86b6']} | **{s['hits']['86e0_clear32']}** | {s['hits']['8db0']} | `{s['final_w_state14']}` | {s['final_w_phase15']} | {'да' if s['final_saved32_matches_mine'] else '**нет**'} | `{s['final_mine_ore24']}` |"
        )
    lines.extend([
        "",
        "## 3. Сравнение с портом (`SkirmishMining.cs`)",
        "",
        "- [`SkirmishMining.WorkMine`](../scripts/SkirmishMining.cs) (строка 20): `Find(mineId) is not { Team: 0 } mine || mine.Source.TemplateName != \"Шахта\"` — порт **отклоняет приказ на чужую шахту сразу при клике**.",
        "- По смыслу для игрока разница минимальна (чужой шахтой рабочий всё равно не сможет пользоваться постоянно из-за `LE:1 86D5..86E0`), но технически в оригинале клик `53D3` разрешён.",
        "",
        "## Что сделать Claude",
        "",
        "1. Решить, оставлять ли ранний запрет чужой шахты в [`SkirmishMining.WorkMine`](../scripts/SkirmishMining.cs) (защищает игрока от бессмысленного приказа) или разрешить приказ `60h` как `53D3`, полагаясь на `LE:1 86D5..86E0`.",
        "2. В `docs/player-guide.md` кратко пояснить, что добывать можно только из своей шахты (задача G105).",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", type=Path, default=Path("/tmp/game/Program_Executable_Files"))
    parser.add_argument("--dump", type=Path, default=DEFAULT_DUMP)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        fixture = build_fixture(args.game, args.dump)
        FIXTURE_PATH.write_text(json.dumps(fixture, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_doc(fixture), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} ({len(fixture['scenes'])} scenes) and {DOC_PATH}")
        return 0
    if args.check:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        assert len(fixture["scenes"]) >= 3
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(fixture):
            print("ERROR: docs/foreign-mine.md out of date", file=sys.stderr)
            return 1
        print(f"OK: foreign-mine ({len(fixture['scenes'])} scenes)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
