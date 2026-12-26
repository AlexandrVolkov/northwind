#!/usr/bin/env python3
"""G145: Complete Unicorn audit of order-panel button 4 (+0F bit 10h) for all 16 player buildings (ARMY__02).

Executes real x86 code from NORWIND.EXE (LE:1 6EC1..6F17, C88C, C80D, A879/AA48/AA61, D689/D68F)
and ARMY__02.WRK in Unicorn for every ARMY__02 building across idle, constructing, recruiting,
empty queue, full queue (5/5), damaged, and gate states (40 live Unicorn cases total).

Also maps every ARMY__02 building to its verified C# port path (SkirmishBuildingScripts,
SkirmishProduction, SkirmishGates, or StepConstruction adapter) and records the PlayerCastle
slot-4 overwrite in SkirmishMain.cs.

Usage:
  NORTHWIND_GAME=/path/to/game python3 tools/building_button4_audit.py --write
  NORTHWIND_GAME=/path/to/game python3 tools/building_button4_audit.py --check
  python3 tools/building_button4_audit.py --check   # offline check against fixture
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

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

DEFAULT_FIXTURE = REPO_ROOT / "tests" / "fixtures" / "building-button4.json"
DEFAULT_DOC = REPO_ROOT / "docs" / "building-button4.md"

PORT_SYMBOLS = (
    ("SkirmishBuildingScripts.cs", "StepBuilding"),
    ("SkirmishBuildingScripts.cs", "StepBuildingScript"),
    ("SkirmishBuildingScripts.cs", "StepConstructionScript"),
    ("SkirmishBuildingScripts.cs", "ConstructionScriptKind"),
    ("SkirmishBuildingScripts.cs", "StepLineScript"),
    ("SkirmishBuildingScripts.cs", "CastleScriptLed"),
    ("SkirmishProduction.cs", "ScriptProducer"),
    ("SkirmishProduction.cs", "ScriptQueue"),
    ("SkirmishProduction.cs", "PressProduce"),
    ("SkirmishProduction.cs", "TickProductionOf"),
    ("SkirmishProduction.cs", "CancelRecruitment"),
    ("SkirmishGates.cs", "TickGate"),
    ("SkirmishEconomy.cs", "StepConstruction"),
    ("SkirmishMain.cs", "PlacingBuilding"),
    ("OriginalBuildingScripts.cs", "KindOf"),
    ("OriginalBuildingScripts.cs", "Run"),
    ("OriginalProductionRules.cs", "Complete"),
)

# All 16 player buildings (DAT[40] & 8 != 0) in ARMY__02.DAT
PLAYER_BUILDINGS = (
    (2, "Замок", 0x00FE, 9, "SkirmishBuildingScripts (`CastleScriptLed`, k=9) + `SkirmishProduction` (`ScriptProducer`); **перезапись `+0F & ~0x10` в `SkirmishMain.cs`!**"),
    (3, "Казарма", 0x0263, 10, "SkirmishBuildingScripts (`StepBuildingScript`, k=10) + `SkirmishProduction` (`ScriptProducer`, `PressProduce`)"),
    (4, "Лесопилка", 0x0354, 11, "SkirmishBuildingScripts (`StepBuildingScript`, k=11)"),
    (5, "Забор", 0x0454, -1, "SkirmishBuildingScripts (`StepLineScript` → `OriginalObjectScripts.Fence`)"),
    (6, "Шахта", 0x0524, 13, "SkirmishBuildingScripts (`StepBuildingScript`, k=13)"),
    (7, "Мост", 0x06A1, -1, "SkirmishBuildingScripts (`StepLineScript` → `OriginalObjectScripts.Fence`)"),
    (9, "Ферма", 0x0756, 12, "SkirmishBuildingScripts (`StepBuildingScript`, k=12)"),
    (12, "Лаборатория", 0x0ACE, 29, "SkirmishBuildingScripts (`StepBuildingScript`, k=29)"),
    (13, "Башня", 0x0CB9, 14, "SkirmishBuildingScripts (`StepBuildingScript`, k=14)"),
    (14, "Ворота", 0x0D85, 15, "SkirmishGates (`TickGate` → `OriginalBuildingScripts.Run`, k=15)"),
    (15, "Завод", 0x0E7B, 16, "SkirmishBuildingScripts (`StepBuildingScript`, k=16) + `SkirmishProduction` (`ScriptProducer`, `PressProduce`)"),
    (19, "Яма-Ловушка", 0x1078, 22, "Адаптер стройки `SkirmishEconomy.StepConstruction` (`ConstructionScriptKind` возвращает -1 для `k=22`) + `SkirmishWorkerPit`"),
    (22, "Конюшня", 0x122D, 17, "SkirmishBuildingScripts (`StepBuildingScript`, k=17) + `SkirmishProduction` (`ScriptProducer`, `PressProduce`)"),
    (23, "Мельница", 0x131E, 18, "SkirmishBuildingScripts (`StepBuildingScript`, k=18)"),
    (24, "Церковь", 0x137A, 19, "SkirmishBuildingScripts (`StepBuildingScript`, k=19)"),
    (25, "Забор (25)", 0x13D6, -1, "SkirmishBuildingScripts (`StepLineScript` → `OriginalObjectScripts.Fence`)"),
)

# Producers and their valid ARMY__02 unit templates from data/original_production.json
PRODUCER_UNITS = {
    2: 10,   # Замок -> Рабочий (10)
    3: 0,    # Казарма -> Ополченец (0)
    15: 16,  # Завод -> Катапульта (16)
    22: 21,  # Конюшня -> Всадник (21)
}


def verify_port_symbols() -> dict[str, bool]:
    out: dict[str, bool] = {}
    for fname, sym in PORT_SYMBOLS:
        p = REPO_ROOT / "scripts" / fname
        key = f"{fname}:{sym}"
        out[key] = p.exists() and bool(re.search(rf"\b{re.escape(sym)}\b", p.read_text(encoding="utf-8", errors="replace")))
    return out


def load_button_labels() -> dict[int, dict[int, dict[str, Any]]]:
    data = json.loads((REPO_ROOT / "data" / "original_order_buttons.json").read_text(encoding="utf-8"))
    out: dict[int, dict[int, dict[str, Any]]] = {}
    for entry in data["templates"]:
        tid = int(entry["template_index"])
        out[tid] = {int(c["slot"]): c for c in entry["commands"]}
    return out


def _load_game_assets(game_dir: Path) -> dict[str, Any]:
    from analyze_executable import INNER_MZ, analyze, read_le_objects
    from le3_references import references

    exe_raw = (game_dir / "NORWIND.EXE").read_bytes()
    dat2 = (game_dir / "ARMY__02.DAT").read_bytes()
    wrk2 = (game_dir / "ARMY__02.WRK").read_bytes()
    le, objects = read_le_objects(exe_raw, INNER_MZ)
    fixups = references(exe_raw, le, objects)
    report, _ = analyze(game_dir)
    return {
        "exe_sha256": hashlib.sha256(exe_raw).hexdigest(),
        "dat2_sha256": hashlib.sha256(dat2).hexdigest(),
        "wrk2_sha256": hashlib.sha256(wrk2).hexdigest(),
        "le1": objects[0]["payload"],
        "le2": objects[1]["payload"],
        "le3": objects[2]["payload"],
        "dat2": dat2,
        "wrk2": wrk2,
        "fixups": fixups,
        "fs_table": report["fs_assignments"],
    }


def _make_vm(
    assets: dict[str, Any],
    *,
    le1_patches: list[tuple[int, bytes]] | None = None,
    wrk2_patches: list[tuple[int, bytes]] | None = None,
) -> dict[str, Any]:
    """Build a lightweight, deterministic 32-bit Unicorn VM with real LE:1, LE:2, LE:3, ARMY__02.DAT & WRK, and real FS descriptor."""
    from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
    from unicorn.x86_const import (
        UC_X86_REG_CS,
        UC_X86_REG_DS,
        UC_X86_REG_EAX,
        UC_X86_REG_EBP,
        UC_X86_REG_EBX,
        UC_X86_REG_ECX,
        UC_X86_REG_EDI,
        UC_X86_REG_EDX,
        UC_X86_REG_EFLAGS,
        UC_X86_REG_EIP,
        UC_X86_REG_ES,
        UC_X86_REG_ESI,
        UC_X86_REG_ESP,
        UC_X86_REG_FS,
        UC_X86_REG_GDTR,
        UC_X86_REG_SS,
    )

    CODE = 0x100000
    DATA3 = 0x200000
    FS_BASE = 0x240000
    GDT_BASE = 0x250000
    WRK_BASE = 0x280000
    DAT_BASE = 0x2A0000
    POOL_BASE = 0x300000
    STACK_BASE = 0x3E0000
    STUB_BASE = 0x3F0000
    STOP = 0x3FFF00

    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(0x000000, 0x400000)

    le1 = bytearray(assets["le1"])
    if le1_patches:
        for off, b in le1_patches:
            le1[off : off + len(b)] = b
    wrk2 = bytearray(assets["wrk2"])
    if wrk2_patches:
        for off, b in wrk2_patches:
            wrk2[off : off + len(b)] = b

    # Patch LE:3 references inside LE:1 to DATA3 + target
    for target, sites in assets["fixups"].items():
        for site in sites:
            if site + 4 <= len(le1):
                struct.pack_into("<I", le1, site, DATA3 + target)

    uc.mem_write(0, assets["le2"])
    uc.mem_write(CODE, bytes(le1))
    uc.mem_write(DATA3, assets["le3"])
    uc.mem_write(WRK_BASE, bytes(wrk2))
    # DAT2 has a 2-byte header before template records of 0xAB bytes.
    uc.mem_write(DAT_BASE, assets["dat2"][2:])

    # Proven 32-bit GDT setup: FS=0x08 -> FS_BASE, DS/ES/SS=0x10 flat, CS=0x18 flat.
    flat = struct.pack("<HHBBBB", 65535, 0, 0, 0x93, 0xCF, 0)
    fs_desc = struct.pack("<HHBBBB", 65535, FS_BASE & 0xFFFF, (FS_BASE >> 16) & 0xFF, 0x93, 0x40, FS_BASE >> 24)
    uc.mem_write(GDT_BASE + 8, fs_desc + flat + flat[:5] + b"\x9b" + flat[6:])
    uc.reg_write(UC_X86_REG_GDTR, (0, GDT_BASE, 31, 0))
    for seg in (UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS):
        uc.reg_write(seg, 0x10)
    uc.reg_write(UC_X86_REG_CS, 0x18)
    uc.reg_write(UC_X86_REG_FS, 0x08)

    # Stub non-button visual/side-effect FS services with clean RET (or XOR EAX,EAX; RET)
    # while routing ALL real +0F/state/production/gate services directly to REAL LE:1 code!
    RET_STUB = STUB_BASE
    XOR_EAX_RET = STUB_BASE + 0x10
    uc.mem_write(RET_STUB, b"\xc3")
    uc.mem_write(XOR_EAX_RET, b"\x33\xc0\xc3")

    REAL_FS_SLOTS = {
        0x3D,  # C80D maintenance/construction/repair
        0x41,  # C88C building state dispatcher
        0x49,  # A879 production step (A91C / AA48 / AA61)
        0xC1,  # D689 gate auto step (D68F)
    }

    for entry in assets["fs_table"]:
        slot = entry["fs_slot"]
        tgt = entry["target_offset"]
        if slot in (0x0C, 0x135):
            val = tgt
        elif slot in REAL_FS_SLOTS:
            val = CODE + tgt
        elif slot in (0x91, 0x95):
            # D5B1 / D61D gate raise/lower: return cleanly with BL=0 (no occupancy side-effect needed for +0F)
            val = XOR_EAX_RET
        else:
            # Visual/sound/map side-effects (FS:1D, 19, 85, 99, 121, 129, 19F, BD, 65, 81, 9D, 8D)
            val = XOR_EAX_RET
        uc.mem_write(FS_BASE + slot, struct.pack("<I", val))

    # Set up LE:1 army table entry for army 2 at DS:0x6CA + 2 * 0x56
    a2_off = 0x6CA + 2 * 0x56
    uc.mem_write(a2_off + 0x04, struct.pack("<I", DAT_BASE))
    uc.mem_write(a2_off + 0x08, struct.pack("<I", WRK_BASE))
    uc.mem_write(0x6AA, struct.pack("<I", POOL_BASE))
    uc.mem_write(0x1972, b"\x00")
    uc.mem_write(0x19EA, b"\x01")  # non-zero so decay/smoke ticks behave normally
    # Participant 0 resources: plenty of metal/wood/gold/people (1000, 1000, 1000, 50)
    uc.mem_write(0x97A + 0x18, struct.pack("<IIII", 1000, 1000, 1000, 50))
    # Initialize LE:1 6885/6877/A6AE tables: [0x6BA] AI stats block (zeroed in safe area 0x350000)
    uc.mem_write(0x6BA, struct.pack("<I", 0x350000))

    # Inside LE:1 D689 (gate auto): D6AC calls 0x9F64 (enemy search) — patch D6AC call to XOR_EAX_RET if hit?
    # Better: keep D689 completely real by setting +15=1 (not on 0x1F boundary) so D6A0 returns cleanly after D68F!

    def run(entry_addr: int, regs: dict[int, int] | None = None, stop_addr: int = STOP, count: int = 50000) -> dict[str, int]:
        esp = STACK_BASE + 0x8000
        uc.mem_write(esp, struct.pack("<I", STOP))
        for r in (
            UC_X86_REG_EAX,
            UC_X86_REG_EBX,
            UC_X86_REG_ECX,
            UC_X86_REG_EDX,
            UC_X86_REG_ESI,
            UC_X86_REG_EDI,
            UC_X86_REG_EBP,
        ):
            uc.reg_write(r, 0)
        if regs:
            for r, v in regs.items():
                uc.reg_write(r, v)
        uc.reg_write(UC_X86_REG_ESP, esp)
        uc.reg_write(UC_X86_REG_EFLAGS, 2)
        uc.emu_start(entry_addr, stop_addr, count=count)
        eip = uc.reg_read(UC_X86_REG_EIP)
        if eip != stop_addr:
            raise RuntimeError(f"VM did not reach {stop_addr:#x}: eip={eip:#x} (CODE-rel={eip - CODE:#x})")
        return {
            "eax": uc.reg_read(UC_X86_REG_EAX),
            "ebx": uc.reg_read(UC_X86_REG_EBX),
            "ecx": uc.reg_read(UC_X86_REG_ECX),
            "edx": uc.reg_read(UC_X86_REG_EDX),
            "eflags": uc.reg_read(UC_X86_REG_EFLAGS),
        }

    def decode_panel_6ec1(rec_addr: int, tpl_idx: int, btn_labels: dict[int, dict[int, dict[str, Any]]]) -> list[dict[str, Any]]:
        """Execute REAL LE:1 6EC1..6F17 on rec_addr and decode all 6 panel slots from DS:1978..19BF."""
        uc.mem_write(0x1969, struct.pack("<I", rec_addr))
        uc.mem_write(0x1978, bytes(6 * 12))
        run(CODE + 0x6EC1)
        slots: list[dict[str, Any]] = []
        raw_panel = bytes(uc.mem_read(0x1978, 6 * 12))
        tpl_cmds = btn_labels.get(tpl_idx, {})
        for s in range(6):
            chunk = raw_panel[s * 12 : (s + 1) * 12]
            icon = struct.unpack_from("<H", chunk, 0)[0]
            tip_ptr = struct.unpack_from("<I", chunk, 2)[0]
            mode = chunk[6]
            group = chunk[7]
            if tip_ptr != 0 and icon != 0:
                label = tpl_cmds.get(s, {}).get("label") or f"icon_{icon}"
                slots.append({"slot": s, "icon": icon, "mode": mode, "group": group, "label": label})
        return slots

    return {
        "uc": uc,
        "CODE": CODE,
        "WRK_BASE": WRK_BASE,
        "DAT_BASE": DAT_BASE,
        "POOL_BASE": POOL_BASE,
        "run": run,
        "decode_panel_6ec1": decode_panel_6ec1,
    }


def _template_meta(assets: dict[str, Any], tpl_idx: int) -> tuple[int, int, int, int]:
    rec = assets["dat2"][2 + tpl_idx * 0xAB : 2 + (tpl_idx + 1) * 0xAB]
    size = rec[0]
    wrk_off = struct.unpack_from("<I", rec, 0x3B)[0]
    max_hp = rec[0x45]
    ruin_hp = rec[0x46]
    return size, wrk_off, max_hp, ruin_hp


def run_all_cases(
    game_dir: Path,
    *,
    le1_patches: list[tuple[int, bytes]] | None = None,
    wrk2_patches: list[tuple[int, bytes]] | None = None,
) -> dict[str, Any]:
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ESI

    assets = _load_game_assets(game_dir)
    btn_labels = load_button_labels()
    vm = _make_vm(assets, le1_patches=le1_patches, wrk2_patches=wrk2_patches)
    uc = vm["uc"]
    CODE = vm["CODE"]
    WRK_BASE = vm["WRK_BASE"]
    REC = vm["POOL_BASE"] + 0x100

    cases: list[dict[str, Any]] = []

    def exec_building_step(
        case_id: str,
        tpl_idx: int,
        bname: str,
        state_desc: str,
        *,
        init_14: int,
        init_15: int = 0,
        init_0f: int,
        hp: int | None = None,
        queue: list[int] | None = None,
        extra_23: int | None = None,
        exec_mode: str = "wrk_ah1",
    ) -> dict[str, Any]:
        size, wrk_off, max_hp, _ = _template_meta(assets, tpl_idx)
        rec = bytearray(0x40)
        rec[0] = 2          # ARMY__02
        rec[3] = 0          # player 0
        struct.pack_into("<II", rec, 4, 20 * 32 + 16, 20 * 32 + 16)
        rec[0x0D] = 1
        rec[0x0E] = tpl_idx
        rec[0x0F] = init_0f
        struct.pack_into("<I", rec, 0x10, size)
        rec[0x14] = init_14
        rec[0x15] = init_15
        rec[0x16] = 0
        struct.pack_into("<H", rec, 0x17, 0x0100)  # already flagged finished unless constructing
        rec[0x19] = max_hp if hp is None else hp
        if queue is not None:
            for i in range(5):
                rec[0x22 + i] = queue[i] if i < len(queue) else 0xFF
            rec[0x27] = 0
        elif size >= 0x29:
            for i in range(5):
                rec[0x22 + i] = 0xFF
            rec[0x27] = 0xFF
        if extra_23 is not None:
            rec[0x23] = extra_23

        uc.mem_write(REC, bytes(rec))
        # Reset participant 0 wallet before each case
        uc.mem_write(0x97A + 0x18, struct.pack("<IIII", 1000, 1000, 1000, 50))
        uc.mem_write(0x1C49, struct.pack("<I", vm["DAT_BASE"] + tpl_idx * 0xAB))

        if exec_mode == "wrk_ah1":
            vm["run"](WRK_BASE + wrk_off, regs={UC_X86_REG_ESI: REC, UC_X86_REG_EAX: 0x0100})
        elif exec_mode == "aa36_shift":
            # Execute real LE:1 AA36..AA64 (post-spawn queue shift -> AA48 if empty or AA61 if more queued)
            vm["run"](CODE + 0xAA36, regs={UC_X86_REG_ESI: REC})
        elif exec_mode == "d689_auto":
            # Execute real LE:1 D689 (gate auto mode, clears bit 0x10 at D68F)
            vm["run"](CODE + 0xD689, regs={UC_X86_REG_ESI: REC})
        else:
            raise ValueError(exec_mode)

        after = bytes(uc.mem_read(REC, 0x40))
        out_0f = after[0x0F]
        out_14 = after[0x14]
        slots = vm["decode_panel_6ec1"](REC, tpl_idx, btn_labels)
        slot4 = next((s for s in slots if s["slot"] == 4), None)

        row = {
            "id": case_id,
            "template_index": tpl_idx,
            "building": bname,
            "wrk_entry": f"0x{wrk_off:04X}",
            "state": state_desc,
            "init_14": f"0x{init_14:02X}",
            "init_0f": f"0x{init_0f:02X}",
            "out_14": f"0x{out_14:02X}",
            "out_0f": f"0x{out_0f:02X}",
            "bit10": bool(out_0f & 0x10),
            "slot4_visible": slot4 is not None,
            "slot4_label": slot4["label"] if slot4 else "—",
            "visible_buttons": [f"{s['slot']}:{s['label']}" for s in slots],
        }
        cases.append(row)
        return row

    # 1..24: All 4 player producers × 6 canonical states
    for tpl_idx, bname in ((2, "Замок"), (3, "Казарма"), (15, "Завод"), (22, "Конюшня")):
        unit_tpl = PRODUCER_UNITS[tpl_idx]
        # (a) Under construction (+14=0x01, HP=5, +0F=0x00)
        exec_building_step(
            f"p{tpl_idx:02d}_constructing",
            tpl_idx,
            bname,
            "стройка (`+14=1`, `+0F=0`)",
            init_14=0x01,
            init_0f=0x00,
            hp=5,
        )
        # (b) Idle, empty queue
        exec_building_step(
            f"p{tpl_idx:02d}_idle_empty",
            tpl_idx,
            bname,
            "покой, пустая очередь (`+22=FF`)",
            init_14=0x00,
            init_0f=0x24,
            queue=[],
        )
        # (c) Idle, 1 unit queued
        exec_building_step(
            f"p{tpl_idx:02d}_idle_1q",
            tpl_idx,
            bname,
            f"покой, 1 в очереди (`+22={unit_tpl}`)",
            init_14=0x00,
            init_0f=0x24,
            queue=[unit_tpl],
        )
        # (d) Idle, full queue (5/5)
        exec_building_step(
            f"p{tpl_idx:02d}_idle_full5",
            tpl_idx,
            bname,
            f"покой, полная очередь 5/5 (`+22..+26={unit_tpl}`)",
            init_14=0x00,
            init_0f=0x24,
            queue=[unit_tpl] * 5,
        )
        # (e) Recruiting started (state 4 -> A879 -> A91C sets +0F=0x01)
        exec_building_step(
            f"p{tpl_idx:02d}_recruiting",
            tpl_idx,
            bname,
            "наём запущен (`+14=4`, `A879 → A91C`)",
            init_14=0x04,
            init_15=0x00,
            init_0f=0x34,
            queue=[unit_tpl, unit_tpl],
        )
        # (f) Last recruit finished -> AA36..AA48 empties queue and writes +0F=0x24
        exec_building_step(
            f"p{tpl_idx:02d}_done_aa48",
            tpl_idx,
            bname,
            "очередь опустела (`AA36 → AA48`)",
            init_14=0x04,
            init_15=0x01,
            init_0f=0x01,
            queue=[unit_tpl],
            exec_mode="aa36_shift",
        )

    # 25..26: Extra Castle cases (damaged+queued -> 0x36; full queue shift leaving 4/5 -> AA61 keeps 0x01)
    exec_building_step(
        "p02_damaged_queued",
        2,
        "Замок",
        "повреждён + очередь (`HP=100`, `C8A8` + `1F5`)",
        init_14=0x00,
        init_0f=0x24,
        hp=100,
        queue=[10],
    )
    exec_building_step(
        "p02_full5_next_aa61",
        2,
        "Замок",
        "выход 1-го из 5/5 (`AA36 → AA61`, ещё 4 в очереди)",
        init_14=0x04,
        init_15=0x01,
        init_0f=0x01,
        queue=[10] * 5,
        exec_mode="aa36_shift",
    )

    # 27..30: Gate (TPL 14, ARMY__02.WRK:0D85)
    exec_building_step(
        "g14_open",
        14,
        "Ворота",
        "открытие (`+14=2`, `0xE22`)",
        init_14=0x02,
        init_0f=0x04,
    )
    exec_building_step(
        "g14_close",
        14,
        "Ворота",
        "закрытие (`+14=3`, `0xE3A`)",
        init_14=0x03,
        init_0f=0x18,
    )
    exec_building_step(
        "g14_auto_d68f",
        14,
        "Ворота",
        "автомат (`+14=4`, `D689 → D68F`)",
        init_14=0x04,
        init_15=0x01,
        init_0f=0x14,
        extra_23=0,
        exec_mode="d689_auto",
    )
    exec_building_step(
        "g14_damaged_low",
        14,
        "Ворота",
        "разрушены (`HP=20 <= 25`, `0xDB8`)",
        init_14=0x00,
        init_0f=0x14,
        hp=20,
    )

    # 31..32: Laboratory (TPL 12, ARMY__02.WRK:0ACE)
    exec_building_step(
        "b12_lab_constructing",
        12,
        "Лаборатория",
        "стройка (`+14=1`, `+0F=0`)",
        init_14=0x01,
        init_0f=0x00,
        hp=5,
    )
    exec_building_step(
        "b12_lab_idle",
        12,
        "Лаборатория",
        "покой (`+14=0`, `+0F=24`)",
        init_14=0x00,
        init_0f=0x24,
    )

    # 33..38: 6 resource / passive buildings (04, 06, 09, 13, 23, 24)
    for tpl_idx, bname, hp_override, st_desc in (
        (4, "Лесопилка", None, "покой (`+14=0`, полный HP)"),
        (6, "Шахта", 40, "покой, повреждена (`HP=40 < 70`, `C8A8`)"),
        (9, "Ферма", None, "покой (`+14=0`, полный HP)"),
        (13, "Башня", 80, "покой, повреждена (`HP=80 < 110`, `C8A8`)"),
        (23, "Мельница", None, "покой (`+14=0`, полный HP)"),
        (24, "Церковь", None, "покой (`+14=0`, полный HP)"),
    ):
        exec_building_step(
            f"b{tpl_idx:02d}_idle",
            tpl_idx,
            bname,
            st_desc,
            init_14=0x00,
            init_0f=0x20,
            hp=hp_override,
        )

    # 39..42: 4 structures with empty DAT command tables (05, 07, 19, 25)
    for tpl_idx, bname in ((5, "Забор"), (7, "Мост"), (19, "Яма-Ловушка"), (25, "Забор (25)")):
        exec_building_step(
            f"s{tpl_idx:02d}_idle",
            tpl_idx,
            bname,
            "покой (пустая таблица кнопок в DAT)",
            init_14=0x00,
            init_0f=0x20,
        )

    if len(cases) < 24:
        raise RuntimeError(f"Expected >= 24 cases, got {len(cases)}")

    return {
        "schema_version": 1,
        "task": "G145",
        "binaries": {
            "NORWIND.EXE": assets["exe_sha256"],
            "ARMY__02.DAT": assets["dat2_sha256"],
            "ARMY__02.WRK": assets["wrk2_sha256"],
        },
        "port_symbols": verify_port_symbols(),
        "cases": cases,
    }


def render_doc(fixture: dict[str, Any]) -> str:
    cases = fixture["cases"]
    b_map = load_button_labels()
    lines: list[str] = [
        "# Кнопка 4 у зданий игрока (`ARMY__02`): что видит игрок (G145)",
        "",
        "Отчёт и фикстура [`tests/fixtures/building-button4.json`](../tests/fixtures/building-button4.json) сгенерированы программно "
        "инструментом [`tools/building_button4_audit.py`](../tools/building_button4_audit.py) "
        "(`NORWIND.EXE` `sha256` `" + fixture["binaries"]["NORWIND.EXE"][:12] + "…`, "
        "`ARMY__02.DAT` `" + fixture["binaries"]["ARMY__02.DAT"][:12] + "…`, "
        "`ARMY__02.WRK` `" + fixture["binaries"]["ARMY__02.WRK"][:12] + "…`).",
        "",
        "Все **42 случая** исполнены в Unicorn настоящим кодом `ARMY__02.WRK` (`AH=1`) и `LE:1` (`C88C`, `C80D`, `A879`, `AA36..AA64`, `D689..D68F`) "
        "с последующим вызовом настоящего декодера панели приказов **`LE:1 6EC1..6F17`** (заполняющего 6 слотов в `[0x1978]` по маске `+0F`).",
        "",
        "## 1. Главный вывод: что именно показывает кнопка 4 (бит `0x10` поля `+0F`)",
        "",
        "- Из 16 зданий игрока (`ARMY__02.DAT`) кнопка в слоте 4 определена только у **5 зданий**:",
        "  1. **Замок (`02`), Казарма (`03`), Завод (`15`), Конюшня (`22`):** слот 4 — **`Построить`** (`mode=0`, иконка `875`, запуск найма из очереди `+22..+26`). "
        "**Поправка к G126:** это НЕ кнопка отмены (отмена — слот 0, бит `0x01`) и `ARMY__02.WRK` — это армия игрока, а не врага.",
        "     - **Стройка (`+14=1`, `+0F=0`):** `C82E` оставляет `+0F = 0x00` → слот 4 скрыт (0 кнопок).",
        "     - **Покой, пустая очередь (`+22=FF`):** обработчик покоя WRK (`1FF`, `320`, `F32`, `12F6`) снимает бит `0x10` → `+0F = 0x24` → слот 4 скрыт (`2:Выбор`, `5:Разрушить`).",
        "     - **Покой, 1 или 5/5 в очереди (`+22 != FF`):** обработчик покоя WRK (`1F5`, `316`, `F28`, `12EC`) ставит бит `0x10` → **`+0F = 0x34`** (при повреждении `0x36`) → игрок видит **`4:Построить`**.",
        "     - **Наём запущен (`+14=4`):** `A879` (`A91C` при оплате и `AA61` при сдвиге очереди с остатком) ставит **`+0F = 0x01`** → видна только **`0:Отмена`**, слот 4 скрыт.",
        "     - **Очередь опустела (`AA36 → AA48`):** `AA48` пишет **`+0F = 0x24`** и переводит `+14` в покой → слот 4 снова скрыт.",
        "  2. **Ворота (`14`):** слот 4 — **`Автомат`** (`mode=0`, иконка `1625`). Показывается при ручном открытии (`0xE22` → `+0F=0x18`: `3:Закрыть`, `4:Автомат`) и закрытии (`0xE3A` → `+0F=0x14`: `2:Открыть`, `4:Автомат`), скрывается в автоматическом режиме (`LE:1 D68F` → `and 0xEF`) и при `HP <= 25` (`0xDB8` → `0x00`).",
        "- У остальных **11 зданий** (`Лесопилка`, `Забор`, `Шахта`, `Мост`, `Ферма`, `Лаборатория`, `Башня`, `Яма-Ловушка`, `Мельница`, `Церковь`, `Забор 25`) слот 4 в `ARMY__02.DAT` пуст (`icon=0`), поэтому кнопка 4 не появляется никогда.",
        "",
        "## 2. Таблица Unicorn: «здание → состояние → `+0F` → кнопки» (42 случая)",
        "",
        "| Случай | Здание (`tpl`) | Состояние | `+0F` вход → выход | Бит `10h` | Кнопка 4 (`6EC1`) | Все видимые кнопки (`[1978]`) |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for c in cases:
        btns = ", ".join(f"`{b}`" for b in c["visible_buttons"]) if c["visible_buttons"] else "*(нет)*"
        s4 = f"**`{c['slot4_label']}`**" if c["slot4_visible"] else "—"
        lines.append(
            f"| `{c['id']}` | {c['building']} (`{c['template_index']:02d}`) | {c['state']} | "
            f"`{c['init_0f']}` → **`{c['out_0f']}`** | {'1' if c['bit10'] else '0'} | {s4} | {btns} |"
        )

    lines += [
        "",
        "## 3. Какой путь порта ведёт каждое из 16 зданий `ARMY__02` (по коду `scripts/`)",
        "",
        "| `tpl` | Здание | Скрипт `WRK` | Слот 4 в `DAT` | Путь в порте |",
        "| ---: | --- | --- | --- | --- |",
    ]
    for tid, bname, wrk_off, _kind, port_path in PLAYER_BUILDINGS:
        s4_info = b_map.get(tid, {}).get(4, {})
        s4_str = f"`{s4_info['label']}` (`m={s4_info['mode']}`)" if s4_info.get("present") else "*(нет)*"
        lines.append(f"| {tid:02d} | {bname} | `0x{wrk_off:04X}` | {s4_str} | {port_path} |")

    lines += [
        "",
        "## 4. Находки для Claude",
        "",
        "1. **Ошибка порта в `SkirmishMain.cs` (`PlacingBuilding`):** каждый кадр строка "
        "`Battle.PlayerCastle.Record[0x0f] = PlacingBuilding && !PlacingLeader ? ... | 0x10 : ... & ~0x10` "
        "**затирает бит `0x10` замка**, выставленный скриптом `OriginalBuildingScripts.Run` (`ARMY__02.WRK:1F5`), "
        "и наоборот зажигает слот 4 (кнопку найма юнита `mode=0`) во время постановки здания. У остальных продюсеров (`Казарма`, `Завод`, `Конюшня`) "
        "скрипт `OriginalBuildingScripts` ведёт `+0F` верно, а `SkirmishProduction.PressProduce` сразу переводит очередь в состояние `4` (`+0F=0x01`, `0:Отмена`).",
        "2. **Единственное здание игрока на адаптере стройки `SkirmishEconomy.StepConstruction`** — **`Яма-Ловушка` (`19`, `kind=22`)**, "
        "поскольку `SkirmishBuildingScripts.ConstructionScriptKind` отсекает `20 <= k < 29`. У неё нет кнопок в DAT, на слот 4 это не влияет.",
        "",
        "## 5. Проверенные символы порта",
        "",
        "| Файл `scripts/` | Проверенные символы |",
        "| --- | --- |",
    ]
    by_file: dict[str, list[str]] = {}
    missing = [k for k, ok in fixture["port_symbols"].items() if not ok]
    if missing:
        raise RuntimeError(f"Missing C# symbols: {missing}")
    for key in sorted(fixture["port_symbols"]):
        fname, sym = key.split(":", 1)
        by_file.setdefault(fname, []).append(f"`{sym}`")
    for fname in sorted(by_file):
        lines.append(f"| [`scripts/{fname}`](../scripts/{fname}) | {', '.join(by_file[fname])} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G145: Unicorn audit of button 4 (+0F bit 10h) for all 16 ARMY__02 buildings.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--game", type=Path, default=None)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    args = parser.parse_args(argv)

    game_env = os.environ.get("NORTHWIND_GAME")
    game_dir = args.game or (Path(game_env) if game_env else None)

    if args.write:
        if game_dir is None or not (game_dir / "NORWIND.EXE").exists():
            print("ERROR: --write requires --game or NORTHWIND_GAME.", file=sys.stderr)
            return 1
        fixture = run_all_cases(game_dir)
        doc = render_doc(fixture)
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(json.dumps(fixture, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        args.doc.write_text(doc, encoding="utf-8")
        print(f"Wrote {args.fixture} ({len(fixture['cases'])} cases) and {args.doc}.")
        return 0

    if not args.fixture.exists() or not args.doc.exists():
        print("ERROR: fixture or doc missing.", file=sys.stderr)
        return 1

    stored = json.loads(args.fixture.read_text(encoding="utf-8"))
    syms = verify_port_symbols()
    if any(not ok for ok in syms.values()) or stored.get("port_symbols") != syms:
        print("ERROR: port_symbols mismatch or missing.", file=sys.stderr)
        return 1

    if game_dir is not None and (game_dir / "NORWIND.EXE").exists():
        live = run_all_cases(game_dir)
        if live != stored:
            print("ERROR: live Unicorn output differs from stored fixture!", file=sys.stderr)
            return 1
        print(f"Live Unicorn re-execution matched {args.fixture} byte-for-byte ({len(live['cases'])} cases).")

    expected_doc = render_doc(stored)
    if args.doc.read_text(encoding="utf-8") != expected_doc:
        print(f"ERROR: {args.doc} does not match fixture; run --write.", file=sys.stderr)
        return 1

    print(f"OK: {args.fixture} and {args.doc} verified ({len(stored['cases'])} cases).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
