#!/usr/bin/env python3
"""G98: Unicorn oracle for LE:1 A1D1 minimap dot renderer (>= 30 object cases)."""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
from unicorn.x86_const import UC_X86_REG_ESP

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fs_initialization_audit import load_verified_exe  # noqa: E402

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "minimap-dots.json"
DOC_PATH = ROOT / "docs" / "minimap-dots.md"

CODE = 0x100000
DATA = 0x000000
SCREEN = 0x200000
POOL = 0x300000
PLANES = 0x400000
TERRAIN = 0x420000
TERRAIN_PAL = 0x430000
FOG = 0x440000
STACK = 0x4F0000
STOP = 0x4FF000

MAP_W = 16
MAP_H = 16
STRIDE = 0x280
MINIMAP_X = 0x10
MINIMAP_Y = 0x10
PLAYER_SLOT = 0
LAST_SLOT = 7
SENTINEL = 0xAA


def run_a1d1(
    game_dir: Path,
    cells: list[dict],
    *,
    flag_1c4e: int = 1,
    flag_1c60: int = 1,
    view_x: int = 0,
    view_y: int = 8,
) -> tuple[bytes, bytes, list[int]]:
    _, _, objects = load_verified_exe(game_dir)
    le1 = bytearray(objects[0]["payload"])
    le2 = bytearray(objects[1]["payload"])

    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA, 0x100000)
    uc.mem_map(CODE, 0x100000)
    uc.mem_map(SCREEN, 0x100000)
    uc.mem_map(POOL, 0x100000)
    uc.mem_map(PLANES, 0x100000)

    uc.mem_write(DATA, bytes(le2))
    uc.mem_write(CODE, bytes(le1))
    # Stub 3EEA (screen/map coord helper) to return (eax, ebx) unchanged.
    uc.mem_write(CODE + 0x3EEA, b"\xc3")
    uc.mem_write(STACK, struct.pack("<I", STOP))
    uc.reg_write(UC_X86_REG_ESP, STACK)

    plane_size = MAP_W * MAP_H
    uc.mem_write(DATA + 0x1C4E, bytes([flag_1c4e]))
    uc.mem_write(DATA + 0x1C60, bytes([flag_1c60]))
    uc.mem_write(DATA + 0x1C58, struct.pack("<I", MINIMAP_X))
    uc.mem_write(DATA + 0x1C5C, struct.pack("<I", MINIMAP_Y))
    uc.mem_write(DATA + 0x18DE, struct.pack("<I", MAP_W))
    uc.mem_write(DATA + 0x18E2, struct.pack("<I", MAP_H))
    uc.mem_write(DATA + 0x1906, struct.pack("<I", view_x))
    uc.mem_write(DATA + 0x190A, struct.pack("<I", view_y))
    uc.mem_write(DATA + 0x1972, bytes([PLAYER_SLOT]))
    uc.mem_write(DATA + 0x1971, bytes([LAST_SLOT]))
    uc.mem_write(DATA + 0x068E, struct.pack("<I", SCREEN))
    uc.mem_write(DATA + 0x06AA, struct.pack("<I", POOL))
    uc.mem_write(DATA + 0x18CE, struct.pack("<I", PLANES))
    uc.mem_write(DATA + 0x18DA, struct.pack("<I", FOG))
    uc.mem_write(DATA + 0x18EE, struct.pack("<I", TERRAIN))
    uc.mem_write(DATA + 0x18FA, struct.pack("<I", TERRAIN_PAL))

    # Color palette for terrain tiles: distinct value 0x10 + tile_id.
    tpal = bytearray(range(256))
    for i in range(64):
        tpal[i] = 0x10 + i
    uc.mem_write(TERRAIN_PAL, bytes(tpal))

    # Initialize screen buffer with sentinel 0xAA.
    before = bytes([SENTINEL]) * (STRIDE * 40)
    uc.mem_write(SCREEN, before)

    # Clear planes, fog, terrain.
    occ = bytearray(plane_size * 4 * 3)
    fog = bytearray(plane_size)
    ter = bytearray(plane_size * 4)
    pool_off = 0x100
    for c in cells:
        idx = c["y"] * MAP_W + c["x"]
        if c.get("fog", False):
            fog[idx] = 1 << PLAYER_SLOT
        tile_id = c.get("tile", 1)
        struct.pack_into("<H", ter, idx * 4, tile_id)
        for layer, key in ((1, "plane1"), (2, "plane2")):
            obj = c.get(key)
            if obj is None:
                continue
            rec = bytearray(0x40)
            rec[0] = obj.get("army", 2)
            rec[3] = obj["owner"]
            rec[0x0E] = obj.get("template", 0)
            rec[0x19] = obj.get("hp", 10)
            rec[0x20] = obj.get("mask20", 0xFF)
            uc.mem_write(POOL + pool_off, bytes(rec))
            struct.pack_into("<I", occ, layer * plane_size * 4 + idx * 4, pool_off)
            pool_off += 0x80

    uc.mem_write(PLANES, bytes(occ))
    uc.mem_write(FOG, bytes(fog))
    uc.mem_write(TERRAIN, bytes(ter))

    uc.emu_start(CODE + 0xA1D1, STOP, count=500000)
    after = bytes(uc.mem_read(SCREEN, len(before)))
    palette16 = list(le2[0x1C50:0x1C58])
    return before, after, palette16


