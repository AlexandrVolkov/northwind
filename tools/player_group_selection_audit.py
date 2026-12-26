#!/usr/bin/env python3
"""G39: Audit how the original NORWIND.EXE creates and drives a player group on selection.

Runs unpatched LE:1 selection & order code in Unicorn (zero instruction patches; only non-logic
UI/sound sinks DF2A, DEE4, 670F, 6EB2, A4A9, DF7E, 65DF, D182 are intercepted via UC_HOOK_CODE
to record calls and return cleanly):
  1. single_unit_click_and_box:
     - 1a: direct click (4965 -> 4AE9 -> 6A73): sets [1969], [1C89]=0, no +9DF squad created.
     - 1b: drag-box around 1 unit (4B12 -> 200B5 -> B616(eax=1) -> 4B82 -> BA2E -> 6A73 -> 20143/200AB):
       temporarily allocates id=0xFF, marks unit, then clears unit[+1B]=0, sets [1969], [1C89]=0,
       and deletes the temporary squad (ai[+9DF]=0, bitmap cleared).
  2. multi_unit_box_select:
     - drag-box over 3 player units (2 militia + 1 archer) + 1 player castle (skipped by DAT[+40]&0xC):
       4B12 -> 200B5 -> B616(eax=3) -> 4BD3 -> [1C87]=0xFF -> 6ACD([1C89]=1,[1969]=0) ->
       205FB(census) -> 1F3E9(BL=0) -> banner widget 0x2BE ([0x4C]++).
  3. group_move_order:
     - from the 3-unit group ([1C89]=1, [1C87]=0xFF), runs 4D50 ([19C0]=0x48, target cell (12,14)):
       20232 -> 1F464(BL=0x80, CL=12, CH=14) writes squad[+2]=1, +4=0x80, +5=0, +0D=12, +0E=14;
       then steps real 1ED26 + 1F078 so the squad dispatches +14=0x48 and +22/+23 to members.

Usage:
    python3 tools/player_group_selection_audit.py --game "$NORTHWIND_GAME" --write
    python3 tools/player_group_selection_audit.py --game "$NORTHWIND_GAME" --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path
from typing import Any

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDI,
    UC_X86_REG_EDX,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects  # noqa: E402
from forestry_source import source_constants  # noqa: E402
from verify_campaign_marks import BASE, STOP, machine  # noqa: E402

DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "player-group-selection.json"
DOC_PATH = ROOT / "docs" / "player-group-selection.md"
ORDER_BUTTONS_PATH = ROOT / "data" / "original_order_buttons.json"
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"

AI_ADDR = 0x72000
POOL_ADDR = 0x60000
DAT_ADDR = 0x52000
WIDGET_ADDR = 0x76000
STACK_TOP = 0x80000

# UI / sound sink addresses in LE:1 (never touch [1C87]/[1C89]/+9DF logic; only UI/SFX queues)
UI_SINK_NAMES: dict[int, str] = {
    0xDF2A: "ui_drop_queue_df2a",
    0xDEE4: "ui_spawn_panel_dee4",
    0x670F: "ui_clear_widgets_670f",
    0x6EB2: "ui_clear_command_slots_6eb2",
    0xA4A9: "sfx_play_a4a9",
    0xDF7E: "ui_alloc_banner_df7e",
    0x65DF: "ui_banner_tick_65df",
    0xD182: "wrk_dispatch_d182",
}

# Verified LE:1 writers/readers of [1C87], [1C89], and +9DF for player selection & orders
SELECTION_PATHS: list[dict[str, Any]] = [
    {
        "phase": "Инициализация / сброс уровня",
        "le1_addr": "0x253A / 0x9DF6 / 0x11177",
        "annotation": "le1-menu-buttons-11150",
        "writes": "`[0x1C87] = 0`, `[0x1969] = 0`, `[0x1A1B] = 0`",
        "order_detail": "Обнуляет выделение при старте карты и выходе в меню.",
    },
    {
        "phase": "Щелчок по одному объекту (без рамки)",
        "le1_addr": "0x4965 → 0x4AE9..0x4AFD → 0x6A73",
        "annotation": "le1-play-hover-4965 / le1-select-clear-6a73",
        "writes": "`[0x1969] = [5]`, `[0x1C89] = 0`, `[0x1A1B] = 1`",
        "order_detail": "Вызывает `6A73` (сбрасывает `[1C89]=0`, проигрывает голос `AH=2` через `D182`), `[1C87]` и `+0x9DF` не трогает.",
    },
    {
        "phase": "Начало перетаскивания рамки",
        "le1_addr": "0x4965 → 0x4A88..0x4AC7 → 0x4B03",
        "annotation": "le1-play-hover-4965 / le1-box-select-4b03",
        "writes": "`[0x1C7E] = X0`, `[0x1C82] = Y0`, `[0x1C86] = 1 → 2`",
        "order_detail": "При зажатой ЛКМ (`[4] == 3`) запоминает угол `(X0, Y0)`; при первом сдвиге мыши ставит `[0]=0x28` и `[1C86]=2`.",
    },
    {
        "phase": "Завершение рамки (или Enter `0x4A2C`)",
        "le1_addr": "0x4B12 → 0x200B5 → 0xB616",
        "annotation": "le1-box-select-4b03 / ai-squad-registry / le1-unit-actions-b616",
        "writes": "`ai[+7B+id]=1`, `ai[+9DF]++`, `squad[0..1]=(owner,id)`, `[0x1C88]=id`, `obj[+1B]=id`",
        "order_detail": "`200B5` выделяет старший свободный `id` (`0xFF..1`, при `count==50` вытесняет отряд с мин. `+4`). `B616` помечает все объекты владельца в прямоугольнике (плоскости 2, 1, 0), пропуская здания (`DAT[+40] & 0xC != 0`) и объекты без кнопок (`+0F == 0`).",
    },
    {
        "phase": "Рамка: 0 объектов",
        "le1_addr": "0x4B79 → 0x4BAB..0x4BD2",
        "annotation": "le1-box-select-4b03",
        "writes": "`20143` + `200AB` удаляют временный слот `+9DF` и бит в `+7B+id`",
        "order_detail": "Прежнее выделение (`[1969]`, `[1C87]`, `[1C89]`) сохраняется.",
    },
    {
        "phase": "Рамка: ровно 1 объект (`EAX == 1`)",
        "le1_addr": "0x4B7D → 0x4B82..0x4BD2",
        "annotation": "le1-box-select-4b03 / le1-select-clear-6a73",
        "writes": "`obj[+1B]=0`, `[0x1969]=obj`, `[0x1C89]=0`, затем `20143`+`200AB` удаляют временный отряд",
        "order_detail": "Одиночный юнит в рамке **никогда** не создаёт группу: `BA2E` находит его, чистит `+1B=0`, зовёт `6A73`, а `4BAB` удаляет временную запись из `+9DF`.",
    },
    {
        "phase": "Рамка: ≥ 2 объектов (`EAX >= 2`)",
        "le1_addr": "0x4BD3 → 0x6ACD → 0x205FB → 0x1F3E9",
        "annotation": "le1-box-select-4b03 / le1-select-group-6acd / ai-squad-census",
        "writes": "`[0x1C87]=[0x1C88]`, `[0x1969]=0`, `[0x1C89]=1`, `205FB` (перепись 0x52 B), `1F3E9(BL=0)` (`+2=0,+4=0,+5=0`), баннер `0x2BE` (`[0x4C]++`)",
        "order_detail": "Группа закреплена в блоке ИИ игрока `[0xED20]+0x9DF`. Флаг-виджет `0x2BE` хранит `id` в `+2`, владельца в `+1D` и смещение первого бойца (`BA2E`) в `+18`.",
    },
    {
        "phase": "Повторный выбор по флажку группы",
        "le1_addr": "0x65DF → 0x6671..0x667E → 0x6ACD",
        "annotation": "le1-widget-follow-65df / le1-select-group-6acd",
        "writes": "`[0x1C87] = widget[+2]`, `[0x1969] = 0`, `[0x1C89] = 1`",
        "order_detail": "Клик по флажку группы восстанавливает активную группу без пересоздания записи `+9DF`.",
    },
    {
        "phase": "Сжатие панели группы и распад при 1 бойце",
        "le1_addr": "0x5787 → 0xB6F1 → 0xB9EB → 0x57AF..0x57CD",
        "annotation": "le1-object-panel-5787 / le1-unit-actions-b6f1 / group-command-panel-filter",
        "writes": "Пересекает 6 слотов кнопок в `[0x1978]` (шаг `0x0C`); если живых `EAX == 1` → `[0x1969]=BA2E`, `[0x1C89]=0`",
        "order_detail": "Правый клик (`4C46`) и панель слотов (`616F`) читают только пересечённые кнопки из `[0x1978]`.",
    },
]

# Complete mapping of order buttons (data/original_order_buttons.json) when [1C89]==0 vs [1C89]!=0
ORDER_MODE_DISPATCH: list[dict[str, Any]] = [
    {
        "mode": 0,
        "label": "Стоять",
        "arm_addr": "0x622F",
        "exec_addr": "0x622F",
        "single_path": "`[1969][+14] = (+14 & 7) | [19C0]` (обычно `0x40`)",
        "group_path": "`0xB8A2(AL=[1972], AH=[19C0], BL=[1C87])` — прямая рассылка `+14` всем членам с `+1B==[1C87]` (без `+9DF`)",
        "skirmish_adapter": "`Skirmish.Stop(Selection)` (`40h` каждому юниту; очищает `Goal`/`Target`/`LastJob`)",
    },
    {
        "mode": 1,
        "label": "Идти",
        "arm_addr": "0x4D41",
        "exec_addr": "0x4D50",
        "single_path": "`[1969][+22]=cx, [+23]=cy, [+14]=(+14 & 7) | [19C0]` (`0x48`)",
        "group_path": "`20232` → **`1F464(BL=0x80, CL=cx, CH=cy)`** (`squad[+2]=1, +4=0x80, +5=0, +0D=cx, +0E=cy`) → тики `1ED26`/`1F078` ведут отряд строем",
        "skirmish_adapter": "`Skirmish.Move(Selection, cell)` (кольцевой подбор клеток вокруг цели)",
    },
    {
        "mode": 2,
        "label": "Атаковать",
        "arm_addr": "0x4E27",
        "exec_addr": "0x4E40",
        "single_path": "`[1969][+1C]=target_rel, [+14]=(+14 & 7) | [19C0]` (`0x50`)",
        "group_path": "`20232` → `219C3(cx, cy, 10, 10)` + **`1F306(BL=0x80)`** (переводит отряд в боевой режим атаки зоны вокруг цели)",
        "skirmish_adapter": "`Skirmish.Attack(Selection, targetId)` (ставит `actor.Target` каждому бойцу)",
    },
    {
        "mode": 4,
        "label": "Рубить (лес)",
        "arm_addr": "0x50E5",
        "exec_addr": "0x50F4",
        "single_path": "`[1969][+32]=cx, [+33]=cy, [+14]=(+14 & 7) | [19C0]` (`0x58`)",
        "group_path": "`20232` → **`1F62B`** (G28: `squad[+2]=9, +0D=cx, +0E=cy` → `1F476` раздаёт деревья и `0x58`)",
        "skirmish_adapter": "`Skirmish.GatherTimber(Selection, cell)` (пишет `+32/+33` и `58h`, 24.12)",
    },
    {
        "mode": 6,
        "label": "Захватить / посадка",
        "arm_addr": "0x5297",
        "exec_addr": "0x52A6",
        "single_path": "`[1969][+1C]=target_rel, [+14]=(+14 & 7) | [19C0]` (`0x58`)",
        "group_path": "`20232` → **`1FB9C(BL=0x96, EDX=target)`** (захват здания отрядом с приоритетом `0x96`)",
        "skirmish_adapter": "`SkirmishMain.ApplyPanelOrder` (только одиночный `_orderUnit` → `Battle.OrderCapture`)",
    },
    {
        "mode": 8,
        "label": "Обслуживать шахту",
        "arm_addr": "0x53C4",
        "exec_addr": "0x53D3",
        "single_path": "`[1969][+1C]=mine_rel, [+14]=(+14 & 7) | [19C0]` (`0x60`)",
        "group_path": "`20232` → **`1F71A`** (G28: `squad[+2]=10, +0F=mine_rel` → `1F65E` раздаёт `0x60` и шахту)",
        "skirmish_adapter": "`Skirmish.WorkMine(Selection, mineId)` (пишет `+1C` и `60h` каждому рабочему)",
    },
]

# C# anchors verified dynamically (no brittle line numbers, G25)
CS_ANCHORS: list[tuple[str, str, str]] = [
    ("scripts/OriginalUnitActions.cs", "F4B03", r"public static void F4B03\("),
    ("scripts/OriginalUnitActions.cs", "F4C46", r"public static void F4C46\("),
    ("scripts/OriginalUnitActions.cs", "F4D50", r"public static void F4D50\("),
    ("scripts/OriginalUnitActions.cs", "F4E40", r"public static void F4E40\("),
    ("scripts/OriginalUnitActions.cs", "FB616", r"public static void FB616\("),
    ("scripts/OriginalUnitActions.cs", "F6A73", r"public static void F6A73\("),
    ("scripts/OriginalUnitActions.cs", "F6ACD", r"public static void F6ACD\("),
    ("scripts/OriginalAiSquads.cs", "OriginalAiSquads", r"class OriginalAiSquads"),
    ("scripts/OriginalPointerCommands.cs", "OriginalPointerCommands", r"class OriginalPointerCommands"),
    ("scripts/SkirmishMain.cs", "IssueOrder", r"public void IssueOrder\(Vector2 point\)"),
    ("scripts/SkirmishMain.cs", "OrderSlot", r"public void OrderSlot\(SkirmishActor unit, InterfaceSlot slot\)"),
    ("scripts/SkirmishMain.cs", "ApplyPanelOrder", r"private void ApplyPanelOrder\(Vector2 point\)"),
    ("scripts/Skirmish.cs", "Move", r"public int Move\(IEnumerable<uint> ids, Vector2I destination\)"),
    ("scripts/Skirmish.cs", "Attack", r"public bool Attack\(IEnumerable<uint> ids, uint targetId\)"),
    ("scripts/Skirmish.cs", "Stop", r"public void Stop\(IEnumerable<uint> ids\)"),
    ("scripts/SkirmishMining.cs", "WorkMine", r"public bool WorkMine\(IEnumerable<uint> ids, uint mineId\)"),
]


def _load_relocated_le3(raw: bytes) -> bytes:
    le, objs = read_le_objects(raw, INNER_MZ)
    le3 = bytearray(objs[2]["payload"])

    def u32(at: int) -> int:
        return struct.unpack_from("<I", raw, le + at)[0]

    size, pages, records = u32(0x28), u32(0x68), le + u32(0x6C)
    p0 = len(objs[0]["pages"]) + len(objs[1]["pages"])
    for lp in range(len(objs[2]["pages"])):
        pos = records + u32(pages + (p0 + lp) * 4)
        end = records + u32(pages + (p0 + lp) * 4 + 4)
        while pos < end:
            kind, flags, delta, obj = struct.unpack_from("<BBhB", raw, pos)
            pos += 5
            if kind == 2:
                continue
            target = struct.unpack_from("<I" if flags else "<H", raw, pos)[0]
            pos += 4 if flags else 2
            src = lp * size + delta
            if obj == 1 and 0 <= src <= len(le3) - 4:
                struct.pack_into("<I", le3, src, BASE + target)
            elif obj in (2, 3) and 0 <= src <= len(le3) - 4:
                struct.pack_into("<I", le3, src, target)
    return bytes(le3)


def _setup_world(game: Path, le3_reloc: bytes, dat2: bytes, rng: bytes, units: list[dict[str, Any]]) -> tuple[Any, list[dict[str, Any]]]:
    """Initialize unpatched LE:1 CPU with flat 32x32 map, player 0 AI block at AI_ADDR, and object chain."""
    cpu = machine(game)
    w = cpu.mem_write
    put = lambda p, *vals: w(p, struct.pack(f"<{len(vals)}I", *vals))

    w(0x0, le3_reloc)
    sz = struct.unpack_from("<H", dat2, 0)[0]
    put(0x6BA, AI_ADDR)
    put(0x6AA, POOL_ADDR)
    put(0xED20, AI_ADDR)
    put(0x6CE + 2 * 86, DAT_ADDR)
    w(DAT_ADDR, dat2[2 : 2 + sz])
    w(0x71F + 2 * 86, bytes([sz // 171]))

    # 32x32 clear explored map
    put(0x18DA, 0x30000, 32, 32, 32 * 32, 32 * 32, 0x31000)
    w(0x30000, bytes(32 * 32))
    w(0x31000, bytes(32 * 32 * 4))
    put(0x18FE, 0x33000)
    w(0x33000, struct.pack("<IIII", 0, 0, 0, 0))
    put(0x18CE, 0x34000, 0x35000, 0x36000)
    for plane in (0x34000, 0x35000, 0x36000):
        w(plane, bytes(32 * 32 * 4))

    # Participant 0 (player, army 2)
    w(0x6C6, bytes([2, 0, 1]))
    w(0x1972, bytes([0]))  # player slot = 0
    w(0x1C4E, bytes([1]))
    w(0x97A, bytes([2]))
    w(0x297E, rng)
    w(0x19EB, bytes([5]))
    w(0x19EC, bytes([11]))
    w(0x4C, bytes([0]))  # active group banner count = 0
    w(0x1C87, bytes([0]))
    w(0x1C88, bytes([0]))
    w(0x1C89, bytes([0]))
    put(0x1969, 0)

    # Empty player 0 AI settlement block at AI_ADDR
    w(AI_ADDR, bytes(0x1A35))
    w(AI_ADDR, bytes([0]))  # owner = 0
    for j in range(20):
        for tbl in (0x1AB, 0x34F, 0x4F3, 0x697, 0x83B):
            w(AI_ADDR + tbl + 21 * j, bytes([0xFF]))

    # Clear banner widget scratch buffer
    w(WIDGET_ADDR, bytes(0x100))

    # Build object chain for player 0 and populate occupancy plane 0 ([0x18CE] = 0x34000)
    put(0x97A + 14, 64)
    put(0x97A + 9, 64 * (len(units) + 1))
    for i, u in enumerate(units):
        rel = 64 * (i + 1)
        p = POOL_ADDR + rel
        w(p, bytes(64))
        w(p, bytes([2, 0, 0, u.get("owner", 0)]))
        put(p + 4, u["cx"] * 32, u["cy"] * 32)
        w(p + 0x0D, bytes([u.get("layer", 0)]))
        w(p + 0x0E, bytes([u["template"], u.get("workflags", 0x0F)]))
        put(p + 0x10, 64)  # stride
        w(p + 0x14, bytes([u.get("state", 0)]))
        w(p + 0x19, bytes([u.get("hp", 50)]))
        w(p + 0x1B, bytes([u.get("squad_id", 0)]))
        # Write occupancy plane 0
        cell_idx = u["cy"] * 32 + u["cx"]
        plane_base = 0x34000 + u.get("layer", 0) * (32 * 32 * 4)
        put(plane_base + cell_idx * 4, rel)

    # Hook UI/sound sinks (unpatched LE:1 code!) to record calls and return cleanly
    sink_log: list[dict[str, Any]] = []
    sink_addrs = {BASE + off: off for off in UI_SINK_NAMES}

    def on_code(uc: Any, address: int, _size: int, _ud: Any) -> None:
        off = sink_addrs.get(address)
        if off is None:
            return
        eax = uc.reg_read(UC_X86_REG_EAX)
        esi = uc.reg_read(UC_X86_REG_ESI)
        sink_log.append({
            "le1_off": f"0x{off:04X}",
            "name": UI_SINK_NAMES[off],
            "al": eax & 0xFF,
            "ah": (eax >> 8) & 0xFF,
            "esi": f"0x{esi:X}",
        })
        if off == 0xDF7E:
            # DF7E allocates a banner widget and returns its pointer in EDI
            uc.reg_write(UC_X86_REG_EDI, WIDGET_ADDR)
        esp = uc.reg_read(UC_X86_REG_ESP)
        ret_addr = struct.unpack("<I", bytes(uc.mem_read(esp, 4)))[0]
        uc.reg_write(UC_X86_REG_ESP, esp + 4)
        uc.reg_write(UC_X86_REG_EIP, ret_addr)

    cpu.hook_add(UC_HOOK_CODE, on_code)
    return cpu, sink_log


def _call(cpu: Any, entry_off: int, regs: dict[int, int] | None = None, max_insns: int = 200_000) -> None:
    cpu.mem_write(STACK_TOP, struct.pack("<I", STOP))
    cpu.reg_write(UC_X86_REG_ESP, STACK_TOP)
    for r, v in (regs or {}).items():
        cpu.reg_write(r, v)
    cpu.emu_start(BASE + entry_off, STOP, count=max_insns)
    if cpu.reg_read(UC_X86_REG_EIP) != STOP:
        raise RuntimeError(f"LE:1 0x{entry_off:X} did not reach STOP (stopped at 0x{cpu.reg_read(UC_X86_REG_EIP):X})")


def _snapshot_state(cpu: Any, n_units: int) -> dict[str, Any]:
    r = lambda p, n: bytes(cpu.mem_read(p, n))
    g1c87 = r(0x1C87, 1)[0]
    g1c88 = r(0x1C88, 1)[0]
    g1c89 = r(0x1C89, 1)[0]
    g1969 = struct.unpack("<I", r(0x1969, 4))[0]
    g1a1b = r(0x1A1B, 1)[0]
    g004c = r(0x4C, 1)[0]
    sq_count = r(AI_ADDR + 0x9DF, 1)[0]
    bitmap_nonzero = [i for i in range(256) if r(AI_ADDR + 0x7B + i, 1)[0] != 0]

    squads: list[dict[str, Any]] = []
    for k in range(sq_count):
        raw_sq = r(AI_ADDR + 0x9E0 + k * 0x52, 0x52)
        squads.append({
            "slot": k,
            "owner": raw_sq[0],
            "squad_id": raw_sq[1],
            "state": raw_sq[2],
            "priority": raw_sq[4],
            "phase": raw_sq[5],
            "target_x": raw_sq[0x0D],
            "target_y": raw_sq[0x0E],
            "member_count_22": struct.unpack_from("<I", raw_sq, 0x22)[0],
            "role_counts_26_36": [struct.unpack_from("<I", raw_sq, 0x26 + 4 * j)[0] for j in range(5)],
            "plane_mask_3a": raw_sq[0x3A],
            "flags_41": raw_sq[0x41],
            "bbox_4d_50": list(raw_sq[0x4D:0x51]),
            "raw_hex": raw_sq.hex(),
        })

    units_state: list[dict[str, Any]] = []
    for i in range(n_units):
        rel = 64 * (i + 1)
        rec = r(POOL_ADDR + rel, 64)
        units_state.append({
            "index": i,
            "pool_rel": rel,
            "template": rec[0x0E],
            "workflags_0f": rec[0x0F],
            "action_14": rec[0x14],
            "squad_1b": rec[0x1B],
            "goal_22_23": [rec[0x22], rec[0x23]],
            "target_1c": struct.unpack_from("<I", rec, 0x1C)[0],
        })

    banner = r(WIDGET_ADDR, 0x20)
    return {
        "g1969_rel": (g1969 - POOL_ADDR) if g1969 >= POOL_ADDR else g1969,
        "g1c87_squad_id": g1c87,
        "g1c88_temp_id": g1c88,
        "g1c89_is_group": g1c89,
        "g1a1b_panel_dirty": g1a1b,
        "g004c_banner_count": g004c,
        "banner_widget": {
            "squad_id_02": banner[2],
            "first_member_rel_18": struct.unpack_from("<I", banner, 0x18)[0],
            "owner_1d": banner[0x1D],
        },
        "ai_9df_squad_count": sq_count,
        "ai_7b_allocated_ids": bitmap_nonzero,
        "squads": squads,
        "units": units_state,
    }


def run_all_scenarios(game: Path, root: Path = ROOT) -> dict[str, Any]:
    exe_raw = (game / "NORWIND.EXE").read_bytes()
    exe_sha = hashlib.sha256(exe_raw).hexdigest()
    if exe_sha != EXE_SHA256:
        raise ValueError(f"Unexpected NORWIND.EXE sha256: {exe_sha}")
    le3_reloc = _load_relocated_le3(exe_raw)
    dat2 = (game / "ARMY__02.DAT").read_bytes()
    rng = bytes(source_constants(game)["random_values"])

    # --- Scenario 1a: Single unit direct click (4965 -> 4AE9 -> 6A73) ---
    units_s1 = [{"cx": 4, "cy": 4, "template": 0, "workflags": 0x0F}]  # 1 militia
    cpu1a, log1a = _setup_world(game, le3_reloc, dat2, rng, units_s1)
    cpu1a.mem_write(0x00, struct.pack("<H", 0))
    cpu1a.mem_write(0x04, bytes([0x08]))  # LMB clicked (bit 3)
    cpu1a.mem_write(0x05, struct.pack("<I", POOL_ADDR + 64))  # hovered object = militia 0
    cpu1a.mem_write(0x0D, bytes([0x01]))  # friendly selectable (bit 2 clear)
    _call(cpu1a, 0x4965)
    snap1a = _snapshot_state(cpu1a, len(units_s1))

    # --- Scenario 1b: Drag-box around 1 unit (4B12 -> 200B5 -> B616(eax=1) -> 4B82 -> 6A73 -> 20143/200AB) ---
    cpu1b, log1b = _setup_world(game, le3_reloc, dat2, rng, units_s1)
    cpu1b.mem_write(0x04, bytes([0x00]))  # LMB released (bit 1 clear)
    cpu1b.mem_write(0x1C7E, struct.pack("<II", 3 * 32, 3 * 32))
    cpu1b.mem_write(0x1955, struct.pack("<II", 6 * 32, 6 * 32))
    _call(cpu1b, 0x4B12)
    snap1b = _snapshot_state(cpu1b, len(units_s1))

    # --- Scenario 2: Drag-box around 3 player units + 1 player castle (castle must be skipped!) ---
    units_s2 = [
        {"cx": 4, "cy": 4, "template": 0, "workflags": 0x0F},  # militia #0
        {"cx": 5, "cy": 4, "template": 0, "workflags": 0x0F},  # militia #1
        {"cx": 5, "cy": 5, "template": 1, "workflags": 0x0F},  # archer  #2
        {"cx": 6, "cy": 5, "template": 2, "workflags": 0x1F},  # castle  #3 (DAT[+40]&0xC != 0 -> skipped!)
    ]
    cpu2, log2 = _setup_world(game, le3_reloc, dat2, rng, units_s2)
    cpu2.mem_write(0x04, bytes([0x00]))  # LMB released
    cpu2.mem_write(0x1C7E, struct.pack("<II", 3 * 32, 3 * 32))
    cpu2.mem_write(0x1955, struct.pack("<II", 7 * 32, 6 * 32))
    _call(cpu2, 0x4B12)
    snap2 = _snapshot_state(cpu2, len(units_s2))

    # --- Scenario 3: Move order to selected 3-unit group (4D50 -> 20232 -> 1F464 -> 1ED26/1F078) ---
    # Continue directly on cpu2 (after Scenario 2 created squad 0xFF with [1C89]=1, [1C87]=0xFF)!
    log2_len_before_move = len(log2)
    cpu2.mem_write(0x04, bytes([0x09]))  # tool active (bit 0) + LMB click (bit 3)
    cpu2.mem_write(0x1955, struct.pack("<II", 12 * 32, 14 * 32))  # destination cell (12, 14)
    cpu2.mem_write(0x19C0, bytes([0x48]))  # Move command byte (slot 1: 0x40 | (1 << 3))
    _call(cpu2, 0x4D50)
    snap3_after_4d50 = _snapshot_state(cpu2, len(units_s2))

    # Now step the player's squad state machine (1ED26 + 1F078) for 40 ticks so it issues 0x48 to members
    for _ in range(40):
        _call(cpu2, 0x1ED26, {UC_X86_REG_ESI: AI_ADDR})
        _call(cpu2, 0x1F078, {UC_X86_REG_ESI: AI_ADDR})
    snap3_after_ticks = _snapshot_state(cpu2, len(units_s2))

    # Verify order_buttons.json mode targets match our table
    order_buttons = json.loads((root / "data" / "original_order_buttons.json").read_text(encoding="utf-8"))
    mode_targets = order_buttons["mode_targets"]
    order_modes_verified = []
    for om in ORDER_MODE_DISPATCH:
        expected = mode_targets.get(str(om["mode"]))
        order_modes_verified.append({
            **om,
            "order_buttons_target_hex": f"0x{expected:04X}" if expected is not None else None,
            "matches_order_buttons_json": (expected is not None and f"0x{expected:04X}" == om["arm_addr"]),
        })

    # Verify C# anchors dynamically (G25: no C# line numbers)
    anchors_checked = []
    for rel_file, sym, rx in CS_ANCHORS:
        txt = (root / rel_file).read_text(encoding="utf-8")
        anchors_checked.append({"file": rel_file, "symbol": sym, "resolved": bool(re.search(rx, txt))})

    return {
        "format_version": 1,
        "task": "G39",
        "source_exe_sha256": exe_sha,
        "source_dat2_sha256": hashlib.sha256(dat2).hexdigest(),
        "summary": {
            "scenarios": 4,
            "single_click_creates_group": snap1a["g1c89_is_group"] != 0 or snap1a["ai_9df_squad_count"] != 0,
            "single_box_creates_group": snap1b["g1c89_is_group"] != 0 or snap1b["ai_9df_squad_count"] != 0,
            "multi_box_squad_id": snap2["g1c87_squad_id"],
            "multi_box_member_count": snap2["squads"][0]["member_count_22"],
            "multi_box_building_skipped": snap2["units"][3]["squad_1b"] == 0,
            "move_order_squad_state": snap3_after_4d50["squads"][0]["state"],
            "move_order_squad_priority": snap3_after_4d50["squads"][0]["priority"],
            "move_order_target": [snap3_after_4d50["squads"][0]["target_x"], snap3_after_4d50["squads"][0]["target_y"]],
            "move_order_members_receiving_48h": sum(1 for u in snap3_after_ticks["units"][:3] if (u["action_14"] & 0x78) == 0x48),
            "all_order_modes_match_json": all(m["matches_order_buttons_json"] for m in order_modes_verified),
            "all_cs_anchors_resolved": all(a["resolved"] for a in anchors_checked),
        },
        "selection_paths": SELECTION_PATHS,
        "order_modes": order_modes_verified,
        "cs_anchors": anchors_checked,
        "scenarios": {
            "single_unit_click": {"after": snap1a, "ui_sinks": log1a},
            "single_unit_box": {"after": snap1b, "ui_sinks": log1b},
            "multi_unit_box_select": {"after": snap2, "ui_sinks": log2[:log2_len_before_move]},
            "group_move_order": {
                "after_4d50": snap3_after_4d50,
                "after_40_squad_ticks": snap3_after_ticks,
                "ui_sinks_during_4d50": log2[log2_len_before_move:],
            },
        },
    }


def render_markdown(data: dict[str, Any]) -> str:
    s = data["summary"]
    s1a = data["scenarios"]["single_unit_click"]["after"]
    s1b = data["scenarios"]["single_unit_box"]["after"]
    s2 = data["scenarios"]["multi_unit_box_select"]["after"]
    s3_cmd = data["scenarios"]["group_move_order"]["after_4d50"]
    s3_tick = data["scenarios"]["group_move_order"]["after_40_squad_ticks"]
    sq2 = s2["squads"][0]
    sq3 = s3_cmd["squads"][0]

    lines: list[str] = [
        "# G39. Как оригинал создаёт группу игрока при выделении (`[1C87]`, `[1C89]`, `+9DF`)",
        "",
        "Инструмент: [`tools/player_group_selection_audit.py`](../tools/player_group_selection_audit.py), "
        "фикстура Unicorn (непатченный `NORWIND.EXE` LE:1): [`tests/fixtures/player-group-selection.json`](../tests/fixtures/player-group-selection.json), "
        "тест: [`tests/test_player_group_selection.py`](../tests/test_player_group_selection.py).",
        "",
        "## 1. Главный вывод",
        "",
        "- **У игрока в оригинале нет отдельной «таблицы выделения»:** группа игрока — это обычная 82-байтовая (`0x52` B) запись отряда в **блоке ИИ самого игрока** (`[0xED20] + 0x9DF`, `count` до `50 = 0x32` записей; битовая карта занятых `id` в `[0xED20] + 0x7B..0x17A`).",
        "- **Два режима выделения управляются тремя глобалами `LE:3`:**",
        "  - `[0x1C89] == 0` — одиночный объект в `[0x1969]` (щелчок `4965 → 4AE9 → 6A73` либо рамка `4B12` с `EAX == 1`, которая **удаляет временный отряд** и чистит `unit[+1B] = 0`);",
        "  - `[0x1C89] == 1` — группа с номером **`[0x1C87]`** (`0xFF` вниз до `1` из `20095`, `[0x1969] = 0`), каждый член помечен `unit[+0x1B] = [0x1C87]`, а запись в `+0x9DF` заполнена `205FB` (перепись состава и bbox) и `1F3E9(BL=0)` (начальное состояние `0`).",
        "- **Все ключевые процедуры LE:1 уже перенесены в C#:** `F4B03`, `F4C46`, `F4D50`, `F4E40`, `FB616`, `F6A73`, `F6ACD` ([`scripts/OriginalUnitActions.cs`](../scripts/OriginalUnitActions.cs)), `OriginalAiSquads` (`20095..20232`, `205FB`, `1F3E9`, `1F464`, `1F306`, `1F62B`, `1F71A`, `1ED26`, `1F078`) и `OriginalPointerCommands`. Схватка пока не держит блок `[0xED20]` игрока и не тикает `1ED26`/`1F078` для отрядов игрока, поэтому приказы игрока идут адаптерами (`Move`, `Attack`, `Stop`, `GatherTimber`, `WorkMine`).",
        "",
        "## 2. Все писатели `[0x1C87]`, `[0x1C89]` и `+0x9DF` в `LE:1` (порядок выполнения)",
        "",
        "| Этап | Адрес `LE:1` | Пометка `annotations.json` | Что пишет | Детали порядка |",
        "|---|---|---|---|---|",
    ]
    for p in data["selection_paths"]:
        lines.append(f"| {p['phase']} | `{p['le1_addr']}` | `{p['annotation']}` | {p['writes']} | {p['order_detail']} |")

    lines += [
        "",
        "## 3. Связь с кнопками приказов (`data/original_order_buttons.json` и правый клик `4C46`)",
        "",
        "При клике по слоту `0..5` панели (`616F → 61C7`) вычисляется байт команды **`[0x19C0] = 0x40 | (slot << 3)`** (`0x40` Стоять, `0x48` Идти, `0x50` Атаковать, `0x58` Рубить/Захватить, `0x60` Шахта) и происходит переход по `mode` из [`data/original_order_buttons.json`](../data/original_order_buttons.json). "
        "Правый клик (`4C46`) проверяет пересечённые слоты `[0x1978]` (заполненные `6EC1` + `B6F1`), ставит тот же `[0x19C0]` и зовёт те же обработчики:",
        "",
        "| `mode` | Кнопка | Вход `mode_targets` | Обработчик клика | Одиночный (`[1C89]==0`) | Группа (`[1C89]!=0`) | Текущий адаптер схватки |",
        "|---:|---|---|---|---|---|---|",
    ]
    for m in data["order_modes"]:
        lines.append(
            f"| `{m['mode']}` | {m['label']} | `{m['arm_addr']}` (json: `{m['order_buttons_target_hex']}`) | `{m['exec_addr']}` | "
            f"{m['single_path']} | {m['group_path']} | {m['skirmish_adapter']} |"
        )

    lines += [
        "",
        "## 4. Результаты прогонов непатченного `LE:1` в Unicorn",
        "",
        f"Исходник: `NORWIND.EXE` (`{data['source_exe_sha256'][:16]}…`), `ARMY__02.DAT` (`{data['source_dat2_sha256'][:16]}…`). Все `{len(data['cs_anchors'])}` якорей C# резолвятся (`all_cs_anchors_resolved = {s['all_cs_anchors_resolved']}`), все `mode_targets` совпадают с `original_order_buttons.json` (`{s['all_order_modes_match_json']}`).",
        "",
        "| Сценарий | Вход `LE:1` | `[1969]` (отн.) | `[1C87]` | `[1C89]` | `ai[+9DF]` | `unit[+1B]` | Итог в `+9DF` / записях юнитов |",
        "|---|---|---:|---:|---:|---:|---|---|",
        f"| 1a. Щелчок по 1 ополченцу | `0x4965` (`[4]=8`, `[5]=+0x40`) | `0x{s1a['g1969_rel']:X}` | `0x{s1a['g1c87_squad_id']:02X}` | `{s1a['g1c89_is_group']}` | `{s1a['ai_9df_squad_count']}` | `{[u['squad_1b'] for u in s1a['units']]}` | Группа не создаётся; вызваны `6A73` и голос `D182(AH=2)` |",
        f"| 1b. Рамка вокруг 1 ополченца | `0x4B12` (`(3,3)..(6,6)`) | `0x{s1b['g1969_rel']:X}` | `0x{s1b['g1c87_squad_id']:02X}` | `{s1b['g1c89_is_group']}` | `{s1b['ai_9df_squad_count']}` | `{[u['squad_1b'] for u in s1b['units']]}` | Временный `id=0x{s1b['g1c88_temp_id']:02X}` выделен в `200B5`, затем `4B82` обнулил `+1B`, поставил `[1969]` и удалил слот (`20143`/`200AB`) |",
        f"| 2. Рамка вокруг 3 юнитов + замка | `0x4B12` (`(3,3)..(7,6)`) | `0x{s2['g1969_rel']:X}` | `0x{s2['g1c87_squad_id']:02X}` | `{s2['g1c89_is_group']}` | `{s2['ai_9df_squad_count']}` | `{[u['squad_1b'] for u in s2['units']]}` | Замок пропущен (`DAT[+40]&0xC`); создан отряд `id=0xFF`, `count(+22)={sq2['member_count_22']}`, `state={sq2['state']}`, `prio={sq2['priority']}`, `bbox={sq2['bbox_4d_50']}`, баннер `[0x4C]={s2['g004c_banner_count']}` |",
        f"| 3a. Приказ «Идти (12,14)» группе | `0x4D50` (`[19C0]=0x48`) | `0x{s3_cmd['g1969_rel']:X}` | `0x{s3_cmd['g1c87_squad_id']:02X}` | `{s3_cmd['g1c89_is_group']}` | `{s3_cmd['ai_9df_squad_count']}` | `{[u['squad_1b'] for u in s3_cmd['units']]}` | `20232 → 1F464(BL=0x80)`: `state(+2)={sq3['state']}`, `prio(+4)=0x{sq3['priority']:02X}`, `phase(+5)={sq3['phase']}`, `target(+0D/+0E)=({sq3['target_x']},{sq3['target_y']})` |",
        f"| 3b. После 40 тиков `1ED26`+`1F078` | `0x1ED26` + `0x1F078` | `0x{s3_tick['g1969_rel']:X}` | `0x{s3_tick['g1c87_squad_id']:02X}` | `{s3_tick['g1c89_is_group']}` | `{s3_tick['ai_9df_squad_count']}` | `{[u['squad_1b'] for u in s3_tick['units']]}` | Все **{s['move_order_members_receiving_48h']}/3** члена получили `+14=0x48` и клетки `{[u['goal_22_23'] for u in s3_tick['units'][:3]]}` |",
        "",
        "### Байты записи отряда (`0x52` B в `[0xED20] + 0x9E0`) из Unicorn",
        "",
        f"- После рамки (сценарий 2): `owner={sq2['owner']}`, `id=0x{sq2['squad_id']:02X}`, `state={sq2['state']}`, `priority=0x{sq2['priority']:02X}`, `phase={sq2['phase']}`, `+22={sq2['member_count_22']}`, `roles(+26..+36)={sq2['role_counts_26_36']}`, `planes(+3A)=0x{sq2['plane_mask_3a']:02X}`, `flags(+41)=0x{sq2['flags_41']:02X}`, `bbox(+4D..+50)={sq2['bbox_4d_50']}`.",
        f"- После `4D50 → 1F464` (сценарий 3a): `state={sq3['state']}`, `priority=0x{sq3['priority']:02X}`, `phase={sq3['phase']}`, `target=({sq3['target_x']}, {sq3['target_y']})`.",
        "",
        "## Что сделать Claude",
        "",
        "Чтобы заменить адаптерные приказы игрока на оригинальные группы `[1C87]`/`[1C89]`/`+9DF` (все x86-процедуры уже перенесены):",
        "",
        "1. **[`scripts/Skirmish.cs`](../scripts/Skirmish.cs) (инициализация и тик игрока):** завести `0x1A35`-байтовый блок `_aiBlocks[Rules.PlayerSlot]` для слота игрока (с `[0x9DF] = 0`, таблицами `+1AB..+83B = 0xFF`) и в `Tick()` крутить только шаги отрядов `OriginalAiSquads` (`1ED26` + `1F078`, без `1E7EA` стратега ИИ!) для отрядов игрока из `+0x9DF`.",
        "2. **[`scripts/SkirmishMain.cs`](../scripts/SkirmishMain.cs), метод `_Input` (завершение ЛКМ-драга/щелчка) и `Skirmish.cs` (новый `SelectBox` / `SelectSingle`):**",
        "   - При щелчке по 1 объекту (или рамке с 1 юнитом): ставить `_selectedObject = actor.Id` (`[1969]`), `_groupSelected = false` (`[1C89]=0`), сбрасывая временный `+1B=0` (точно по `4B82` + `6A73`).",
        "   - При рамке с ≥ 2 живыми юнитами игрока (`(DAT[+40] & 0xC) == 0 && +0F != 0`): вызывать перенесённую цепочку `200B5` (выделить `id` `0xFF..1` в `_aiBlocks[player]`) → `B616` (пометить `+1B = id`) → `205FB` (перепись) → `1F3E9(0)` → выставить `_activeGroupId = id` (`[1C87]`), `_groupSelected = true` (`[1C89]=1`), `_selectedObject = 0` (`[1969]=0`).",
        "   - При клике по флажку/горячей клавише группы — восстанавливать `_activeGroupId` и `_groupSelected = true` (как `65DF → 6ACD`); когда живых членов остаётся 1 — переводить обратно в одиночное выделение (как `5787 → 57AF`).",
        "3. **[`scripts/SkirmishMain.cs`](../scripts/SkirmishMain.cs) (`IssueOrder`, `OrderSlot`, `ApplyPanelOrder`) и [`scripts/Skirmish.cs`](../scripts/Skirmish.cs) / [`scripts/SkirmishMining.cs`](../scripts/SkirmishMining.cs):** направить приказы выделенной группе (`[1C89] != 0`) через `OriginalPointerCommands` / `OriginalAiSquads` (`20232` → `1F464` / `1F306` / `1F62B` / `1F71A` / `1FB9C` / `B8A2`), что заменит адаптеры:",
        "   - `Skirmish.Move` (кольцевой подбор клеток вместо строя `1F464` → `1F078`);",
        "   - `Skirmish.Attack` (прямой цикл `actor.Target` вместо `219C3` + `1F306`);",
        "   - `Skirmish.Stop` (очистка полей вместо `B8A2`);",
        "   - `Skirmish.GatherTimber` (приказ каждому рабочему вместо `1F62B`, G28);",
        "   - `SkirmishMining.WorkMine` (приказ каждому рабочему вместо `1F71A`, G28);",
        "   - одиночный `OrderCapture` в `ApplyPanelOrder` (вместо группового `1FB9C(0x96)`).",
        "4. **Чем проверить:**",
        "   - Python-оракул G39: `python3 tools/player_group_selection_audit.py --check && python3 -m unittest tests/test_player_group_selection.py -v`.",
        "   - Существующие C#-проверки: `dotnet run --project tests/Northwind.Tests.csproj -- pointer-commands`, `dotnet run --project tests/Northwind.Tests.csproj -- ai-squads`, `dotnet run --project tests/Northwind.Tests.csproj -- ai-workers`.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH)
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    data = run_all_scenarios(args.game)
    rendered_json = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    rendered_doc = render_markdown(data)

    if args.write:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(rendered_json, encoding="utf-8")
        args.doc.parent.mkdir(parents=True, exist_ok=True)
        args.doc.write_text(rendered_doc, encoding="utf-8")
        print(
            f"Wrote {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} "
            f"(group id=0x{data['summary']['multi_box_squad_id']:02X}, "
            f"members={data['summary']['multi_box_member_count']}, "
            f"move 48h={data['summary']['move_order_members_receiving_48h']}/3)."
        )
        return 0

    if args.check:
        ok = True
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != rendered_json:
            print(f"OUT OF DATE: {args.fixture}", file=sys.stderr)
            ok = False
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != rendered_doc:
            print(f"OUT OF DATE: {args.doc}", file=sys.stderr)
            ok = False
        if ok:
            print("OK: player-group-selection fixture and report are up to date.")
        return 0 if ok else 1

    print(rendered_doc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
