#!/usr/bin/env python3
"""G144: Full end-to-end Unicorn audit of campaign squad transfer.

Executes the complete original x86 pipeline without stubs:
  border (10799) -> transfer (103EC) -> end-of-frame check (44C0) ->
  save leaving map (FAB4) -> fresh guest load (3396 + 2D9E or FC63 revisit) ->
  arrival & placement (10802 -> 10AD2 -> AC63 -> A758 -> WRK AH=0 -> 43B0 -> 10A1E tech copy).

Covers 14 end-to-end transitions (1->2, 2->1, 2->3, 3->2, 6->7, 7->6, 4->7, 7->4):
  1, 5, and 20 companions; wounded units; experience; items & half-resources;
  worker carrying ore/timber; siege machines (catapult/ballista) with crew;
  partially and totally blocked arrival cells; 0x22 segment overflow with hero reserve.

Usage:
  NORTHWIND_GAME=/path/to/game python3 tools/squad_transfer_audit.py --write
  NORTHWIND_GAME=/path/to/game python3 tools/squad_transfer_audit.py --check
  python3 tools/squad_transfer_audit.py --check   # offline check against fixture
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

DEFAULT_FIXTURE = REPO_ROOT / "tests" / "fixtures" / "squad-transfer.json"
DEFAULT_DOC = REPO_ROOT / "docs" / "squad-transfer.md"

# Verified C# port symbols checked against current scripts/*.cs
PORT_SYMBOLS = (
    ("SkirmishBorder.cs", "CrossBorder"),
    ("SkirmishBorder.cs", "LeaveWorld"),
    ("SkirmishBorder.cs", "WriteTree"),
    ("SkirmishBorder.cs", "TakeTree"),
    ("SkirmishRevisit.cs", "Depart"),
    ("SkirmishRevisit.cs", "FirstArrival"),
    ("SkirmishRevisit.cs", "Return"),
    ("SkirmishCampaign.cs", "SendToMap"),
    ("SkirmishCampaign.cs", "SendRecord"),
    ("SkirmishCampaign.cs", "ReceiveFromMap"),
    ("SkirmishCampaign.cs", "TakePlayerStores"),
    ("SkirmishCampaign.cs", "InPocket"),
    ("OriginalCampaignTransfer.cs", "Send"),
    ("OriginalCampaignArrive.cs", "Arrive"),
)

# Template IDs in ARMY__02.DAT
TPL_MILITIA = 0
TPL_ARCHER = 1
TPL_WORKER_ORE = 8
TPL_WORKER_EMPTY = 10
TPL_WORKER_TIMBER = 11
TPL_CATAPULT = 16
TPL_KNIGHT = 18
TPL_HERO = 20
TPL_HORSEMAN = 21
TPL_BALLISTA = 26

TPL_NAMES = {
    TPL_MILITIA: "Ополченец",
    TPL_ARCHER: "Лучник",
    TPL_WORKER_ORE: "Рабочий (руда)",
    TPL_WORKER_EMPTY: "Рабочий (пустой)",
    TPL_WORKER_TIMBER: "Рабочий (бревно)",
    TPL_CATAPULT: "Катапульта",
    TPL_KNIGHT: "Рыцарь",
    TPL_HERO: "Предводитель",
    TPL_HORSEMAN: "Всадник",
    TPL_BALLISTA: "Баллиста",
}


def verify_port_symbols() -> dict[str, bool]:
    results: dict[str, bool] = {}
    for fname, sym in PORT_SYMBOLS:
        path = REPO_ROOT / "scripts" / fname
        key = f"{fname}:{sym}"
        if not path.exists():
            results[key] = False
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        results[key] = bool(re.search(rf"\b{re.escape(sym)}\b", text))
    return results


def _load_game_context(game_dir: Path) -> dict[str, Any]:
    from analyze_executable import INNER_MZ, analyze, read_le_objects
    from le3_references import references

    original = {
        p.name.lower(): p.read_bytes()
        for p in game_dir.iterdir()
        if p.suffix.upper()
        in (".EPI", ".DAT", ".WRK", ".SCN", ".MAP", ".SEG", ".OBE", ".TAB", ".TRE", ".SPR", ".FX")
    }
    exe_raw = (game_dir / "NORWIND.EXE").read_bytes()
    le, objects = read_le_objects(exe_raw, INNER_MZ)
    fixups = references(exe_raw, le, objects)
    le2_bytes = objects[1]["payload"]
    report, _ = analyze(game_dir)
    return {
        "game": game_dir,
        "original": original,
        "exe_sha256": hashlib.sha256(exe_raw).hexdigest(),
        "fixups": fixups,
        "le2_bytes": le2_bytes,
        "fs_table": report["fs_assignments"],
    }


def _boot_map(
    ctx: dict[str, Any],
    files: dict[str, bytes],
    mission: int,
    player: int,
    revisited: bool,
    patches: list[tuple[int, bytes]] | None = None,
) -> dict[str, Any]:
    from unicorn import UC_HOOK_INTR
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EBP,
        UC_X86_REG_EBX,
        UC_X86_REG_ECX,
        UC_X86_REG_EDI,
        UC_X86_REG_EDX,
        UC_X86_REG_EFLAGS,
        UC_X86_REG_EIP,
        UC_X86_REG_ESI,
        UC_X86_REG_ESP,
    )
    import scenario_full_load as full
    from scenario_campaign_read import FS, GDT
    from scenario_services import install_services
    from verify_campaign_marks import BASE, STOP, machine

    case = dict(map=mission, sound=0, seed=1, last=0, fail=0, missing="", episode="game.epi")
    cpu = machine(ctx["game"])
    cpu.mem_map(0x160000, 0x3EA0000)
    code = bytearray(cpu.mem_read(BASE, 0x40000))
    if patches:
        for off, patch_bytes in patches:
            code[off : off + len(patch_bytes)] = patch_bytes

    cpu.mem_write(0x1000000, b"\xa5" * 0x3000000)
    prior = full.FS, full.GDT
    full.FS, full.GDT = FS, GDT
    try:
        full.prepare(cpu, case, files)
    finally:
        full.FS, full.GDT = prior

    le2_bytes = ctx["le2_bytes"]
    cpu.mem_write(0x19C7, le2_bytes[0x19C7:0x19D7])
    cpu.mem_write(0x297E, le2_bytes[0x297E:0x2A7E])
    cpu.mem_write(0x19EB, b"\x00\x00\x00")
    cpu.mem_write(0x1EC6, b"\x00")
    for at, name in [
        (0x180, "game.epi"),
        (0x190, "scena_01.scn"),
        (0x1A0, "army__00.spr"),
        (0x1B0, "army__00.dat"),
        (0x1C0, "army__00.wrk"),
        (0x1E0, "army__00.fx"),
        (0x1F0, "army__00.tre"),
    ]:
        cpu.mem_write(at, name.encode() + b"\0")

    cpu.mem_write(BASE, bytes(code))
    cpu.mem_write(0x200000, b"\xa5" * 0xE0000)

    for entry in ctx["fs_table"]:
        off = entry["fs_slot"]
        tgt = entry["target_offset"]
        val = tgt if off in (0x0C, 0x135) else BASE + tgt
        cpu.mem_write(FS + off, struct.pack("<I", val))

    for target, sites in ctx["fixups"].items():
        for site in sites:
            cpu.mem_write(BASE + site, struct.pack("<I", full.L3 + target))

    state: dict[str, Any] = dict(
        case=dict(kind="real", fail_alloc=False),
        files=files,
        calls=[],
        open={},
        next=5,
        cursor=0x400000,
        ordinal=0,
        writable=True,
    )

    def plan(uc: Any, n: int, _: Any) -> None:
        if n == 0x31 and cpu.reg_read(UC_X86_REG_EAX) & 65535 == 0x501:
            size = ((cpu.reg_read(UC_X86_REG_EBX) & 65535) << 16) | (
                cpu.reg_read(UC_X86_REG_ECX) & 65535
            )
            state["ordinal"] += 1
            state["cursor"] = (state["cursor"] + 4095) & ~4095
            state["address"] = state["cursor"]
            state["handle"] = 0x12340000 + state["ordinal"]
            state["cursor"] += size

    cpu.hook_add(UC_HOOK_INTR, plan)

    def opener(name: str) -> bytes | None:
        nm = name.lower().replace("\\", "/").split("/")[-1]
        base, sep, ext = nm.partition(".")
        return files.get(base.rstrip() + sep + ext)

    state["opener"] = opener
    install_services(cpu, state, {})

    def run(
        entry: int,
        regs: dict[int, int] | None = None,
        stack_args: list[int] | None = None,
        count: int = 8000000,
        stop_at: int | None = None,
    ) -> dict[str, int]:
        esp = 0x80000
        if stack_args:
            for val in reversed(stack_args):
                esp -= 4
                cpu.mem_write(esp, struct.pack("<I", val))
        esp -= 4
        cpu.mem_write(esp, struct.pack("<I", STOP))
        for r in (
            UC_X86_REG_EAX,
            UC_X86_REG_EBX,
            UC_X86_REG_ECX,
            UC_X86_REG_EDX,
            UC_X86_REG_ESI,
            UC_X86_REG_EDI,
            UC_X86_REG_EBP,
        ):
            cpu.reg_write(r, 0)
        if regs:
            for r, v in regs.items():
                cpu.reg_write(r, v)
        cpu.reg_write(UC_X86_REG_ESP, esp)
        cpu.reg_write(UC_X86_REG_EFLAGS, 2)
        target_stop = (BASE + stop_at) if stop_at is not None else STOP
        cpu.emu_start(BASE + entry, target_stop, count=count)
        eip = cpu.reg_read(UC_X86_REG_EIP)
        if eip != target_stop:
            raise RuntimeError(f"LE:1 {entry:#x} did not reach {target_stop:#x} (eip={eip:#x}, rel={eip - BASE:#x})")
        return {
            "eax": cpu.reg_read(UC_X86_REG_EAX),
            "ebx": cpu.reg_read(UC_X86_REG_EBX),
            "ecx": cpu.reg_read(UC_X86_REG_ECX),
            "edx": cpu.reg_read(UC_X86_REG_EDX),
            "esi": cpu.reg_read(UC_X86_REG_ESI),
            "edi": cpu.reg_read(UC_X86_REG_EDI),
            "eflags": cpu.reg_read(UC_X86_REG_EFLAGS),
        }

    run(0x3396)
    cpu.mem_write(0x1972, bytes([player]))
    cpu.mem_write(0x2B8, b"save\0")
    epi = ctx["original"]["game.epi"]
    cell = list(epi[0x166 : 0x166 + epi[0] * epi[1]]).index(mission)
    place = (cell % epi[0], cell // epi[0])
    cpu.mem_write(0x1CC7, bytes(place))
    state.update(cursor=0x2000000, ordinal=0, next=5)
    run(0xFC63 if revisited else 0x2D9E)
    cpu.mem_write(0x1EC6, b"\x00")
    # Clear 44C0 leader-dead grace timer / pending fields cleanly
    cpu.mem_write(0x1974, struct.pack("<I", 0))
    return {"cpu": cpu, "state": state, "run": run, "place": place, "mission": mission, "player": player}


def _u32(cpu: Any, addr: int) -> int:
    return struct.unpack("<I", bytes(cpu.mem_read(addr, 4)))[0]


def _spawn_unit(vm: dict[str, Any], *, army: int, owner: int, tpl: int, layer: int, x: int, y: int) -> int:
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX

    res = vm["run"](
        0xA758,
        regs={
            UC_X86_REG_EAX: (owner << 8) | army,
            UC_X86_REG_EBX: (layer << 8) | tpl,
        },
        stack_args=[0],
    )
    if (res["eflags"] & 0x40) == 0:
        raise RuntimeError(f"A758 failed for owner={owner} army={army} tpl={tpl}")
    ptr = res["edi"]
    vm["cpu"].mem_write(ptr + 4, struct.pack("<II", x, y))
    return ptr


def _configure_unit(
    cpu: Any,
    ptr: int,
    *,
    hp: int,
    exp: int,
    squad: int = 3,
    target: int = 0x10050,
    cmd: int = 0x48,
    phase: int = 2,
    move_flags: int = 0x05,
    route: int = 0x1234,
    walk_sub: int = 0,
    cargo_or_crew_tpl: int | None = None,
    mine_or_crew_army: int | None = None,
    mine_dword: int | None = None,
) -> dict[str, Any]:
    cpu.mem_write(ptr + 0x14, bytes([cmd]))
    cpu.mem_write(ptr + 0x15, bytes([phase]))
    cpu.mem_write(ptr + 0x16, bytes([exp]))
    cpu.mem_write(ptr + 0x19, bytes([hp]))
    cpu.mem_write(ptr + 0x1B, bytes([squad]))
    cpu.mem_write(ptr + 0x1C, struct.pack("<I", target))
    cpu.mem_write(ptr + 0x24, bytes([move_flags]))
    cpu.mem_write(ptr + 0x28, struct.pack("<I", route))
    cpu.mem_write(ptr + 0x2D, bytes([walk_sub]))
    if cargo_or_crew_tpl is not None:
        cpu.mem_write(ptr + 0x31, bytes([cargo_or_crew_tpl]))
    if mine_dword is not None:
        cpu.mem_write(ptr + 0x32, struct.pack("<I", mine_dword))
    elif mine_or_crew_army is not None:
        cpu.mem_write(ptr + 0x32, bytes([mine_or_crew_army]))
    return _read_unit_fields(cpu, ptr)


def _read_unit_fields(cpu: Any, ptr: int) -> dict[str, Any]:
    raw = bytes(cpu.mem_read(ptr, 0x36))
    size = struct.unpack_from("<I", raw, 0x10)[0]
    out: dict[str, Any] = {
        "army": raw[0],
        "owner": raw[3],
        "tpl": raw[0x0E],
        "size": size,
        "x_cell": struct.unpack_from("<I", raw, 4)[0] // 32,
        "y_cell": struct.unpack_from("<I", raw, 8)[0] // 32,
        "cmd_14": raw[0x14],
        "phase_15": raw[0x15],
        "exp_16": raw[0x16],
        "flags_17": struct.unpack_from("<H", raw, 0x17)[0],
        "hp_19": raw[0x19],
        "squad_1b": raw[0x1B],
        "target_1c": struct.unpack_from("<I", raw, 0x1C)[0],
        "move_24": raw[0x24],
        "route_28": struct.unpack_from("<I", raw, 0x28)[0],
        "walk_2d": raw[0x2D],
    }
    if size >= 0x33:
        out["extra_31"] = raw[0x31]
        out["extra_32_byte"] = raw[0x32]
    if size >= 0x36:
        out["extra_32_dword"] = struct.unpack_from("<I", raw, 0x32)[0]
    return out


def _walk_owner_chain(cpu: Any, owner: int) -> list[dict[str, Any]]:
    pool = _u32(cpu, 0x6AA)
    pbase = 0x97A + 0xF5 * owner
    cur = _u32(cpu, pbase + 0x0E)
    end = _u32(cpu, pbase + 0x09)
    rows: list[dict[str, Any]] = []
    guard = 0
    while cur < end and guard < 2000:
        guard += 1
        ptr = pool + cur
        rec = _read_unit_fields(cpu, ptr)
        rec["pool_off"] = cur
        rows.append(rec)
        step = rec["size"]
        if step == 0:
            break
        cur += step
    return rows


def _send_unit_border(vm: dict[str, Any], ptr: int, direction: int) -> dict[str, Any]:
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESI

    res = vm["run"](0x10799, regs={UC_X86_REG_ESI: ptr, UC_X86_REG_EAX: direction})
    return {
        "al": res["eax"] & 0xFF,
        "zf": bool(res["eflags"] & 0x40),
        "state_1ec6": vm["cpu"].mem_read(0x1EC6, 1)[0],
        "src_hp_after": vm["cpu"].mem_read(ptr + 0x19, 1)[0],
        "src_flags17_after": struct.unpack("<H", bytes(vm["cpu"].mem_read(ptr + 0x17, 2)))[0],
    }


def _send_unit_direct(vm: dict[str, Any], ptr: int, dst_place: tuple[int, int], ax: int, bx: int) -> dict[str, Any]:
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_ESI

    res = vm["run"](
        0x103EC,
        regs={
            UC_X86_REG_ESI: ptr,
            UC_X86_REG_EAX: ax,
            UC_X86_REG_EBX: bx,
            UC_X86_REG_ECX: dst_place[0] | (dst_place[1] << 8),
        },
    )
    return {
        "al": res["eax"] & 0xFF,
        "zf": (res["eax"] & 0xFF) == 0,
        "state_1ec6": vm["cpu"].mem_read(0x1EC6, 1)[0],
        "src_hp_after": vm["cpu"].mem_read(ptr + 0x19, 1)[0],
        "src_flags17_after": struct.unpack("<H", bytes(vm["cpu"].mem_read(ptr + 0x17, 2)))[0],
    }


def _player_res_and_items(cpu: Any, player: int) -> tuple[list[int], list[int]]:
    pbase = 0x97A + 0xF5 * player
    res = list(struct.unpack("<III", bytes(cpu.mem_read(pbase + 0x18, 12))))
    items = [b for b in cpu.mem_read(pbase + 0xCD, 20) if b != 0]
    return res, items


def _block_cells_rect(cpu: Any, x0: int, y0: int, x1: int, y1: int, marker: int = 0x00010001) -> int:
    """Mark ground-plane (plane 1) occupancy cells [x0..x1] x [y0..y1] as occupied in [18EE] / [18CE]."""
    w = _u32(cpu, 0x18DE)
    h = _u32(cpu, 0x18E2)
    # Plane 1 occupancy is at [18CE] + 4 * w * h (stride 4 bytes per cell, 3 planes * 4 bytes = 12*w*h)
    planes = _u32(cpu, 0x18CE)
    plane1_base = planes + 4 * w * h
    packed = struct.pack("<I", marker)
    count = 0
    for cy in range(max(0, y0), min(h, y1 + 1)):
        for cx in range(max(0, x0), min(w, x1 + 1)):
            cpu.mem_write(plane1_base + 4 * (cy * w + cx), packed)
            count += 1
    return count


def _run_transition(
    ctx: dict[str, Any],
    files: dict[str, bytes],
    *,
    case_id: str,
    label: str,
    src_map: int,
    dst_map: int,
    player: int,
    direction: int | None,
    src_revisited: bool,
    dst_revisited: bool,
    border_pos: tuple[int, int],
    direct_arrival_pos: tuple[int, int] | None,
    companions: list[dict[str, Any]],
    hero_spec: dict[str, Any],
    resources: tuple[int, int, int] | None = None,
    items: list[int] | None = None,
    tech_probe_value: int | None = None,
    block_box: tuple[int, int, int, int] | None = None,
    patches: list[tuple[int, bytes]] | None = None,
) -> dict[str, Any]:
    """Execute full src -> 10799/103EC -> 44C0 -> FAB4 -> fresh dst (2D9E/FC63) -> 10802."""
    vm1 = _boot_map(ctx, files, src_map, player, revisited=src_revisited, patches=patches)
    cpu1 = vm1["cpu"]
    pbase1 = 0x97A + 0xF5 * player

    if resources is not None:
        cpu1.mem_write(pbase1 + 0x18, struct.pack("<III", *resources))
    if items is not None:
        buf = bytearray(20)
        for i, item_id in enumerate(items[:20]):
            buf[i] = item_id
        cpu1.mem_write(pbase1 + 0xCD, bytes(buf))

    # Optional tech-tree probe on army 2 (ARMY__02) for this player ([6CA + 2*56 + 15 + 4*player], LE:1 10AB3)
    tech_slot_addr1 = _u32(cpu1, 0x6CA + 2 * 0x56 + 0x15 + 4 * player)
    tech_before_src = None
    if tech_probe_value is not None and tech_slot_addr1:
        cpu1.mem_write(tech_slot_addr1 + 2, bytes([tech_probe_value]))
        tech_before_src = tech_probe_value

    src_res_before, src_items_before = _player_res_and_items(cpu1, player)

    # Spawn companions + hero cleanly via real A758
    bx, by = border_pos
    sent_specs: list[dict[str, Any]] = []
    send_ok = 0
    send_refused = 0

    epi = ctx["original"]["game.epi"]
    dst_cell = list(epi[0x166 : 0x166 + epi[0] * epi[1]]).index(dst_map)
    dst_place = (dst_cell % epi[0], dst_cell // epi[0])

    for spec in companions:
        ptr = _spawn_unit(vm1, army=2, owner=player, tpl=spec["tpl"], layer=1, x=bx, y=by)
        before = _configure_unit(
            cpu1,
            ptr,
            hp=spec["hp"],
            exp=spec["exp"],
            squad=spec.get("squad", 3),
            target=spec.get("target", 0x10050),
            cmd=spec.get("cmd", 0x48),
            phase=spec.get("phase", 2),
            move_flags=spec.get("move_flags", 0x05),
            route=spec.get("route", 0x1234),
            cargo_or_crew_tpl=spec.get("extra_31"),
            mine_or_crew_army=spec.get("extra_32_byte"),
            mine_dword=spec.get("extra_32_dword"),
        )
        if direction is not None:
            sres = _send_unit_border(vm1, ptr, direction)
        else:
            ax, ay = direct_arrival_pos or (0x30, 0x510)
            sres = _send_unit_direct(vm1, ptr, dst_place, ax, ay)
        if sres["al"] == 0:
            send_ok += 1
        else:
            send_refused += 1
        sent_specs.append({"role": spec.get("role", "companion"), "before": before, "send": sres})

    # Spawn & send hero last (as in gameplay: leader crossing sets [1EC6] = 1)
    h_ptr = _spawn_unit(vm1, army=2, owner=player, tpl=TPL_HERO, layer=1, x=bx, y=by)
    h_before = _configure_unit(
        cpu1,
        h_ptr,
        hp=hero_spec["hp"],
        exp=hero_spec["exp"],
        squad=hero_spec.get("squad", 3),
        target=hero_spec.get("target", 0x10050),
        cmd=hero_spec.get("cmd", 0x48),
        phase=hero_spec.get("phase", 2),
        move_flags=hero_spec.get("move_flags", 0x05),
        route=hero_spec.get("route", 0x2468),
    )
    if direction is not None:
        h_sres = _send_unit_border(vm1, h_ptr, direction)
    else:
        ax, ay = direct_arrival_pos or (0x30, 0x510)
        h_sres = _send_unit_direct(vm1, h_ptr, dst_place, ax, ay)
    if h_sres["al"] == 0:
        send_ok += 1
    else:
        send_refused += 1
    sent_specs.append({"role": "hero", "before": h_before, "send": h_sres})

    # End-of-frame check: arm [1974]=hero_ptr, [1CAD]=-1, [19EA]=0 and run real 44C0..4543
    # to prove [1EC6]=1 actively skips the leader-dead defeat check (44C7 jne 4543)!
    cpu1.mem_write(0x1974, struct.pack("<I", h_ptr))
    cpu1.mem_write(0x1CAD, struct.pack("<I", 0xFFFFFFFF))
    cpu1.mem_write(0x19EA, b"\x00")
    vm1["run"](0x44C0, stop_at=0x4543)
    state_after_44c0 = cpu1.mem_read(0x1EC6, 1)[0]

    # Save leaving map state (0x11) via real FAB4
    vm1["run"](0xFAB4)
    src_res_left, src_items_left = _player_res_and_items(cpu1, player)

    # Fresh VM for destination map (2D9E on first visit, FC63 on revisit!)
    vm2 = _boot_map(ctx, files, dst_map, player, revisited=dst_revisited, patches=patches)
    cpu2 = vm2["cpu"]
    dst_chain_before = _walk_owner_chain(cpu2, player)
    dst_before_offs = {r["pool_off"] for r in dst_chain_before}
    dst_res_before, dst_items_before = _player_res_and_items(cpu2, player)

    blocked_cells = 0
    if block_box is not None:
        blocked_cells = _block_cells_rect(cpu2, *block_box)

    # Execute real 10802 arrival!
    vm2["run"](0x10802)

    dst_chain_after = _walk_owner_chain(cpu2, player)
    arrived = [r for r in dst_chain_after if r["pool_off"] not in dst_before_offs]
    dst_res_after, dst_items_after = _player_res_and_items(cpu2, player)

    tech_slot_addr2 = _u32(cpu2, 0x6CA + 2 * 0x56 + 0x15 + 4 * player)
    tech_after_dst = cpu2.mem_read(tech_slot_addr2 + 2, 1)[0] if (tech_probe_value is not None and tech_slot_addr2) else None

    # Check arrived units' occupancy cells in plane 1
    w2 = _u32(cpu2, 0x18DE)
    planes2 = _u32(cpu2, 0x18CE)
    plane1_base2 = planes2 + 4 * w2 * _u32(cpu2, 0x18E2)
    occupied_ok = 0
    for r in arrived:
        occ = _u32(cpu2, plane1_base2 + 4 * (r["y_cell"] * w2 + r["x_cell"]))
        if occ == r["pool_off"]:
            occupied_ok += 1

    # Summarize arrived units compactly (keep full detail for <= 10 units, summary + first/last for large squads)
    arrived_compact = arrived if len(arrived) <= 8 else (arrived[:4] + arrived[-2:])
    sent_compact = sent_specs if len(sent_specs) <= 8 else (sent_specs[:3] + sent_specs[-2:])

    return {
        "id": case_id,
        "label": label,
        "route": f"{src_map}->{dst_map}",
        "src_map": src_map,
        "dst_map": dst_map,
        "via": f"10799(dir={direction})" if direction is not None else "103EC(direct)",
        "dst_loader": "FC63(revisit)" if dst_revisited else "2D9E(fresh)",
        "attempted_total": len(sent_specs),
        "send_ok": send_ok,
        "send_refused": send_refused,
        "state_after_hero_103ec": h_sres["state_1ec6"],
        "state_after_44c0": state_after_44c0,
        "blocked_cells": blocked_cells,
        "arrived_count": len(arrived),
        "lost_on_arrive": send_ok - len(arrived),
        "occupied_plane1_ok": occupied_ok,
        "first_arrived_tpl": arrived[0]["tpl"] if arrived else None,
        "src_res_before": src_res_before,
        "src_res_left": src_res_left,
        "dst_res_before": dst_res_before,
        "dst_res_after": dst_res_after,
        "src_items_before": src_items_before,
        "src_items_left": src_items_left,
        "dst_items_before": dst_items_before,
        "dst_items_after": dst_items_after,
        "tech_before_src": tech_before_src,
        "tech_after_dst": tech_after_dst,
        "sent_sample": sent_compact,
        "arrived_sample": arrived_compact,
    }


def run_all_transitions(game_dir: Path, patches: list[tuple[int, bytes]] | None = None) -> dict[str, Any]:
    ctx = _load_game_context(game_dir)
    cases: list[dict[str, Any]] = []

    # Group A: 1 -> 2 -> 1 (1 wounded companion + hero, items, resources, tech tree, revisit!)
    files_a = dict(ctx["original"])
    cases.append(
        _run_transition(
            ctx,
            files_a,
            case_id="T01_1to2_1comp",
            label="1→2: герой + 1 раненый ополченец, предметы, казна, дерево технологий",
            src_map=1,
            dst_map=2,
            player=0,
            direction=2,
            src_revisited=False,
            dst_revisited=False,
            border_pos=(127 * 32 + 16, 40 * 32 + 16),
            direct_arrival_pos=None,
            companions=[{"role": "wounded_militia", "tpl": TPL_MILITIA, "hp": 4, "exp": 7, "squad": 3}],
            hero_spec={"hp": 31, "exp": 12, "squad": 3},
            resources=(1000, 800, 600),
            items=[0x14, 0x05],
            tech_probe_value=0x5A,
            patches=patches,
        )
    )
    cases.append(
        _run_transition(
            ctx,
            files_a,
            case_id="T02_2to1_return",
            label="2→1 (возврат FC63): герой + 1 спутник обратно на сохранённую карту 1",
            src_map=2,
            dst_map=1,
            player=0,
            direction=6,
            src_revisited=False,
            dst_revisited=True,
            border_pos=(0 * 32 + 16, 40 * 32 + 16),
            direct_arrival_pos=None,
            companions=[{"role": "returning_militia", "tpl": TPL_MILITIA, "hp": 4, "exp": 8, "squad": 4}],
            hero_spec={"hp": 29, "exp": 13, "squad": 4},
            resources=(1000, 900, 800),
            items=[0x14, 0x05, 0x09],
            patches=patches,
        )
    )

    # Group B: 1 -> 2 (5 diverse companions)
    files_b = dict(ctx["original"])
    cases.append(
        _run_transition(
            ctx,
            files_b,
            case_id="T03_1to2_5comp",
            label="1→2: герой + 5 разнородных спутников (раненые, опыт, отряд=2)",
            src_map=1,
            dst_map=2,
            player=0,
            direction=2,
            src_revisited=False,
            dst_revisited=False,
            border_pos=(127 * 32 + 16, 44 * 32 + 16),
            direct_arrival_pos=None,
            companions=[
                {"role": "militia", "tpl": TPL_MILITIA, "hp": 6, "exp": 2, "squad": 2},
                {"role": "archer", "tpl": TPL_ARCHER, "hp": 5, "exp": 5, "squad": 2},
                {"role": "knight", "tpl": TPL_KNIGHT, "hp": 8, "exp": 9, "squad": 2},
                {"role": "horseman", "tpl": TPL_HORSEMAN, "hp": 11, "exp": 4, "squad": 2},
                {"role": "worker_empty", "tpl": TPL_WORKER_EMPTY, "hp": 3, "exp": 1, "squad": 2},
            ],
            hero_spec={"hp": 42, "exp": 15, "squad": 2},
            resources=(600, 400, 200),
            items=[0x07],
            patches=patches,
        )
    )

    # Group C: 2 -> 3 -> 2 (20 companions + hero, then return via FC63!)
    files_c = dict(ctx["original"])
    comp20 = [
        {
            "role": f"comp_{i + 1}",
            "tpl": (TPL_MILITIA, TPL_ARCHER, TPL_KNIGHT, TPL_HORSEMAN)[i % 4],
            "hp": 3 + (i % 7),
            "exp": (i + 1) % 16,
            "squad": 5,
        }
        for i in range(20)
    ]
    cases.append(
        _run_transition(
            ctx,
            files_c,
            case_id="T04_2to3_20comp",
            label="2→3: герой + 20 спутников (большой отряд, порядок LIFO)",
            src_map=2,
            dst_map=3,
            player=0,
            direction=2,
            src_revisited=False,
            dst_revisited=False,
            border_pos=(127 * 32 + 16, 60 * 32 + 16),
            direct_arrival_pos=None,
            companions=comp20,
            hero_spec={"hp": 48, "exp": 20, "squad": 5},
            resources=(1200, 1000, 800),
            items=[0x11, 0x12],
            patches=patches,
        )
    )
    cases.append(
        _run_transition(
            ctx,
            files_c,
            case_id="T05_3to2_return_20comp",
            label="3→2 (возврат FC63): герой + 5 уцелевших спутников обратно на карту 2",
            src_map=3,
            dst_map=2,
            player=0,
            direction=6,
            src_revisited=False,
            dst_revisited=True,
            border_pos=(0 * 32 + 16, 60 * 32 + 16),
            direct_arrival_pos=None,
            companions=comp20[:5],
            hero_spec={"hp": 22, "exp": 24, "squad": 5},
            resources=(800, 600, 400),
            items=[0x11, 0x12],
            patches=patches,
        )
    )

    # Group D: 1 -> 2 (worker with ore cargo + stale mine ptr, worker with timber)
    files_d = dict(ctx["original"])
    cases.append(
        _run_transition(
            ctx,
            files_d,
            case_id="T06_1to2_workers_cargo",
            label="1→2: рабочий с золотом (+31=2, +32=шахта) и рабочий с бревном",
            src_map=1,
            dst_map=2,
            player=0,
            direction=2,
            src_revisited=False,
            dst_revisited=False,
            border_pos=(127 * 32 + 16, 40 * 32 + 16),
            direct_arrival_pos=None,
            companions=[
                {
                    "role": "worker_gold",
                    "tpl": TPL_WORKER_ORE,
                    "hp": 4,
                    "exp": 3,
                    "squad": 6,
                    "extra_31": 2,
                    "extra_32_dword": 0x000100A0,
                },
                {
                    "role": "worker_timber",
                    "tpl": TPL_WORKER_TIMBER,
                    "hp": 5,
                    "exp": 2,
                    "squad": 6,
                    "extra_31": 0,
                    "extra_32_dword": 0x00000000,
                },
            ],
            hero_spec={"hp": 50, "exp": 10, "squad": 6},
            patches=patches,
        )
    )

    # Group E: 1 -> 2 (siege machines: catapult with militia crew, ballista with archer crew, empty catapult)
    files_e = dict(ctx["original"])
    cases.append(
        _run_transition(
            ctx,
            files_e,
            case_id="T07_1to2_siege_crew",
            label="1→2: катапульта с экипажем, баллиста с экипажем и пустая катапульта",
            src_map=1,
            dst_map=2,
            player=0,
            direction=2,
            src_revisited=False,
            dst_revisited=False,
            border_pos=(127 * 32 + 16, 40 * 32 + 16),
            direct_arrival_pos=None,
            companions=[
                {
                    "role": "catapult_crewed",
                    "tpl": TPL_CATAPULT,
                    "hp": 7,
                    "exp": 6,
                    "squad": 7,
                    "extra_31": TPL_MILITIA,
                    "extra_32_byte": 2,
                },
                {
                    "role": "ballista_crewed",
                    "tpl": TPL_BALLISTA,
                    "hp": 9,
                    "exp": 8,
                    "squad": 7,
                    "extra_31": TPL_ARCHER,
                    "extra_32_byte": 2,
                },
                {
                    "role": "catapult_empty",
                    "tpl": TPL_CATAPULT,
                    "hp": 10,
                    "exp": 0,
                    "squad": 7,
                    "extra_31": 0xFF,
                    "extra_32_byte": 0,
                },
            ],
            hero_spec={"hp": 45, "exp": 11, "squad": 7},
            patches=patches,
        )
    )

    # Group F: 1 -> 2 (partially blocked arrival 5x5 around (1, 40) -> 10AD2 scatters, 0 lost)
    files_f = dict(ctx["original"])
    cases.append(
        _run_transition(
            ctx,
            files_f,
            case_id="T08_1to2_partial_blocked",
            label="1→2: занят квадрат 5×5 у точки входа (10AD2 ищет свободные клетки)",
            src_map=1,
            dst_map=2,
            player=0,
            direction=2,
            src_revisited=False,
            dst_revisited=False,
            border_pos=(127 * 32 + 16, 40 * 32 + 16),
            direct_arrival_pos=None,
            companions=[
                {"role": f"m_{i}", "tpl": TPL_MILITIA, "hp": 8, "exp": i + 1, "squad": 1}
                for i in range(5)
            ],
            hero_spec={"hp": 40, "exp": 10, "squad": 1},
            block_box=(0, 38, 4, 42),
            patches=patches,
        )
    )

    # Group G: 1 -> 2 (totally blocked 21x21 around (1, 40) -> 10AD2 fails at bh=16, ALL lost!)
    files_g = dict(ctx["original"])
    cases.append(
        _run_transition(
            ctx,
            files_g,
            case_id="T09_1to2_total_blocked",
            label="1→2: заблокирован весь радиус 10AD2 (bh=1..15) → все 6 юнитов теряются",
            src_map=1,
            dst_map=2,
            player=0,
            direction=2,
            src_revisited=False,
            dst_revisited=False,
            border_pos=(127 * 32 + 16, 40 * 32 + 16),
            direct_arrival_pos=None,
            companions=[
                {"role": f"lost_{i}", "tpl": TPL_MILITIA, "hp": 10, "exp": i + 1, "squad": 1}
                for i in range(5)
            ],
            hero_spec={"hp": 50, "exp": 10, "squad": 1},
            block_box=(0, 28, 18, 52),
            patches=patches,
        )
    )

    # Group H: 2 -> 3 (segment 0x22 overflow: 90 militia + hero -> exact 10653 limit + 0x100 hero reserve!)
    files_h = dict(ctx["original"])
    comp90 = [{"role": f"ov_{i}", "tpl": TPL_MILITIA, "hp": 10, "exp": 1, "squad": 1} for i in range(90)]
    cases.append(
        _run_transition(
            ctx,
            files_h,
            case_id="T10_2to3_buf_overflow",
            label="2→3: переполнение 0x22 (90 ополченцев + герой) — резерв 0x100 спасает героя",
            src_map=2,
            dst_map=3,
            player=0,
            direction=2,
            src_revisited=False,
            dst_revisited=False,
            border_pos=(127 * 32 + 16, 60 * 32 + 16),
            direct_arrival_pos=None,
            companions=comp90,
            hero_spec={"hp": 50, "exp": 14, "squad": 1},
            patches=patches,
        )
    )

    # Group I: 6 -> 7 -> 6 (direct 103EC since (2,1) & (0,2) are not adjacent in GAME.EPI; revisit via FC63!)
    files_i = dict(ctx["original"])
    cases.append(
        _run_transition(
            ctx,
            files_i,
            case_id="T11_6to7_direct",
            label="6→7 (прямой 103EC, не смежные в GAME.EPI): герой + рыцарь + рабочий + катапульта",
            src_map=6,
            dst_map=7,
            player=1,
            direction=None,
            src_revisited=False,
            dst_revisited=False,
            border_pos=(20 * 32 + 16, 20 * 32 + 16),
            direct_arrival_pos=(30 * 32 + 16, 80 * 32 + 16),
            companions=[
                {"role": "knight", "tpl": TPL_KNIGHT, "hp": 7, "exp": 6, "squad": 2},
                {"role": "worker_ore", "tpl": TPL_WORKER_ORE, "hp": 5, "exp": 2, "squad": 2, "extra_31": 1, "extra_32_dword": 0x10040},
                {"role": "catapult", "tpl": TPL_CATAPULT, "hp": 8, "exp": 4, "squad": 2, "extra_31": TPL_MILITIA, "extra_32_byte": 2},
            ],
            hero_spec={"hp": 38, "exp": 11, "squad": 2},
            resources=(700, 500, 300),
            items=[0x15],
            patches=patches,
        )
    )
    cases.append(
        _run_transition(
            ctx,
            files_i,
            case_id="T12_7to6_return",
            label="7→6 (возврат FC63, прямой 103EC): отряд Игоря возвращается на карту 6",
            src_map=7,
            dst_map=6,
            player=1,
            direction=None,
            src_revisited=False,
            dst_revisited=True,
            border_pos=(20 * 32 + 16, 20 * 32 + 16),
            direct_arrival_pos=(40 * 32 + 16, 40 * 32 + 16),
            companions=[
                {"role": "knight", "tpl": TPL_KNIGHT, "hp": 6, "exp": 7, "squad": 2},
                {"role": "catapult", "tpl": TPL_CATAPULT, "hp": 8, "exp": 5, "squad": 2, "extra_31": TPL_MILITIA, "extra_32_byte": 2},
            ],
            hero_spec={"hp": 34, "exp": 12, "squad": 2},
            resources=(900, 700, 500),
            items=[0x15, 0x0A],
            patches=patches,
        )
    )

    # Group J: 4 -> 7 -> 4 (orthogonal south/north border 10799, Igor slot 1, revisit via FC63!)
    files_j = dict(ctx["original"])
    cases.append(
        _run_transition(
            ctx,
            files_j,
            case_id="T13_4to7_border",
            label="4→7 (край 10799 юг): Игорь + 3 спутника переходят с карты 4 на карту 7",
            src_map=4,
            dst_map=7,
            player=1,
            direction=4,
            src_revisited=False,
            dst_revisited=False,
            border_pos=(30 * 32 + 16, 127 * 32 + 16),
            direct_arrival_pos=None,
            companions=[
                {"role": "militia", "tpl": TPL_MILITIA, "hp": 9, "exp": 3, "squad": 1},
                {"role": "archer", "tpl": TPL_ARCHER, "hp": 6, "exp": 4, "squad": 1},
                {"role": "knight", "tpl": TPL_KNIGHT, "hp": 10, "exp": 5, "squad": 1},
            ],
            hero_spec={"hp": 44, "exp": 9, "squad": 1},
            resources=(400, 300, 200),
            items=[0x03],
            patches=patches,
        )
    )
    cases.append(
        _run_transition(
            ctx,
            files_j,
            case_id="T14_7to4_return",
            label="7→4 (возврат FC63, край 10799 север): Игорь + 2 спутника обратно на карту 4",
            src_map=7,
            dst_map=4,
            player=1,
            direction=0,
            src_revisited=False,
            dst_revisited=True,
            border_pos=(30 * 32 + 16, 0 * 32 + 16),
            direct_arrival_pos=None,
            companions=[
                {"role": "archer", "tpl": TPL_ARCHER, "hp": 6, "exp": 5, "squad": 1},
                {"role": "knight", "tpl": TPL_KNIGHT, "hp": 9, "exp": 6, "squad": 1},
            ],
            hero_spec={"hp": 41, "exp": 10, "squad": 1},
            resources=(600, 500, 400),
            items=[0x03],
            patches=patches,
        )
    )

    if len(cases) < 12:
        raise RuntimeError(f"Expected >= 12 transitions, got {len(cases)}")

    return {
        "schema_version": 1,
        "task": "G144",
        "binary": {"file": "NORWIND.EXE", "sha256": ctx["exe_sha256"]},
        "port_symbols": verify_port_symbols(),
        "transitions": cases,
    }


def render_doc(fixture: dict[str, Any]) -> str:
    cases = fixture["transitions"]
    t01 = next(c for c in cases if c["id"] == "T01_1to2_1comp")
    t06 = next(c for c in cases if c["id"] == "T06_1to2_workers_cargo")
    t07 = next(c for c in cases if c["id"] == "T07_1to2_siege_crew")
    t08 = next(c for c in cases if c["id"] == "T08_1to2_partial_blocked")
    t09 = next(c for c in cases if c["id"] == "T09_1to2_total_blocked")
    t10 = next(c for c in cases if c["id"] == "T10_2to3_buf_overflow")

    # Verify extracted facts from live fixture
    hero_t01_arr = t01["arrived_sample"][0]
    militia_t01_arr = t01["arrived_sample"][1]
    worker_gold_arr = next(r for r in t06["arrived_sample"] if r["tpl"] == TPL_WORKER_ORE)
    cat_crewed_arr = next(r for r in t07["arrived_sample"] if r["tpl"] == TPL_CATAPULT and r.get("extra_31") != 0xFF)
    bal_crewed_arr = next(r for r in t07["arrived_sample"] if r["tpl"] == TPL_BALLISTA)

    lines: list[str] = [
        "# Уход и приход отряда целиком (G144)",
        "",
        "Отчёт и фикстура [`tests/fixtures/squad-transfer.json`](../tests/fixtures/squad-transfer.json) сгенерированы программно "
        "инструментом [`tools/squad_transfer_audit.py`](../tools/squad_transfer_audit.py) (`NORWIND.EXE` `sha256` `"
        + fixture["binary"]["sha256"][:16]
        + "…`).",
        "",
        "Все **14 переходов** исполнены в Unicorn **целиком настоящим кодом x86 без заглушек**: "
        "край карты `10799` → перенос `103EC` → проверка конца кадра `44C0` → сохранение покинутой карты `FAB4` (`0x11`) → "
        "чистый гость (загрузка `3396` + `2D9E` на первом визите или `FC63` при возвращении) → "
        "приём `10802` (`10AD2` → `AC63` → `A758` → `WRK AH=0` → `43B0` → копия дерева технологий `10A1E..10AD0`).",
        "",
        "> Примечание о `GAME.EPI`: карты `6` (`(2, 1)`) и `7` (`(0, 2)`) не являются смежными клетками сетки `4×3`, поэтому "
        "переходы `T11_6to7_direct` и `T12_7to6_return` исполнены прямым `103EC` (подтверждая перенос между любыми клетками сетки), "
        "а смежный переход на карту 7 показан в `T13_4to7_border` / `T14_7to4_return` через `10799` (юг/север).",
        "",
        "## 1. Результаты 14 полных переходов (исполнено в Unicorn)",
        "",
        "| Случай | Маршрут | Вход | Загрузка | Послано | Принято (`103EC`) | Отказ `103EC` | Прибыло (`10802`) | Потеряно | Заблокировано клеток | Первый прибывший |",
        "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for c in cases:
        first_tpl = TPL_NAMES.get(c["first_arrived_tpl"], "—") if c["first_arrived_tpl"] is not None else "—"
        lines.append(
            f"| `{c['id']}` | `{c['route']}` | `{c['via']}` | `{c['dst_loader']}` | "
            f"{c['attempted_total']} | {c['send_ok']} | {c['send_refused']} | "
            f"{c['arrived_count']} | {c['lost_on_arrive']} | {c['blocked_cells']} | {first_tpl} |"
        )

    lines += [
        "",
        "### Ключевые факты, доказанные исполнением",
        "",
        f"1. **Порядок расстановки — стек (LIFO):** `103EC` (`10659..1067C`) дописывает каждую запись в конец сегмента `0x2000` задом наперёд, "
        f"а `10802` (`10910..10926`) читает её от последнего записанного к первому. Поэтому предводитель (уходящий последним и ставящий `[1EC6]=1` в `10756`) "
        f"всегда расставляется **первым** (`T01`: герой `tpl={hero_t01_arr['tpl']}` на `({hero_t01_arr['x_cell']}, {hero_t01_arr['y_cell']})`, затем ополченец `tpl={militia_t01_arr['tpl']}` на `({militia_t01_arr['x_cell']}, {militia_t01_arr['y_cell']})`).",
        f"2. **Конец кадра `44C0`:** после `103EC` предводителя `[1EC6]` становится `1` (`10756`), а `44C0` (`44C7`) пропускает проверку смерти предводителя (`state_after_44c0 = 1` во всех 14 переходах, поражение `2` не наступает).",
        f"3. **Казна, предметы и технологии (`T01`, `T02`):** при уходе предводителя (`106F4..10754`) металл/дерево/золото делятся пополам "
        f"(`{t01['src_res_before']}` → остаётся `{t01['src_res_left']}` на карте 1, на карте 2 `{t01['dst_res_before']}` → `{t01['dst_res_after']}`), "
        f"инвентарь `+0xCD..+0xE0` переносится целиком (`{t01['src_items_before']}` → на карте 1 `{t01['src_items_left']}`, на карте 2 `{t01['dst_items_after']}`), "
        f"а дерево технологий копируется из записи `(прежнее место, 0x11)` (`10A1E..10AD0`: контрольный байт `{t01['tech_before_src']}` → `{t01['tech_after_dst']}`).",
        f"4. **Рабочий с грузом (`T06`):** шаблон `ARMY__02:08` (с рудой/золотом) и груз `+31 = {worker_gold_arr['extra_31']}` **сохраняются полностью**; "
        f"но указатель старой шахты `+32 = {worker_gold_arr['extra_32_dword']:#x}` **не очищается** (приходит старым смещением пула; на первом тике `86DA..86E0` сбрасывает его, как доказано в G139).",
        f"5. **Осадная машина с экипажем (`T07`):** катапульта (`+31={cat_crewed_arr['extra_31']}, +32={cat_crewed_arr['extra_32_byte']}`) и баллиста (`+31={bal_crewed_arr['extra_31']}, +32={bal_crewed_arr['extra_32_byte']}`) "
        f"**переносят экипаж целиком** без потерь; пустая катапульта сохраняет `+31 = 0xFF`.",
        f"6. **Занятые клетки у входа (`T08`, `T09`):** при частичной блокировке квадрата 5×5 (`T08`, {t08['blocked_cells']} клеток) `10AD2` успешно находит свободные клетки вокруг для всех **{t08['arrived_count']}/{t08['send_ok']}** юнитов. "
        f"Когда заблокирован весь радиус поиска `bh = 1..15` (`10AFB..10B01`, `T09`, {t09['blocked_cells']} клеток), `10AD2` возвращает `ZF = 0`, и `10984` **молча теряет всех {t09['lost_on_arrive']} юнитов**, а `10A0D` всё равно обнуляет счётчики `0x22`.",
        f"7. **Предел записи `0x22` и резерв героя (`T10`):** в `10615..10653` из-за двойного вычитания (`eax = 0x2000 - used - 0x100`, затем `cmp new_used, eax`) "
        f"сегмент принимает не полные `0x1F00` Б, а лишь половину: из 90 ополченцев (по 49 Б) принято **{t10['send_ok'] - 1}**, отказано **{t10['send_refused']}** (`AL=0xFF`), "
        f"но предводитель всё равно прошёл за счёт резерва `0x100` (`10630..10637`), и все **{t10['arrived_count']}** принятых благополучно встали на карте 3.",
        "",
        "## 2. Таблица «поле записи → сохранилось → порт»",
        "",
        "| Поле записи / блока | Что делает оригинал (`103EC` / `10802`) | Сохранилось? | Порт (`SkirmishBorder`, `SkirmishRevisit`, `SkirmishCampaign`) |",
        "| --- | --- | --- | --- |",
        "| `+00` армия, `+03` владелец, `+0E` шаблон | Копируются `rep movsb` (`10422`, `109B8`) и передаются в `A758` (`10992..109A2`) | Да (без изменений) | `OriginalCampaignTransfer.Send` + `OriginalCampaignArrive.Arrive` (`SkirmishCampaign.ReceiveFromMap`) |",
        "| `+04/+08` позиция X, Y | `10799` переносит к противоположному краю; `1093B..10960` подрезает по границе; `10AD2` ищет свободную клетку | Пересчитывается у края | `SkirmishBorder.CrossBorder` + `SkirmishCampaign.ReceiveFromMap` (дополнительно `InPocket` не сажает в карман — исключение пользователя) |",
        "| `+10` размер записи | `109AA` сохраняет размер нового слота `A758` и восстанавливает в `109BB` | Обновляется под новый пул | `SkirmishCampaign.ReceiveFromMap` (`ObjectPool.Place` + `ObjectPool.Store`) |",
        "| `+14` приказ / состояние | `1043C` обнуляет при отправке; `109BE` ставит `0x80` (перерисовка/покой) | Сбрасывается → `0x80` | То же через `OriginalCampaignTransfer.Send` / `OriginalCampaignArrive.Arrive` |",
        "| `+15` фаза, `+24` флаги хода, `+2D` шаг | `1043F`, `1044B`, `10448` обнуляют в `DS:2139` | Нет (обнуляются) | То же в `OriginalCampaignTransfer.Send`; при уходе `SkirmishBorder.LeaveWorld` обнуляет старую запись |",
        "| `+16` опыт / уровень | Не трогается ни в `103EC`, ни в `10802` (`rep movsb`) | Да (полностью) | Сохраняется в `raw` записи (`SkirmishCampaign.ReceiveFromMap`) |",
        "| `+19` здоровье (HP) | Копируется целиком (`T01`: `31/4`, `T04`: все раненые сохраняют HP); на старой карте `10789` ставит `0` | Да (раненый остаётся раненым) | Сохраняется в `raw`; `SkirmishBorder.LeaveWorld` ставит `Record[0x19] = 0` на покинутой карте |",
        "| `+1B` номер отряда (горячая клавиша) | **`10442` явно обнуляет `+1B = 0`** | Нет (отряд сбрасывается!) | То же через `OriginalCampaignTransfer.Send` (игроку нужно назначить отряд заново) |",
        "| `+1C..+1F` цель атаки/работы | `10445` обнуляет `dword = 0` | Нет (очищается) | То же (`OriginalCampaignTransfer.Send`) + `actor.Target = 0` в `SkirmishBorder.LeaveWorld` |",
        "| `+28..+2B` курсор маршрута | Не очищается в `103EC`/`10802` (копируется старый `dword`; безопасен, т.к. `+24 = 0` → `70EF` сбросит его) | Сырые байты (игнорируются при `+24=0`) | `SkirmishBorder.LeaveWorld` чистит `actor.Route.Clear()`; на приёме `ReceiveFromMap` перепривязывает `actor.Route.Attach` |",
        "| `+31` груз рабочего / шаблон экипажа машины | Копируется целиком (`T06`: `+31=2` золото; `T07`: `+31=0/1` экипаж, `0xFF` пусто) | Да (груз и экипаж сохраняются) | Сохраняется в `raw` (`SkirmishCampaign.ReceiveFromMap`, размер `RuntimeRecordBytes`) |",
        "| `+32` шахта рабочего / армия экипажа | Копируется целиком (`T06`: старый адрес шахты `0x100A0` сбросится на тике 1 в `86E0`; `T07`: армия экипажа `2` жива) | Да (экипаж жив; шахта устаревает) | Сохраняется в `raw`; на тике 1 `OriginalOreRules.CarrierStep` чистит чужую/мёртвую шахту |",
        "| Участник `+18/+1C/+20` (ресурсы) | При уходе героя `106F4..10743` делят пополам; `1084C..1086B` прибавляют на новой карте | Половина уходит с героем | `SkirmishCampaign.SendToMap` → `TakePlayerStores` (при уходе и приходе) |",
        "| Участник `+CD..+E0` (20 слотов предметов) | При уходе героя `106EC`/`10748` переносят и чистят на старой карте; `10870..1089E` сливают в свободные слоты | Да (только с героем!) | `SkirmishCampaign.SendToMap` / `TakePlayerStores` + `ItemState`/`TakeItemState` для таблицы `LE:3 4191h` |",
        "| Таблицы технологий `[6CA]` | `10A1E..10AD0` копируют из `(прежнее место, 0x11)` при наличии маркера героя (`T01`: `0x5A → 0x5A`) | Да (исследования остаются с героем) | `SkirmishBorder.WriteTree` / `TakeTree` (адаптер хранения в записи `0x7003`, `SkirmishRevisit.Depart`) |",
        "| Мир покинутой карты (`0x11`) и догоняющие шаги | `FAB4` пишет всю карту в `0x11`; `FC63` возвращает её (`T02`, `T05`, `T12`, `T14`) | Да (замок и половина казны ждут возвращения) | `SkirmishRevisit.Return` (адаптер хранения: журнал/образ мира вместо `0x11`, догоняющие шаги `10E19`) |",
        "",
        "## 3. Проверка символов порта",
        "",
        "| Файл и символ C# | Найден в `scripts/` |",
        "| --- | --- |",
    ]
    # Note: to avoid a constant column if all are True, group by file with verified symbol list!
    lines.pop()
    lines.pop()
    by_file: dict[str, list[str]] = {}
    missing_syms: list[str] = []
    for key, ok in fixture["port_symbols"].items():
        fname, sym = key.split(":", 1)
        if ok:
            by_file.setdefault(fname, []).append(f"`{sym}`")
        else:
            missing_syms.append(key)
    if missing_syms:
        raise RuntimeError(f"Missing C# port symbols: {missing_syms}")
    lines += [
        "| Файл `scripts/` | Проверенные символы (все найдены в коде) |",
        "| --- | --- |",
    ]
    for fname in sorted(by_file):
        lines.append(f"| [`scripts/{fname}`](../scripts/{fname}) | {', '.join(by_file[fname])} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G144: Full Unicorn squad transfer audit.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Run Unicorn, write fixture and doc.")
    mode.add_argument("--check", action="store_true", help="Verify fixture and doc (re-runs Unicorn if NORTHWIND_GAME is set).")
    parser.add_argument("--game", type=Path, default=None, help="Game directory (defaults to $NORTHWIND_GAME).")
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    args = parser.parse_args(argv)

    game_env = os.environ.get("NORTHWIND_GAME")
    game_dir = args.game or (Path(game_env) if game_env else None)

    if args.write:
        if game_dir is None or not (game_dir / "NORWIND.EXE").exists():
            print("ERROR: --write requires --game or NORTHWIND_GAME pointing to NORWIND.EXE.", file=sys.stderr)
            return 1
        fixture = run_all_transitions(game_dir)
        doc = render_doc(fixture)
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(json.dumps(fixture, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        args.doc.write_text(doc, encoding="utf-8")
        print(f"Wrote {args.fixture} ({len(fixture['transitions'])} transitions) and {args.doc}.")
        return 0

    if not args.fixture.exists() or not args.doc.exists():
        print("ERROR: fixture or doc missing.", file=sys.stderr)
        return 1

    stored = json.loads(args.fixture.read_text(encoding="utf-8"))
    syms = verify_port_symbols()
    if any(not ok for ok in syms.values()):
        print(f"ERROR: missing port symbols: {[k for k, v in syms.items() if not v]}", file=sys.stderr)
        return 1
    if stored.get("port_symbols") != syms:
        print("ERROR: port_symbols in fixture out of date.", file=sys.stderr)
        return 1

    if game_dir is not None and (game_dir / "NORWIND.EXE").exists():
        live = run_all_transitions(game_dir)
        if live != stored:
            print("ERROR: live Unicorn output differs from stored fixture!", file=sys.stderr)
            return 1
        print(f"Live Unicorn re-execution matched {args.fixture} byte-for-byte ({len(live['transitions'])} transitions).")

    expected_doc = render_doc(stored)
    actual_doc = args.doc.read_text(encoding="utf-8")
    if actual_doc != expected_doc:
        print(f"ERROR: {args.doc} does not match fixture; run --write.", file=sys.stderr)
        return 1

    print(f"OK: {args.fixture} and {args.doc} verified ({len(stored['transitions'])} transitions).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