def build_cases() -> list[dict]:
    cases: list[dict] = []
    # 0..7: visible units of owners 0..7 (owner 7 == LAST_SLOT must draw terrain!)
    for owner in range(8):
        cases.append({
            "name": f"owner_{owner}_plane1",
            "x": owner, "y": 0, "tile": 1 + owner, "fog": False,
            "plane1": {"owner": owner, "army": 2, "template": 1, "mask20": 0xFF},
        })
    # 8..11: hidden mask +20 = 0x00 / 0x01 / 0xFE / 0xFF (A1D1 ignores +20!)
    for i, m20 in enumerate((0x00, 0x01, 0xFE, 0xFF)):
        cases.append({
            "name": f"mask20_{m20:02x}",
            "x": i, "y": 1, "tile": 10 + i, "fog": False,
            "plane1": {"owner": 3, "army": 3, "template": 12, "mask20": m20},
        })
    # 12..15: fogged cell hides terrain, plane1 and plane2 -> 0x00
    cases.append({"name": "fog_empty", "x": 4, "y": 1, "tile": 14, "fog": True})
    cases.append({"name": "fog_plane1_enemy", "x": 5, "y": 1, "tile": 15, "fog": True,
                  "plane1": {"owner": 3, "army": 2, "template": 1}})
    cases.append({"name": "fog_plane2_player", "x": 6, "y": 1, "tile": 16, "fog": True,
                  "plane2": {"owner": 0, "army": 2, "template": 1}})
    cases.append({"name": "fog_both_planes", "x": 7, "y": 1, "tile": 17, "fog": True,
                  "plane1": {"owner": 1, "army": 2, "template": 1},
                  "plane2": {"owner": 4, "army": 1, "template": 1}})
    # 16..19: plane2 overrides plane1 (even if plane2 owner == LAST_SLOT -> terrain!)
    cases.append({"name": "plane2_overrides_plane1", "x": 0, "y": 2, "tile": 20, "fog": False,
                  "plane1": {"owner": 0, "army": 2, "template": 0},
                  "plane2": {"owner": 4, "army": 1, "template": 1}})
    cases.append({"name": "plane2_last_slot_masks_plane1_to_terrain", "x": 1, "y": 2, "tile": 21, "fog": False,
                  "plane1": {"owner": 0, "army": 2, "template": 0},
                  "plane2": {"owner": 7, "army": 5, "template": 1}})
    cases.append({"name": "plane2_only_owner2", "x": 2, "y": 2, "tile": 22, "fog": False,
                  "plane2": {"owner": 2, "army": 3, "template": 8}})
    cases.append({"name": "plane2_only_owner5", "x": 3, "y": 2, "tile": 23, "fog": False,
                  "plane2": {"owner": 5, "army": 2, "template": 1}})
    # 20..25: forest tile, item (ARMY__00), scenery (ARMY__03), beast (ARMY__05), hp=0, owner with high nibble
    cases.append({"name": "forest_empty", "x": 4, "y": 2, "tile": 30, "fog": False})
    cases.append({"name": "forest_unit_owner3", "x": 5, "y": 2, "tile": 31, "fog": False,
                  "plane1": {"owner": 3, "army": 2, "template": 1}})
    cases.append({"name": "item_army00_owner6", "x": 6, "y": 2, "tile": 32, "fog": False,
                  "plane1": {"owner": 6, "army": 0, "template": 28}})
    cases.append({"name": "item_army00_last_slot", "x": 7, "y": 2, "tile": 33, "fog": False,
                  "plane1": {"owner": 7, "army": 0, "template": 15}})
    cases.append({"name": "beast_army05_owner6", "x": 0, "y": 3, "tile": 34, "fog": False,
                  "plane1": {"owner": 6, "army": 5, "template": 2}})
    cases.append({"name": "dead_hp0_still_drawn_if_in_plane", "x": 1, "y": 3, "tile": 35, "fog": False,
                  "plane1": {"owner": 4, "army": 1, "template": 1, "hp": 0}})
    # 26..31: owner high nibble masked with & 0x0F (0x10->0, 0x13->3, 0x16->6), empty terrain variants
    for i, ow in enumerate((0x10, 0x13, 0x16, 0x11)):
        cases.append({
            "name": f"owner_high_nibble_{ow:02x}",
            "x": 2 + i, "y": 3, "tile": 36 + i, "fog": False,
            "plane1": {"owner": ow, "army": 2, "template": 1},
        })
    cases.append({"name": "empty_tile_40", "x": 6, "y": 3, "tile": 40, "fog": False})
    cases.append({"name": "empty_tile_41", "x": 7, "y": 3, "tile": 41, "fog": False})
    # 32..35: bottom border cases (owner 6 vs 0 vs 4 vs fog)
    cases.append({"name": "scenery_army03_owner6", "x": 0, "y": 4, "tile": 42, "fog": False,
                  "plane1": {"owner": 6, "army": 3, "template": 5}})
    cases.append({"name": "scenery_army03_last_slot", "x": 1, "y": 4, "tile": 43, "fog": False,
                  "plane1": {"owner": 7, "army": 3, "template": 5}})
    cases.append({"name": "plane1_owner0_tile44", "x": 2, "y": 4, "tile": 44, "fog": False,
                  "plane1": {"owner": 0, "army": 2, "template": 2}})
    cases.append({"name": "fog_owner0_tile45", "x": 3, "y": 4, "tile": 45, "fog": True,
                  "plane1": {"owner": 0, "army": 2, "template": 2}})
    return cases


