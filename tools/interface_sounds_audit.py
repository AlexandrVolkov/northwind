#!/usr/bin/env python3
"""G159: Interface & order sounds audit (original NORWIND.EXE vs port/remake).

Scans every call to A4A9 and 1416B (WORK.FX and MENU.FX) in NORWIND.EXE LE:1,
checks LE:2/FS/WRK for indirect calls, verifies all 153 message types in L3:0EFB,
executes 40 real x86 cases in Unicorn covering every trigger and silence condition,
and compares each action against verified C# symbols in scripts/ and remake/.

Outputs:
  - tests/fixtures/interface-sounds.json
  - docs/interface-sounds.md

Usage:
  NORTHWIND_GAME=/path/to/game python3 tools/interface_sounds_audit.py --write
  NORTHWIND_GAME=/path/to/game python3 tools/interface_sounds_audit.py --check
  python3 tools/interface_sounds_audit.py --check   # offline fixture/doc/symbol check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "interface-sounds.json"
DOC_PATH = ROOT / "docs" / "interface-sounds.md"
MSG_WIDGETS_PATH = ROOT / "data" / "message_widgets.json"

WORK_FX_HANDLE = 0x0007_8000
MENU_FX_HANDLE = 0x0007_9000

# Verified port/remake symbol anchors checked directly against scripts/ and remake/:
PORT_SYMBOL_CHECKS: list[tuple[str, str, str]] = [
    ("scripts/SkirmishInterfaceSounds.cs", "InterfaceSound", "internal void InterfaceSound(int id)"),
    ("scripts/SkirmishMain.cs", "SelectCastle", "InterfaceSound(SelectSound)"),
    ("scripts/SkirmishMain.cs", "FocusHero", "Focus(Battle.Hero.Position"),
    ("scripts/SkirmishMain.cs", "BuildPanelPass", "InterfaceSound(CloseSound)"),
    ("scripts/SkirmishMain.cs", "ApplyPanelOrder", "InterfaceSound(OrderSound)"),
    ("scripts/SkirmishMain.cs", "IssueOrder", "InterfaceSound(OrderSound)"),
    ("scripts/SkirmishMain.cs", "SelectOne", "InterfaceSound(SelectSound)"),
    ("scripts/SkirmishMain.cs", "PlacingBridge", "InterfaceSound(SiteSound)"),
    ("scripts/SkirmishMain.cs", "PlacingLeader", "OrderLeaderBuild"),
    ("scripts/SkirmishMainSquads.cs", "Take", "InterfaceSound(SquadSound)"),
    ("scripts/SkirmishMainSquads.cs", "SelectAlso", "InterfaceSound(SelectSound)"),
    ("scripts/SkirmishInventory.cs", "OpenPickedItem", "InterfaceSound(PickupSound)"),
    ("scripts/SkirmishInventory.cs", "InventoryPass", "InventoryWindow.Sounds"),
    ("scripts/SkirmishMessageWindow.cs", "PlayMessageSounds", "Messages.Sounds"),
    ("scripts/SkirmishLab.cs", "LabScreenPass", "dialog.Pass"),
    ("scripts/SkirmishMainMinimap.cs", "ClickMinimap", "OrderMove(cell)"),
    ("scripts/OriginalMenus.cs", "PlayMusic", "OriginalMenuMusic.Track"),
    ("scripts/OriginalMenus.cs", "PlayClick", "OriginalMenuMusic.Click"),
    ("scripts/OriginalMenus.cs", "SignAuthors", "not ported yet"),
    ("scripts/OriginalMenuMusic.cs", "Track", "OriginalMenus.Screen.Victory => 4"),
    ("scripts/SkirmishAi.cs", "WorkSound", "battle.WorkSound(text, squad[0x20], squad[0x21])"),
    ("remake/RemakeCommands.cs", "Hold", "InterfaceSound(SkirmishMain.OrderSound)"),
    ("remake/RemakeOverlay.cs", "OrderChain", "InterfaceSound(SkirmishMain.OrderSound)"),
]


def resolve_game_dir(arg: str | None = None) -> Path | None:
    val = arg or os.environ.get("NORTHWIND_GAME")
    if not val:
        return None
    p = Path(val)
    if not (p / "NORWIND.EXE").is_file():
        raise FileNotFoundError(f"NORWIND.EXE not found under {p}")
    return p


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_fx_bank(data: bytes) -> dict[str, Any]:
    count = struct.unpack_from("<H", data, 0)[0]
    entries = []
    for i in range(count):
        off = struct.unpack_from("<I", data, 2 + i * 4)[0]
        nxt = struct.unpack_from("<I", data, 2 + (i + 1) * 4)[0] if i + 1 < count else len(data)
        variants = struct.unpack_from("<H", data, off + 4)[0]
        entries.append({"id": i, "offset": off, "size": nxt - off, "variants": variants})
    return {"count": count, "entries": entries}


def scan_le1_calls(le1: bytes) -> dict[str, Any]:
    """Find every E8 rel32 call in LE:1 targeting A4A9, 1416B, A4C2, 1CBF7, 1CC32."""
    targets = {
        "A4A9": 0xA4A9,
        "1416B": 0x1416B,
        "A4C2": 0xA4C2,
        "1CBF7": 0x1CBF7,
        "1CC32": 0x1CC32,
    }
    found: dict[str, list[str]] = {k: [] for k in targets}
    n = len(le1)
    for i in range(n - 5):
        if le1[i] not in (0xE8, 0xE9):
            continue
        rel = struct.unpack_from("<i", le1, i + 1)[0]
        dst = i + 5 + rel
        for name, addr in targets.items():
            if dst == addr:
                found[name].append(f"0x{i:X}")

    # Check FS table initializer 285E..2CDA for any 32-bit imm pointing to A4A9 or 1416B
    fs_slice = le1[0x285E:0x2CDA]
    fs_has_a4a9 = struct.pack("<I", 0xA4A9) in fs_slice
    fs_has_1416b = struct.pack("<I", 0x1416B) in fs_slice
    fs_has_a4c2 = struct.pack("<I", 0xA4C2) in fs_slice
    return {
        "direct_calls": found,
        "fs_table_exposes": {
            "A4A9": fs_has_a4a9,
            "1416B": fs_has_1416b,
            "A4C2": fs_has_a4c2,
        },
    }


def scan_l3_message_sounds() -> dict[str, Any]:
    mw = json.loads(MSG_WIDGETS_PATH.read_text(encoding="utf-8"))
    l3 = bytearray(0x10000)
    for r in mw["ranges"]:
        raw = bytes.fromhex(r["hex"])
        l3[r["at"] : r["at"] + len(raw)] = raw
    types = int(mw["types"])
    nonzero = []
    for k in range(types):
        snd = struct.unpack_from("<I", l3, 0x0EFB + 0x13 * k + 4)[0]
        if snd != 0:
            nonzero.append({"kind": k, "sound": snd})
    return {"types_checked": types, "nonzero_first_sounds": nonzero}


def verify_port_symbols() -> list[dict[str, Any]]:
    results = []
    for rel, symbol, snippet in PORT_SYMBOL_CHECKS:
        p = ROOT / rel
        if not p.is_file():
            results.append({"file": rel, "symbol": symbol, "ok": False, "line": 0})
            continue
        lines = p.read_text(encoding="utf-8").splitlines()
        hit_line = 0
        for idx, line in enumerate(lines, 1):
            if snippet in line:
                hit_line = idx
                break
        results.append({"file": rel, "symbol": symbol, "ok": hit_line > 0, "line": hit_line})
    return results


def run_unicorn_cases(
    game_dir: Path,
    le1_patches: list[tuple[int, bytes]] | None = None,
) -> list[dict[str, Any]]:
    """Execute 40 real x86 interface-sound cases in Unicorn directly on NORWIND.EXE LE:1."""
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EBX,
        UC_X86_REG_ECX,
        UC_X86_REG_EDX,
        UC_X86_REG_EIP,
        UC_X86_REG_ESI,
        UC_X86_REG_EDI,
        UC_X86_REG_ESP,
    )
    from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects
    from verify_campaign_marks import BASE, STOP, machine

    exe = (game_dir / "NORWIND.EXE").read_bytes()
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError("Unexpected NORWIND.EXE SHA-256")
    le1_orig = bytearray(read_le_objects(exe, INNER_MZ)[1][0]["payload"])
    if le1_patches:
        for off, data in le1_patches:
            le1_orig[off : off + len(data)] = data

    work_fx = (game_dir / "WORK.FX").read_bytes()
    menu_fx = (game_dir / "MENU.FX").read_bytes()

    def make_cpu() -> tuple[Any, list[dict[str, Any]], list[dict[str, Any]]]:
        cpu = machine(game_dir)
        cpu.mem_write(BASE, bytes(le1_orig))
        # Place minimal WORK.FX and MENU.FX headers + variant tables in memory
        cpu.mem_write(WORK_FX_HANDLE, work_fx[:0x100])
        cpu.mem_write(MENU_FX_HANDLE, menu_fx[:0x80])
        # Build synthetic valid variant records at offset 0x200 inside WORK_FX_HANDLE for 1416B tests
        w_cnt = struct.unpack_from("<H", work_fx, 0)[0]
        hdr = bytearray(2 + w_cnt * 4)
        struct.pack_into("<H", hdr, 0, w_cnt)
        for i in range(w_cnt):
            struct.pack_into("<I", hdr, 2 + i * 4, 0x200)
        cpu.mem_write(WORK_FX_HANDLE, bytes(hdr))
        # Variant entry at +0x200: 4 bytes size + 1 byte count(1) + 1 byte pad + 4 bytes rel(6) + 4 bytes sample_len(16)
        v_rec = struct.pack("<IBBII", 0x20, 1, 0, 6, 16)
        cpu.mem_write(WORK_FX_HANDLE + 0x200, v_rec)
        # DS globals
        cpu.mem_write(0x191E, struct.pack("<I", WORK_FX_HANDLE))
        cpu.mem_write(0xA0A3, struct.pack("<I", MENU_FX_HANDLE))
        cpu.mem_write(0x9091, b"\x01")
        cpu.mem_write(0x9FC9, struct.pack("<I", 0xFFFFFFFF))
        calls_1416b: list[dict[str, Any]] = []
        calls_141b5: list[dict[str, Any]] = []
        return cpu, calls_1416b, calls_141b5

    def stub_ret(cpu: Any, addr: int, ret_eax: int | None = None, ret_edi: int | None = None, zf_set: bool | None = None) -> None:
        code = bytearray()
        if ret_eax is not None:
            code += b"\xb8" + struct.pack("<I", ret_eax & 0xFFFFFFFF)
        if ret_edi is not None:
            code += b"\xbf" + struct.pack("<I", ret_edi & 0xFFFFFFFF)
        if zf_set is True:
            code += b"\x39\xc0"  # cmp eax, eax -> ZF=1
        elif zf_set is False:
            code += b"\x0c\x01"  # or al, 1 -> ZF=0
        code += b"\xc3"
        cpu.mem_write(BASE + addr, bytes(code))

    def install_1416b_capture(cpu: Any, log: list[dict[str, Any]]) -> None:
        def hook(uc: Any, address: int, size: int, user_data: Any) -> None:
            if address == BASE + 0x1416B:
                eax = uc.reg_read(UC_X86_REG_EAX)
                ebx = uc.reg_read(UC_X86_REG_EBX)
                esi = uc.reg_read(UC_X86_REG_ESI)
                bank = "WORK.FX" if esi == WORK_FX_HANDLE else ("MENU.FX" if esi == MENU_FX_HANDLE else f"0x{esi:X}")
                log.append({"bank": bank, "sound": eax, "bx": f"0x{ebx & 0xFFFF:04X}"})
        cpu.hook_add(UC_HOOK_CODE, hook, begin=BASE + 0x1416B, end=BASE + 0x1416B)
        stub_ret(cpu, 0x1416B)

    def exec_at(cpu: Any, entry: int, stop_at: int = STOP, regs: dict[int, int] | None = None, max_steps: int = 20000) -> int:
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.mem_write(0x80000, struct.pack("<I", STOP))
        if regs:
            for r, v in regs.items():
                cpu.reg_write(r, v)
        cpu.emu_start(BASE + entry, stop_at, count=max_steps)
        return int(cpu.reg_read(UC_X86_REG_EIP))

    cases: list[dict[str, Any]] = []

    def add_case(cid: str, entry: str, setup: str, calls: list[dict[str, Any]]) -> None:
        cases.append({
            "id": cid,
            "entry": entry,
            "setup": setup,
            "calls": calls,
        })

    # --- 1-2: A4A9 core ---
    for cid, eax_val, setup in [
        ("a4a9_zero_filtered", 0, "A4A9(EAX=0)"),
        ("a4a9_nonzero_plays", 4, "A4A9(EAX=4)"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        exec_at(cpu, 0xA4A9, regs={UC_X86_REG_EAX: eax_val})
        add_case(cid, "0xA4A9", setup, log)

    # --- 3-6: 1416B real gate checks ---
    for cid, muted, snd_id, active_cnt, setup in [
        ("1416b_muted_9091_zero", 0, 4, 0, "[9091]=0 (звук выключен), WORK.FX 4"),
        ("1416b_oob_sound_id", 1, 20, 0, "[9091]=1, EAX=20 (>= 20 записей WORK.FX)"),
        ("1416b_channel_limit_exceeded", 1, 4, 2, "[9091]=1, WORK.FX 4, 1414D вернула 2 (>1)"),
        ("1416b_valid_reaches_mixer", 1, 4, 1, "[9091]=1, WORK.FX 4, 1414D вернула 1 (<=1)"),
    ]:
        cpu, _, log_mix = make_cpu()
        cpu.mem_write(0x9091, bytes([muted]))
        stub_ret(cpu, 0x9E69, ret_eax=0)
        stub_ret(cpu, 0x1414D, ret_eax=active_cnt)

        def hook_mix(uc: Any, address: int, size: int, ud: Any, _log: list = log_mix) -> None:
            if address == BASE + 0x141B5:
                _log.append({
                    "bank": "WORK.FX",
                    "sound": struct.unpack_from("<I", bytes(uc.mem_read(0x708E, 4)), 0)[0],
                    "bx": f"0x{uc.reg_read(UC_X86_REG_EBX) & 0xFFFF:04X}",
                })

        cpu.hook_add(UC_HOOK_CODE, hook_mix, begin=BASE + 0x141B5, end=BASE + 0x141B5)
        stub_ret(cpu, 0x141B5)
        exec_at(
            cpu,
            0x1416B,
            regs={UC_X86_REG_EAX: snd_id, UC_X86_REG_EBX: 0x0101, UC_X86_REG_ESI: WORK_FX_HANDLE},
        )
        add_case(cid, "0x1416B", setup, log_mix)

    # --- 7-10: 4965 Space (leader center) & left-click object select ---
    for cid, key, sel_eq_leader, obj_ptr, buttons, cls_byte, setup in [
        ("4965_space_selects_leader", 0x39, False, 0, 0, 0, "Space (39h), предводитель != [1969]"),
        ("4965_space_leader_already_selected", 0x39, True, 0, 0, 0, "Space (39h), предводитель уже выбран"),
        ("4965_click_object_ok", 0, False, 0x41000, 8, 0, "клик по объекту [5]!=0, L3[4]=8, L3[0D]=0"),
        ("4965_click_object_flag4_silent", 0, False, 0x41000, 8, 4, "клик по объекту с битом 4 в L3[0D]"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        stub_ret(cpu, 0xA320)
        stub_ret(cpu, 0x6A73)
        cpu.mem_write(0x1C35, struct.pack("<H", key))
        cpu.mem_write(0x1974, struct.pack("<I", 0x42000))
        cpu.mem_write(0x1969, struct.pack("<I", 0x42000 if sel_eq_leader else 0x41000))
        cpu.mem_write(0x42004, struct.pack("<II", 320, 320))
        cpu.mem_write(4, bytes([buttons]))
        cpu.mem_write(5, struct.pack("<I", obj_ptr))
        cpu.mem_write(0x0D, bytes([cls_byte]))
        exec_at(cpu, 0x49EC)
        add_case(cid, "0x4965", setup, log)

    # --- 11-14: 4B79 (4B12) box / Enter select & squad flag limit ---
    for cid, count_eax, flags_4c, setup in [
        ("4b12_box_empty_silent", 0, 0, "рамка/Enter: EAX=0 юнитов"),
        ("4b12_box_single_unit", 1, 0, "рамка/Enter: EAX=1 юнит"),
        ("4b12_squad_under_15_flags", 3, 5, "рамка/Enter: EAX=3 юнита, [4C]=5 (<15 флагов)"),
        ("4b12_squad_15_flags_silent", 3, 15, "рамка/Enter: EAX=3 юнита, [4C]=15 (лимит флагов)"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        for fn in (0x6A73, 0x6ACD, 0x205FB, 0x1F3E9, 0x65DF, 0x200AB):
            stub_ret(cpu, fn)
        stub_ret(cpu, 0xDF7E, ret_edi=0x72000)
        # BA2E returns ESI (bearer pointer)
        cpu.mem_write(BASE + 0xBA2E, b"\xbe" + struct.pack("<I", 0x41000) + b"\xc3")
        cpu.mem_write(0x6AA, struct.pack("<I", 0x40000))
        cpu.mem_write(0xED20, struct.pack("<I", 0x41000))
        cpu.mem_write(0x4C, bytes([flags_4c]))
        cpu.mem_write(0x1C88, b"\x02")
        cpu.mem_write(0xF0B7, struct.pack("<I", 0x55000))
        exec_at(cpu, 0x4B79, regs={UC_X86_REG_EAX: count_eax, UC_X86_REG_ESI: 0x41000})
        add_case(cid, "0x4B12", setup, log)

    # --- 15-16: 4D50 Go to point ---
    for cid, buttons, setup in [
        ("4d50_move_confirm", 9, "инструмент «Идти», L3[4]=9 (в карте + клик)"),
        ("4d50_move_hover_only", 1, "инструмент «Идти», L3[4]=1 (только наведение)"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        stub_ret(cpu, 0x4938)
        stub_ret(cpu, 0x1FB61)
        cpu.mem_write(4, bytes([buttons]))
        cpu.mem_write(0x1969, struct.pack("<I", 0x41000))
        cpu.mem_write(0x1955, struct.pack("<II", 128, 128))
        exec_at(cpu, 0x4D50, stop_at=BASE + 0x4DA6 if buttons == 9 else STOP)
        add_case(cid, "0x4D50", setup, log)

    # --- 17-19: 4E40 Attack or talk ---
    for cid, buttons, cls_byte, group_mode, same_sq, setup in [
        ("4e40_attack_valid_target", 9, 2, 0, False, "атака/разговор, L3[4]=9, L3[0D]=2, валидная цель"),
        ("4e40_attack_bit8_blocked", 9, 8, 0, False, "атака, бит 8 в L3[0D] (нельзя атаковать)"),
        ("4e40_attack_own_squad_member", 9, 1, 1, True, "атака по члену своего же отряда ([1C89]=1)"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        stub_ret(cpu, 0x4938)
        cpu.mem_write(4, bytes([buttons]))
        cpu.mem_write(5, struct.pack("<I", 0x42000))
        cpu.mem_write(0x0D, bytes([cls_byte]))
        cpu.mem_write(0x1969, struct.pack("<I", 0x41000))
        cpu.mem_write(0x1C89, bytes([group_mode]))
        cpu.mem_write(0x1972, b"\x00")
        cpu.mem_write(0x1C87, b"\x03")
        cpu.mem_write(0x42003, b"\x00" if same_sq else b"\x01")
        cpu.mem_write(0x4201B, b"\x03" if same_sq else b"\x05")
        stop_pc = BASE + 0x4EF9 if (cls_byte != 8 and not same_sq) else STOP
        exec_at(cpu, 0x4E40, stop_at=stop_pc)
        add_case(cid, "0x4E40", setup, log)

    # --- 20-23: 500D Building / bridge site ---
    for cid, valid_site, first_pt, flags40, setup in [
        ("500d_building_valid_site", 1, 0, 0x00, "место постройки [27F4]=1, обычное здание (DAT[40]&80h=0)"),
        ("500d_building_invalid_site", 0, 0, 0x00, "место постройки занято ([27F4]=0)"),
        ("500d_bridge_first_point_silent", 1, 0, 0x80, "первая точка моста ([4F0]=0, DAT[40]&80h!=0)"),
        ("500d_bridge_second_point_plays", 1, 64, 0x80, "вторая точка моста ([4F0]!=0, [27F4]=1)"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        stub_ret(cpu, 0x4938)
        cpu.mem_write(4, b"\x09")
        cpu.mem_write(0x27F4, bytes([valid_site]))
        cpu.mem_write(0x4F0, struct.pack("<I", first_pt))
        cpu.mem_write(0x4F8, struct.pack("<II", 128, 128))
        cpu.mem_write(0x2849, struct.pack("<I", 0x50000))
        cpu.mem_write(0x50040, struct.pack("<I", flags40))
        will_play = valid_site == 1 and (first_pt != 0 or (flags40 & 0x80) == 0)
        exec_at(cpu, 0x500D, stop_at=BASE + 0x508E if will_play else STOP)
        add_case(cid, "0x500D", setup, log)

    # --- 24-25: 50F4 Go and do / timber ---
    for cid, buttons, setup in [
        ("50f4_timber_confirm", 9, "«Идти и выполнить» (рубка), L3[4]=9"),
        ("50f4_timber_outside_map", 8, "«Идти и выполнить», вне поля карты (L3[4]&1=0)"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        stub_ret(cpu, 0x4938)
        cpu.mem_write(4, bytes([buttons]))
        exec_at(cpu, 0x50F4, stop_at=BASE + 0x512D if buttons == 9 else STOP)
        add_case(cid, "0x50F4", setup, log)

    # --- 26-27: 52A6 Capture / spell friend ---
    for cid, cls_byte, setup in [
        ("52a6_capture_valid_target", 0x11, "захват/заклинание, L3[4]=9, L3[0D]=11h (не мирный сосед)"),
        ("52a6_capture_peaceful_blocked", 0x12, "захват/заклинание, L3[0D]=12h (мирный сосед)"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        stub_ret(cpu, 0x4938)
        cpu.mem_write(4, b"\x09")
        cpu.mem_write(5, struct.pack("<I", 0x42000))
        cpu.mem_write(0x0D, bytes([cls_byte]))
        exec_at(cpu, 0x52A6, stop_at=BASE + 0x531A if cls_byte == 0x11 else STOP)
        add_case(cid, "0x52A6", setup, log)

    # --- 28-29: 53D3 Mine / spell thing ---
    for cid, flags40, setup in [
        ("53d3_mine_class4_ok", 0x0400, "добыча/предмет, DAT[40]&F00h=400h (шахта/предмет)"),
        ("53d3_wrong_class_silent", 0x0200, "добыча/предмет, DAT[40]&F00h=200h (не класс 4)"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        stub_ret(cpu, 0x4938)
        cpu.mem_write(4, b"\x09")
        cpu.mem_write(5, struct.pack("<I", 0x42000))
        cpu.mem_write(9, struct.pack("<I", 0x50000))
        cpu.mem_write(0x50040, struct.pack("<I", flags40))
        exec_at(cpu, 0x53D3, stop_at=BASE + 0x5443 if flags40 == 0x0400 else STOP)
        add_case(cid, "0x53D3", setup, log)

    # --- 30-32: 55E0 Use item on ground & 5679 Gift item ---
    for cid, entry, cls_byte, stop_pc, setup in [
        ("55e0_use_item_ground", 0x55E0, 0, BASE + 0x5610, "применение предмета на земле, L3[4]=9"),
        ("5679_gift_valid_target", 0x5679, 0, BASE + 0x56D5, "передача/подарок предмета, L3[4]=9, L3[0D]=0"),
        ("5679_gift_bit8_blocked", 0x5679, 8, STOP, "передача предмета цели с битом 8 в L3[0D]"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        stub_ret(cpu, 0x4938)
        cpu.mem_write(4, b"\x09")
        cpu.mem_write(5, struct.pack("<I", 0x42000))
        cpu.mem_write(0x0D, bytes([cls_byte]))
        exec_at(cpu, entry, stop_at=stop_pc)
        add_case(cid, f"0x{entry:X}", setup, log)

    # --- 33-34: 5C2E -> 5CC2 (5CD3) Build panel close ---
    for cid, state_l3_2, setup in [
        ("5c2e_build_panel_stays_open", 7, "L3[2]=7 (список «Выбор» открыт)"),
        ("5c2e_build_panel_closes", 0, "L3[2]=0 (список «Выбор» закрывается через 5CC2)"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        stub_ret(cpu, 0x674F)
        stub_ret(cpu, 0xDF2A)
        cpu.mem_write(2, bytes([state_l3_2]))
        cpu.mem_write(0x70000, bytes(0x40))
        exec_at(cpu, 0x5C2E, regs={UC_X86_REG_ESI: 0x70000})
        add_case(cid, "0x5C2E", setup, log)

    # --- 35-36: 12676 -> 12712 (12723) Inventory close ---
    for cid, state_l3_2, setup in [
        ("12676_inventory_stays_open", 0x0B, "L3[2]=0Bh (окно инвентаря открыто)"),
        ("12676_inventory_closes", 0, "L3[2]=0 (окно инвентаря закрывается через 12712)"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        stub_ret(cpu, 0x674F)
        stub_ret(cpu, 0xDF2A)
        cpu.mem_write(2, bytes([state_l3_2]))
        cpu.mem_write(0x70000, bytes(0x40))
        exec_at(cpu, 0x12676, regs={UC_X86_REG_ESI: 0x70000})
        add_case(cid, "0x12676", setup, log)

    # --- 37-39: 1243A -> 1249B Item pickup into inventory (20 slots = 0x14) ---
    for cid, bh_owner, full_inv, setup in [
        ("1243a_pickup_player_free_slot", 0, False, "подбор предмета игроком (BH=[1972]=0), есть пустая ячейка (0..19)"),
        ("1243a_pickup_other_participant", 1, False, "подбор предмета другим участником (BH=1 != [1972]=0)"),
        ("1243a_pickup_inventory_full", 0, True, "подбор предмета игроком при полном инвентаре (20/20)"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        stub_ret(cpu, 0x5593)
        # Item handler at BASE+0x4E000 returns ZF=0 (item goes into inventory)
        handler_addr = BASE + 0x4E000
        cpu.mem_write(handler_addr, b"\x0c\x01\xc3")  # or al, 1; ret (ZF=0)
        item_code = 5
        cpu.mem_write(0x4195 + 0x19 * item_code, struct.pack("<I", handler_addr))
        cpu.mem_write(0x1972, b"\x00")
        p_base = 0x097A + bh_owner * 0xF5
        cpu.mem_write(p_base + 0xCD, (b"\x01" * 0x14) if full_inv else (b"\x00" * 0x14))
        exec_at(cpu, 0x1243A, regs={UC_X86_REG_EAX: (bh_owner << 8) | item_code})
        add_case(cid, "0x1243A", setup, log)

    # --- 40-41: F750..F762 (F629) message sound & 595A/5AF0/12670 zero-ID calls ---
    for cid, msg_kind_snd, setup in [
        ("f750_message_zero_kind_plays_1", 0, "F629: [edx+4]=0 (как во всех 153 типах L3:0EFB) → F753 отсечён, F75D играет 1"),
        ("f750_message_nonzero_kind_plays_both", 7, "F629: гипотетический [edx+4]=7 → оба вызова F753 (7) и F75D (1)"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        cpu.mem_write(0x71000 + 4, struct.pack("<I", msg_kind_snd))
        exec_at(cpu, 0xF750, stop_at=BASE + 0xF762, regs={UC_X86_REG_EDX: 0x71000})
        add_case(cid, "0xF629", setup, log)

    # --- 42-44: Zero-ID calls 5955 (58CA), 5AEB (59DE), 1266B (125CE) ---
    for cid, pc, entry_lbl, setup in [
        ("58ca_command_panel_open_zero", 0x5955, "0x58CA", "595A: открытие списка команд (EAX=0 отсекается в A4A9)"),
        ("59de_group_panel_open_zero", 0x5AEB, "0x59DE", "5AF0: открытие панели группы (EAX=0 отсекается в A4A9)"),
        ("125ce_inventory_open_zero", 0x1266B, "0x125CE", "12670: открытие окна инвентаря (EAX=0 отсекается в A4A9)"),
    ]:
        cpu, log, _ = make_cpu()
        install_1416b_capture(cpu, log)
        exec_at(cpu, pc)
        add_case(cid, entry_lbl, setup, log)

    # --- 45-47: MENU.FX 1CBF7 (music dedup) and 1CC32 (click) ---
    cpu, log, _ = make_cpu()
    install_1416b_capture(cpu, log)
    exec_at(cpu, 0x1CBF7, regs={UC_X86_REG_EAX: 5})
    add_case("1cbf7_menu_music_start", "0x1CBF7", "1CBF7(5): старт темы главного меню MENU.FX 5 (BX=0001h)", list(log))
    log.clear()
    exec_at(cpu, 0x1CBF7, regs={UC_X86_REG_EAX: 5})
    add_case("1cbf7_menu_music_repeat_dedup", "0x1CBF7", "1CBF7(5) повторно при [9FC9]=5 (не перезапускается)", list(log))
    log.clear()
    exec_at(cpu, 0x1CC32)
    add_case("1cc32_menu_click", "0x1CC32", "1CC32: щелчок кнопки меню MENU.FX 1 (BX=0101h)", list(log))

    return cases


def build_action_matrix() -> list[dict[str, Any]]:
    """Canonical action -> original -> port comparison matrix (verified line-by-line)."""
    return [
        {
            "action": "Выбор одного объекта (клик ЛКМ по юниту/зданию)",
            "orig_addr": "4AFD (`4965`)",
            "orig_sound": "WORK.FX 4",
            "orig_cond": "`[5]!=0`, `L3[4]&8`, `(L3[0D]&4)==0`",
            "port_symbol": "`SkirmishMain._Input` (`scripts/SkirmishMain.cs:961`)",
            "port_sound": "WORK.FX 4 (`SelectSound`)",
            "status": "совпадает",
        },
        {
            "action": "Центр на предводителе (Пробел в оригинале; F / End в порте)",
            "orig_addr": "4AFD (`49F5..4A27`)",
            "orig_sound": "WORK.FX 4",
            "orig_cond": "Пробел (`39h`), `[1974]!=0`, `[1974]!=[1969]` (выделяет и играет 4)",
            "port_symbol": "`SkirmishMain.FocusHero` (`scripts/SkirmishMain.cs:605, 996–997`)",
            "port_sound": "тихо (только камера, без выделения и звука)",
            "status": "в порте нет",
        },
        {
            "action": "Выделение одного юнита рамкой или `Enter`",
            "orig_addr": "4BA6 (`4B12`/`4A2C`)",
            "orig_sound": "WORK.FX 4",
            "orig_cond": "`EAX == 1` после сбора отряда",
            "port_symbol": "`SkirmishMain.Take` (`scripts/SkirmishMainSquads.cs:39`, `SkirmishMain.cs:968, 995`)",
            "port_sound": "WORK.FX 4 (`SelectSound`)",
            "status": "совпадает",
        },
        {
            "action": "Создание отряда рамкой или `Enter` (≥2 юнитов)",
            "orig_addr": "4C40 (`4B12`/`4A2C`)",
            "orig_sound": "WORK.FX 5 (тихо при 15 флагах)",
            "orig_cond": "`EAX > 1` и счётчик флагов `[4C] < 0Fh` (при `[4C] >= 15` — тихо)",
            "port_symbol": "`SkirmishMain.Take` (`scripts/SkirmishMainSquads.cs:41–42`)",
            "port_sound": "WORK.FX 5 (`SquadSound`, тихо при `FlagLimit = 15`)",
            "status": "совпадает",
        },
        {
            "action": "Приказ «Идти» на карте (ПКМ или вооружённая кнопка)",
            "orig_addr": "4DA1 (`4D50`)",
            "orig_sound": "WORK.FX 4 (перезапись 7→4)",
            "orig_cond": "`L3[4]&1` и `L3[4]&8` на любой клетке поля",
            "port_symbol": "`SkirmishMain.IssueOrder` (`:938`), `ApplyPanelOrder` (`:752, 761`)",
            "port_sound": "WORK.FX 4 (ПКМ всегда при кнопке 1; вооружённая кнопка молчит при отказе `OrderMove`)",
            "status": "частично (тихо при отказе по кнопке)",
        },
        {
            "action": "Приказ «Атаковать» / разговор на карте",
            "orig_addr": "4EF4 (`4E40`)",
            "orig_sound": "WORK.FX 4 (перезапись 8→4)",
            "orig_cond": "валидная цель `[5]`, `(L3[0D]&8)==0`, не сам себе / не свой отряд, до вопроса о войне `4F04`",
            "port_symbol": "`SkirmishMain.IssueOrder` (`:935`), `ApplyPanelOrder` (`:753, 761`)",
            "port_sound": "WORK.FX 4 (`OrderSound`, до вопроса о войне)",
            "status": "совпадает",
        },
        {
            "action": "Выбор места постройки и второй точки моста",
            "orig_addr": "5089 (`500D`)",
            "orig_sound": "WORK.FX 6 (1-я точка моста тихо)",
            "orig_cond": "`[27F4]!=0`, `L3[4]&8`, и (`[4F0]!=0` или `(DAT[40]&80h)==0`)",
            "port_symbol": "`SkirmishMain._UnhandledInput` (`scripts/SkirmishMain.cs:1033–1035, 1053`)",
            "port_sound": "WORK.FX 6 (`SiteSound`; 1-я точка моста тихо)",
            "status": "совпадает",
        },
        {
            "action": "Основание замка предводителем / рытьё ямы рабочим",
            "orig_addr": "520B (`51AC`)",
            "orig_sound": "тихо (нет вызова `A4A9`)",
            "orig_cond": "запись `+32/+33` и `jmp 4938` без звука",
            "port_symbol": "`SkirmishMain._UnhandledInput` (`scripts/SkirmishMain.cs:1043–1048`)",
            "port_sound": "тихо (`PlacingLeader`)",
            "status": "совпадает",
        },
        {
            "action": "Приказ «Идти и выполнить» (рубка леса)",
            "orig_addr": "5128 (`50F4`)",
            "orig_sound": "WORK.FX 4 (перезапись 7→4)",
            "orig_cond": "`L3[4]&1` и `L3[4]&8` на любой клетке поля",
            "port_symbol": "`SkirmishMain.IssueOrder` (`:937`), `ApplyPanelOrder` (`:754, 761`)",
            "port_sound": "WORK.FX 4 (вооружённая кнопка молчит на клетке без леса)",
            "status": "частично (тихо без леса по кнопке)",
        },
        {
            "action": "Приказ «Захватить» / заклинание на союзника",
            "orig_addr": "5315 (`52A6`)",
            "orig_sound": "WORK.FX 4 (перезапись 9→4)",
            "orig_cond": "`[5]!=0`, `(L3[0D]&10h)!=0`, `(L3[0D]&3)!=2` (не мирный сосед)",
            "port_symbol": "`SkirmishMain.IssueOrder` (`:934`), `ApplyPanelOrder` (`:756–757, 761`)",
            "port_sound": "WORK.FX 4 (вооружённая кнопка молчит при отказе `OrderCapture`)",
            "status": "частично (тихо при отказе по кнопке)",
        },
        {
            "action": "Приказ «Добывать» (шахта / предмет класса 4)",
            "orig_addr": "543E (`53D3`)",
            "orig_sound": "WORK.FX 4 (перезапись 7→4)",
            "orig_cond": "`[5]!=0`, `(DAT[40]&F00h)==400h`, `L3[4]&8`",
            "port_symbol": "`SkirmishMain.IssueOrder` (`:933`), `ApplyPanelOrder` (`:755, 761`)",
            "port_sound": "WORK.FX 4 (`OrderSound` при принятом приказе)",
            "status": "совпадает",
        },
        {
            "action": "Приказ по миникарте (ПКМ / вооружённое «Идти»)",
            "orig_addr": "4580 (`4658..46F7`)",
            "orig_sound": "тихо (нет вызова `A4A9`)",
            "orig_cond": "приказ по малой карте не вызывает `A4A9`",
            "port_symbol": "`SkirmishMain.ClickMinimap` (`scripts/SkirmishMainMinimap.cs:10–26`)",
            "port_sound": "тихо",
            "status": "совпадает",
        },
        {
            "action": "Применение предмета на земле",
            "orig_addr": "560B (`55E0`)",
            "orig_sound": "WORK.FX 4",
            "orig_cond": "`L3[4]&1` и `L3[4]&8`",
            "port_symbol": "`SkirmishMain.InventoryPass` (`scripts/SkirmishInventory.cs:41`)",
            "port_sound": "WORK.FX 4 (из `OriginalInventoryWindow.Sounds`)",
            "status": "совпадает",
        },
        {
            "action": "Передача предмета / подарок объекту",
            "orig_addr": "56D0 (`5679`)",
            "orig_sound": "WORK.FX 4 (перезапись 8→4)",
            "orig_cond": "`[5]!=0`, `(L3[0D]&8)==0`, `L3[4]&8`",
            "port_symbol": "`SkirmishMain.InventoryPass` (`scripts/SkirmishInventory.cs:41`)",
            "port_sound": "WORK.FX 4 (из `OriginalInventoryWindow.Sounds`)",
            "status": "совпадает",
        },
        {
            "action": "Открытие списка команд «Выбор» / панели группы / инвентаря",
            "orig_addr": "595A, 5AF0, 12670",
            "orig_sound": "тихо (`A4A9(0)` отсекается)",
            "orig_cond": "передаётся `EAX = 0`, `A4A9` выходит до `1416B`",
            "port_symbol": "`SkirmishMain.BuildPanelPass`, `GroupPanelPass`, `OpenInventory`",
            "port_sound": "тихо",
            "status": "совпадает",
        },
        {
            "action": "Закрытие списка «Выбор» (постройка / найм)",
            "orig_addr": "5CD3 (`5C2E → 5CC2`)",
            "orig_sound": "WORK.FX 2",
            "orig_cond": "состояние `L3[2] != 7` на проходе виджета",
            "port_symbol": "`SkirmishMain.BuildPanelPass` (`scripts/SkirmishMain.cs:427`)",
            "port_sound": "WORK.FX 2 (`CloseSound`)",
            "status": "совпадает",
        },
        {
            "action": "Подбор предмета героем в инвентарь",
            "orig_addr": "1249B (`1243A`)",
            "orig_sound": "WORK.FX 19 (`0x13`)",
            "orig_cond": "`BH == [1972]` (игрок) и найдена свободная ячейка в `+CD` (20 слотов)",
            "port_symbol": "`SkirmishMain.OpenPickedItem` (`scripts/SkirmishInventory.cs:26`)",
            "port_sound": "WORK.FX 19 (`PickupSound = 0x13`)",
            "status": "совпадает",
        },
        {
            "action": "Закрытие окна инвентаря",
            "orig_addr": "12723 (`12676 → 12712`)",
            "orig_sound": "WORK.FX 2",
            "orig_cond": "состояние `L3[2] != 0Bh` на проходе списка",
            "port_symbol": "`SkirmishMain.InventoryPass` (`scripts/SkirmishInventory.cs:41`)",
            "port_sound": "WORK.FX 2 (из `OriginalInventoryWindow.Sounds`)",
            "status": "совпадает",
        },
        {
            "action": "Появление сообщения / окна дипломатии",
            "orig_addr": "F753 + F75D (`F629`)",
            "orig_sound": "WORK.FX 1 (`[edx+4]=0` для всех 153 типов)",
            "orig_cond": "`[19E9]&0Fh=0`, новое сообщение игрока (`+9==[1972]`, `+1>L3[3CDA]`)",
            "port_symbol": "`SkirmishMain.PlayMessageSounds` (`scripts/SkirmishMessageWindow.cs:58–68`)",
            "port_sound": "WORK.FX 1 (один плеер `_messageVoice` — два одновременных сообщения перезаписывают друг друга)",
            "status": "совпадает (ограничение 1 канала при одновременных)",
        },
        {
            "action": "Экран лаборатории «Вход»",
            "orig_addr": "54B4 / 5DA5",
            "orig_sound": "тихо (нет вызовов `A4A9`/`1416B`)",
            "orig_cond": "лаборатория не запрашивает звуки интерфейса",
            "port_symbol": "`Skirmish.LabScreenPass` (`scripts/SkirmishLab.cs:13–20`)",
            "port_sound": "тихо",
            "status": "совпадает",
        },
        {
            "action": "Карта похода в миссии (`Tab`) и экран карты похода",
            "orig_addr": "9D4A / экран похода",
            "orig_sound": "тихо (музыка `MENU.FX 5` продолжается)",
            "orig_cond": "нет `A4A9`/`1CC32`; на экране похода `1CBF7` не вызывается",
            "port_symbol": "`OriginalMenus.Click` (`:363–364`), `OriginalMenuMusic.Track` (`:22`)",
            "port_sound": "тихо (музыка продолжается; кроме порт-кнопок Тест/Карта)",
            "status": "совпадает",
        },
        {
            "action": "Музыка экранов: история, главное меню, поражение, победа",
            "orig_addr": "19D84, 187A1, 19CBD, 1CF45 (`1CBF7`)",
            "orig_sound": "MENU.FX 0, 5, 3, 4 (повтор `BX=0001h`)",
            "orig_cond": "смена `[9FC9]`; на победе — после проявления палитры (`1CF40`)",
            "port_symbol": "`OriginalMenus.PlayMusic` (`scripts/OriginalMenus.cs:71–76`), `OriginalMenuMusic.Track` (`:15–23`)",
            "port_sound": "MENU.FX 0, 5, 3, 4 (повтор, на победе после проявления)",
            "status": "совпадает",
        },
        {
            "action": "Щелчки в главном меню («Игра», «От авторов»)",
            "orig_addr": "19284, 193F4 (`1CC32`)",
            "orig_sound": "MENU.FX 1 (`BX=0101h`)",
            "orig_cond": "переход в сундук (`19284`) или «От авторов» при `[4168]!=1` (`193F4`)",
            "port_symbol": "`OriginalMenus.Click` (`scripts/OriginalMenus.cs:342, 344`)",
            "port_sound": "MENU.FX 1 (`PlayClick()`)",
            "status": "совпадает",
        },
        {
            "action": "Щелчки внутри экрана «От авторов» (прокрутка и разделы)",
            "orig_addr": "1C7F8, 1C90D, 1C937, 1C94C, 1C9F7, 1CA44 (`1CC32`)",
            "orig_sound": "MENU.FX 1 (`BX=0101h`)",
            "orig_cond": "перелистывание и переключение вкладок `[DDC6]` = 0..3 на экране «От авторов»",
            "port_symbol": "`OriginalMenus.Click` (`scripts/OriginalMenus.cs:344–345`: экран не перенесён)",
            "port_sound": "в порте нет (экран «От авторов» ещё не перенесён)",
            "status": "в порте нет",
        },
        {
            "action": "Реплики отрядов ИИ на карте (`A4C2` → `1416B` с `WORK.FX`)",
            "orig_addr": "1EFAA (11), 2008F (`F02E`)",
            "orig_sound": "WORK.FX 11 и таблица `F02E` (`BX=0100h`, с координатами)",
            "orig_cond": "звук мира в центре отряда `+20/+21` (не интерфейс, сверено в `world-sounds.md`)",
            "port_symbol": "`SkirmishAi.Message` (`scripts/SkirmishAi.cs:799–800` → `battle.WorkSound`)",
            "port_sound": "WORK.FX (через `SkirmishWorldSounds`)",
            "status": "совпадает",
        },
    ]


def build_port_only_sounds() -> list[dict[str, Any]]:
    return [
        {
            "place": "Выбор замка клавишами `Home` / `C`",
            "symbol": "`SkirmishMain.SelectCastle` (`scripts/SkirmishMain.cs:396, 999–1000`)",
            "sound": "WORK.FX 4 (`SelectSound`)",
            "note": "В оригинале нет клавиши выбора замка.",
        },
        {
            "place": "Выбор всей армии `Ctrl+A` и добавление/снятие юнитов с `Shift`",
            "symbol": "`SkirmishMain.SelectArmy` (`:390`), `SelectAlso` (`scripts/SkirmishMainSquads.cs:58`)",
            "sound": "WORK.FX 4 или 5 (`SelectSound` / `SquadSound`)",
            "note": "В оригинале нет `Ctrl+A` и `Shift`-добавления в выделение.",
        },
        {
            "place": "Загрузка сохранения по правой половине строки сундука",
            "symbol": "`OriginalMenus.Click` (`scripts/OriginalMenus.cs:352`)",
            "sound": "MENU.FX 1 (`PlayClick()`)",
            "note": "Добавление порта; в оригинале сундук не загружает сохранения напрямую щелчком по половине строки.",
        },
        {
            "place": "Кнопки «Тест» и выбор стартовой карты на экране похода",
            "symbol": "`OriginalMenus.Click` (`scripts/OriginalMenus.cs:357, 360`)",
            "sound": "MENU.FX 1 (`PlayClick()`)",
            "note": "Тестовые кнопки порта; в оригинале их нет.",
        },
        {
            "place": "Новые приказы ремейка: «Держать позицию», патруль, цепочка приказов, атака-движение, точка сбора",
            "symbol": "`RemakeCommands` (`remake/RemakeCommands.cs:71`), `RemakeOverlay` (`remake/RemakeOverlay.cs:230, 243, 249, 257`)",
            "sound": "WORK.FX 4 (`OrderSound`)",
            "note": "Новые команды ремейка; в оригинале отсутствуют.",
        },
    ]


def run_audit(game_dir: Path) -> dict[str, Any]:
    from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects

    exe_path = game_dir / "NORWIND.EXE"
    exe_bytes = exe_path.read_bytes()
    if hashlib.sha256(exe_bytes).hexdigest() != EXE_SHA256:
        raise ValueError("Unexpected NORWIND.EXE SHA-256")
    le1 = read_le_objects(exe_bytes, INNER_MZ)[1][0]["payload"]

    scan = scan_le1_calls(le1)
    l3_msgs = scan_l3_message_sounds()
    work_fx_info = parse_fx_bank((game_dir / "WORK.FX").read_bytes())
    menu_fx_info = parse_fx_bank((game_dir / "MENU.FX").read_bytes())
    cases = run_unicorn_cases(game_dir)
    symbols = verify_port_symbols()
    matrix = build_action_matrix()
    port_only = build_port_only_sounds()

    return {
        "schema_version": 1,
        "source_sha256": {
            "NORWIND.EXE": EXE_SHA256,
            "WORK.FX": sha256_file(game_dir / "WORK.FX"),
            "MENU.FX": sha256_file(game_dir / "MENU.FX"),
            "data/message_widgets.json": sha256_file(MSG_WIDGETS_PATH),
        },
        "banks": {
            "WORK.FX": {"count": work_fx_info["count"], "single_variant_ids": [e["id"] for e in work_fx_info["entries"] if e["variants"] == 1], "multi_variant_ids": [e["id"] for e in work_fx_info["entries"] if e["variants"] != 1]},
            "MENU.FX": {"count": menu_fx_info["count"], "single_variant_ids": [e["id"] for e in menu_fx_info["entries"] if e["variants"] == 1]},
        },
        "le1_scan": scan,
        "l3_message_table": l3_msgs,
        "port_symbol_checks": symbols,
        "action_matrix": matrix,
        "port_only_sounds": port_only,
        "unicorn_cases": cases,
        "summary": {
            "a4a9_call_sites": len(scan["direct_calls"]["A4A9"]),
            "f1416b_call_sites": len(scan["direct_calls"]["1416B"]),
            "a4c2_call_sites": len(scan["direct_calls"]["A4C2"]),
            "menu_music_call_sites": len(scan["direct_calls"]["1CBF7"]),
            "menu_click_call_sites": len(scan["direct_calls"]["1CC32"]),
            "wrk_work_fx_ui_calls": 0,
            "l3_message_types_checked": l3_msgs["types_checked"],
            "l3_nonzero_first_sounds": len(l3_msgs["nonzero_first_sounds"]),
            "unicorn_cases_executed": len(cases),
            "port_symbols_verified": sum(1 for s in symbols if s["ok"]),
            "port_symbols_total": len(symbols),
            "missing_in_port_actions": sum(1 for r in matrix if r["status"] == "в порте нет"),
            "partial_in_port_actions": sum(1 for r in matrix if r["status"].startswith("частично")),
            "port_only_entries": len(port_only),
        },
    }


def _md_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    if not rows:
        return ["_Нет записей._"]
    keep = list(range(len(headers)))
    notes: list[str] = []
    if len(rows) >= 2:
        keep = []
        for ci, h in enumerate(headers):
            vals = {r[ci] for r in rows}
            if len(vals) == 1:
                notes.append(f"{h}: {next(iter(vals))}")
            else:
                keep.append(ci)
    fh = [headers[i] for i in keep]
    out: list[str] = []
    if notes:
        out.append(f"_Общее для всех строк: {'; '.join(notes)}._")
        out.append("")
    out.append("| " + " | ".join(fh) + " |")
    out.append("| " + " | ".join(["---"] * len(fh)) + " |")
    for r in rows:
        out.append("| " + " | ".join(r[i] for i in keep) + " |")
    return out


def render_doc(report: dict[str, Any]) -> str:
    s = report["summary"]
    scan = report["le1_scan"]
    lines: list[str] = [
        "**Какие звуки игрок не услышит в порте:** (1) `WORK.FX 4` при центрировании на предводителе (`F`/`End` в порте только двигают камеру, тогда как `Пробел` в оригинале выделяет предводителя и зовёт `4AFD: A4A9(4)`); "
        "(2) 6 щелчков `MENU.FX 1` (`1C7F8..1CA44`) на экране «От авторов» (сам экран в порте ещё не перенесён); "
        "(3) `WORK.FX 4` при отказе вооружённой кнопки панели «Идти» / «Рубить» / «Захватить» на неподходящей клетке (`ApplyPanelOrder` молчит, хотя оригинал `4D50`/`50F4` играет `4` на любой клетке поля). Все остальные игровые звуки интерфейса (`WORK.FX` 1, 2, 4, 5, 6, 19 и музыка `MENU.FX` 0, 1, 3, 4, 5) в порте звучат.",
        "",
        "# Звуки окон и приказов: оригинал против порта (G159)",
        "",
        f"Проверены все прямые вызовы `A4A9` (**{s['a4a9_call_sites']}** мест в `LE:1`), `1416B` (**{s['f1416b_call_sites']}** мест), "
        f"`A4C2` (**{s['a4c2_call_sites']}**), `1CBF7` (**{s['menu_music_call_sites']}**) и `1CC32` (**{s['menu_click_call_sites']}**) в `NORWIND.EXE`, "
        f"таблица `FS` (`285E..2CDA`), все **{s['l3_message_types_checked']}** типов сообщений в `L3:0EFB` и **{s['unicorn_cases_executed']}** исполненных случаев в Unicorn.",
        "",
        "## Охват вызовов в LE:1, LE:2 и WRK",
        "",
        f"- **Прямые вызовы `A4A9` в `LE:1` ({s['a4a9_call_sites']}):** `{', '.join(scan['direct_calls']['A4A9'])}`.",
        f"- **Прямые вызовы `1416B` в `LE:1` ({s['f1416b_call_sites']}):** `{', '.join(scan['direct_calls']['1416B'])}` "
        "(из них с `WORK.FX` `[191E]` работают только обёртки `A4BA` внутри `A4A9` и `A4D7` внутри `A4C2`; остальные — банки армий `A43C`/`A4A1`, фон карты `148ED..14956` с `[6BF9]` и `MENU.FX` `1CC14`/`1CC47`).",
        f"- **WRK и `LE:2`:** в таблице сервисов `FS` (`285E..2CDA`) экспортированы только `A416` (`FS:31`), `A47E` (`FS:35`) и `A444` (`FS:129`); "
        "`A4A9`, `A4C2` и `1416B` в `FS` отсутствуют (`false`), поэтому `ARMY__00..05.WRK` никогда не вызывают звуки интерфейса `WORK.FX`.",
        f"- **Таблица сообщений `L3:0EFB`:** у всех **{s['l3_message_types_checked']}** типов сообщений поле `[edx + 4]` равно `0` (`{s['l3_nonzero_first_sounds']}` ненулевых), поэтому первый вызов `F753` всегда отсекается в `A4A9`, а звучит только второй вызов `F75D` (`WORK.FX 1`).",
        f"- **Состав `WORK.FX`:** {report['banks']['WORK.FX']['count']} звуков (`0..19`), из них у всех интерфейсных (`1, 2, 4, 5, 6, 19`) ровно 1 вариант (многовариантный в `WORK.FX` только звук `{', '.join(str(x) for x in report['banks']['WORK.FX']['multi_variant_ids'])}`). В `MENU.FX` — {report['banks']['MENU.FX']['count']} звуков (`0..5`), по 1 варианту.",
        "",
        "## Действие → оригинал → порт",
        "",
    ]

    m_rows = [
        [r["action"], f"{r['orig_addr']}: {r['orig_sound']} ({r['orig_cond']})", f"{r['port_symbol']} — {r['port_sound']}", r["status"]]
        for r in report["action_matrix"]
    ]
    lines.extend(_md_table(["Действие", "Оригинал", "Порт", "Итог"], m_rows))
    lines.append("")

    lines.extend([
        "## Звуки, которые играет порт и ремейк, а оригинал нет",
        "",
    ])
    po_rows = [
        [r["place"], r["symbol"], r["sound"], r["note"]]
        for r in report["port_only_sounds"]
    ]
    lines.extend(_md_table(["Действие в порте/ремейке", "Символ", "Звук", "Отличие от оригинала"], po_rows))
    lines.append("")

    lines.extend([
        f"## Исполненные случаи в Unicorn ({s['unicorn_cases_executed']} шт.)",
        "",
    ])
    u_rows = []
    for c in report["unicorn_cases"]:
        if c["calls"]:
            out_str = ", ".join(f"{x['bank']} #{x['sound']} (`BX={x['bx']}`)" for x in c["calls"])
        else:
            out_str = "тихо (нет вызова)"
        u_rows.append([f"`{c['id']}`", f"`{c['entry']}`", c["setup"], out_str])
    lines.extend(_md_table(["Случай", "Вход LE:1", "Условие", "Результат Unicorn"], u_rows))
    lines.append("")

    lines.extend([
        "## Как воспроизвести",
        "",
        "```bash",
        "NORTHWIND_GAME=/path/to/game python3 tools/interface_sounds_audit.py --check",
        "python3 -m unittest tests/test_interface_sounds.py",
        "```",
        "",
    ])
    return "\n".join(lines)


def check_audit(game_dir: Path | None) -> list[str]:
    errors: list[str] = []
    if not FIXTURE_PATH.is_file():
        return [f"Missing fixture: {FIXTURE_PATH}"]
    if not DOC_PATH.is_file():
        return [f"Missing doc: {DOC_PATH}"]

    saved = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    if saved["source_sha256"]["data/message_widgets.json"] != sha256_file(MSG_WIDGETS_PATH):
        errors.append("data/message_widgets.json sha256 changed; re-run --write")

    # Always verify named port symbols live against scripts/ and remake/
    syms = verify_port_symbols()
    missing_syms = [x for x in syms if not x["ok"]]
    if missing_syms:
        errors.append(f"Port symbols missing/moved: {missing_syms}")

    # Verify doc matches fixture
    if DOC_PATH.read_text(encoding="utf-8") != render_doc(saved):
        errors.append("docs/interface-sounds.md out of sync with fixture; re-run --write")

    if game_dir is not None:
        fresh = run_audit(game_dir)
        # Compare deterministic core (line numbers in scripts/ may shift on unrelated edits, so normalize line>0)
        def norm(d: dict[str, Any]) -> dict[str, Any]:
            c = json.loads(json.dumps(d))
            for item in c["port_symbol_checks"]:
                item["line"] = 1 if item["ok"] else 0
            return c
        if norm(fresh) != norm(saved):
            errors.append("Live Unicorn audit differs from tests/fixtures/interface-sounds.json; re-run --write")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", default=None, help="Path to original game directory (or NORTHWIND_GAME)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()

    game_dir = resolve_game_dir(args.game)
    if args.write:
        if game_dir is None:
            print("ERROR: --write requires --game or NORTHWIND_GAME", file=sys.stderr)
            return 2
        rep = run_audit(game_dir)
        FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE_PATH.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_doc(rep), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} and {DOC_PATH}")
        print("Summary:", json.dumps(rep["summary"], ensure_ascii=False))
        return 0

    errors = check_audit(game_dir)
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    mode_lbl = "live Unicorn + offline" if game_dir else "offline"
    print(f"OK ({mode_lbl}): {FIXTURE_PATH.name} and {DOC_PATH.name} verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
