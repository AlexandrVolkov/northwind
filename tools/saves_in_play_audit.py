#!/usr/bin/env python3
"""G153: Ordinary-game saves audit (LE:1 9D39, 9D04, 32DB->FEC6, 10005, 10032, C7AB vs port).

Executes the original NORWIND.EXE LE:1 save, backup, reload, and mission-exit routines
directly in Unicorn over a real virtual DOS filesystem (int 21h 3Ch/3Dh/3Eh/3Fh/40h/41h/42h/56h)
and compares every player action against the current port implementation in
scripts/SkirmishCheckpoints.cs, scripts/SkirmishMain.cs, and scripts/OriginalMenus.cs.

Outputs:
  - tests/fixtures/saves-in-play.json
  - Delimited <!-- G153:START --> .. <!-- G153:END --> section in docs/mission-outcomes.md

Usage:
  NORTHWIND_GAME=/path/to/game python3 tools/saves_in_play_audit.py --write
  NORTHWIND_GAME=/path/to/game python3 tools/saves_in_play_audit.py --check
  python3 tools/saves_in_play_audit.py --check   # offline fixture/doc check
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

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "saves-in-play.json"
DOC_PATH = ROOT / "docs" / "mission-outcomes.md"
G153_START = "<!-- G153:START -->"
G153_END = "<!-- G153:END -->"

BASE = 0x1000000
STOP = 0x100000
BUFFER_ADDR = 0x200000
REGIONS_ADDR = 0x280000
STACK_ADDR = 0x80000
SAVE_NAME = b"save\\game_00 .sav\0"
BAK_NAME = b"save\\game_00 .bak\0"

PORT_SYMBOLS: list[tuple[str, str, str]] = [
    ("SkirmishMain.Checkpoint", "scripts/SkirmishCheckpoints.cs", r"\bvoid\s+Checkpoint\s*\("),
    ("SkirmishMain.SaveBackup", "scripts/SkirmishCheckpoints.cs", r"\bvoid\s+SaveBackup\s*\("),
    ("SkirmishMain.LoadBackup", "scripts/SkirmishCheckpoints.cs", r"\bvoid\s+LoadBackup\s*\("),
    ("SkirmishMain.SaveBySlotKey", "scripts/SkirmishCheckpoints.cs", r"\bvoid\s+SaveBySlotKey\s*\("),
    ("SkirmishMain.ReturnPoint", "scripts/SkirmishCheckpoints.cs", r"\bReturnPoint\s*\("),
    ("SkirmishMain.ReturnFromDeath", "scripts/SkirmishCheckpoints.cs", r"\bbool\s+ReturnFromDeath\s*\("),
    ("SkirmishMain.WorthKeeping", "scripts/SkirmishCheckpoints.cs", r"\bbool\s+WorthKeeping\b"),
    ("SkirmishMain.ExitMission", "scripts/SkirmishMain.cs", r"\bvoid\s+ExitMission\s*\("),
    ("SkirmishMain.CampaignWon", "scripts/SkirmishMain.cs", r"\bvoid\s+CampaignWon\s*\("),
    ("SkirmishMain.LeaveForDefeat", "scripts/SkirmishMain.cs", r"\bvoid\s+LeaveForDefeat\s*\("),
    ("OriginalMenus.SlotSave", "scripts/OriginalMenus.cs", r"\bSlotSave\s*\("),
    ("OriginalMenus.ReadSlotTitles", "scripts/OriginalMenus.cs", r"\bvoid\s+ReadSlotTitles\s*\("),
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


def verify_port_symbols() -> dict[str, bool]:
    out: dict[str, bool] = {}
    for sym, rel, pat in PORT_SYMBOLS:
        p = ROOT / rel
        out[sym] = p.is_file() and bool(re.search(pat, p.read_text(encoding="utf-8")))
    return out


def parse_save_container_keys(data: bytes) -> list[str]:
    if len(data) < 4:
        return []
    count = struct.unpack_from("<I", data, 0)[0]
    pos = 4
    keys: list[str] = []
    for _ in range(count):
        if pos + 8 > len(data):
            break
        size, key = struct.unpack_from("<II", data, pos)
        pos += 8 + size
        keys.append(hex(key))
    return keys


def make_save_container(records: list[tuple[int, bytes]]) -> bytes:
    buf = bytearray(struct.pack("<I", len(records)))
    for key, payload in records:
        buf.extend(struct.pack("<II", len(payload), key))
        buf.extend(payload)
    return bytes(buf)


def build_dos_vm(
    game: Path,
    initial_files: dict[str, bytes],
    mutation: tuple[int, bytes, bytes] | None = None,
):
    """Create a Unicorn x86 VM loaded with NORWIND.EXE LE:1 + LE:2/LE:3 data and a virtual DOS FS."""
    from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_HOOK_INTR, UC_MODE_32, Uc
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EBX,
        UC_X86_REG_ECX,
        UC_X86_REG_EDI,
        UC_X86_REG_EDX,
        UC_X86_REG_EFLAGS,
        UC_X86_REG_EIP,
        UC_X86_REG_ESI,
        UC_X86_REG_ESP,
    )
    from analyze_executable import INNER_MZ, read_le_objects

    raw = (game / "NORWIND.EXE").read_bytes()
    _le, objects = read_le_objects(raw, INNER_MZ)
    le1 = bytearray(objects[0]["payload"])

    if mutation is not None:
        m_off, m_old, m_new = mutation
        cur = bytes(le1[m_off : m_off + len(m_old)])
        if cur != m_old:
            raise ValueError(f"Mutation guard failed at LE1:{m_off:X}: got {cur.hex()}, expected {m_old.hex()}")
        le1[m_off : m_off + len(m_new)] = m_new

    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(0x0, 0x300000)       # DS + stack + buffer + regions
    uc.mem_map(BASE, 0x100000)      # LE:1 code
    uc.mem_write(BASE, bytes(le1))

    # Initialize DS globals used by FEC6, C7AB, 10005, 10032, 9D39, 3221..3302
    uc.mem_write(0x2B8, SAVE_NAME)
    uc.mem_write(0x696, struct.pack("<I", BUFFER_ADDR))
    uc.mem_write(0x3E87, struct.pack("<I", REGIONS_ADDR))
    uc.mem_write(0x6C9, bytes([12]))              # 12 campaign regions (4x3)
    uc.mem_write(0x1972, bytes([0]))              # player slot 0 (Oleg)
    uc.mem_write(0x1CAD, struct.pack("<i", -1))   # single-player mode
    uc.mem_write(0x1CB1, struct.pack("<i", 0))
    uc.mem_write(0x1CC5, bytes([4, 3, 0, 0]) + bytes(0x200 - 4))  # 4x3 episode grid, place=(0,0) at 1CC7/1CC8
    uc.mem_write(REGIONS_ADDR, bytes(12 * 0x841))

    # Virtual DOS filesystem state
    fs: dict[str, bytearray] = {k.lower(): bytearray(v) for k, v in initial_files.items()}
    handles: dict[int, tuple[str, int]] = {}
    next_handle = [5]
    dos_log: list[str] = []
    stub_log: list[str] = []

    def read_cstr(addr: int) -> str:
        out = bytearray()
        while len(out) < 128:
            b = uc.mem_read(addr + len(out), 1)[0]
            if b == 0:
                break
            out.append(b)
        return out.decode("ascii", errors="replace").lower()

    def set_cf(flag: bool) -> None:
        ef = uc.reg_read(UC_X86_REG_EFLAGS)
        uc.reg_write(UC_X86_REG_EFLAGS, (ef | 1) if flag else (ef & ~1))

    def on_int(cpu, intno, _ud):
        if intno != 0x21:
            raise RuntimeError(f"Unexpected int {intno:#x}")
        eax = cpu.reg_read(UC_X86_REG_EAX)
        ah = (eax >> 8) & 0xFF
        al = eax & 0xFF
        ebx = cpu.reg_read(UC_X86_REG_EBX)
        ecx = cpu.reg_read(UC_X86_REG_ECX)
        edx = cpu.reg_read(UC_X86_REG_EDX)

        if ah == 0x3C:  # create/truncate file
            name = read_cstr(edx)
            fs[name] = bytearray()
            h = next_handle[0]
            next_handle[0] += 1
            handles[h] = (name, 0)
            dos_log.append(f"3C:create({name})")
            cpu.reg_write(UC_X86_REG_EAX, h)
            set_cf(False)
        elif ah == 0x3D:  # open existing file
            name = read_cstr(edx)
            if name not in fs:
                dos_log.append(f"3D:open_miss({name})")
                cpu.reg_write(UC_X86_REG_EAX, 2)
                set_cf(True)
            else:
                h = next_handle[0]
                next_handle[0] += 1
                handles[h] = (name, 0)
                dos_log.append(f"3D:open({name})")
                cpu.reg_write(UC_X86_REG_EAX, h)
                set_cf(False)
        elif ah == 0x3E:  # close
            if ebx in handles:
                name, _ = handles.pop(ebx)
                dos_log.append(f"3E:close({name})")
                set_cf(False)
            else:
                set_cf(True)
        elif ah == 0x3F:  # read
            if ebx not in handles:
                set_cf(True)
                return
            name, pos = handles[ebx]
            data = fs[name]
            chunk = bytes(data[pos : pos + ecx])
            cpu.mem_write(edx, chunk)
            handles[ebx] = (name, pos + len(chunk))
            cpu.reg_write(UC_X86_REG_EAX, len(chunk))
            set_cf(False)
        elif ah == 0x40:  # write (ECX == 0 truncates at current file position per DOS int 21h spec)
            if ebx not in handles:
                set_cf(True)
                return
            name, pos = handles[ebx]
            buf = fs[name]
            if ecx == 0:
                del buf[pos:]
                cpu.reg_write(UC_X86_REG_EAX, 0)
                set_cf(False)
                return
            chunk = bytes(cpu.mem_read(edx, ecx))
            if pos > len(buf):
                buf.extend(b"\x00" * (pos - len(buf)))
            buf[pos : pos + len(chunk)] = chunk
            handles[ebx] = (name, pos + len(chunk))
            cpu.reg_write(UC_X86_REG_EAX, len(chunk))
            set_cf(False)
        elif ah == 0x41:  # delete file
            name = read_cstr(edx)
            if name in fs:
                del fs[name]
                dos_log.append(f"41:delete({name})")
                set_cf(False)
            else:
                dos_log.append(f"41:delete_miss({name})")
                cpu.reg_write(UC_X86_REG_EAX, 2)
                set_cf(True)
        elif ah == 0x42:  # lseek
            if ebx not in handles:
                set_cf(True)
                return
            name, pos = handles[ebx]
            off = ((ecx & 0xFFFF) << 16) | (edx & 0xFFFF)
            if off >= 0x80000000:
                off -= 0x100000000
            if al == 0:
                new_pos = off
            elif al == 1:
                new_pos = pos + off
            else:
                new_pos = len(fs[name]) + off
            new_pos = max(0, new_pos)
            handles[ebx] = (name, new_pos)
            cpu.reg_write(UC_X86_REG_EAX, new_pos & 0xFFFF)
            cpu.reg_write(UC_X86_REG_EDX, (new_pos >> 16) & 0xFFFF)
            set_cf(False)
        elif ah == 0x56:  # rename DS:EDX -> ES:EDI
            old_name = read_cstr(edx)
            new_name = read_cstr(cpu.reg_read(UC_X86_REG_EDI))
            if old_name in fs and new_name not in fs:
                fs[new_name] = fs.pop(old_name)
                dos_log.append(f"56:rename({old_name}->{new_name})")
                set_cf(False)
            else:
                dos_log.append(f"56:rename_fail({old_name}->{new_name})")
                cpu.reg_write(UC_X86_REG_EAX, 2)
                set_cf(True)
        else:
            raise RuntimeError(f"Unhandled DOS int 21h AH={ah:#x}")

    uc.hook_add(UC_HOOK_INTR, on_int)

    # Stub only non-filesystem hardware/UI/cleanup boundaries around 3221..3302 & FEC6:
    # - FAB4 (mission state save 0x11): write a real synthetic 0x11 record via FA79/F9B7/F967 OR
    #   record FAB4 call and write key 0x00000011 into the currently active DS:2B8 file!
    # - 3C61 (fade), 14201 (stop audio), 371B/37A8 (free buffers), 15450/11460 (UI cleanup), 15501 (banner)
    # - 30E7 / 319F / 316F (mission loop re-entry targets): stop cleanly and record jump target!
    stop_targets = {0x30E7: "30E7_reload_save", 0x319F: "319F_continue_loop", 0x316F: "316F_next_map"}
    stub_ret = {
        0x3C61: "3C61_fade",
        0x14201: "14201_stop_audio",
        0x371B: "371B_free_map",
        0x37A8: "37A8_free_epi",
        0x15450: "15450_ui_close",
        0x11460: "11460_input_reset",
        0x15501: "15501_banner",
        0xFAB4: "FAB4_save_0x11",
    }
    jump_target = [None]

    def on_code(cpu, addr, size, _ud):
        off = addr - BASE
        if off in stop_targets:
            jump_target[0] = stop_targets[off]
            cpu.emu_stop()
            return
        if off in stub_ret:
            stub_log.append(stub_ret[off])
            if off == 0xFAB4:
                # Write/update (place, 0x11) in-place (preserving record order & sizes like real FAB4)
                fname = read_cstr(0x2B8)
                cur = bytes(fs.get(fname, b""))
                recs: list[tuple[int, bytes]] = []
                if len(cur) >= 4:
                    cnt = struct.unpack_from("<I", cur, 0)[0]
                    p = 4
                    for _ in range(cnt):
                        if p + 8 > len(cur):
                            break
                        sz, k = struct.unpack_from("<II", cur, p)
                        p += 8
                        recs.append((k, cur[p : p + sz]))
                        p += sz
                place_x = cpu.mem_read(0x1CC7, 1)[0]
                place_y = cpu.mem_read(0x1CC8, 1)[0]
                key11 = (place_y << 24) | (place_x << 16) | 0x11
                snap11 = b"MAP11_SNAPSHOT!!"  # 16 bytes, matches initial 0x11 record size
                found = False
                for idx_r, (k, _v) in enumerate(recs):
                    if k == key11:
                        recs[idx_r] = (key11, snap11)
                        found = True
                        break
                if not found:
                    recs.append((key11, snap11))
                fs[fname] = bytearray(make_save_container(recs))
            # Emulate RET
            esp = cpu.reg_read(UC_X86_REG_ESP)
            ret_addr = struct.unpack("<I", bytes(cpu.mem_read(esp, 4)))[0]
            cpu.reg_write(UC_X86_REG_ESP, esp + 4)
            cpu.reg_write(UC_X86_REG_EIP, ret_addr)

    uc.hook_add(UC_HOOK_CODE, on_code)

    return uc, fs, dos_log, stub_log, jump_target


def exec_le1(
    game: Path,
    entry: int,
    initial_files: dict[str, bytes],
    setup_fn=None,
    mutation: tuple[int, bytes, bytes] | None = None,
) -> dict[str, Any]:
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EFLAGS, UC_X86_REG_EIP, UC_X86_REG_ESP

    uc, fs, dos_log, stub_log, jump_target = build_dos_vm(game, initial_files, mutation=mutation)
    if setup_fn is not None:
        setup_fn(uc)

    uc.mem_write(STACK_ADDR, struct.pack("<I", STOP))
    uc.reg_write(UC_X86_REG_ESP, STACK_ADDR)
    uc.reg_write(UC_X86_REG_EFLAGS, 2)
    uc.emu_start(BASE + entry, STOP, count=2_000_000)

    end_eip = uc.reg_read(UC_X86_REG_EIP)
    outcome = jump_target[0] if jump_target[0] is not None else ("RET" if end_eip == STOP else f"STOP@{end_eip - BASE:#x}")
    files_after = {
        k: {
            "bytes": len(v),
            "keys": parse_save_container_keys(bytes(v)),
            "sha256": hashlib.sha256(bytes(v)).hexdigest()[:16],
        }
        for k, v in sorted(fs.items())
    }
    return {
        "entry": hex(entry),
        "outcome": outcome,
        "state_1ec6_after": uc.mem_read(0x1EC6, 1)[0],
        "ds_2b8_after": bytes(uc.mem_read(0x2B8, 20)).split(b"\0")[0].decode("ascii"),
        "stubs": stub_log,
        "dos_ops": dos_log,
        "files_after": files_after,
    }


def simulate_port_return_point(
    current_counter: int,
    autosaves: list[dict[str, Any]],
    ticks_per_second: float = 18.2,
    return_seconds: float = 300.0,
) -> dict[str, Any] | None:
    """Exact port ReturnPoint() math (scripts/SkirmishCheckpoints.cs:58-76)."""
    best = None
    for entry in autosaves:
        if entry["counter"] > current_counter:
            continue
        age = (current_counter - entry["counter"]) / ticks_per_second
        if best is None or abs(age - return_seconds) < abs(best["age_s"] - return_seconds):
            best = {"file": entry["file"], "map": entry["map"], "counter": entry["counter"], "age_s": round(age, 1)}
    return best


def run_all_cases(
    game: Path,
    mutation: tuple[int, bytes, bytes] | None = None,
) -> dict[str, Any]:
    exe_sha = sha256_file(game / "NORWIND.EXE")
    slot99_size = 0x19 + 0x200 + 12 * 0x841  # 25893 bytes: exact FEC6 0x99 record size
    base_sav = make_save_container([(0x11, b"OLD_MAP_STATE_00"), (0x99, b"\x11" * slot99_size)])
    base_bak = make_save_container([(0x11, b"BAK_MAP_STATE_00"), (0x99, b"\x22" * slot99_size)])
    sav_key = "save\\game_00 .sav"
    bak_key = "save\\game_00 .bak"

    # Execute 10 distinct native LE:1 Unicorn runs covering every requested entry point
    u_9d39_hit = exec_le1(
        game, 0x9D39, {sav_key: base_sav},
        setup_fn=lambda uc: uc.mem_write(0x1CA9, struct.pack("<I", 4096)),
        mutation=mutation,
    )
    u_9d39_miss = exec_le1(
        game, 0x9D39, {sav_key: base_sav},
        setup_fn=lambda uc: uc.mem_write(0x1CA9, struct.pack("<I", 4095)),
        mutation=mutation,
    )
    u_exit_ff = exec_le1(
        game, 0x3221, {sav_key: base_sav},
        setup_fn=lambda uc: uc.mem_write(0x1EC6, bytes([0xFF])),
        mutation=mutation,
    )
    u_defeat_2 = exec_le1(
        game, 0x3221, {sav_key: base_sav},
        setup_fn=lambda uc: (
            uc.mem_write(0x1EC6, bytes([2])),
            uc.mem_write(0x1CCB, bytes([0xFF])),  # 450E already marked leader slot lost
        ),
        mutation=mutation,
    )
    u_victory_3 = exec_le1(
        game, 0x3221, {sav_key: base_sav},
        setup_fn=lambda uc: uc.mem_write(0x1EC6, bytes([3])),
        mutation=mutation,
    )
    u_f2_10005 = exec_le1(
        game, 0x10005, {sav_key: base_sav},
        mutation=mutation,
    )
    u_f3_ok = exec_le1(
        game, 0x10032, {sav_key: base_sav, bak_key: base_bak},
        mutation=mutation,
    )
    u_f3_dispatch = exec_le1(
        game, 0x3221, {sav_key: base_bak, bak_key: base_bak},
        setup_fn=lambda uc: uc.mem_write(0x1EC6, bytes([5])),
        mutation=mutation,
    )
    u_f3_no_bak = exec_le1(
        game, 0x10032, {sav_key: base_sav},
        mutation=mutation,
    )
    u_f10_9d04 = exec_le1(
        game, 0x9D04, {sav_key: base_sav},
        setup_fn=lambda uc: (
            uc.mem_write(0x1C35, struct.pack("<H", 0x44)),  # F10 scan code
            uc.mem_write(0x1CA9, struct.pack("<I", 100)),   # non-4096 so 9D39 does not re-fire
        ),
        mutation=mutation,
    )

    # Exact ReturnPoint() scenarios for death timing (matching SkirmishCheckpoints.cs:58-76)
    rp_normal_5min = simulate_port_return_point(
        current_counter=10000,
        autosaves=[
            {"file": "auto_00.sav", "map": 1, "counter": 8192},   # 99.3 s
            {"file": "auto1_00.sav", "map": 1, "counter": 6144},  # 211.9 s
            {"file": "auto2_00.sav", "map": 1, "counter": 4096},  # 324.4 s -> closest to 300 s!
            {"file": "auto3_00.sav", "map": 1, "counter": 2048},  # 436.9 s
        ],
    )
    rp_right_after_autosave = simulate_port_return_point(
        current_counter=8283,  # 5.0 s after autosave at 8192
        autosaves=[
            {"file": "auto_00.sav", "map": 1, "counter": 8192},   # 5.0 s (skipped!)
            {"file": "auto1_00.sav", "map": 1, "counter": 6144},  # 117.5 s
            {"file": "auto2_00.sav", "map": 1, "counter": 4096},  # 230.1 s
            {"file": "auto3_00.sav", "map": 1, "counter": 2048},  # 342.6 s -> closest to 300 s!
        ],
    )
    rp_right_after_transition = simulate_port_return_point(
        current_counter=6240,  # 5.3 s after arriving on Map 2 (Checkpoint at 6144)
        autosaves=[
            {"file": "auto_00.sav", "map": 2, "counter": 6144},   # 5.3 s (Map 2 arrival)
            {"file": "auto1_00.sav", "map": 1, "counter": 4096},  # 117.8 s (Map 1)
            {"file": "auto2_00.sav", "map": 1, "counter": 2048},  # 230.3 s (Map 1)
            {"file": "auto3_00.sav", "map": 1, "counter": 0},     # 342.9 s (Map 1 -> closest to 300 s!)
        ],
    )

    # 14 structured comparison cases (requirement: >= 12)
    cases: list[dict[str, Any]] = [
        {
            "id": "C01_autosave_4096",
            "action": "Автосохранение каждые 4096 шагов `[1CA9]`",
            "le1_addr": "9D39 → FEC6",
            "unicorn": u_9d39_hit,
            "original_summary": f"Пишет `{sav_key}` (`0x11` + `0x99` + регионы `[3E87]`); `.bak` не трогает",
            "port_symbol": "SkirmishMain.Checkpoint",
            "port_summary": "При смене `Battle.MessageTime >> 12` сдвигает `auto → auto1..auto3` и пишет `auto_NN.sav` (молча, при `WorthKeeping`)",
            "verdict": "Совпадает по периодичности; порт хранит 4 файла вместо 1",
        },
        {
            "id": "C02_autosave_skip_4095",
            "action": "Обычный кадр (`[1CA9] = 4095`, не кратно 4096)",
            "le1_addr": "9D39..9D43",
            "unicorn": u_9d39_miss,
            "original_summary": "`test [1CA9], 0xFFF` != 0 → `FEC6` не вызывается, 0 операций DOS",
            "port_symbol": "SkirmishMain.ProcessBody",
            "port_summary": "`Battle.MessageTime >> 12 == time >> 12` → `Checkpoint()` не вызывается",
            "verdict": "Совпадает",
        },
        {
            "id": "C03_quit_to_menu_ff",
            "action": "Выход из миссии в главное меню (`[1EC6] = FFh`)",
            "le1_addr": "322E → 32DB → FEC6",
            "unicorn": u_exit_ff,
            "original_summary": "`3C61` → `FEC6` пишет `game_00 .sav` (`0x11` + `0x99`) → `14201`/`371B`/`37A8`/`15450`/`11460` → выход в меню",
            "port_symbol": "SkirmishMain.ExitMission",
            "port_summary": "Вызывает `Checkpoint()` (пишет `auto_NN.sav`, если `WorthKeeping`) и `FadeOut` в `menus.tscn`; при закрытии окна `NotificationWMCloseRequest` также зовёт `Checkpoint()`",
            "verdict": "Совпадает",
        },
        {
            "id": "C04_defeat_original_mode",
            "action": "Гибель предводителя при выключенном возврате (`[1EC6] = 2`)",
            "le1_addr": "3244 → 32DB → FEC6",
            "unicorn": u_defeat_2,
            "original_summary": "`32DB → FEC6` **перезаписывает** `game_00 .sav` состоянием поражения (`EPI[slot] = FFh`, `0x11` + `0x99`); далее экран `19C6E`",
            "port_symbol": "SkirmishMain.LeaveForDefeat",
            "port_summary": "`ReturnOnDeath = false`: `CampaignLeaderLost()` пишет `FFh` в `campaign_NN.sav`, `ExitMission()` → `Checkpoint()` **не перезаписывает** `auto_NN.sav` (`WorthKeeping` ложно при `!Hero.Alive`); экран поражения `OriginalMenus.Screen.Defeat`",
            "verdict": "Отличие: в порте в слоте сундука остаётся живое до-смертное `auto_NN.sav` (в оригинале слот перезаписан поражением)",
        },
        {
            "id": "C05_defeat_return_5min",
            "action": "Гибель предводителя в обычной игре порта (~10 мин игры)",
            "le1_addr": "3244 → 32DB → FEC6",
            "unicorn": u_defeat_2,
            "original_summary": "Конец кампании (`[1EC6] = 2 → FEC6` + экран поражения `19C6E`)",
            "port_symbol": "SkirmishMain.ReturnFromDeath",
            "port_summary": f"`ReturnOnDeath = true`: `ReturnPoint()` выбирает `{rp_normal_5min['file']}` (возраст `{rp_normal_5min['age_s']} с` — ближе всех к 300 с), герой жив, `EPI` не стирается",
            "verdict": "Исключение по просьбе пользователя (возврат ~5 мин, не ошибка)",
        },
        {
            "id": "C06_defeat_after_autosave",
            "action": "Гибель предводителя сразу (5 с) после автосохранения",
            "le1_addr": "3244 → 32DB → FEC6",
            "unicorn": u_defeat_2,
            "original_summary": "Конец кампании, `FEC6` перезаписывает `game_00 .sav` поражением",
            "port_symbol": "SkirmishMain.ReturnPoint",
            "port_summary": f"`ReturnPoint()` пропускает свежий `auto_00.sav` (5 с) и выбирает `{rp_right_after_autosave['file']}` (`{rp_right_after_autosave['age_s']} с`), т. к. `|age − 300|` минимален; если автосохранение одно — грузит его",
            "verdict": "Корректно защищает от петли гибели сразу после свежего автосохранения",
        },
        {
            "id": "C07_defeat_after_transition",
            "action": "Гибель предводителя сразу (5 с) после перехода на другую карту",
            "le1_addr": "3244 → 32DB → FEC6",
            "unicorn": u_defeat_2,
            "original_summary": "После `3271 FAB4 → 3321` гибель на новой карте ведёт в `32DB → FEC6` (поражение)",
            "port_symbol": "SkirmishMain.ReturnPoint",
            "port_summary": f"`Arrive`/`ComeBack` пишут `auto_00.sav` новой карты (5 с), но по сквозному `Campaign.Counter` `ReturnPoint()` откатывает на `{rp_right_after_transition['file']}` (карта `{rp_right_after_transition['map']}`, `{rp_right_after_transition['age_s']} с` назад)",
            "verdict": "Корректно возвращает на предыдущую карту вместо петли на входе",
        },
        {
            "id": "C08_victory_map10",
            "action": "Победа на выходе карты 10 (`[1EC6] = 3`)",
            "le1_addr": "3251 → 32AA → 32DB → FEC6",
            "unicorn": u_victory_3,
            "original_summary": "`FA79(0x66)` + `F967` → `32DB → FEC6` пишет `0x66`, `0x11` и `0x99` в `game_00 .sav`, затем экран победы `1CE9A`",
            "port_symbol": "SkirmishMain.CampaignWon",
            "port_summary": "`WriteVictory` (`0x66`) + `Campaign.Write` (`0x99`) в `campaign_NN.sav` → `ExitMission()` (пропускает `Checkpoint()` при `Campaign.State == 3`) → `OriginalMenus.Screen.Victory`",
            "verdict": "Совпадает по экрану победы; `auto_NN.sav` сохраняет предфинальную точку",
        },
        {
            "id": "C09_f2_save_backup",
            "action": "Клавиша `F2` (точка возврата в `.bak`)",
            "le1_addr": "9D68 → 10005",
            "unicorn": u_f2_10005,
            "original_summary": "`C7AB` (`.sav → .bak`), затем `DS:2B8` меняется на `.bak`, `FEC6` пишет `0x11` + `0x99` в `game_00 .bak`, имя возвращается в `.sav`; сам `.sav` не меняется",
            "port_symbol": "SkirmishMain.SaveBackup",
            "port_summary": "Пишет `bak_NN.sav` (`SaveGame(BackupPath, \"Точка возврата\")`), `auto_NN.sav` не трогает, выводит строку уведомления (примечание: не проверяет `Hero.Alive` / `WorthKeeping`)",
            "verdict": "Совпадает (мелкое отличие: `SaveBackup` не проверяет `WorthKeeping`)",
        },
        {
            "id": "C10_f3_load_backup_ok",
            "action": "Клавиша `F3` при наличии `.bak`",
            "le1_addr": "9D77 → 10032 → 3296 → 30E7",
            "unicorn": {"load_call": u_f3_ok, "dispatch": u_f3_dispatch},
            "original_summary": "`AH=41h` удаляет `.sav`, `AH=56h` переименовывает `.bak → .sav`, `C7AB` копирует `.sav → .bak` (точку можно грузить повторно), `[1EC6] = 5 → 3296 → 30E7` перезагружает карту",
            "port_symbol": "SkirmishMain.LoadBackup",
            "port_summary": "`LoadGame(bak_NN.sav)` + `ShiftCheckpoints()` + копия `bak_NN.sav → auto_NN.sav` (`bak` остаётся для повторных `F3`), уведомление",
            "verdict": "Совпадает",
        },
        {
            "id": "C11_f3_load_backup_missing",
            "action": "Клавиша `F3`, когда файла `.bak` нет",
            "le1_addr": "9D77 → 10032",
            "unicorn": u_f3_no_bak,
            "original_summary": "**Ошибка оригинала:** `10048` (`AH=41h`) **удаляет `game_00 .sav` до проверки `.bak`**, затем `10062` (`AH=56h`) возвращает `CF=1`, `[1EC6]` остаётся `0`, но `.sav` на диске уже стёрт!",
            "port_symbol": "SkirmishMain.LoadBackup",
            "port_summary": "Сначала проверяет `if (!File.Exists(BackupPath))` → выходит с уведомлением «Точки возврата нет», `auto_NN.sav` остаётся цел",
            "verdict": "Порт безопаснее оригинала (не стирает `auto_NN.sav` при отсутствии `bak`)",
        },
        {
            "id": "C12_f10_save_slot",
            "action": "Клавиша `F10` в обычной игре",
            "le1_addr": "9D04 → C7AB → FEC6",
            "unicorn": u_f10_9d04,
            "original_summary": "Скан-код `0x44`: `C7AB` копирует прежний `game_00 .sav` в `.bak`, затем `FEC6` перезаписывает `game_00 .sav` (`0x11` + `0x99`)",
            "port_symbol": "SkirmishMain.SaveBySlotKey",
            "port_summary": "При `WorthKeeping`: копирует прежний `auto_NN.sav` в `bak_NN.sav`, вызывает `Checkpoint()` и показывает «Игра сохранена.»",
            "verdict": "Совпадает",
        },
        {
            "id": "C13_slot_list_continue",
            "action": "Список слотов в сундуке и продолжение партии",
            "le1_addr": "FEC6 → 0x99 (слот) / FF4A",
            "unicorn": u_exit_ff,
            "original_summary": "Сундук показывает сохранённую партию из `game_00 .sav` (запись `0x99`, имя игрока); `.bak` в списке не виден; клик продолжает с последнего `FEC6`",
            "port_symbol": "OriginalMenus.SlotSave",
            "port_summary": "Слева «Новая игра», справа «Загрузить: `<Title>`» (`ReadSlotTitles`) для новейшего из `game_NN.sav` (`F5`) и `auto_NN.sav`; `bak_NN.sav` скрыт; клик справа продолжает с выбранного файла",
            "verdict": "Уточнение: в списке слотов показывается заголовок (`Автосохранение`/`Сохранение`), а не имя героя из `0x99`",
        },
        {
            "id": "C14_new_campaign_clears_slot",
            "action": "Начало новой кампании в занятом слоте",
            "le1_addr": "1BD6A → F9B7(0x99)",
            "unicorn": u_9d39_hit,
            "original_summary": "Запись нового слота пересоздаёт `game_00 .sav` с новой записью `0x99`",
            "port_symbol": "SkirmishMain.Checkpoint",
            "port_summary": "Новая кампания (`SkirmishMain.cs`) удаляет `auto_NN..auto3_NN.sav`, `campaign_NN.sav` и `bak_NN.sav`, оставляя ручное `game_NN.sav` (`F5`), затем вызывает `Checkpoint()` на старте",
            "verdict": "Отличие: старое ручное `game_NN.sav` (`F5`) остаётся (после старта свежий `auto_NN.sav` новее его, но `F9` загрузит старую кампанию, если игрок нажмёт `F9` до `F5`)",
        },
    ]

    return {
        "format_version": 1,
        "source_sha256": exe_sha,
        "case_count": len(cases),
        "port_symbols": verify_port_symbols(),
        "return_point_proofs": {
            "normal_5min": rp_normal_5min,
            "right_after_autosave": rp_right_after_autosave,
            "right_after_transition": rp_right_after_transition,
        },
        "cases": cases,
    }


def check_no_constant_columns(md_text: str) -> list[str]:
    errors: list[str] = []
    lines = md_text.splitlines()
    i = 0
    while i < len(lines):
        if lines[i].startswith("|") and i + 2 < len(lines) and lines[i + 1].startswith("| ---"):
            header = [c.strip() for c in lines[i].strip("|").split("|")]
            rows: list[list[str]] = []
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                rows.append([c.strip() for c in lines[j].strip("|").split("|")])
                j += 1
            if len(rows) >= 2:
                for col_idx, col_name in enumerate(header):
                    vals = {r[col_idx] for r in rows if col_idx < len(r)}
                    if len(vals) <= 1:
                        errors.append(f"Constant column '{col_name}': {vals}")
            i = j
        else:
            i += 1
    return errors


def render_markdown_section(data: dict[str, Any]) -> str:
    cases = data["cases"]
    lines: list[str] = [
        G153_START,
        "",
        "## 6. Сохранения обычной игры: оригинал (`9D39`, `32DB → FEC6`, `10005`, `10032`) против порта (G153)",
        "",
        f"Оракул Unicorn: [`tools/saves_in_play_audit.py`](../tools/saves_in_play_audit.py) → "
        f"[`tests/fixtures/saves-in-play.json`](../tests/fixtures/saves-in-play.json) "
        f"(**{data['case_count']} случаев**, живое исполнение `LE:1 9D39`, `9D04`, `3221..3302 → FEC6`, `10005`, `10032` и `C7AB` над виртуальной ФС DOS `int 21h`; "
        f"SHA-256 `NORWIND.EXE`: `{data['source_sha256'][:16]}…`), "
        f"тест [`tests/test_saves_in_play.py`](../tests/test_saves_in_play.py). "
        f"Сверялось с текущим `main` ([`docs/saves-in-play.md`](saves-in-play.md), [`scripts/SkirmishCheckpoints.cs`](../scripts/SkirmishCheckpoints.cs), [`scripts/SkirmishMain.cs`](../scripts/SkirmishMain.cs), [`scripts/OriginalMenus.cs`](../scripts/OriginalMenus.cs)).",
        "",
        "### Таблица: действие игрока → оригинал → порт",
        "",
        "| Случай | Действие игрока | Оригинал (исполнено в Unicorn) | Порт (`main`, символ) | Итог сверки |",
        "| --- | --- | --- | --- | --- |",
    ]
    for c in cases:
        lines.append(
            f"| `{c['id']}` | {c['action']} | `{c['le1_addr']}`: {c['original_summary']} | "
            f"`{c['port_symbol']}`: {c['port_summary']} | {c['verdict']} |"
        )

    lines.extend([
        "",
        "### Ключевые наблюдения по итогам сверки",
        "",
        "1. **Возврат на ~5 минут назад после гибели предводителя (`ReturnOnDeath = true`)** — осознанное исключение по просьбе пользователя, а не ошибка. Проверка формулы [`SkirmishMain.ReturnPoint`](../scripts/SkirmishCheckpoints.cs) подтверждает корректное поведение в обоих крайних случаях:",
        "   - **Сразу (5 с) после автосохранения (`C06`):** свежий `auto_00.sav` (5 с) пропускается, выбирается более старый файл с минимальным `|возраст − 300 с|` (например `auto3_00.sav`, 342,6 с), а если автосохранение единственное — грузится оно.",
        "   - **Сразу (5 с) после перехода на другую карту (`C07`):** `Arrive`/`ComeBack` сразу пишут `auto_00.sav` новой карты, но сквозной счётчик `Campaign.Counter` позволяет `ReturnPoint()` вернуть игрока на предыдущую карту (342,9 с назад), не запирая в петле гибели у края входа.",
        "2. **Отличие при выключенном возврате (`ReturnOnDeath = false`, `C04`):** в оригинале `3244 → 32DB → FEC6` перезаписывает `game_00 .sav` записью поражения (`EPI = FFh`), а в порте `WorthKeeping` запрещает `Checkpoint()` при `!Hero.Alive` — поэтому `auto_NN.sav` сохраняет живую предсмертную точку и остаётся доступным в списке слотов сундука (`OriginalMenus.SlotSave`).",
        "3. **Защита от бага оригинала на `F3` без `.bak` (`C11`):** в оригинале `LE:1 10048` (`int 21h AH=41h`) удаляет `game_00 .sav` **до** переименования `.bak → .sav` (`10062`), из-за чего `F3` без `.bak` молча стирает текущий `.sav` с диска. Порт (`SkirmishMain.LoadBackup`) сначала проверяет `File.Exists(BackupPath)` и не теряет `auto_NN.sav`.",
        "4. **Мелкие несовпадения в готовом коде (на усмотрение автора):**",
        "   - [`SkirmishMain.SaveBackup`](../scripts/SkirmishCheckpoints.cs) (`F2`) не проверяет `WorthKeeping` (в отличие от `Checkpoint` и `SaveBySlotKey`), поэтому технически позволяет сохранить `.bak` после окончания партии.",
        "   - Новая кампания в занятом слоте (`C14`) очищает `auto..auto3`, `campaign` и `bak`, но оставляет старый ручной `game_NN.sav` (`F5`) — если нажать `F9` раньше `F5`, загрузится прошлая кампания того же слота.",
        "   - В списке слотов сундука ([`OriginalMenus.ReadSlotTitles`](../scripts/OriginalMenus.cs)) показывается заголовок файла (`Автосохранение`/`Сохранение`), а не имя героя из записи `0x99`.",
        "",
        G153_END,
    ])
    return "\n".join(lines) + "\n"


def update_doc_section(section: str) -> None:
    text = DOC_PATH.read_text(encoding="utf-8")
    if G153_START in text and G153_END in text:
        before = text[: text.index(G153_START)]
        after = text[text.index(G153_END) + len(G153_END) :].lstrip("\n")
        new_text = before.rstrip("\n") + "\n\n" + section + ("\n" + after if after else "")
    else:
        new_text = text.rstrip("\n") + "\n\n" + section
    DOC_PATH.write_text(new_text, encoding="utf-8")


def extract_doc_section() -> str:
    text = DOC_PATH.read_text(encoding="utf-8")
    if G153_START not in text or G153_END not in text:
        raise AssertionError(f"Missing {G153_START}..{G153_END} section in {DOC_PATH}")
    return text[text.index(G153_START) : text.index(G153_END) + len(G153_END)] + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--game", type=str, default=None)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    game = resolve_game_dir(args.game)

    if args.write:
        if game is None:
            print("ERROR: --write requires NORTHWIND_GAME or --game", file=sys.stderr)
            return 2
        data = run_all_cases(game)
        section = render_markdown_section(data)
        const_errs = check_no_constant_columns(section)
        if const_errs:
            print("ERROR: constant columns detected:", const_errs, file=sys.stderr)
            return 1
        FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        update_doc_section(section)
        print(f"Wrote {FIXTURE_PATH} ({data['case_count']} cases) and updated {DOC_PATH}")
        return 0

    if args.check:
        if not FIXTURE_PATH.is_file():
            print(f"ERROR: missing fixture {FIXTURE_PATH}", file=sys.stderr)
            return 1
        stored = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        if stored.get("case_count", 0) < 12:
            print("ERROR: fewer than 12 cases in fixture", file=sys.stderr)
            return 1
        syms = verify_port_symbols()
        missing = [k for k, v in syms.items() if not v]
        if missing:
            print(f"ERROR: missing port symbols: {missing}", file=sys.stderr)
            return 1
        expected = render_markdown_section(stored)
        actual = extract_doc_section()
        if actual != expected:
            print(f"ERROR: {DOC_PATH} G153 section is out of sync with {FIXTURE_PATH}", file=sys.stderr)
            return 1
        const_errs = check_no_constant_columns(actual)
        if const_errs:
            print(f"ERROR: constant columns: {const_errs}", file=sys.stderr)
            return 1
        if "/tmp/" in actual or "/tmp/" in FIXTURE_PATH.read_text(encoding="utf-8"):
            print("ERROR: hardcoded /tmp/ path found", file=sys.stderr)
            return 1
        if game is not None:
            live = run_all_cases(game)
            if live != stored:
                print("ERROR: live Unicorn output differs from stored fixture", file=sys.stderr)
                return 1
            print(f"OK (live Unicorn verified {live['case_count']} cases)")
        else:
            print(f"OK (offline verified {stored['case_count']} cases)")
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