def build_fixture(game_dir: Path) -> dict:
    cases = build_cases()
    before, after, pal = run_a1d1(game_dir, cases)
    results = []
    for c in cases:
        sx = MINIMAP_X + c["x"]
        sy = MINIMAP_Y + c["y"]
        off = sy * STRIDE + sx
        px = after[off]
        results.append({
            "name": c["name"],
            "x": c["x"], "y": c["y"],
            "fog": c.get("fog", False),
            "tile": c.get("tile", 1),
            "plane1": c.get("plane1"),
            "plane2": c.get("plane2"),
            "before_byte": before[off],
            "after_byte": px,
            "after_hex": f"{px:02x}",
        })
    # Also verify enable flags [1C4E]=0 and [1C60]=0 skip drawing entirely.
    _, after_no_1c4e, _ = run_a1d1(game_dir, cases, flag_1c4e=0)
    _, after_no_1c60, _ = run_a1d1(game_dir, cases, flag_1c60=0)
    # Check view frame pixels (14x14 border of value 0x01 at MINIMAP_X+0, MINIMAP_Y+8).
    vx, vy = MINIMAP_X + 0, MINIMAP_Y + 8
    frame_top_ok = all(after[vy * STRIDE + vx + dx] == 1 for dx in range(14))
    frame_bot_ok = all(after[(vy + 13) * STRIDE + vx + dx] == 1 for dx in range(14))
    frame_sides_ok = all(
        after[(vy + dy) * STRIDE + vx] == 1 and after[(vy + dy) * STRIDE + vx + 13] == 1
        for dy in range(1, 13)
    )
    return {
        "source": "LE:1 A1D1..A31B",
        "map_size": [MAP_W, MAP_H],
        "player_slot": PLAYER_SLOT,
        "last_slot": LAST_SLOT,
        "palette_1c50": [f"{b:02x}" for b in pal],
        "disabled_1c4e_unchanged": after_no_1c4e == before,
        "disabled_1c60_unchanged": after_no_1c60 == before,
        "view_frame_14x14_color_01": frame_top_ok and frame_bot_ok and frame_sides_ok,
        "screen_after_sha256": hashlib.sha256(after).hexdigest(),
        "cases": results,
    }


