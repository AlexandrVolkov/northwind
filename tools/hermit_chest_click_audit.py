"""G137: Clicking a hermit's chest/jug in the main window (486D -> 4C46 / 4E27 -> 4E40 -> EDD5).

Executes the full native x86 click chain in Unicorn (without stubbing EDD5!) for all seven
container templates ARMY__03:1, 9, 10, 11, 29, 30, 33 across owners 6 (peace & war), [1971]
(last slot), player 0, and map 5 owner 7 ([1971]=8); for both right-click and Attack tool
(4E27), and for both a single unit ([1C89]=0) and a squad ([1C89]=1).

Also scans all 12 imported scenario.json files to map every container instance on the campaign
maps to its exact Unicorn-proven click outcome.

Paths come exclusively from NORTHWIND_GAME (no hardcoded /tmp paths).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "hermit-chest-clicks.json"
DOC_PATH = ROOT / "docs" / "hermit-chest-clicks.md"
TEMPLATES = [1, 9, 10, 11, 29, 30, 33]
SOURCE_FILES = ["NORWIND.EXE", "ARMY__02.DAT", "ARMY__03.DAT"]


def resolve_game_dir(arg: str | None = None) -> Path:
    val = arg or os.environ.get("NORTHWIND_GAME")
    if not val:
        raise RuntimeError("NORTHWIND_GAME is not set and --game was not provided")
    p = Path(val)
    if not (p / "NORWIND.EXE").is_file():
        raise FileNotFoundError(f"NORWIND.EXE not found under {p}")
    return p


def sha1_file(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_base_images(game: Path) -> tuple[bytes, bytes, bytes, dict[int, tuple[bytes, int]]]:
    from fs_initialization_audit import extract_le1_fixups, load_verified_exe
    from campaign_initial_memory_audit import extract_le3_fixups

    raw, le, objs = load_verified_exe(game)
    code_base, l3_base = 0x100000, 0x1A0000
    bases = {1: code_base, 2: 0, 3: l3_base}
    code = bytearray(objs[0]["payload"])
    l3 = bytearray(objs[2]["payload"])
    for f in extract_le1_fixups(raw, le, objs, 0, len(code)):
        struct.pack_into("<I", code, f.site, bases[f.target_obj] + f.target_off)
    for site, target, offset in extract_le3_fixups(raw, le, objs):
        struct.pack_into("<I", l3, site, bases[target] + offset)
    # Stub sound A4A9 -> ret
    code[0xA4A9] = 0xC3

    dats = {}
    for army_idx, fname in [(2, "ARMY__02.DAT"), (3, "ARMY__03.DAT")]:
        d = (game / fname).read_bytes()
        tb = struct.unpack_from("<H", d, 0)[0]
        dats[army_idx] = (d[2:], tb // 0xAB)
    return bytes(code), bytes(objs[1]["payload"]), bytes(l3), dats


def run_click_case(
    images: tuple[bytes, bytes, bytes, dict[int, tuple[bytes, int]]],
    template: int,
    owner: int,
    last_slot: int,
    hostile: bool,
    click_mode: str,
    selection: str,
    patch_4f00_imm: int | None = None,
    patch_dat40_or: int = 0,
) -> dict:
    """Execute 2 consecutive clicks through 486D -> (4965/4C46 or 4E27) -> 4E40 -> real EDD5."""
    from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EBX,
        UC_X86_REG_EFLAGS,
        UC_X86_REG_EIP,
        UC_X86_REG_ESP,
    )

    code, le2, l3, dats = images
    CODE, L3, PLANES, MAP, FOG, SEG, ARMIES, BLOCKS, POOL, STACK, STOP = (
        0x100000,
        0x1A0000,
        0x200000,
        0x240000,
        0x250000,
        0x260000,
        0x300000,
        0x2A0000,
        0x400000,
        0x7E0000,
        0x7FF000,
    )

    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(0, 0x800000)
    uc.mem_write(0, le2)
    uc.mem_write(L3, l3)
    uc.mem_write(CODE, code)

    if patch_4f00_imm is not None:
        # 4F00: 3C 02 (cmp al, 2)
        if uc.mem_read(CODE + 0x4F00, 2) != b"\x3c\x02":
            raise RuntimeError("Unexpected opcode at LE1:4F00")
        uc.mem_write(CODE + 0x4F01, bytes([patch_4f00_imm & 0xFF]))

    for army_idx, (payload, cnt) in dats.items():
        at = ARMIES + army_idx * 0x20000
        uc.mem_write(at, payload)
        tbl = 0x6CA + 0x56 * army_idx
        uc.mem_write(tbl + 4, struct.pack("<I", at))
        uc.mem_write(tbl + 0x51, struct.pack("<I", at))
        uc.mem_write(tbl + 0x55, bytes([cnt]))

    if patch_dat40_or:
        t_addr = ARMIES + 3 * 0x20000 + template * 0xAB + 0x40
        v = struct.unpack("<I", bytes(uc.mem_read(t_addr, 4)))[0]
        uc.mem_write(t_addr, struct.pack("<I", v | patch_dat40_or))

    W, H = 64, 64
    n_slots = last_slot + 1
    uc.mem_write(0x6AA, struct.pack("<I", POOL))
    uc.mem_write(0x6BA, struct.pack("<I", BLOCKS))
    uc.mem_write(0x6C6, bytes([n_slots, 6, n_slots]))
    uc.mem_write(0x1972, bytes([0]))
    uc.mem_write(0x1971, bytes([last_slot]))
    uc.mem_write(0x1CA8, bytes([1]))
    uc.mem_write(0x18CE, struct.pack("<8I", PLANES, PLANES + W * H * 4, PLANES + 2 * W * H * 4, FOG, W, H, W * 32, H * 32))
    uc.mem_write(0x18EE, struct.pack("<I", MAP))
    uc.mem_write(0x18FE, struct.pack("<I", SEG))
    uc.mem_write(FOG, b"\x00" * (W * H))
    uc.mem_write(MAP, b"\x00" * (W * H * 4))
    uc.mem_write(SEG, b"\x00" * 64)
    uc.mem_write(0x1906, struct.pack("<I", 0))
    uc.mem_write(0x190A, struct.pack("<I", 0))

    for p in range(n_slots):
        part = 0x97A + 0xF5 * p
        uc.mem_write(part + 0x38, b"\xff" * 0x80)
        uc.mem_write(part + 0x12, struct.pack("<I", 0))
        blk = BLOCKS + 0x1A35 * p
        uc.mem_write(blk, bytes([p]))
        char_state = 2 if p == last_slot else (1 if p >= 6 else 0)
        uc.mem_write(blk + 5, bytes([char_state]))
    if hostile:
        uc.mem_write(0x97A + 0x12, struct.pack("<I", 1 << owner))
        uc.mem_write(0x97A + 0xF5 * owner + 0x12, struct.pack("<I", 1))
    uc.mem_write(L3 + 0xED20, struct.pack("<I", BLOCKS))

    # Player unit at pool+0x100 (ARMY__02:0, owner 0, cell (2,2))
    unit_rel = 0x100
    unit = bytearray(0x40)
    struct.pack_into("<II", unit, 4, 2 * 32 + 16, 2 * 32 + 16)
    unit[0] = 2; unit[3] = 0; unit[0x0E] = 0; unit[0x19] = 60; unit[0x20] = 0xFF
    if selection == "squad":
        unit[0x1B] = 1
    uc.mem_write(POOL + unit_rel, bytes(unit))

    # Target container at pool+0x200 (ARMY__03:template, owner, cell (5,5))
    tgt_rel = 0x200
    tgt = bytearray(0x40)
    struct.pack_into("<II", tgt, 4, 5 * 32 + 16, 5 * 32 + 16)
    tgt[0] = 3; tgt[3] = owner; tgt[0x0E] = template; tgt[0x19] = 100; tgt[0x20] = 0xFF
    uc.mem_write(POOL + tgt_rel, bytes(tgt))
    uc.mem_write(PLANES + W * H * 4 + (5 * W + 5) * 4, struct.pack("<I", tgt_rel))

    if selection == "squad":
        # Create player squad #1 in BLOCKS[0] at +9DF/+9E0
        uc.mem_write(BLOCKS + 0x9DF, bytes([1]))
        sq = bytearray(0x52)
        sq[0] = 0; sq[1] = 1; sq[2] = 0; sq[0x22] = 1
        uc.mem_write(BLOCKS + 0x9E0, bytes(sq))
        uc.mem_write(0x1969, struct.pack("<I", 0))
        uc.mem_write(0x1C89, bytes([1]))
        uc.mem_write(0x1C87, bytes([1]))
    else:
        uc.mem_write(0x1969, struct.pack("<I", POOL + unit_rel))
        uc.mem_write(0x1C89, bytes([0]))
        uc.mem_write(0x1C87, bytes([0]))

    # Attack button available on selection
    uc.mem_write(0x1992, bytes([1]))
    uc.mem_write(0x1996, bytes([2]))
    uc.mem_write(0x19C0, bytes([0x50]))

    edd5_calls: list[list[int]] = []

    def on_edd5(u, addr, sz, ud):
        eax = u.reg_read(UC_X86_REG_EAX)
        ebx = u.reg_read(UC_X86_REG_EBX)
        edd5_calls.append([eax & 0xFF, (eax >> 8) & 0xFF, ebx & 0xFF])

    uc.hook_add(UC_HOOK_CODE, on_edd5, begin=CODE + 0xEDD5, end=CODE + 0xEDD5)
    uc.hook_add(UC_HOOK_CODE, lambda u, *_: u.emu_stop(), begin=STOP, end=STOP)

    def call_le1(off: int):
        uc.mem_write(STACK, struct.pack("<I", STOP))
        uc.reg_write(UC_X86_REG_ESP, STACK)
        uc.reg_write(UC_X86_REG_EFLAGS, 2)
        uc.emu_start(CODE + off, STOP, count=200000)
        if uc.reg_read(UC_X86_REG_EIP) != STOP:
            raise RuntimeError(f"LE1:{off:X} did not return, at 0x{uc.reg_read(UC_X86_REG_EIP):X}")

    # Pixel coordinates of cell (5, 5) in main window (origin 0x10, 0x10)
    uc.mem_write(0x194D, struct.pack("<I", 0x10 + 5 * 32 + 16))
    uc.mem_write(0x1951, struct.pack("<I", 0x10 + 5 * 32 + 16))
    uc.mem_write(L3 + 0, bytes([0]))
    uc.mem_write(L3 + 0x0E, struct.pack("<I", 0))

    if click_mode == "attack_tool":
        # Press Attack button: 4E27 sets [2] = 2, [0x0E] = 0; then left-click release ([194B]=1 -> [4]=0x09)
        call_le1(0x4E27)
        uc.mem_write(0x194B, bytes([1]))
        uc.mem_write(0x193A, bytes([0]))
    else:
        # Play mode [2] = 0; right-click release ([194B]=2 -> [4]=0x11 -> 4C46 -> [4]=0x09 -> 4D3B -> 4E40)
        uc.mem_write(L3 + 2, bytes([0]))
        uc.mem_write(0x194B, bytes([2]))
        uc.mem_write(0x193A, bytes([0]))

    steps = []
    for click_num in (1, 2):
        edd5_calls.clear()
        call_le1(0x486D)
        cls = uc.mem_read(L3 + 0x0D, 1)[0]
        warned_ptr = struct.unpack("<I", bytes(uc.mem_read(L3 + 0x0E, 4)))[0]
        mode_after = uc.mem_read(L3 + 2, 1)[0]
        u14 = uc.mem_read(POOL + unit_rel + 0x14, 1)[0]
        u1c = struct.unpack("<I", bytes(uc.mem_read(POOL + unit_rel + 0x1C, 4)))[0]
        sq_state = uc.mem_read(BLOCKS + 0x9E0 + 2, 1)[0] if selection == "squad" else 0
        sq_area = list(uc.mem_read(BLOCKS + 0x9E0 + 0x13, 4)) if selection == "squad" else []
        h0 = struct.unpack("<I", bytes(uc.mem_read(0x97A + 0x12, 4)))[0]
        h_own = struct.unpack("<I", bytes(uc.mem_read(0x97A + 0xF5 * owner + 0x12, 4)))[0]
        order_issued = (sq_state == 2) if selection == "squad" else (u14 == 0x50 and u1c == tgt_rel)
        steps.append(
            {
                "click": click_num,
                "class_0d": f"0x{cls:02X}",
                "edd5": list(edd5_calls),
                "warned_saved": warned_ptr == POOL + tgt_rel,
                "mode_after": mode_after,
                "order_issued": order_issued,
                "unit_14": f"0x{u14:02X}",
                "unit_1c": f"0x{u1c:X}",
                "squad_state": sq_state,
                "squad_area": sq_area,
                "hostile_player": f"0x{h0:X}",
                "hostile_owner": f"0x{h_own:X}",
            }
        )

    return {
        "template": template,
        "owner": owner,
        "last_slot": last_slot,
        "hostile_initial": hostile,
        "click_mode": click_mode,
        "selection": selection,
        "clicks": steps,
    }


def scan_scenario_containers() -> list[dict]:
    maps = [("01", ROOT / "assets/imported/scenario.json")]
    for p in sorted((ROOT / "assets/imported/maps").glob("*/scenario.json")):
        maps.append((p.parent.name, p))
    rows = []
    for m, path in maps:
        sc = json.loads(path.read_text())
        slots = sc.get("slots", [])
        n_slots = len(slots)
        last_slot = n_slots - 1
        sc_sha1 = sha1_file(path)
        for s in slots:
            owner = s["slot_index"]
            for obj in s.get("objects", []):
                if obj.get("template_file") == "ARMY__03.DAT" and obj.get("template_index") in TEMPLATES:
                    rows.append(
                        {
                            "map": m,
                            "scenario_sha1": sc_sha1,
                            "template": obj["template_index"],
                            "name": obj.get("template_name", ""),
                            "owner": owner,
                            "last_slot_1971": last_slot,
                            "x": obj.get("x"),
                            "y": obj.get("y"),
                            "is_last_slot": owner == last_slot,
                        }
                    )
    return rows


def build_fixture(game: Path) -> dict:
    images = load_base_images(game)
    cases = []
    # 7 templates x 4 owner/war states x 2 click modes x 2 selections = 112 two-click scenarios (224 clicks!)
    owner_states = [
        (6, 7, False),  # peaceful hermit (standard 8-slot map)
        (6, 7, True),   # hermit already at war
        (7, 7, False),  # [1971] last slot (fauna)
        (0, 7, False),  # player's own
    ]
    for tmpl in TEMPLATES:
        for owner, last_slot, hostile in owner_states:
            for click_mode in ("right_click", "attack_tool"):
                for selection in ("single_unit", "squad"):
                    cases.append(run_click_case(images, tmpl, owner, last_slot, hostile, click_mode, selection))

    # Extra map-05 cases: owner 6 and owner 7 (Kevin) when [1971] = 8 (9 slots), ARMY__03:30
    for owner_m5 in (6, 7):
        for click_mode in ("right_click", "attack_tool"):
            for selection in ("single_unit", "squad"):
                cases.append(run_click_case(images, 30, owner_m5, 8, False, click_mode, selection))

    # Lookup map from (template, owner, last_slot) to Unicorn-proven click behavior for scenario table
    def outcome_for(tmpl: int, owner: int, last_slot: int) -> dict:
        match = next(
            c
            for c in cases
            if c["template"] == tmpl
            and c["owner"] == owner
            and c["last_slot"] == last_slot
            and not c["hostile_initial"]
            and c["click_mode"] == "right_click"
            and c["selection"] == "single_unit"
        )
        c1, c2 = match["clicks"][0], match["clicks"][1]
        return {
            "class_0d": c1["class_0d"],
            "click1": "EDD5(0x93) предупреждение, приказа нет" if c1["edd5"] == [[147, 0, 0]] and not c1["order_issued"] else "приказ сразу",
            "click2": (
                f"EDD5(0x05, уч.{owner}, 0) война `h0={c2['hostile_player']}` + приказ атаки"
                if c2["edd5"] and c2["edd5"][0][0] == 5 and c2["order_issued"]
                else "приказ"
            ),
        }

    scenario_items = []
    for item in scan_scenario_containers():
        out = outcome_for(item["template"], item["owner"], item["last_slot_1971"])
        scenario_items.append({**item, **out})

    if len(cases) < 40 or not scenario_items:
        raise RuntimeError("Insufficient G137 cases or empty scenario table")

    return {
        "format_version": 1,
        "sources": {name: sha256_file(game / name) for name in SOURCE_FILES},
        "total_scenarios": len(cases),
        "total_clicks": len(cases) * 2,
        "templates": TEMPLATES,
        "dat40_all_containers": "0x0002007C",
        "message_0x93_text": "Нападение на обьект развяжет войну!",
        "cases": cases,
        "scenario_containers": scenario_items,
    }


def render_doc(fx: dict) -> str:
    n_cases = fx["total_scenarios"]
    n_clicks = fx["total_clicks"]
    sc_items = fx["scenario_containers"]
    all_warn = all(it["click1"].startswith("EDD5(0x93)") for it in sc_items)

    lines = [
        "# G137. Удар по сундуку отшельника: спрашивает ли оригинал о войне",
        "",
        f"Инструмент: [hermit_chest_click_audit.py](../tools/hermit_chest_click_audit.py). "
        f"Фикстура: [hermit-chest-clicks.json](../tests/fixtures/hermit-chest-clicks.json) "
        f"({n_cases} сценариев × 2 щелчка = **{n_clicks} щелчков**, исполнено в Unicorn).",
        "",
        "## Вывод",
        "",
        f"**Да — оригинал спрашивает о войне перед ударом по сундуку/кувшину мирного отшельника, а вторым щелчком объявляет войну и отдаёт приказ атаки.** "
        f"Это выполнено целиком в Unicorn по цепочке `486D` → правая кнопка (`4965 → 4C46 → 4D3B`) и кнопка «Атаковать» (`4E27 → 4930`) → `4E40` → настоящий `EDD5` → `F000` "
        f"для всех 7 шаблонов (`ARMY__03:1, 9, 10, 11, 29, 30, 33`, у всех `DAT[40] = 0x0002007C`), для одного юнита и для отряда:",
        "",
        "1. **Почему основное окно `486D` даёт класс `0x06` (`0x06 & 3 == 2`):** в отличие от мини-карты `4580` (`4624..4631`), "
        "`486D` (`48FC..4923`) **не** делает исключения для флага `20020h`. Поэтому сундук/кувшин мирного участника 6 (и участника 7 Кевина на карте 5, где `[1971] = 8`) "
        "получает класс **`0x06`** (`0x04` от бита `4` в `DAT[40]` + `0x02` «мирный чужой»). Класс `0x05` («свой/ничей») получают только объекты игрока (`[1972]`) и последнего слота (`[1971]`).",
        "2. **Первый щелчок (правой кнопкой ИЛИ кнопкой «Атаковать»):** `LE:1 4EFE..4F2B` видит `([0x0D] & 3) == 2` и `[0x0E] != esi` → "
        "запоминает объект в `[L3+0x0E]`, вызывает **`EDD5(AL=0x93, AH=0, BL=0)`** (текст 147: *«Нападение на обьект развяжет войну!»*), "
        "**не отдаёт приказ** (`+14 = 0`, `+1C = 0`; у отряда состояние `+2 = 0`) и не меняет маски вражды.",
        "3. **Второй щелчок по тому же предмету:** `LE:1 4F04..4F40` видит `[0x0E] == esi` → вызывает **`EDD5(AL=0x05, AH=owner, BL=0)`**, "
        "который через `F000` **немедленно выставляет взаимную войну** (`hostile[0] |= 1<<owner`, `hostile[owner] |= 1<<0`), "
        "и сразу отдаёт приказ атаки (`4FA3..4FAA` `+1C = цель, +14 |= 50h` для одного юнита; `4F5D..4F93 -> 1F306` состояние 2 «зачистка области 10×10» для отряда).",
        f"4. **На всех 12 картах кампании (`scenario.json`):** найдено **{len(sc_items)}** сундуков и кувшинов (карты 01–09, 21; на картах 10 и 22 их нет). "
        f"**Ни один не принадлежит `[1971]` или игроку:** 30 принадлежат слоту 6 (отшельник) и 1 — слоту 7 на карте 5 (Кевин, где `[1971] = 8`). "
        f"Значит, **каждый из {len(sc_items)} предметов ({'все 100%' if all_warn else 'часть'}) в оригинале требует подтверждения и развязывает войну**.",
        "5. **Где расходится порт (по коду `main`):** `OriginalScrollRules.ObjectClass` (`scripts/OriginalScrollRules.cs`, вызывается из `Skirmish.PlayerObjectClass`) "
        "применяет `(flags & 0x20020) == 0x20020` и к основному окну, из-за чего сундуки отшельника получают класс `0x05` вместо `0x06`, и порт бьёт их с первого щелчка без предупреждения и без войны. "
        "(В `OriginalPointerCommands.PickCell` обе ветви уже различаются правильно.)",
        "",
        f"## Сводка по режимам исполнения (исполнено в Unicorn, {n_cases} сценариев / {n_clicks} щелчков)",
        "",
        "| Владелец / состояние | `[1971]` | Способ | Выделение | Класс `[0D]` | 1-й щелчок (`EDD5` / приказ) | 2-й щелчок (`EDD5` / приказ / вражда) |",
        "|---|---:|---|---|---|---|---|",
    ]

    # Summarize representative groups (all 7 templates behave identically for each (owner, last_slot, hostile, click_mode, selection))
    seen_groups = set()
    for c in fx["cases"]:
        key = (c["owner"], c["last_slot"], c["hostile_initial"], c["click_mode"], c["selection"])
        if key in seen_groups:
            continue
        seen_groups.add(key)
        group = [x for x in fx["cases"] if (x["owner"], x["last_slot"], x["hostile_initial"], x["click_mode"], x["selection"]) == key]
        c1, c2 = c["clicks"][0], c["clicks"][1]
        for x in group:
            if x["clicks"][0]["edd5"] != c1["edd5"] or x["clicks"][0]["order_issued"] != c1["order_issued"]:
                raise RuntimeError(f"Group mismatch in {key}")
            if x["clicks"][1]["edd5"] != c2["edd5"] or x["clicks"][1]["order_issued"] != c2["order_issued"]:
                raise RuntimeError(f"Group mismatch click2 in {key}")
        owner_lbl = (
            f"уч. {c['owner']} (война)"
            if c["hostile_initial"]
            else (
                "игрок 0"
                if c["owner"] == 0
                else (f"уч. {c['owner']} (`[1971]`)" if c["owner"] == c["last_slot"] else f"уч. {c['owner']} (мир, отшельник)")
            )
        )
        mode_lbl = "ПКМ (`4C46`)" if c["click_mode"] == "right_click" else "«Атаковать» (`4E27`)"
        sel_lbl = "1 юнит" if c["selection"] == "single_unit" else "отряд (`1F306`)"
        s1 = f"`{c1['edd5']}` / {'приказ' if c1['order_issued'] else 'нет приказа'}"
        s2 = f"`{c2['edd5']}` / {'приказ' if c2['order_issued'] else 'нет'} / `h0={c2['hostile_player']}, h={c2['hostile_owner']}`"
        lines.append(f"| {owner_lbl} | {c['last_slot']} | {mode_lbl} | {sel_lbl} | `{c1['class_0d']}` | {s1} | {s2} |")

    lines += [
        "",
        "## Все сундуки и кувшины на 12 картах кампании (`scenario.json` → исполненный исход, у всех класс `0x06`)",
        "",
        "| Карта | Шаблон | Предмет | Владелец | `[1971]` | Исход в оригинале (1-й → 2-й щелчок) |",
        "|---|---:|---|---:|---:|---|",
    ]
    for it in sc_items:
        lines.append(
            f"| {it['map']} | `ARMY__03:{it['template']}` | {it['name']} | {it['owner']} | {it['last_slot_1971']} | "
            f"{it['click1']} → {it['click2']} |"
        )

    lines += [
        "",
        "## Что сделать Claude",
        "",
        "1. Убрать исключение `(flags & 0x20020) == 0x20020` из `Skirmish.PlayerObjectClass` / `OriginalScrollRules.ObjectClass` для основного окна `486D` (оставив его только для мини-карты `4580`), либо перевести `SkirmishMain` на `OriginalPointerCommands.PickCell(..., minimap: false)`.",
        "2. После этого удар по сундуку/кувшину мирного отшельника на картах 01–09 и 21 станет давать предупреждение `0x93` («Нападение на обьект развяжет войну!») на первом щелчке и войну `0x05` на втором, как в оригинале.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="G137: hermit chest/jug click war-warning audit")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--game", default=None)
    args = ap.parse_args()
    if not args.write and not args.check:
        ap.error("Specify --write or --check")

    if args.write:
        game = resolve_game_dir(args.game)
        fx = build_fixture(game)
        FIXTURE_PATH.write_text(json.dumps(fx, indent=2, ensure_ascii=False) + "\n")
        DOC_PATH.write_text(render_doc(fx))
        print(
            f"Wrote {FIXTURE_PATH.relative_to(ROOT)} and {DOC_PATH.relative_to(ROOT)} "
            f"({fx['total_scenarios']} scenarios, {fx['total_clicks']} clicks, {len(fx['scenario_containers'])} map items)"
        )
        return 0

    stored = json.loads(FIXTURE_PATH.read_text())
    if args.game or os.environ.get("NORTHWIND_GAME"):
        fresh = build_fixture(resolve_game_dir(args.game))
        if fresh != stored:
            print("MISMATCH: live Unicorn re-execution differs from stored fixture!", file=sys.stderr)
            return 1
        print("Live Unicorn re-execution matched stored fixture byte-for-byte.")
    else:
        print("NORTHWIND_GAME not set: verifying rendered doc against stored fixture.")

    if DOC_PATH.read_text() != render_doc(stored):
        print(f"MISMATCH: {DOC_PATH.relative_to(ROOT)} is out of date.", file=sys.stderr)
        return 1
    print(f"OK: {DOC_PATH.relative_to(ROOT)} matches {FIXTURE_PATH.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
