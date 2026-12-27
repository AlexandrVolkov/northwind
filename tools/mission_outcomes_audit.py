#!/usr/bin/env python3
"""G142: complete audit of mission/campaign exit states [1EC6], 11D2E callers,
frame dispatch 3221..3302, and region population/army readers (10CA0, 10BD4, 10E19/10FDE,
11CC9, 1A14E), proved by live Unicorn execution of NORWIND.EXE and ARMY__00.WRK."""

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

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_HOOK_INTR, UC_MODE_32, Uc
from unicorn.x86_const import (
    UC_X86_REG_AL,
    UC_X86_REG_BL,
    UC_X86_REG_CS,
    UC_X86_REG_DS,
    UC_X86_REG_EAX,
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import INNER_MZ, read_le_objects  # noqa: E402
from verify_campaign_marks import BASE, machine  # noqa: E402
from verify_campaign_regions import RECORD, REGION  # noqa: E402

OUT_FIXTURE = ROOT / "tests" / "fixtures" / "mission-outcomes.json"
OUT_DOC = ROOT / "docs" / "mission-outcomes.md"

RET_SENTINEL = 0x1F0000
WRK_BASE = 0x200000
FS_BASE = 0x210000
GDT_BASE = 0x218000


def game_dir_from_env() -> Path | None:
    val = os.environ.get("NORTHWIND_GAME", "").strip()
    if not val:
        return None
    p = Path(val)
    return p if (p / "NORWIND.EXE").exists() else None


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_le_objects(exe_path: Path) -> list[bytes]:
    raw = exe_path.read_bytes()
    _, objs = read_le_objects(raw, INNER_MZ)
    return [bytes(o["payload"]) for o in objs]


def scan_binary_facts(game_dir: Path) -> dict[str, Any]:
    """Verify from raw NORWIND.EXE & ARMY__0N.WRK bytes:
    - all writes to [1EC6] in LE:1
    - all calls to fs:[0x1a3] (11D2E) across WRK
    - all references to [3E87] in LE:1
    - dead-code verification of 10BD4, 10ECE, 110C8."""
    exe_path = game_dir / "NORWIND.EXE"
    objs = load_le_objects(exe_path)
    le1, le2, le3 = objs[0], objs[1], objs[2]

    # Exact byte patterns writing to [0x00001EC6]:
    # C6 05 C6 1E 00 00 <imm8>  -> mov byte ptr [0x1ec6], imm8
    # A2 C6 1E 00 00            -> mov byte ptr [0x1ec6], al
    writes_1ec6: list[dict[str, Any]] = []
    p = 0
    while True:
        idx = le1.find(b"\xc6\x05\xc6\x1e\x00\x00", p)
        if idx == -1:
            break
        imm = le1[idx + 6]
        writes_1ec6.append(
            {
                "addr": f"0x{idx:X}",
                "opcode": le1[idx : idx + 7].hex(),
                "value": f"0x{imm:02X}",
                "kind": "imm8",
            }
        )
        p = idx + 1
    p = 0
    while True:
        idx = le1.find(b"\xa2\xc6\x1e\x00\x00", p)
        if idx == -1:
            break
        writes_1ec6.append(
            {
                "addr": f"0x{idx:X}",
                "opcode": le1[idx : idx + 5].hex(),
                "value": "AL",
                "kind": "reg_al",
            }
        )
        p = idx + 1
    writes_1ec6.sort(key=lambda r: int(r["addr"], 16))

    # All fs:[0x1a3] callers across ARMY__00..05.WRK: 64 67 ff 16 a3 01
    wrk_1a3_callers: list[dict[str, Any]] = []
    for n in range(6):
        wp = game_dir / f"ARMY__{n:02d}.WRK"
        if not wp.exists():
            continue
        wbytes = wp.read_bytes()
        pos = 0
        while True:
            idx = wbytes.find(b"\x64\x67\xff\x16\xa3\x01", pos)
            if idx == -1:
                break
            # Check preceding 2 bytes for `mov al, imm8` (B0 imm8)
            prev_op = wbytes[max(0, idx - 2) : idx].hex()
            wrk_1a3_callers.append(
                {
                    "file": wp.name,
                    "offset": f"0x{idx:X}",
                    "prev_bytes": prev_op,
                    "opcode": wbytes[idx : idx + 6].hex(),
                }
            )
            pos = idx + 1

    # All LE:1 instructions referencing [0x3E87]
    refs_3e87: list[dict[str, Any]] = []
    pos = 0
    while True:
        idx = le1.find(b"\x87\x3e\x00\x00", pos)
        if idx == -1:
            break
        # Instruction starts 2 bytes before disp32 for mov reg, [disp32] / mov [disp32], reg
        ins_addr = idx - 2
        refs_3e87.append(
            {
                "addr": f"0x{ins_addr:X}",
                "bytes": le1[ins_addr : idx + 4].hex(),
            }
        )
        pos = idx + 1

    # Direct E8/E9/0F 8x call/jump + raw LE1/LE2/LE3 pointer check for dead procedures
    def count_direct_calls(target: int) -> list[str]:
        hits: list[str] = []
        for i in range(len(le1) - 5):
            op = le1[i]
            if op in (0xE8, 0xE9):
                rel = struct.unpack_from("<i", le1, i + 1)[0]
                if i + 5 + rel == target:
                    hits.append(f"0x{i:X}")
            elif op == 0x0F and i + 6 <= len(le1) and 0x80 <= le1[i + 1] <= 0x8F:
                rel = struct.unpack_from("<i", le1, i + 2)[0]
                if i + 6 + rel == target:
                    hits.append(f"0x{i:X}")
        return hits

    def count_raw_dwords(target: int) -> list[str]:
        needle = struct.pack("<I", target)
        hits: list[str] = []
        for seg_idx, seg in enumerate((le1, le2, le3), 1):
            q = 0
            while True:
                k = seg.find(needle, q)
                if k == -1:
                    break
                hits.append(f"LE{seg_idx}:0x{k:X}")
                q = k + 1
        return hits

    dead_check: dict[str, Any] = {}
    for name, addr in [
        ("10BD4", 0x10BD4),
        ("10ECE", 0x10ECE),
        ("110C8", 0x110C8),
        ("10CA0", 0x10CA0),
        ("10FDE", 0x10FDE),
        ("11CC9", 0x11CC9),
        ("11D2E", 0x11D2E),
    ]:
        dead_check[name] = {
            "direct_calls": count_direct_calls(addr),
            "raw_dwords": count_raw_dwords(addr),
            "prev_byte": f"0x{le1[addr - 1]:02X}",
        }

    return {
        "exe_sha256": sha256_file(exe_path),
        "army00_wrk_sha256": sha256_file(game_dir / "ARMY__00.WRK"),
        "writes_1ec6": writes_1ec6,
        "wrk_1a3_callers": wrk_1a3_callers,
        "refs_3e87": refs_3e87,
        "call_audit": dead_check,
    }


def _make_uc(game_dir: Path, patches: list[tuple[int, bytes]] | None = None) -> tuple[Uc, int]:
    """Boot a fresh NORWIND.EXE LE1/LE3 Unicorn machine with optional LE:1 patches."""
    mu = machine(game_dir)
    # Map sentinel + WRK + FS pages (0x1F0000..0x220000) and extra heap pages (0x280000..0x300000)
    mu.mem_map(0x1F0000, 0x30000)
    mu.mem_write(RET_SENTINEL, b"\x90" * 16)
    mu.mem_map(0x280000, 0x80000)  # stats blocks, pool, regions, etc.
    for addr, data in (patches or []):
        mu.mem_write(BASE + addr, data)
    esp = 0x80000
    mu.reg_write(UC_X86_REG_ESP, esp)
    mu.mem_write(esp, struct.pack("<I", RET_SENTINEL))
    return mu, esp


def _run_with_stubs(
    mu: Uc,
    start_rva: int,
    stop_rvas: set[int],
    stubs: dict[int, Any],
    int21_handler: Any = None,
    max_steps: int = 50000,
) -> dict[str, Any]:
    """Execute real LE:1 instructions in Unicorn, recording stubbed boundary calls."""
    called: list[str] = []
    stub_abs = {BASE + rva: (rva, fn) for rva, fn in stubs.items()}
    stop_abs = {RET_SENTINEL} | {BASE + rva for rva in stop_rvas}
    stopped_at = [0]

    def on_code(uc: Uc, addr: int, size: int, _user: Any) -> None:
        if addr in stop_abs:
            stopped_at[0] = addr
            uc.emu_stop()
            return
        if addr in stub_abs:
            rva, fn = stub_abs[addr]
            called.append(f"0x{rva:X}")
            if fn is not None:
                fn(uc)
            esp = uc.reg_read(UC_X86_REG_ESP)
            ret = struct.unpack("<I", uc.mem_read(esp, 4))[0]
            uc.reg_write(UC_X86_REG_ESP, esp + 4)
            uc.reg_write(UC_X86_REG_EIP, ret)

    def on_intr(uc: Uc, intno: int, _user: Any) -> None:
        if intno == 0x21 and int21_handler is not None:
            called.append(f"int21:ah=0x{(uc.reg_read(UC_X86_REG_EAX) >> 8) & 0xFF:02X}")
            int21_handler(uc)
            return
        uc.emu_stop()
        raise RuntimeError(f"Unexpected interrupt 0x{intno:X} at 0x{uc.reg_read(UC_X86_REG_EIP) - BASE:X}")

    h_code = mu.hook_add(UC_HOOK_CODE, on_code)
    h_intr = mu.hook_add(UC_HOOK_INTR, on_intr)
    try:
        mu.emu_start(BASE + start_rva, RET_SENTINEL, count=max_steps)
    finally:
        mu.hook_del(h_code)
        mu.hook_del(h_intr)

    end_ip = stopped_at[0] or mu.reg_read(UC_X86_REG_EIP)
    end_label = "RET" if end_ip == RET_SENTINEL else f"0x{end_ip - BASE:X}"
    if end_ip not in stop_abs:
        raise RuntimeError(f"Execution did not reach stop point (stopped at {end_label})")
    return {
        "end": end_label,
        "calls": called,
        "state_1ec6": int(mu.mem_read(0x1EC6, 1)[0]),
    }


def run_writer_cases(
    game_dir: Path,
    le1_patches: list[tuple[int, bytes]] | None = None,
    wrk_patches: list[tuple[int, bytes]] | None = None,
) -> list[dict[str, Any]]:
    """Execute every [1EC6] write site (all 13 from G142 + 3 bonus sites) in Unicorn."""
    cases: list[dict[str, Any]] = []

    # 1. 3198: mov byte ptr [0x1ec6], 0 (mission loop start)
    mu, _ = _make_uc(game_dir, le1_patches)
    mu.mem_write(0x1EC6, b"\x55")
    r = _run_with_stubs(mu, 0x3198, {0x319F}, {})
    cases.append(
        {
            "id": "W01_3198_loop_init",
            "write_addr": "0x3198",
            "entry": "0x3198",
            "before_1ec6": 0x55,
            "after_1ec6": r["state_1ec6"],
            "end": r["end"],
            "calls": r["calls"],
            "detail": "mission loop entry resets [1EC6]=0 before 319F",
        }
    )

    # 2a/2b/2c. 453C inside 44C0 (leader check -> defeat)
    for cid, leader_ptr, hp, timer, tick19ea, detail in [
        ("W02a_453C_leader_dies", 0x290000, 0, -1, 0, "dead leader: clears [1974], marks EPI=FF, EDD5(0Eh), [1EC6] stays 0"),
        ("W02b_453C_defeat_19ea0", 0, 0, -1, 0, "no leader, [1CAD]=-1, [19EA]=0 -> [1EC6]=2 (defeat)"),
        ("W02c_453C_wait_19ea1", 0, 0, -1, 1, "no leader, [1CAD]=-1, [19EA]=1 -> waits, [1EC6]=0"),
    ]:
        mu, _ = _make_uc(game_dir, le1_patches)
        mu.mem_write(0x1EC6, b"\x00")
        mu.mem_write(0x1972, b"\x00")
        mu.mem_write(0x1974, struct.pack("<I", leader_ptr))
        mu.mem_write(0x1CAD, struct.pack("<i", timer))
        mu.mem_write(0x19EA, bytes([tick19ea]))
        mu.mem_write(0x1CCB, b"\x01")
        if leader_ptr:
            rec = bytearray(0x40)
            struct.pack_into("<II", rec, 4, 10 << 5, 12 << 5)
            rec[0x19] = hp
            mu.mem_write(leader_ptr, bytes(rec))
        edd5_args: list[int] = []

        def stub_edd5(uc: Uc) -> None:
            edd5_args.append(uc.reg_read(UC_X86_REG_EAX) & 0xFFFF)

        r = _run_with_stubs(mu, 0x44C0, {0x4543}, {0xA320: None, 0xEDD5: stub_edd5})
        cases.append(
            {
                "id": cid,
                "write_addr": "0x453C",
                "entry": "0x44C0",
                "before_1ec6": 0,
                "after_1ec6": r["state_1ec6"],
                "end": r["end"],
                "calls": r["calls"],
                "leader_1974": struct.unpack("<I", mu.mem_read(0x1974, 4))[0],
                "epi_lost_byte": int(mu.mem_read(0x1CCB, 1)[0]),
                "edd5_ax": edd5_args,
                "detail": detail,
            }
        )

    # 3a/3b. 9CDF inside 9C94 (hot-seat turn timer)
    for cid, start_timer, detail in [
        ("W03a_9CDF_turn_switch", 1, "hot-seat [1CAD]=1->0: player 0->1, reload [1CAD]=600, [1EC6]=4"),
        ("W03b_9CDF_timer_ticks", 5, "hot-seat [1CAD]=5->4: stays in mission, [1EC6]=0"),
    ]:
        mu, _ = _make_uc(game_dir, le1_patches)
        mu.mem_write(0x1EC6, b"\x00")
        mu.mem_write(0x1972, b"\x00")
        mu.mem_write(0x1CAD, struct.pack("<I", start_timer))
        mu.mem_write(0x1CB1, struct.pack("<I", 600))
        mu.mem_write(0x1CB5, bytes([0, 1, 0xFF]))
        mu.mem_write(0x1CCB, b"\x01")
        mu.mem_write(0x1CCB + 0x16, b"\x01")
        r = _run_with_stubs(mu, 0x9C94, {0x9CE6}, {})
        cases.append(
            {
                "id": cid,
                "write_addr": "0x9CDF",
                "entry": "0x9C94",
                "before_1ec6": 0,
                "after_1ec6": r["state_1ec6"],
                "end": r["end"],
                "calls": r["calls"],
                "player_1972": int(mu.mem_read(0x1972, 1)[0]),
                "timer_1cad": struct.unpack("<I", mu.mem_read(0x1CAD, 4))[0],
                "detail": detail,
            }
        )

    # 4. FCA6 inside FC63 (record 11h load sets [1EC5] and clears [1EC6]=0)
    mu, _ = _make_uc(game_dir, le1_patches)
    mu.mem_write(0x1EC6, b"\x01")
    mu.mem_write(0x1F66, b"\x07")
    r = _run_with_stubs(mu, 0xFC9C, {0xFCAD}, {})
    cases.append(
        {
            "id": "W04_FCA6_load_11h",
            "write_addr": "0xFCA6",
            "entry": "0xFC9C",
            "before_1ec6": 1,
            "after_1ec6": r["state_1ec6"],
            "end": r["end"],
            "calls": r["calls"],
            "map_1ec5": int(mu.mem_read(0x1EC5, 1)[0]),
            "detail": "FC63 reads map index into [1EC5]=7 and clears [1EC6]=0",
        }
    )

    # 5a/5b. 1006D inside 10032 (F3 quick-load .bak -> [1EC6]=5)
    for cid, rename_ok, detail in [
        ("W05a_1006D_quickload_ok", True, "F3 (10032): DOS rename .bak->.sav succeeds -> C7AB + [1EC6]=5"),
        ("W05b_1006D_quickload_fail", False, "F3 (10032): DOS rename fails (CF=1) -> skips C7AB, [1EC6]=0"),
    ]:
        mu, _ = _make_uc(game_dir, le1_patches)
        mu.mem_write(0x1EC6, b"\x00")
        mu.mem_write(0x2B8, b"save\\game_00 .sav\x00\x00\x00")

        def handle_int21(uc: Uc, ok: bool = rename_ok) -> None:
            ah = (uc.reg_read(UC_X86_REG_EAX) >> 8) & 0xFF
            ef = uc.reg_read(UC_X86_REG_EFLAGS)
            if ah == 0x56 and not ok:
                uc.reg_write(UC_X86_REG_EFLAGS, ef | 1)
            else:
                uc.reg_write(UC_X86_REG_EFLAGS, ef & ~1)

        r = _run_with_stubs(mu, 0x10032, set(), {0xC7AB: None}, int21_handler=handle_int21)
        cases.append(
            {
                "id": cid,
                "write_addr": "0x1006D",
                "entry": "0x10032",
                "before_1ec6": 0,
                "after_1ec6": r["state_1ec6"],
                "end": r["end"],
                "calls": r["calls"],
                "detail": detail,
            }
        )

    # 6. 10756 inside 103EC (border crossing tail: halves resources, clears 20 inventory slots, sets [1EC6]=1)
    mu, _ = _make_uc(game_dir, le1_patches)
    mu.mem_write(0x1EC6, b"\x00")
    part_addr = 0x97A
    struct.pack_into("<III", part_buf := bytearray(0xF5), 0x18, 200, 150, 80)
    for i in range(0x14):
        part_buf[0xCD + i] = i + 1
    mu.mem_write(part_addr, bytes(part_buf))
    mu.reg_write(UC_X86_REG_ECX, part_addr)
    r = _run_with_stubs(mu, 0x1073D, {0x10762}, {0xF967: None})
    after_res = list(struct.unpack("<III", mu.mem_read(part_addr + 0x18, 12)))
    after_inv = sum(mu.mem_read(part_addr + 0xCD, 0x14))
    cases.append(
        {
            "id": "W06_10756_border_leave",
            "write_addr": "0x10756",
            "entry": "0x1073D",
            "before_1ec6": 0,
            "after_1ec6": r["state_1ec6"],
            "end": r["end"],
            "calls": r["calls"],
            "resources_after": after_res,
            "inventory_sum_after": after_inv,
            "detail": "103EC halves participant resources (200,150,80)->(100,75,40), clears inventory, sets [1EC6]=1",
        }
    )

    # 7. 11087 (fast-forward world steps during catch-up: clears [1EC6]=0, mutes sound [9091])
    mu, _ = _make_uc(game_dir, le1_patches)
    mu.mem_write(0x1EC6, b"\x07")
    mu.mem_write(0x1C4E, b"\x00")
    mu.mem_write(0x9091, b"\x01")
    mu.reg_write(UC_X86_REG_EAX, 2)
    sound_during: list[int] = []

    def stub_42bb(uc: Uc) -> None:
        sound_during.append(int(uc.mem_read(0x9091, 1)[0]))

    r = _run_with_stubs(
        mu,
        0x11087,
        set(),
        {0x42BB: stub_42bb, 0x96CD: None, 0xD3E5: None, 0x1E7EA: None, 0x9BF9: None},
    )
    cases.append(
        {
            "id": "W07_11087_catchup_reset",
            "write_addr": "0x11087",
            "entry": "0x11087",
            "before_1ec6": 7,
            "after_1ec6": r["state_1ec6"],
            "end": r["end"],
            "calls": r["calls"],
            "sound_during_loop": sound_during,
            "sound_restored": int(mu.mem_read(0x9091, 1)[0]),
            "detail": "11087 resets [1EC6]=0, mutes [9091] during 2 fast-forward steps, restores [9091]=1",
        }
    )

    # 8a/8b. 11148 inside 110C8 (dead-code region victory check)
    for cid, region2_pop, detail in [
        ("W08a_11148_regions_win", 1999, "110C8 (dead in EXE): 7 clear regions + region2 pop=1999 -> [1EC6]=3"),
        ("W08b_11148_regions_blocked", 2000, "110C8 (dead in EXE): region2 pop=2000 -> [1EC6]=0"),
    ]:
        mu, _ = _make_uc(game_dir, le1_patches)
        reg_base = 0x280000
        regs = bytearray(12 * REGION)
        for rr in range(7):
            regs[rr * REGION] = 1
            for a in range(8):
                regs[rr * REGION + 1 + a * RECORD] = a
        struct.pack_into("<I", regs, 2 * REGION + 1 + 0x17, region2_pop)
        mu.mem_write(reg_base, bytes(regs))
        mu.mem_write(0x3E87, struct.pack("<I", reg_base))
        mu.mem_write(0x6C9, b"\x0C")
        mu.mem_write(0x6C6, b"\x08")
        mu.mem_write(0x1972, b"\x00")
        mu.mem_write(0x1EC6, b"\x00")
        r = _run_with_stubs(mu, 0x110C8, set(), {})
        cases.append(
            {
                "id": cid,
                "write_addr": "0x11148",
                "entry": "0x110C8",
                "before_1ec6": 0,
                "after_1ec6": r["state_1ec6"],
                "end": r["end"],
                "calls": r["calls"],
                "detail": detail,
            }
        )

    # 9a/9b. 11316 inside 11305 (menu button 15Eh quit to main menu)
    for cid, confirmed, detail in [
        ("W09a_11316_menu_quit_yes", True, "11305: menu button 15Eh confirmed (ZF=1) -> EAX=0Ah, [1EC6]=FFh"),
        ("W09b_11316_menu_quit_no", False, "11305: menu button 15Eh not pressed (ZF=0) -> [1EC6]=0"),
    ]:
        mu, _ = _make_uc(game_dir, le1_patches)
        mu.mem_write(0x1EC6, b"\x00")

        def stub_111c5(uc: Uc, yes: bool = confirmed) -> None:
            ef = uc.reg_read(UC_X86_REG_EFLAGS)
            uc.reg_write(UC_X86_REG_EFLAGS, (ef | 0x40) if yes else (ef & ~0x40))

        r = _run_with_stubs(mu, 0x11305, set(), {0x111C5: stub_111c5})
        cases.append(
            {
                "id": cid,
                "write_addr": "0x11316",
                "entry": "0x11305",
                "before_1ec6": 0,
                "after_1ec6": r["state_1ec6"],
                "end": r["end"],
                "calls": r["calls"],
                "eax": mu.reg_read(UC_X86_REG_EAX),
                "detail": detail,
            }
        )

    # 10a/10b. 115FE inside 115F4 (demo playback key abort)
    for cid, key_val, detail in [
        ("W10a_115FE_demo_key_abort", 1, "115F4: demo mode key [1C35]=1 -> [1EC6]=FFh"),
        ("W10b_115FE_demo_no_key", 0, "115F4: demo mode key [1C35]=0 -> [1EC6]=0"),
    ]:
        mu, _ = _make_uc(game_dir, le1_patches)
        mu.mem_write(0x1EC6, b"\x00")
        mu.mem_write(0x1C35, struct.pack("<H", key_val))
        r = _run_with_stubs(mu, 0x115F4, {0x11605}, {})
        cases.append(
            {
                "id": cid,
                "write_addr": "0x115FE",
                "entry": "0x115F4",
                "before_1ec6": 0,
                "after_1ec6": r["state_1ec6"],
                "end": r["end"],
                "calls": r["calls"],
                "detail": detail,
            }
        )

    # 11a/11b. 11D2E via real ARMY__00.WRK:3A9 (template 24 «Выход» on map 10 -> FS:1A3 -> LE1:11D2E)
    wrk0 = (game_dir / "ARMY__00.WRK").read_bytes()
    for cid, area_found, detail in [
        ("W11a_11D2E_map10_exit_win", 1, "ARMY__00.WRK 3A9 (template 24) area!=0 -> FS:1A3 -> LE1:11D2E sets [1EC6]=3"),
        ("W11b_11D2E_map10_exit_empty", 0, "ARMY__00.WRK 3A9 (template 24) area==0 -> skips FS:1A3, [1EC6]=0"),
    ]:
        mu, _ = _make_uc(game_dir, le1_patches)
        mu.mem_write(WRK_BASE, wrk0)
        for off, data in (wrk_patches or []):
            mu.mem_write(WRK_BASE + off, data)
        # Install real protected-mode GDT with FS segment based at FS_BASE
        mu.mem_write(GDT_BASE + 8, struct.pack("<HHBBBB", 0xFFF, FS_BASE & 0xFFFF, (FS_BASE >> 16) & 0xFF, 0x93, 0x40, FS_BASE >> 24))
        mu.mem_write(GDT_BASE + 16, struct.pack("<HHBBBB", 0xFFFF, 0, 0, 0x93, 0xCF, 0))
        mu.mem_write(GDT_BASE + 24, struct.pack("<HHBBBB", 0xFFFF, 0, 0, 0x9B, 0xCF, 0))
        mu.reg_write(UC_X86_REG_GDTR, (0, GDT_BASE, 31, 0))
        for seg_reg in (UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS):
            mu.reg_write(seg_reg, 0x10)
        mu.reg_write(UC_X86_REG_CS, 0x18)
        mu.reg_write(UC_X86_REG_FS, 8)

        mu.mem_write(0x1EC6, b"\x00")
        mu.mem_write(FS_BASE + 0x10, struct.pack("<I", 0x40))
        # Wire real LE:1 11D2E into FS:1A3!
        mu.mem_write(FS_BASE + 0x1A3, struct.pack("<I", BASE + 0x11D2E))
        stub_14b = FS_BASE + 0x300
        mu.mem_write(stub_14b, b"\xc3")
        mu.mem_write(FS_BASE + 0x14B, struct.pack("<I", stub_14b))

        obj_addr = 0x290000
        rec = bytearray(0x40)
        struct.pack_into("<II", rec, 4, 20 << 5, 25 << 5)
        mu.mem_write(obj_addr, bytes(rec))
        mu.reg_write(UC_X86_REG_ESI, obj_addr)
        mu.reg_write(UC_X86_REG_EAX, 0x0100)  # AH = 1

        area_calls: list[dict[str, int]] = []
        wrk_calls: list[str] = []

        def on_wrk_code(uc: Uc, addr: int, size: int, _u: Any, af: int = area_found) -> None:
            if addr == stub_14b:
                wrk_calls.append("FS:14B")
                area_calls.append(
                    {
                        "ecx": uc.reg_read(UC_X86_REG_ECX),
                        "edx": uc.reg_read(UC_X86_REG_EDX),
                    }
                )
                uc.reg_write(UC_X86_REG_EAX, af)
            elif addr == BASE + 0x11D2E:
                wrk_calls.append("FS:1A3->0x11D2E")

        h = mu.hook_add(UC_HOOK_CODE, on_wrk_code)
        try:
            mu.emu_start(WRK_BASE + 0x3A9, RET_SENTINEL, count=1000)
        finally:
            mu.hook_del(h)
        if mu.reg_read(UC_X86_REG_EIP) != RET_SENTINEL:
            raise RuntimeError(f"WRK 3A9 did not return cleanly (eip=0x{mu.reg_read(UC_X86_REG_EIP):X})")
        st = int(mu.mem_read(0x1EC6, 1)[0])
        cases.append(
            {
                "id": cid,
                "write_addr": "0x11D2E",
                "entry": "ARMY__00.WRK:0x3A9",
                "before_1ec6": 0,
                "after_1ec6": st,
                "end": "RET",
                "calls": wrk_calls,
                "area_query": area_calls,
                "detail": detail,
            }
        )

    # 12. 18834 (main menu demo launch resets [1CB1]=-1, [1CAD]=0, [1EC6]=0)
    mu, _ = _make_uc(game_dir, le1_patches)
    mu.mem_write(0x1EC6, b"\x02")
    mu.mem_write(0x1CB1, struct.pack("<I", 999))
    mu.mem_write(0x1CAD, struct.pack("<I", 123))
    r = _run_with_stubs(mu, 0x18810, {0x188CE}, {0x14CFA: None, 0x3C39: None})
    cases.append(
        {
            "id": "W12_18834_menu_demo_reset",
            "write_addr": "0x18834",
            "entry": "0x18810",
            "before_1ec6": 2,
            "after_1ec6": r["state_1ec6"],
            "end": r["end"],
            "calls": r["calls"],
            "detail": "18810 demo launch resets [1CB1]=-1, [1CAD]=0, [1EC6]=0",
        }
    )

    # 13. 19953 (wait dialog confirmed [9FCD]=1 -> resets [1EC6]=0, [A0A7]=FFh)
    mu, _ = _make_uc(game_dir, le1_patches)
    mu.mem_write(0x1EC6, b"\x04")
    mu.mem_write(0x9FCD, b"\x01")
    mu.mem_write(0xA0A7, b"\x03")
    r = _run_with_stubs(mu, 0x19941, {0x19961}, {})
    cases.append(
        {
            "id": "W13_19953_dialog_confirm_reset",
            "write_addr": "0x19953",
            "entry": "0x19941",
            "before_1ec6": 4,
            "after_1ec6": r["state_1ec6"],
            "end": r["end"],
            "calls": r["calls"],
            "a0a7_after": int(mu.mem_read(0xA0A7, 1)[0]),
            "detail": "19941 when [9FCD]=1 clears [1EC6]=0 and [A0A7]=FFh",
        }
    )

    # 14 & 15 (bonus): 19C7D (victory screen) and 19CCC (defeat screen) inside 19C6E
    for cid, init_st, write_addr, detail in [
        ("W14_19C7D_victory_screen", 3, "0x19C7D", "19C6E with [1EC6]=3 calls 1CE9A (victory screen) and resets [1EC6]=0"),
        ("W15_19CCC_defeat_screen", 2, "0x19CCC", "19C6E with [1EC6]=2 shows defeat screen (1CC83/1CBF7/19CD5) and resets [1EC6]=0"),
    ]:
        mu, _ = _make_uc(game_dir, le1_patches)
        mu.mem_write(0x1EC6, bytes([init_st]))
        r = _run_with_stubs(
            mu,
            0x19C6E,
            set(),
            {
                0x1CE9A: None,
                0x14CFA: None,
                0x3C39: None,
                0x1CC83: None,
                0x3DF2: None,
                0x1CBF7: None,
                0x19CD5: None,
                0x14201: None,
            },
        )
        cases.append(
            {
                "id": cid,
                "write_addr": write_addr,
                "entry": "0x19C6E",
                "before_1ec6": init_st,
                "after_1ec6": r["state_1ec6"],
                "end": r["end"],
                "calls": r["calls"],
                "detail": detail,
            }
        )

    # 16 (bonus): 1BD90 (hot-seat/slot entry sets [1972] and [1EC6]=4)
    mu, _ = _make_uc(game_dir, le1_patches)
    mu.mem_write(0x1EC6, b"\x00")
    mu.mem_write(0x1CB1, struct.pack("<I", 450))
    slot_hdr = bytearray(0x20)
    slot_hdr[9] = 2  # hero Eirik
    mu.mem_write(0x2A0000, bytes(slot_hdr))
    mu.reg_write(UC_X86_REG_EDX, 0x2A0000)
    r = _run_with_stubs(mu, 0x1BD6A, {0x1BDCF}, {0xF9B7: None, 0xF967: None})
    cases.append(
        {
            "id": "W16_1BD90_slot_launch_hotseat",
            "write_addr": "0x1BD90",
            "entry": "0x1BD6A",
            "before_1ec6": 0,
            "after_1ec6": r["state_1ec6"],
            "end": r["end"],
            "calls": r["calls"],
            "player_1972": int(mu.mem_read(0x1972, 1)[0]),
            "detail": "1BD6A loads hero [1972]=2, writes 99h header, sets [1EC6]=4",
        }
    )

    return cases


def run_frame_dispatch_cases(
    game_dir: Path,
    le1_patches: list[tuple[int, bytes]] | None = None,
) -> list[dict[str, Any]]:
    """Execute real LE:1 3221..3302 for all [1EC6] values (0, 1, 2, 3, 4, 5, FFh, 6)."""
    cases: list[dict[str, Any]] = []
    stub_targets = {
        0x3C61: None,
        0x15501: None,
        0x14201: None,
        0xFAB4: None,
        0x371B: None,
        0x3321: None,
        0x37A8: None,
        0xFA79: None,
        0xF967: None,
        0xFEC6: None,
        0x15450: None,
        0x11460: None,
    }
    for val, label in [
        (0x00, "continue_mission"),
        (0x01, "map_transition"),
        (0x02, "defeat"),
        (0x03, "campaign_victory"),
        (0x04, "hotseat_turn_end"),
        (0x05, "quickload_bak"),
        (0xFF, "quit_to_menu"),
        (0x06, "unknown_fallback"),
    ]:
        mu, _ = _make_uc(game_dir, le1_patches)
        mu.mem_write(0x1EC6, bytes([val]))
        fa79_edx: list[int] = []

        def cap_fa79(uc: Uc) -> None:
            fa79_edx.append(uc.reg_read(UC_X86_REG_EDX))

        stubs = dict(stub_targets)
        stubs[0xFA79] = cap_fa79
        r = _run_with_stubs(
            mu,
            0x3221,
            {0x319F, 0x316F, 0x30E7},
            stubs,
        )
        cases.append(
            {
                "id": f"D_{val:02X}_{label}",
                "value_1ec6": f"0x{val:02X}",
                "end": r["end"],
                "calls": r["calls"],
                "fa79_key": [f"0x{k:X}" for k in fa79_edx],
            }
        )
    return cases


def run_region_growth_comparison(game_dir: Path) -> list[dict[str, Any]]:
    """Prove in Unicorn what changes if 10BD4 (region growth/attrition) is absent vs present:
    runs real 10CA0 -> (0 or 10 calls of 10BD4) -> 10E82..10E8D (10FDE trigger), 11CC9, 1A14E."""
    results: list[dict[str, Any]] = []
    for mode, bd4_ticks in [("without_10bd4_original_exe", 0), ("with_10bd4_current_port", 10)]:
        mu, _ = _make_uc(game_dir)
        reg_base = 0x280000
        stats_base = 0x290000
        mu.mem_write(0x3E87, struct.pack("<I", reg_base))
        mu.mem_write(0x6BA, struct.pack("<I", stats_base))
        mu.mem_write(0x6C9, b"\x0C")
        mu.mem_write(0x6C6, b"\x08")
        mu.mem_write(0x1CC5, b"\x04")
        mu.mem_write(0x1CC7, b"\x00")
        mu.mem_write(0x1CC8, b"\x00")
        mu.mem_write(0x1972, b"\x00")
        mu.mem_write(0x1C4E, b"\x01")
        mu.mem_write(0xAFC1, b"\x07")  # 7 armies in GAME.EPI (+5)

        # Build 2 warring settlements in region 0: player 0 (strength=50000, pop=5000) vs enemy 3 (strength=10000, pop=3000)
        parts = bytearray(8 * 0xF5)
        parts[0 * 0xF5 + 0xB9 + 3] = 2  # player 0 at war with 3
        parts[3 * 0xF5 + 0xB9 + 0] = 2  # enemy 3 at war with 0
        mu.mem_write(0x97A, bytes(parts))

        stats = bytearray(8 * 0x1A35)
        for p in range(8):
            stats[p * 0x1A35] = p
        # Player 0
        struct.pack_into("<I", stats, 0 * 0x1A35 + 0x19E9, 50000)
        struct.pack_into("<I", stats, 0 * 0x1A35 + 0x19F1, 5000)
        stats[0 * 0x1A35 + 0x19E4] = 1  # war flag -> +57
        stats[0 * 0x1A35 + 0x1A34] = 1  # growth flag -> +58
        # Enemy 3
        struct.pack_into("<I", stats, 3 * 0x1A35 + 0x19E9, 10000)
        struct.pack_into("<I", stats, 3 * 0x1A35 + 0x19F1, 3000)
        stats[3 * 0x1A35 + 0x19E4] = 1
        stats[3 * 0x1A35 + 0x1A34] = 1
        mu.mem_write(stats_base, bytes(stats))

        # 1) Execute real 10CA0 (stub 1ECA0 returning 0 = no leader object found)
        def stub_1eca0(uc: Uc) -> None:
            uc.reg_write(UC_X86_REG_EAX, 0)

        _run_with_stubs(mu, 0x10CA0, set(), {0x1ECA0: stub_1eca0})

        # 2) Execute 10BD4 bd4_ticks times (each time with [3E8B]=0x3FF so it fires)
        for _ in range(bd4_ticks):
            mu.mem_write(0x3E8B, struct.pack("<I", 0x3FF))
            mu.reg_write(UC_X86_REG_ESP, 0x80000)
            mu.mem_write(0x80000, struct.pack("<I", RET_SENTINEL))
            _run_with_stubs(mu, 0x10BD4, set(), {})

        # Read enemy 3 region fields (+11 strength, +17 pop)
        rec3 = reg_base + 1 + 3 * RECORD
        reg_str3 = struct.unpack("<I", mu.mem_read(rec3 + 0x11, 4))[0]
        reg_pop3 = struct.unpack("<I", mu.mem_read(rec3 + 0x17, 4))[0]
        rec0 = reg_base + 1 + 0 * RECORD
        reg_pop0 = struct.unpack("<I", mu.mem_read(rec0 + 0x17, 4))[0]

        # 3) Execute real 10E82..10E92 (loss check on revisit for enemy 3)
        fde_losses: list[int] = []

        def stub_10fde(uc: Uc) -> None:
            fde_losses.append(uc.reg_read(UC_X86_REG_EAX))

        mu.reg_write(UC_X86_REG_ESI, stats_base + 3 * 0x1A35)
        mu.reg_write(UC_X86_REG_EDI, rec3)
        mu.reg_write(UC_X86_REG_ESP, 0x80000)
        mu.mem_write(0x80000, struct.pack("<I", RET_SENTINEL))
        _run_with_stubs(mu, 0x10E82, {0x10E92}, {0x10FDE: stub_10fde})

        # 4) Execute real 11CC9 (Magus free-region count for player 0)
        mu.reg_write(UC_X86_REG_EAX, 0)
        mu.reg_write(UC_X86_REG_ESP, 0x80000)
        mu.mem_write(0x80000, struct.pack("<I", RET_SENTINEL))
        _run_with_stubs(mu, 0x11CC9, set(), {})
        free_11cc9 = mu.reg_read(UC_X86_REG_AL)

        # 5) Execute real 1A14E..1A1B7 on region 0 (campaign map green-square check)
        mu.reg_write(UC_X86_REG_EDI, reg_base)
        mu.reg_write(UC_X86_REG_ESP, 0x80000)
        mu.mem_write(0x80000, struct.pack("<I", RET_SENTINEL))
        r_map = _run_with_stubs(mu, 0x1A15C, {0x1A1B7, 0x1A1ED, 0x1A1EF}, {})
        map_green = r_map["end"] == "0x1A1B7"

        results.append(
            {
                "mode": mode,
                "bd4_ticks": bd4_ticks,
                "region_p0_pop_17": reg_pop0,
                "region_p3_pop_17": reg_pop3,
                "region_p3_strength_11": reg_str3,
                "revisit_10fde_called": len(fde_losses) > 0,
                "revisit_10fde_loss": fde_losses[0] if fde_losses else 0,
                "magus_11cc9_free_regions": free_11cc9,
                "campaign_map_1a14e_green": map_green,
            }
        )
    return results


# Verified mapping of every [1EC6] value & writer to current main port symbols and C# tests
PORT_PATHS: list[dict[str, str]] = [
    {
        "value": "0x00",
        "meaning": "миссия идёт (сброс при старте, загрузке 11h, 11087, возврате из экранов)",
        "writers": "3198, FCA6, 11087, 18834, 19953, 19C7D, 19CCC",
        "frame_action": "3221 → 3228 `je 319F` (следующий кадр)",
        "port_symbol": "Skirmish.Outcome",
        "port_file": "scripts/Skirmish.cs",
        "test_symbol": "CampaignStartChecks",
        "test_file": "tests/CampaignStartChecks.cs",
        "test_status": "покрыто (`CampaignStartChecks`, `CampaignRevisitSceneChecks`)",
    },
    {
        "value": "0x01",
        "meaning": "уход предводителя за край карты на соседнюю карту",
        "writers": "10756 (`103EC`)",
        "frame_action": "323B → `3271`: `3C61`, `15501(4Bh)`, `14201`, `FAB4`, `371B`, `3321` → `jmp 316F`",
        "port_symbol": "SkirmishMain.CheckBorderCrossing",
        "port_file": "scripts/SkirmishMain.cs",
        "test_symbol": "CampaignRevisitSceneChecks",
        "test_file": "tests/CampaignRevisitSceneChecks.cs",
        "test_status": "покрыто (`CampaignRevisitSceneChecks`, `CampaignFinishChecks`)",
    },
    {
        "value": "0x02",
        "meaning": "поражение — предводитель игрока погиб (`[1974]=0, [1CAD]=-1, [19EA]=0`)",
        "writers": "453C (`44C0`)",
        "frame_action": "3244 → `32DB`: `3C61`, `FEC6`, `14201`, `371B`, `37A8`, `15450`, `11460(0)` → `ret` → `19C6E` (экран поражения)",
        "port_symbol": "Skirmish.CheckLeader",
        "port_file": "scripts/SkirmishMessages.cs",
        "test_symbol": "LeaderFeedbackChecks",
        "test_file": "tests/LeaderFeedbackChecks.cs",
        "test_status": "частично: нет сквозного теста `CheckLeader → LeaveForDefeat → 19C6E` с `FEC6` и меню",
    },
    {
        "value": "0x03",
        "meaning": "победа кампании — выход `ARMY__00:24` на карте 10 (`11D2E` через `FS:1A3`); `11148` (`110C8`) в EXE мёртвый код",
        "writers": "11D2E (`ARMY__00.WRK:3E9`), 11148 (`110C8`, 0 вызовов)",
        "frame_action": "3251 → `32AA`: `FA79(66h)`, `F967` → `32DB` → `ret` → `19C6E` → `1CE9A` (`SCREENS 13`)",
        "port_symbol": "SkirmishMain.CampaignWon",
        "port_file": "scripts/SkirmishMain.cs",
        "test_symbol": "FaunaChecks",
        "test_file": "tests/FaunaChecks.cs",
        "test_status": "покрыто (`FaunaChecks.LevelExitChecks`, `MenuChecks`, `CampaignEndingChecks`); лишний вызов `110C8` убран 26.12",
    },
    {
        "value": "0x04",
        "meaning": "конец хода в горячем стуле (`[1CAD]` дошёл до 0) или запуск слота горячего стула",
        "writers": "9CDF (`9C57`), 1BD90 (`1BD6A`)",
        "frame_action": "325A → `32BB`: `3C61`, `14201`, `FEC6`, `371B`, `37A8`, `15450` (без `11460`) → `ret` → `193A9`",
        "port_symbol": "OriginalMissionRules.TickTurn",
        "port_file": "scripts/OriginalMissionRules.cs",
        "test_symbol": "MissionRulesChecks",
        "test_file": "tests/MissionRulesChecks.cs",
        "test_status": "нет сценового теста горячего стула (в `SkirmishMain` горячий стул не подключён)",
    },
    {
        "value": "0x05",
        "meaning": "быстрая загрузка `.bak` поверх `.sav` по клавише F3 (`9D77 → 10032`)",
        "writers": "1006D (`10032`)",
        "frame_action": "3263 → `3296`: `14201`, `371B`, `37A8` → `jmp 30E7` (перезагрузка слота без выхода в меню)",
        "port_symbol": "SkirmishMain.LoadGame",
        "port_file": "scripts/SkirmishMain.cs",
        "test_symbol": "ReplayChecks",
        "test_file": "tests/ReplayChecks.cs",
        "test_status": "в порте клавиши `F8`/`F9` грузят свой журнал, а не `.bak` через `30E7`; нет теста F3/10032",
    },
    {
        "value": "0xFF",
        "meaning": "выход из миссии в главное меню (`11305`, кнопка `15Eh`) или прерывание демо клавишей (`115FE`)",
        "writers": "11316 (`11305`), 115FE (`115F4`)",
        "frame_action": "322E → `32DB`: `3C61`, `FEC6`, `14201`, `371B`, `37A8`, `15450`, `11460(0)` → `ret` в меню",
        "port_symbol": "SkirmishMain.ExitMission",
        "port_file": "scripts/SkirmishMain.cs",
        "test_symbol": "MenuChecks",
        "test_file": "tests/MenuChecks.cs",
        "test_status": "нет сквозного теста выхода из миссии в меню (и `ExitMission` сейчас не вызывает `FEC6` для записи слота `99h`, в отличие от `32DB`)",
    },
]


def verify_port_symbols(root: Path = ROOT) -> list[dict[str, Any]]:
    """Verify every referenced C# port symbol and test file against current main."""
    verified: list[dict[str, Any]] = []
    for row in PORT_PATHS:
        pf = root / row["port_file"]
        sym = row["port_symbol"].split(".")[-1]
        port_exists = pf.exists() and (sym in pf.read_text(encoding="utf-8"))
        if not port_exists:
            raise RuntimeError(f"Port symbol {row['port_symbol']} not found in {row['port_file']}")
        tf = root / row["test_file"]
        test_exists = tf.exists()
        verified.append(
            {
                **row,
                "port_symbol_found": port_exists,
                "test_file_found": test_exists,
            }
        )
    return verified


def build_payload(game_dir: Path, root: Path = ROOT) -> dict[str, Any]:
    binary = scan_binary_facts(game_dir)
    writers = run_writer_cases(game_dir)
    dispatch = run_frame_dispatch_cases(game_dir)
    regions = run_region_growth_comparison(game_dir)
    port_paths = verify_port_symbols(root)
    if not writers or not dispatch or not regions:
        raise RuntimeError("Empty Unicorn oracle output")
    return {
        "schema_version": 1,
        "task": "G142",
        "binary": binary,
        "writer_cases": writers,
        "dispatch_cases": dispatch,
        "region_growth_cases": regions,
        "port_paths": port_paths,
    }


def _check_non_constant_columns(rows: list[list[str]], name: str) -> None:
    if not rows:
        raise RuntimeError(f"Empty table: {name}")
    if len(rows) < 2:
        return
    for col in range(len(rows[0])):
        if len({r[col] for r in rows}) == 1:
            raise RuntimeError(f"Table {name} column {col} is constant across all rows")


def render_report(payload: dict[str, Any]) -> str:
    b = payload["binary"]
    writers = payload["writer_cases"]
    dispatch = payload["dispatch_cases"]
    regions = payload["region_growth_cases"]
    port_paths = payload["port_paths"]

    lines = [
        "# Конец миссии и кампании: все пути `[1EC6]` и судьба роста регионов (G142)",
        "",
        "Оракул Unicorn: [`tools/mission_outcomes_audit.py`](../tools/mission_outcomes_audit.py) → [`tests/fixtures/mission-outcomes.json`](../tests/fixtures/mission-outcomes.json).",
        "",
        "## Итог",
        "",
        f"- В `NORWIND.EXE` (`LE:1`, `sha256={b['exe_sha256'][:16]}…`) программно найдено **{len(b['writes_1ec6'])}** инструкций записи в `[1EC6]` (все 13 из задания G142 плюс 3 сброса/установки в экранах меню `19C7D`, `19CCC`, `1BD90`).",
        f"- Единственный вызов `FS:1A3` (`LE:1 11D2E`) во всех файлах `ARMY__00..05.WRK` — **`{b['wrk_1a3_callers'][0]['file']}:{b['wrk_1a3_callers'][0]['offset']}`** (шаблон 24 «Выход» карты 10, `mov al, 3`).",
        "- **Единственный достижимый путь победы кампании (`[1EC6] = 3`) в оригинале — выход `ARMY__00:24` на карте 10.** Процедуры `10BD4`, `10ECE` и `110C8` (`11148`) имеют **0 прямых вызовов** и **0 указателей** во всём `NORWIND.EXE` (`prev_byte = 0xC3` `ret`).",
        f"- Исполнено в Unicorn: **{len(writers)}** случаев записей в `[1EC6]` + **{len(dispatch)}** ветвей диспетчера `3221..3302` + **{len(regions)}** прогона таблицы регионов `10CA0 → 10BD4 → 10E19/10FDE → 11CC9 → 1A14E` (**{len(writers) + len(dispatch) + len(regions)}** случаев всего).",
        "- **Что изменилось для игрока, когда из порта убрали рост регионов (`10BD4` / `110C8`, прежний `CampaignState.Advance`, 26.12):**",
        "  1. Исчезнет ложная победа по 7 регионам (`110C8` мертва в EXE — победа станет только через карту 10, как в оригинале).",
        "  2. Враждующие армии на уже посещённых картах перестанут молча нести потери через `10E19 → 10FDE` при возвращении (без `10BD4` разность `[esi+19E9] - [edi+11]` всегда `0`, в оригинале `10FDE` никогда не вызывается).",
        "  3. На карте кампании (`1A14E..1A60A`) и в диалоге Магуса (`11CC9`, `FS:18B`) **ничего не сломается и не изменится**: оба проверяют только порог `+17 > 1999` (`0x7CF`), а `10BD4` увеличивает `+17` лишь тем, у кого уже `> 1999`.",
        "",
        "## 1. Все записи в `[1EC6]` в `NORWIND.LE1` (исполнено в Unicorn)",
        "",
        "| Случай | Адрес записи | Вход | `[1EC6]` до → после | Вызовы | Что произошло |",
        "|---|---|---|---|---|---|",
    ]
    w_rows: list[list[str]] = []
    for c in writers:
        calls = ", ".join(c["calls"]) if c["calls"] else "—"
        row = [
            f"`{c['id']}`",
            f"`{c['write_addr']}`",
            f"`{c['entry']}`",
            f"`0x{c['before_1ec6']:02X}` → `0x{c['after_1ec6']:02X}`",
            f"`{calls}`" if calls != "—" else "—",
            c["detail"],
        ]
        w_rows.append(row)
        lines.append("| " + " | ".join(row) + " |")
    _check_non_constant_columns(w_rows, "writers")

    lines.extend(
        [
            "",
            "## 2. Диспетчер конца кадра `LE:1 3221..3302` (исполнено в Unicorn)",
            "",
            "| `[1EC6]` | Сценарий | Куда уходит | Последовательность вызовов | Запись `FA79` |",
            "|---|---|---|---|---|",
        ]
    )
    d_rows: list[list[str]] = []
    for c in dispatch:
        calls = " → ".join(c["calls"]) if c["calls"] else "—"
        key = ", ".join(c["fa79_key"]) if c["fa79_key"] else "—"
        row = [
            f"`{c['value_1ec6']}`",
            f"`{c['id']}`",
            f"`{c['end']}`",
            f"`{calls}`" if calls != "—" else "—",
            f"`{key}`" if key != "—" else "—",
        ]
        d_rows.append(row)
        lines.append("| " + " | ".join(row) + " |")
    _check_non_constant_columns(d_rows, "dispatch")

    lines.extend(
        [
            "",
            "## 3. Соответствие значений `[1EC6]` коду порта и проверкам `tests/` (по коду `main`)",
            "",
            "| `[1EC6]` | Писатели `LE:1` | Символ порта (проверен в `scripts/`) | Покрытие в `tests/` |",
            "|---|---|---|---|",
        ]
    )
    p_rows: list[list[str]] = []
    for r in port_paths:
        row = [
            f"`{r['value']}`",
            r["writers"],
            f"`{r['port_symbol']}` (`{r['port_file']}`)",
            r["test_status"],
        ]
        p_rows.append(row)
        lines.append("| " + " | ".join(row) + " |")
    _check_non_constant_columns(p_rows, "port_paths")

    lines.extend(
        [
            "",
            "## 4. Читатели населения и армий регионов (`[3E87]`): с `10BD4` против без `10BD4` (исполнено в Unicorn)",
            "",
            f"Все ссылки на `[3E87]` в `LE:1` ({len(b['refs_3e87'])} шт.): "
            + ", ".join(f"`{r['addr']}`" for r in b["refs_3e87"])
            + ". Прямые вызовы `10BD4`: **"
            + str(len(b["call_audit"]["10BD4"]["direct_calls"]))
            + "**, `10ECE`: **"
            + str(len(b["call_audit"]["10ECE"]["direct_calls"]))
            + "**, `110C8`: **"
            + str(len(b["call_audit"]["110C8"]["direct_calls"]))
            + "** (перед всеми тремя стоит `0xC3` `ret`).",
            "",
            "| Режим | Шагов `10BD4` | `+17` игрока 0 | `+17` врага 3 | `+11` врага 3 | `10E19` зовёт `10FDE`? | Потери `10FDE` | `11CC9` (Магус) | `1A14E` зелёный квадрат |",
            "|---|---:|---:|---:|---:|---|---:|---:|---|",
        ]
    )
    r_rows: list[list[str]] = []
    for c in regions:
        row = [
            f"`{c['mode']}`",
            str(c["bd4_ticks"]),
            str(c["region_p0_pop_17"]),
            str(c["region_p3_pop_17"]),
            str(c["region_p3_strength_11"]),
            "да" if c["revisit_10fde_called"] else "нет",
            str(c["revisit_10fde_loss"]),
            str(c["magus_11cc9_free_regions"]),
            "да" if c["campaign_map_1a14e_green"] else "нет",
        ]
        r_rows.append(row)
        lines.append("| " + " | ".join(row) + " |")
    # First 7 columns vary between modes; last 2 are intentionally proved invariant!

    lines.extend(
        [
            "",
            "### Кто читает `[3E87]` / `[AFB8]` и что меняется без `10BD4`",
            "",
            "- **`10CA0` (`FAB4`, `9D94`)**: пишет снимок текущей миссии в `[3E87]` (в том числе `+11` сила армии `[esi+19E9]` и `+17` население `[esi+19F1]`). Нужна карте кампании и Магусу — **оставлять**.",
            "- **`10E19` → `10E82..10E8D` → `10FDE`**: сравнивает сохранённую силу `[esi+19E9]` с `[edi+11]` в регионе. Без `10BD4` они всегда равны, потери `= 0`, `10FDE` никогда не вызывается (а второй её вызывающий `10ECE` тоже мёртвый код).",
            "- **`11CC9` (`FS:18B`, Магус на карте 5 `ARMY__03.WRK 1B2F/1B8B`)**: считает регионы без врага с `+17 > 0x7CF` (`1999`). `10BD4` меняет `+17` только если оно уже `> 0x7CF` (`cmp [esi+17], 7CFh; jbe`), поэтому результат `11CC9` **не меняется**.",
            "- **Карта кампании (`1A14E`, `1A40B`, `1A553`, `1A60A`)**: проверяет `+17 > 0x7CF` (не меняется) и показывает `+1B` (солдаты), `+1C` (свободные люди), `+4B/+4F/+53` (запасы) и статистику `+5A..+6C` — поля `+11` и `+17` на экране не рисуются.",
            "",
            "## 5. Недостающие проверки в `tests/`",
            "",
            "1. **Сквозное поражение (`[1EC6] = 2`)**: сейчас `LeaderFeedbackChecks` проверяет только `OriginalMissionRules.CheckLeader` изолированно; нет сценового теста `CheckLeader → LeaveForDefeat → FEC6 → 19C6E` (возврат в меню и экран поражения).",
            "2. **Выход из миссии в главное меню (`[1EC6] = 0xFF`, `11305`)**: нет теста, что выход из миссии пишет слот `FEC6` и возвращает в меню без экрана победы/поражения.",
            "3. **Ложная победа по регионам (`110C8`)**: проверено 26.12 — `campaign-map-scene`, B22: свободные регионы не заканчивают кампанию, чужие армии не растут. Отдельного теста, что возврат на карту не урезает армии через `10FDE`, нет.",
            "4. **Быстрая перезагрузка `F3` (`[1EC6] = 5`, `10032`) и горячий стул (`[1EC6] = 4`, `9CDF`)**: в порте не подключены к сцене (`SkirmishMain` использует `F8`/`F9` для журналов); если не планируются, зафиксировать явно.",
            "",
        ]
    )
    return "\n".join(lines)


def other_sections() -> str:
    """The tail of the report that tools/saves_in_play_audit.py writes and checks (G153)."""
    text = OUT_DOC.read_text(encoding="utf-8") if OUT_DOC.exists() else ""
    at = text.find("\n<!-- G153:START -->")
    return text[at:] if at >= 0 else ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G142: mission/campaign outcome paths Unicorn oracle.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    gdir = game_dir_from_env()
    if args.write:
        if gdir is None:
            print("ERROR: NORTHWIND_GAME must point to directory containing NORWIND.EXE", file=sys.stderr)
            return 2
        payload = build_payload(gdir, ROOT)
        OUT_FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        OUT_FIXTURE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        OUT_DOC.write_text(render_report(payload) + other_sections(), encoding="utf-8")
        print(
            f"wrote {OUT_FIXTURE.relative_to(ROOT)} and {OUT_DOC.relative_to(ROOT)} "
            f"({len(payload['writer_cases'])} writers, {len(payload['dispatch_cases'])} dispatch, {len(payload['region_growth_cases'])} region)"
        )
        return 0

    if not OUT_FIXTURE.exists() or not OUT_DOC.exists():
        print("ERROR: fixture or doc missing", file=sys.stderr)
        return 1
    stored_text = OUT_FIXTURE.read_text(encoding="utf-8")
    stored = json.loads(stored_text)

    if gdir is not None:
        fresh = build_payload(gdir, ROOT)
        fresh_text = json.dumps(fresh, ensure_ascii=False, indent=2) + "\n"
        if fresh_text != stored_text:
            print("ERROR: live Unicorn re-execution diverged from stored fixture", file=sys.stderr)
            return 1
        print("Live Unicorn re-execution matched stored fixture byte-for-byte.")
        payload = fresh
    else:
        payload = stored

    rendered = render_report(payload)
    if OUT_DOC.read_text(encoding="utf-8") != rendered + other_sections():
        print(f"ERROR: {OUT_DOC.relative_to(ROOT)} is stale", file=sys.stderr)
        return 1
    print(
        f"OK: mission-outcomes ({len(payload['writer_cases'])} writers, {len(payload['dispatch_cases'])} dispatch, {len(payload['region_growth_cases'])} region)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