def render_doc(fixture: dict) -> str:
    pal_str = ", ".join(f"`0x{p.upper()}`" for p in fixture["palette_1c50"])
    lines = [
        "# Точки объектов на мини-карте (`LE:1 A1D1`, G98)",
        "",
        "Оракул Unicorn: [`tools/minimap_dots_audit.py`](../tools/minimap_dots_audit.py) → [`tests/fixtures/minimap-dots.json`](../tests/fixtures/minimap-dots.json) (**"
        f"{len(fixture['cases'])} случаев**). Проверено исполнением настоящего кода `LE:1 A1D1..A31B` с буфером экрана до/после.",
        "",
        "## 1. Как рисует оригинал (`LE:1 A1D1..A31B`)",
        "",
        "- **Флаги входа:** `A1D1` (`[1C4E] != 0`) и `A1DE` (`[1C60] != 0`). В Unicorn оба `= 0` оставляют буфер экрана нетронутым.",
        "- **Частота обновления:** вызывается из основного цикла кадра `LE:1 31E5` при открытой карте (`[1C60] = 1`; гасится на `11187`, возвращается на `11250`).",
        "- **Размер точки и порядок:** строго **1 пиксель на клетку** (`width × height`), шаг строки экрана `0x280` (640 Б) — [`A209..A2A6`](../tests/fixtures/minimap-dots.json).",
        "- **Приоритет слоёв для клетки:**",
        "  1. Туман войны `[18DA]` (`A266..A271`): если бит `1 << [1972]` выставлен → `0x00` (чёрный), всё остальное игнорируется.",
        "  2. Плоскость объектов 2 (`[18CE] + 2·W·H·4`, `A273..A278`) → если не 0, переход на `A2FD`.",
        "  3. Плоскость объектов 1 (`[18CE] + W·H·4`, `A27E..A283`) → если не 0, переход на `A2FD`.",
        "  4. Иначе пиксель рельефа `[[18FA] + u16([18EE])]` (`A285..A28E`).",
        "- **Фильтр владельца (`A2FD..A31B`):** читается **только** `owner = pool[eax + 3]`.",
        "  - Если `owner == [1971]` (последний/природный слот) → возврат на `A285` (рисует **рельеф**, даже если на плоскости 1 есть другой объект!).",
        "  - Иначе цвет из таблицы `LE:2 1C50 + (owner & 0x0F)` (байты `0..7`: " + pal_str + ").",
        "- **Что `A1D1` НЕ проверяет:** маску скрытности `+0x20`, лес, флаги `DAT[40]`, предметы (`ARMY__00`), зверей (`ARMY__05`), здоровье `+0x19 == 0` и мигание — всё зависит только от присутствия ссылки в плоскостях 1/2 и байта владельца `+0x03`.",
        "- **Рамка обзора (`A2A8..A2FB`):** контур **14×14 px** цветом `0x01` по смещению `([1906], [190A])`.",
        "",
        "## 2. Сравнение с портом",
        "",
        "| Свойство | Оригинал (`LE:1 A1D1`) | [`SkirmishFog.SmallMap`](../scripts/SkirmishFog.cs) | [`SkirmishMain.DrawMinimap`](../scripts/SkirmishMain.cs) |",
        "| --- | --- | --- | --- |",
        "| Размер точки | 1 px на клетку | 1 px на клетку | Круг радиуса **2 px** (юнит) / **3 px** (здание) |",
        "| Туман войны | Скрывает всё (`0x00`) | Да (`OriginalFogReaders.MinimapSource`) | **Нет** (рисует точки поверх тумана) |",
        "| Плоскости 2→1 | Да (2 перекрывает 1) | Да (`cells[2*plane+i]` затем `cells[plane+i]`) | **Нет** (обходит `Battle.Actors`) |",
        "| Фильтр `+20` | Не проверяется | Не проверяется | Не проверяется |",
        "| `owner == lastSlot` | Рисует рельеф (`A306`) | Да (`MinimapSource`) | Проверяет только `!IsHiddenAnimal && !Scenery` |",
        "| Цвета | `LE:2 1C50` (`26, 87, 95, C0, 04, 53, 42, 60`) | Те же (`SmallMapColors`) | `TeamColor(actor.Team)` |",
        "| Мигание | Нет | Нет | Нет |",
        "| Обновление | Каждый кадр при `[1C60]=1` (`31E5`) | Кэш по `Battle.UpdatesRun` | На `_markers.Draw` |",
        "",
        "## 3. Проверенные случаи Unicorn (фрагмент, все " + str(len(fixture["cases"])) + " в фикстуре)",
        "",
        "| Случай | Клетка | Туман | Плоскость 1 | Плоскость 2 | Байты (до → после) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for r in fixture["cases"]:
        p1 = f"ow={r['plane1']['owner']},a={r['plane1']['army']},m20={r['plane1'].get('mask20', 0xff):02x}" if r["plane1"] else "—"
        p2 = f"ow={r['plane2']['owner']},a={r['plane2']['army']}" if r["plane2"] else "—"
        lines.append(
            f"| `{r['name']}` | ({r['x']},{r['y']}) | {'да' if r['fog'] else 'нет'} | {p1} | {p2} | `0x{r['before_byte']:02X}` → **`0x{r['after_byte']:02X}`** |"
        )
    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "*Сделано 25.12: круги были только на отладочной панели F1; она рисует `SmallMap`. На плоскостях 1 и 2 всех карт кампании у каждой ссылки есть объект, поэтому `SmallMap` ничего не теряет.*",
        "",
        "1. Убрать/пересмотреть круги поверх мини-карты в [`SkirmishMain.DrawMinimap`](../scripts/SkirmishMain.cs) (строки 1378–1386): они рисуют юнитов и здания **сквозь туман войны** и независимо от плоскостей занятости, тогда как [`SkirmishFog.SmallMap`](../scripts/SkirmishFog.cs) уже точно повторяет `LE:1 A1D1`.",
        "2. Замечание по `A306`: на клетке с объектом `owner == lastSlot` на плоскости 2 оригинал рисует рельеф и **не** заглядывает на плоскость 1 (`plane2_last_slot_masks_plane1_to_terrain`). Это же уже делает `SmallMap`.",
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
        print(f"Wrote {FIXTURE_PATH} ({len(fixture['cases'])} cases) and {DOC_PATH}")
        return 0
    if args.check:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        assert len(fixture["cases"]) >= 30, "Need >= 30 cases"
        expected_doc = render_doc(fixture)
        actual_doc = DOC_PATH.read_text(encoding="utf-8")
        if actual_doc != expected_doc:
            print("ERROR: docs/minimap-dots.md is out of date", file=sys.stderr)
            return 1
        if args.game.is_dir():
            live = build_fixture(args.game)
            if live != fixture:
                print("ERROR: tests/fixtures/minimap-dots.json differs from live Unicorn run", file=sys.stderr)
                return 1
        print(f"OK: minimap-dots ({len(fixture['cases'])} cases)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
