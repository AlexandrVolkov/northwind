#!/usr/bin/env python3
"""G15 (C101): Unicorn oracle binding real 285E (DPMI 0000/0007/0008 + LDT) to 3396 -> 2D9E -> FAB4/10CA0 -> FC63 -> A10B -> 42BB -> 96CD.

Verifies:
  1. Genuine LE:1 285E with G8's DPMI 0000/0007/0008 + real LDT + genuine MOV FS, EBX.
  2. Native campaign loader & save roundtrip chain 3396 -> 2D9E -> FAB4/10CA0 -> FC63 with zero game-service stubs.
  3. First post-load FS-accessing procedures (A10B, 42BB, 96CD) running real ARMY__00..05.WRK scripts that read FS data slots
     and invoke real relocated LE:1 engine services through `call dword ptr fs:[offset]`.
  4. Static comparison of the real 285E FS table + dynamic runtime FS slots against scripts/OriginalBlockH285E.cs (read-only).
  5. Sabotage suite verifying observable divergence without execution crashes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from unicorn import UC_HOOK_INTR, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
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
    UC_X86_REG_LDTR,
    UC_X86_REG_SS,
)

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import scenario_full_load as full
from fs_initialization_audit import (
    FS_REGION_SIZE,
    analyze_procedure_structure,
    decode_descriptor,
    extract_le1_fixups,
    ldt_selector,
    load_verified_exe,
    make_descriptor,
    normalize_fs_region,
)
from scenario_services import install_services
from verify_campaign_marks import BASE, STOP, machine

ROOT = TOOLS_DIR.parent
DEFAULT_FIXTURE = ROOT / "tests" / "fixtures" / "fs-loader-audit.json"
DEFAULT_DOC = ROOT / "docs" / "fs-loader-audit.md"
CS_BLOCK_H285E = ROOT / "scripts" / "OriginalBlockH285E.cs"
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"

GDT_ADDR = 0x3F80000
LDT_ADDR = 0x3F81000
DUMMY_FS_BASE = 0x3F40000
SEL_DS = 0x10
SEL_CS = 0x18
SEL_LDT_SYS = 0x20

# Dynamic FS slots NOT written by 285E; populated at runtime by 2480, 42BB, A10B, 9BF9.
DYNAMIC_FS_SLOTS: dict[int, dict[str, Any]] = {
    0x000: {"size": 4, "writer": "LE:1 0x2618 (2480 ← 2D9E)", "source": "DS:[0x18EA] (высота карты в пикселях)"},
    0x004: {"size": 4, "writer": "LE:1 0x2622 (2480 ← 2D9E)", "source": "DS:[0x18E6] (ширина карты в пикселях)"},
    0x008: {"size": 4, "writer": "LE:1 0x2636 (2480 ← 2D9E)", "source": "DS:[0x6AA] (база пула объектов карты)"},
    0x010: {"size": 1, "writer": "LE:1 0x262C (2480) / 0x42E1 (42BB)", "source": "DS:[0x19EA] (счётчик тактов / чётность)"},
    0x13D: {"size": 1, "writer": "LE:1 0xA1CB (A10B)", "source": "DS:[0x19E7] (маска частот 5/2 тиков)"},
    0x142: {"size": 1, "writer": "LE:1 0x2640 (2480 ← 2D9E)", "source": "DS:[0x6C6] (число участников сценария)"},
    0x17F: {"size": 4, "writer": "LE:1 0x9C19 (9BF9)", "source": "DS:[0x1CA9] (счётчик тактов кампании)"},
}

DEFAULT_CASES: list[dict[str, Any]] = [
    {"name": "game_map01_fsA", "map": 1, "episode": "game.epi", "sound": 0, "seed": 1, "last": 0, "fs_base": 0x3F00000, "ldt_index": 3},
    {"name": "game_map02_fsB", "map": 2, "episode": "game.epi", "sound": 1, "seed": 2, "last": 0, "fs_base": 0x3F10000, "ldt_index": 5},
    {"name": "game_map05_fsA", "map": 5, "episode": "game.epi", "sound": 0, "seed": 1, "last": 0, "fs_base": 0x3F00000, "ldt_index": 3},
    {"name": "game_map09_fsB", "map": 9, "episode": "game.epi", "sound": 1, "seed": 2, "last": 1, "fs_base": 0x3F10000, "ldt_index": 5},
    {"name": "demo_map21_fsA", "map": 21, "episode": "demo.epi", "sound": 0, "seed": 1, "last": 0, "fs_base": 0x3F00000, "ldt_index": 3},
    {"name": "demo2_map22_fsB", "map": 22, "episode": "demo2.epi", "sound": 1, "seed": 2, "last": 0, "fs_base": 0x3F10000, "ldt_index": 5},
]


def load_le1_annotation_titles() -> dict[int, str]:
    """Map LE:1 start offset -> short title from annotations.json (best-effort)."""
    if not ANNOTATIONS_PATH.is_file():
        return {}
    data = json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8"))
    out: dict[int, str] = {}
    for r in data.get("regions", []):
        if r.get("object") != "LE:1":
            continue
        start = r.get("start")
        if isinstance(start, str):
            try:
                start = int(start, 16)
            except ValueError:
                continue
        if isinstance(start, int):
            out.setdefault(start, str(r.get("title", "")))
    return out


def build_full_relocated_le1(raw: bytes, le: int, objs: list[dict[str, Any]]) -> bytes:
    """Apply all LE:1 fixups (LE:1 -> BASE, LE:2 -> 0, LE:3 -> full.L3)."""
    payload = objs[0]["payload"]
    fixups = extract_le1_fixups(raw, le, objs, start=0, end=len(payload))
    buf = bytearray(payload)
    bases = {1: BASE, 2: 0, 3: full.L3}
    for f in fixups:
        struct.pack_into("<I", buf, f.site, (bases[f.target_obj] + f.target_off) & 0xFFFFFFFF)
    return bytes(buf)


def compare_with_cs_port(
    raw: bytes, le: int, objs: list[dict[str, Any]], cs_path: Path = CS_BLOCK_H285E
) -> dict[str, Any]:
    """Compare all 107 static writes in NORWIND.EXE 285E against scripts/OriginalBlockH285E.cs (read-only)."""
    fixups = extract_le1_fixups(raw, le, objs)
    info = analyze_procedure_structure(objs[0]["payload"], fixups)
    orig_writes = {w["fs_offset"]: w for w in info["fs_writes"]}

    cs_text = cs_path.read_text(encoding="utf-8")
    cs_writes: dict[int, int] = {}
    for m in re.finditer(
        r"s\.M\.Write32\(unchecked\(s\.SegBase\[4\]\s*\+\s*0x([0-9a-fA-F]+)u\),\s*\(0x([0-9a-fA-F]+)u\)\);",
        cs_text,
    ):
        cs_writes[int(m.group(1), 16)] = int(m.group(2), 16)

    orig_keys = set(orig_writes)
    cs_keys = set(cs_writes)
    matched = sorted(
        off for off in (orig_keys & cs_keys) if orig_writes[off]["target_offset"] == cs_writes[off]
    )
    mismatched = [
        {
            "fs_offset": f"0x{off:03X}",
            "orig": f"{orig_writes[off]['target_obj']}:0x{orig_writes[off]['target_offset']:X}",
            "cs": f"0x{cs_writes[off]:X}",
        }
        for off in sorted(orig_keys & cs_keys)
        if orig_writes[off]["target_offset"] != cs_writes[off]
    ]
    missing_in_cs = [f"0x{off:03X}" for off in sorted(orig_keys - cs_keys)]
    extra_in_cs = [f"0x{off:03X}" for off in sorted(cs_keys - orig_keys)]

    sets_seg_fs = bool(re.search(r"s\.Seg\[4\]\s*=", cs_text))
    sets_segbase_fs = bool(re.search(r"s\.SegBase\[4\]\s*=", cs_text))
    dpmi_calls = len(re.findall(r"s\.W\.Int\(0x31,\s*s\)", cs_text))

    return {
        "cs_file": str(cs_path.relative_to(ROOT)),
        "orig_static_count": len(orig_writes),
        "cs_static_count": len(cs_writes),
        "exact_match_count": len(matched),
        "mismatched": mismatched,
        "missing_in_cs": missing_in_cs,
        "extra_in_cs": extra_in_cs,
        "non_le1_slots": [
            {
                "fs_offset": f"0x{off:03X}",
                "target": f"{orig_writes[off]['target_obj']}:0x{orig_writes[off]['target_offset']:X}",
                "cs_value": f"0x{cs_writes[off]:X}",
            }
            for off in sorted(orig_keys)
            if orig_writes[off]["target_obj"] != "LE:1"
        ],
        "cs_sets_seg4": sets_seg_fs,
        "cs_sets_segbase4": sets_segbase_fs,
        "cs_int31_call_count": dpmi_calls,
        "dynamic_runtime_slots_outside_285e": [
            {"fs_offset": f"0x{off:03X}", **meta} for off, meta in sorted(DYNAMIC_FS_SLOTS.items())
        ],
    }


def run_loader_case(
    game_dir: Path,
    reloc_code: bytes,
    files: dict[str, bytes],
    fs_writes: list[dict[str, Any]],
    case: dict[str, Any],
    *,
    fail_dpmi: int | None = None,
    code_patch: tuple[int, int, int] | None = None,
    run_ticks: int = 2,
) -> dict[str, Any]:
    """Run real 285E -> 3396 -> 2D9E -> FAB4/10CA0 -> FC63 -> A10B -> 42BB(xN) -> 96CD in Unicorn."""
    fs_base = int(case["fs_base"])
    alloc_sel = ldt_selector(int(case["ldt_index"]), rpl=3)
    init_sel = ldt_selector(1, rpl=3)

    cpu = machine(game_dir)
    cpu.mem_map(0x160000, 0x3EA0000)
    cpu.mem_write(0x1000000, b"\xa5" * 0x3000000)

    prep_case = {
        "map": case["map"],
        "sound": case["sound"],
        "seed": case["seed"],
        "last": case["last"],
        "fail": 0,
        "missing": "",
    }
    prev_fs, prev_gdt = full.FS, full.GDT
    full.FS, full.GDT = fs_base, GDT_ADDR
    try:
        full.prepare(cpu, prep_case, files)
    finally:
        full.FS, full.GDT = prev_fs, prev_gdt

    code_buf = bytearray(reloc_code)
    if code_patch is not None:
        site, before, after = code_patch
        if code_buf[site] != before:
            raise ValueError(f"Patch mismatch at LE:1 0x{site:X}: expected 0x{before:02X}, got 0x{code_buf[site]:02X}")
        code_buf[site] = after
    cpu.mem_write(BASE, bytes(code_buf))
    cpu.mem_write(0x200000, b"\xa5" * 0xE0000)
    cpu.mem_write(0x6CA, bytes((i * 37 + 11) & 255 for i in range(0x6CA, 0x6CA + 6 * 86)))
    for addr, name in (
        (0x180, case["episode"]),
        (0x1A0, "army__00.spr"),
        (0x1B0, "army__00.dat"),
        (0x1C0, "army__00.wrk"),
        (0x1E0, "army__00.fx"),
        (0x1F0, "army__00.tre"),
    ):
        cpu.mem_write(addr, name.encode() + b"\0")

    # Program [0x69E] = FS linear base; fill FS + guard bytes with 0xCC sentinel.
    cpu.mem_write(0x69E, struct.pack("<I", fs_base))
    cpu.mem_write(fs_base, b"\xcc" * 0x200)

    # Real protected-mode GDT + LDT (exact G8 model)
    cpu.mem_write(GDT_ADDR, b"\x00" * 0x1000)
    cpu.mem_write(LDT_ADDR, b"\x00" * 0x1000)
    cpu.mem_write(GDT_ADDR + SEL_DS, make_descriptor(0, 0xFFFFF, 0x92, 0xC0))
    cpu.mem_write(GDT_ADDR + SEL_CS, make_descriptor(0, 0xFFFFF, 0x9A, 0xC0))
    cpu.mem_write(GDT_ADDR + SEL_LDT_SYS, make_descriptor(LDT_ADDR, 0x0FFF, 0x82, 0x00))
    cpu.mem_write(LDT_ADDR + (init_sel >> 3) * 8, make_descriptor(DUMMY_FS_BASE, 0x0FFF, 0xF2, 0x40))
    cpu.reg_write(UC_X86_REG_GDTR, (0, GDT_ADDR, 0x0FFF, 0))
    cpu.reg_write(UC_X86_REG_LDTR, (SEL_LDT_SYS, LDT_ADDR, 0x0FFF, 0x82))
    for reg in (UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS):
        cpu.reg_write(reg, SEL_DS)
    cpu.reg_write(UC_X86_REG_CS, SEL_CS)
    cpu.reg_write(UC_X86_REG_FS, init_sel)

    # Phase 1: DPMI 0000/0007/0008 hook for 285E
    dpmi_log: list[dict[str, Any]] = []
    dpmi_desc: dict[int, list[int]] = {}

    def dpmi_285e_hook(uc, intno, _):
        if intno != 0x31:
            raise ValueError(f"Unexpected INT 0x{intno:02X} inside 285E")
        ax = uc.reg_read(UC_X86_REG_EAX) & 0xFFFF
        bx = uc.reg_read(UC_X86_REG_EBX) & 0xFFFF
        cx = uc.reg_read(UC_X86_REG_ECX) & 0xFFFF
        dx = uc.reg_read(UC_X86_REG_EDX) & 0xFFFF
        eflags = uc.reg_read(UC_X86_REG_EFLAGS)
        if fail_dpmi == ax:
            uc.reg_write(UC_X86_REG_EAX, (uc.reg_read(UC_X86_REG_EAX) & 0xFFFF0000) | 0x8011)
            uc.reg_write(UC_X86_REG_EFLAGS, eflags | 1)
            dpmi_log.append({"ax": f"0x{ax:04X}", "ok": False, "error": "0x8011"})
            return
        if ax == 0x0000:
            if cx != 1:
                raise ValueError(f"Expected CX=1 in DPMI 0000, got {cx}")
            dpmi_desc[alloc_sel] = [0, 0]
            uc.mem_write(LDT_ADDR + (alloc_sel >> 3) * 8, make_descriptor(0, 0, 0xF2, 0x40))
            uc.reg_write(UC_X86_REG_EAX, (uc.reg_read(UC_X86_REG_EAX) & 0xFFFF0000) | alloc_sel)
            uc.reg_write(UC_X86_REG_EFLAGS, eflags & ~1)
            dpmi_log.append({"ax": "0x0000", "ok": True, "selector": f"0x{alloc_sel:04X}"})
        elif ax == 0x0007:
            base = (cx << 16) | dx
            dpmi_desc[bx][0] = base
            uc.mem_write(LDT_ADDR + (bx >> 3) * 8, make_descriptor(base, dpmi_desc[bx][1], 0xF2, 0x40))
            uc.reg_write(UC_X86_REG_EFLAGS, eflags & ~1)
            dpmi_log.append({"ax": "0x0007", "ok": True, "selector": f"0x{bx:04X}", "base": f"0x{base:08X}"})
        elif ax == 0x0008:
            limit = (cx << 16) | dx
            dpmi_desc[bx][1] = limit
            uc.mem_write(LDT_ADDR + (bx >> 3) * 8, make_descriptor(dpmi_desc[bx][0], limit, 0xF2, 0x40))
            uc.reg_write(UC_X86_REG_EFLAGS, eflags & ~1)
            dpmi_log.append({"ax": "0x0008", "ok": True, "selector": f"0x{bx:04X}", "limit": f"0x{limit:05X}"})
        else:
            raise ValueError(f"Unexpected DPMI function 0x{ax:04X}")

    phase = ["init"]
    fs_events: list[tuple[str, str, int, int, int, int]] = []

    def on_fs_read(uc, access, addr, size, val, _):
        data = int.from_bytes(uc.mem_read(addr, size), "little")
        fs_events.append((phase[0], "R", addr - fs_base, size, uc.reg_read(UC_X86_REG_EIP), data))

    def on_fs_write(uc, access, addr, size, val, _):
        fs_events.append((phase[0], "W", addr - fs_base, size, uc.reg_read(UC_X86_REG_EIP), val))

    cpu.hook_add(UC_HOOK_MEM_READ, on_fs_read, begin=fs_base, end=fs_base + 0x1FF)
    cpu.hook_add(UC_HOOK_MEM_WRITE, on_fs_write, begin=fs_base, end=fs_base + 0x1FF)

    def run_proc(name: str, entry: int, *, expect_cf_zero: bool = True) -> dict[str, Any]:
        phase[0] = name
        cpu.mem_write(0x80000, struct.pack("<I", STOP))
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
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.reg_write(UC_X86_REG_EFLAGS, 2)
        cpu.emu_start(BASE + entry, STOP, count=5_000_000)
        eip = cpu.reg_read(UC_X86_REG_EIP)
        esp = cpu.reg_read(UC_X86_REG_ESP)
        eax = cpu.reg_read(UC_X86_REG_EAX)
        cf = bool(cpu.reg_read(UC_X86_REG_EFLAGS) & 1)
        fs_now = cpu.reg_read(UC_X86_REG_FS)
        if eip != STOP or esp != 0x80004:
            raise ValueError(f"Abnormal return in {name}: EIP=0x{eip:X}, ESP=0x{esp:X}")
        if expect_cf_zero and cf:
            raise ValueError(f"Unexpected CF=1 in {name} (EAX=0x{eax:X})")
        return {"eax": eax, "cf": cf, "fs": fs_now}

    h_dpmi = cpu.hook_add(UC_HOOK_INTR, dpmi_285e_hook)
    res_285e = run_proc("285E", 0x285E, expect_cf_zero=(fail_dpmi is None))
    cpu.hook_del(h_dpmi)

    desc_after_285e = decode_descriptor(bytes(cpu.mem_read(LDT_ADDR + (alloc_sel >> 3) * 8, 8)))
    fs_after_285e = normalize_fs_region(bytes(cpu.mem_read(fs_base, FS_REGION_SIZE)), fs_writes, le1_base=BASE, le2_base=0)
    fs_sha_after_285e = hashlib.sha256(fs_after_285e).hexdigest()

    if fail_dpmi is not None:
        return {
            "name": case["name"],
            "dpmi_failed": f"0x{fail_dpmi:04X}",
            "res_285e": {"eax": res_285e["eax"], "cf": res_285e["cf"], "fs": f"0x{res_285e['fs']:04X}"},
            "dpmi_log": dpmi_log,
            "ldt_descriptor": desc_after_285e,
            "fs_sha_after_285e": fs_sha_after_285e,
            "fs_events_285e": len(fs_events),
        }

    # Phase 2: install DOS + DPMI 0501/0502/0600 host (no game-service stubs)
    local_files = dict(files)
    state: dict[str, Any] = {
        "case": {"kind": "real", "fail_alloc": False},
        "files": local_files,
        "calls": [],
        "open": {},
        "next": 5,
        "cursor": 0x400000,
        "ordinal": 0,
        "writable": True,
    }

    def plan_alloc(uc, intno, _):
        if intno == 0x31 and (uc.reg_read(UC_X86_REG_EAX) & 0xFFFF) == 0x0501:
            size = ((uc.reg_read(UC_X86_REG_EBX) & 0xFFFF) << 16) | (uc.reg_read(UC_X86_REG_ECX) & 0xFFFF)
            state["ordinal"] += 1
            state["cursor"] = (state["cursor"] + 4095) & ~4095
            state["address"] = state["cursor"]
            state["handle"] = 0x12340000 + state["ordinal"]
            state["cursor"] += size

    cpu.hook_add(UC_HOOK_INTR, plan_alloc)
    state["opener"] = lambda name: local_files.get(
        name.partition(".")[0].rstrip() + name.partition(".")[1] + name.partition(".")[2]
    )
    install_services(cpu, state, {})

    run_proc("3396", 0x3396)

    # Record loaded WRK base ranges per army (from 0x6CA + army*86 + 9)
    army_count = cpu.mem_read(0x6C7, 1)[0]
    wrk_bases: list[tuple[int, int, int]] = []
    for idx in range(army_count):
        rec = 0x6CA + idx * 86
        army_id = cpu.mem_read(rec + 8, 1)[0]
        wrk_base = struct.unpack_from("<I", bytes(cpu.mem_read(rec + 9, 4)))[0]
        wrk_len = len(files[f"army__{army_id:02}.wrk"])
        wrk_bases.append((army_id, wrk_base, wrk_base + wrk_len))

    state.update(cursor=0x2000000, ordinal=0, next=5)
    run_proc("2D9E", 0x2D9E)

    # Native FAB4 (+ 10CA0) save roundtrip -> FC63 restore
    cpu.mem_write(0x2B8, b"save\0")
    epi = local_files[case["episode"]]
    cell = list(epi[0x166 : 0x166 + epi[0] * epi[1]]).index(case["map"])
    cpu.mem_write(0x1CC7, bytes([cell % epi[0], cell // epi[0]]))
    local_files.pop("save", None)
    state["next"] = 5
    run_proc("FAB4", 0xFAB4)
    saved_sha = hashlib.sha256(local_files["save"]).hexdigest()

    state.update(cursor=0x3000000, ordinal=0, next=5)
    run_proc("FC63", 0xFC63)

    fs_after_fc63_raw = bytes(cpu.mem_read(fs_base, FS_REGION_SIZE))
    fs_after_fc63_norm = normalize_fs_region(fs_after_fc63_raw, fs_writes, le1_base=BASE, le2_base=0)
    fs_sha_after_fc63 = hashlib.sha256(fs_after_fc63_norm).hexdigest()

    # Phase 3: First FS-updating/reading procedures (A10B -> 42BB x run_ticks -> 96CD)
    # Clear pause flag LE:3:0x4169 and set normal speed LE:3:0x908E = 0xFA (threshold 5), 19E4 = 10.
    cpu.mem_write(full.L3 + 0x4169, b"\x00")
    cpu.mem_write(full.L3 + 0x908E, b"\xfa")
    cpu.mem_write(0x1C35, b"\x00\x00")
    cpu.mem_write(0x19E4, b"\x0a")
    cpu.mem_write(0x19E5, b"\x00")
    cpu.mem_write(0x19E6, b"\x00")
    cpu.mem_write(0x1C4D, b"\x00")
    cpu.mem_write(0x1C4E, b"\x01")
    cpu.mem_write(0x1C4F, b"\x01")

    run_proc("A10B", 0xA10B)
    for t in range(run_ticks):
        cpu.mem_write(0x1C4E, b"\x01")
        cpu.mem_write(0x1C4F, b"\x01")
        run_proc("42BB", 0x42BB)
    run_proc("96CD", 0x96CD)

    fs_after_tick_raw = bytes(cpu.mem_read(fs_base, FS_REGION_SIZE))
    fs_after_tick_norm = normalize_fs_region(fs_after_tick_raw, fs_writes, le1_base=BASE, le2_base=0)
    fs_sha_after_tick = hashlib.sha256(fs_after_tick_norm).hexdigest()

    # Summarize FS accesses by phase and slot
    def classify_eip(eip: int) -> str:
        if BASE <= eip < BASE + len(reloc_code):
            return f"LE:1:0x{eip - BASE:X}"
        for army_id, lo, hi in wrk_bases:
            if lo <= eip < hi:
                return f"ARMY__{army_id:02}.WRK"
        return f"0x{eip:X}"

    phase_counts = Counter((p, rw) for p, rw, *_ in fs_events)
    dynamic_writes_after_fc63 = {
        f"0x{off:03X}": (
            f"0x{struct.unpack_from('<I', fs_after_tick_raw, off)[0]:X}"
            if meta["size"] == 4
            else f"0x{fs_after_tick_raw[off]:02X}"
        )
        for off, meta in sorted(DYNAMIC_FS_SLOTS.items())
        if off != 0x17F  # 9BF9 not called here
    }

    slot_reads: dict[int, dict[str, Any]] = {}
    for p, rw, off, size, eip, val in fs_events:
        if rw != "R":
            continue
        ent = slot_reads.setdefault(
            off,
            {
                "fs_offset": f"0x{off:03X}",
                "size": size,
                "kind": "service_ptr" if (size == 4 and BASE <= val < BASE + len(reloc_code)) else "data",
                "target": f"LE:1:0x{val - BASE:X}" if (size == 4 and BASE <= val < BASE + len(reloc_code)) else f"0x{val:X}",
                "count": 0,
                "callers": set(),
            },
        )
        ent["count"] += 1
        ent["callers"].add(classify_eip(eip))

    slot_reads_list = [
        {**{k: v for k, v in ent.items() if k != "callers"}, "callers": sorted(ent["callers"])}
        for _, ent in sorted(slot_reads.items())
    ]

    return {
        "name": case["name"],
        "map": case["map"],
        "episode": case["episode"],
        "sound": case["sound"],
        "fs_base": f"0x{fs_base:08X}",
        "fs_selector": f"0x{res_285e['fs']:04X}",
        "dpmi_log": dpmi_log,
        "ldt_descriptor": desc_after_285e,
        "save_sha256": saved_sha,
        "fs_sha_after_285e": fs_sha_after_285e,
        "fs_sha_after_fc63": fs_sha_after_fc63,
        "fs_sha_after_tick": fs_sha_after_tick,
        "dynamic_slots_after_tick": dynamic_writes_after_fc63,
        "phase_event_counts": {f"{p}:{rw}": c for (p, rw), c in sorted(phase_counts.items())},
        "fs_reads": slot_reads_list,
    }


def run_sabotage_suite(
    game_dir: Path,
    reloc_code: bytes,
    files: dict[str, bytes],
    fs_writes: list[dict[str, Any]],
    baseline: dict[str, Any],
) -> list[dict[str, Any]]:
    """Run clean-RET sabotage mutations proving every layer of the FS + loader + WRK binding is observed."""
    base_case = DEFAULT_CASES[0]
    results: list[dict[str, Any]] = []

    # 1. Fail DPMI 0008 (set limit) -> 285E exits early with EAX=6, CF=1, FS unchanged (0x000F), 0 writes.
    s1 = run_loader_case(game_dir, reloc_code, files, fs_writes, base_case, fail_dpmi=0x0008)
    results.append({
        "name": "dpmi_0008_fail_early_exit",
        "detected": (
            s1["res_285e"]["eax"] == 6
            and s1["res_285e"]["cf"] is True
            and s1["res_285e"]["fs"] == f"0x{ldt_selector(1, rpl=3):04X}"
            and s1["fs_events_285e"] == 0
            and s1["fs_sha_after_285e"] != baseline["fs_sha_after_285e"]
        ),
        "observed": f"EAX={s1['res_285e']['eax']}, CF={s1['res_285e']['cf']}, FS={s1['res_285e']['fs']}, writes={s1['fs_events_285e']}",
    })

    # 2. Mutate 285E write offset at LE:1 0x29FD (FS:[0x0C] -> FS:[0x2D] gap): LE:2 1C8E lands in unused gap.
    s2 = run_loader_case(game_dir, reloc_code, files, fs_writes, base_case, code_patch=(0x2A01, 0x0C, 0x2D))
    results.append({
        "name": "mutate_285e_fs0c_offset",
        "detected": (
            s2["fs_sha_after_285e"] != baseline["fs_sha_after_285e"]
            and s2["fs_sha_after_fc63"] != baseline["fs_sha_after_fc63"]
        ),
        "observed": f"fs_sha_after_285e diverged ({s2['fs_sha_after_285e'][:12]} != {baseline['fs_sha_after_285e'][:12]})",
    })

    # 3. Mutate 42BB `inc byte ptr fs:[0x10]` -> `dec byte ptr fs:[0x10]` at 0x42E4 (0x06 -> 0x0E).
    s3 = run_loader_case(game_dir, reloc_code, files, fs_writes, base_case, code_patch=(0x42E4, 0x06, 0x0E))
    results.append({
        "name": "mutate_42bb_fs10_inc_to_dec",
        "detected": (
            s3["fs_sha_after_fc63"] == baseline["fs_sha_after_fc63"]
            and s3["fs_sha_after_tick"] != baseline["fs_sha_after_tick"]
            and s3["dynamic_slots_after_tick"]["0x010"] != baseline["dynamic_slots_after_tick"]["0x010"]
        ),
        "observed": f"FS:[0x010] after 2 ticks: {s3['dynamic_slots_after_tick']['0x010']} != {baseline['dynamic_slots_after_tick']['0x010']}",
    })

    # 4. Mutate A10B `mov byte ptr fs:[0x13d], al` -> `fs:[0x1c3]` (unused tail byte) at 0xA1CE (0x3D -> 0xC3).
    s4 = run_loader_case(game_dir, reloc_code, files, fs_writes, base_case, code_patch=(0xA1CE, 0x3D, 0xC3))
    results.append({
        "name": "mutate_a10b_fs13d_offset",
        "detected": (
            s4["fs_sha_after_fc63"] == baseline["fs_sha_after_fc63"]
            and s4["fs_sha_after_tick"] != baseline["fs_sha_after_tick"]
            and s4["dynamic_slots_after_tick"]["0x13D"] != baseline["dynamic_slots_after_tick"]["0x13D"]
        ),
        "observed": f"FS:[0x13D] after A10B: {s4['dynamic_slots_after_tick']['0x13D']} != {baseline['dynamic_slots_after_tick']['0x13D']}",
    })

    return results


def generate(game_dir: Path, cases: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    raw, le, objs = load_verified_exe(game_dir)
    reloc_code = build_full_relocated_le1(raw, le, objs)
    fs_writes = analyze_procedure_structure(objs[0]["payload"], extract_le1_fixups(raw, le, objs))["fs_writes"]
    files = {
        p.name.lower(): p.read_bytes()
        for p in game_dir.iterdir()
        if p.suffix.upper() in (".EPI", ".DAT", ".WRK", ".SCN", ".MAP", ".SEG", ".OBE", ".TAB", ".TRE", ".SPR", ".FX")
    }

    run_cases = DEFAULT_CASES if cases is None else cases
    rows = [run_loader_case(game_dir, reloc_code, files, fs_writes, c) for c in run_cases]

    # Aggregate all FS slots read across all scenarios
    ann_titles = load_le1_annotation_titles()
    agg: dict[str, dict[str, Any]] = {}
    for r in rows:
        for sr in r["fs_reads"]:
            off = sr["fs_offset"]
            ent = agg.setdefault(
                off,
                {
                    "fs_offset": off,
                    "size": sr["size"],
                    "kind": sr["kind"],
                    "target": sr["target"],
                    "total_reads": 0,
                    "maps": set(),
                    "callers": set(),
                },
            )
            ent["total_reads"] += sr["count"]
            ent["maps"].add(r["map"])
            ent["callers"].update(sr["callers"])

    observed_slots = []
    for off, ent in sorted(agg.items(), key=lambda kv: int(kv[0], 16)):
        note = ""
        if ent["target"].startswith("LE:1:0x"):
            addr = int(ent["target"].split("0x")[1], 16)
            note = ann_titles.get(addr, "")
        else:
            off_int = int(off, 16)
            if off_int in DYNAMIC_FS_SLOTS:
                note = DYNAMIC_FS_SLOTS[off_int]["source"]
        observed_slots.append({
            "fs_offset": off,
            "size": ent["size"],
            "kind": ent["kind"],
            "target": ent["target"],
            "total_reads": ent["total_reads"],
            "maps": sorted(ent["maps"]),
            "callers": sorted(ent["callers"]),
            "note": note,
        })

    cs_cmp = compare_with_cs_port(raw, le, objs)
    sabotage = run_sabotage_suite(game_dir, reloc_code, files, fs_writes, rows[0]) if cases is None else []

    return {
        "source_exe_sha256": hashlib.sha256(raw).hexdigest(),
        "chain": ["285E", "3396", "2D9E", "FAB4/10CA0", "FC63", "A10B", "42BB(x2)", "96CD"],
        "cases": rows,
        "observed_fs_reads_summary": observed_slots,
        "cs_port_comparison": cs_cmp,
        "sabotage": sabotage,
    }


def render_markdown(data: dict[str, Any]) -> str:
    cs = data["cs_port_comparison"]
    rows = data["cases"]
    obs = data["observed_fs_reads_summary"]
    sab = data["sabotage"]

    service_slots = [s for s in obs if s["kind"] == "service_ptr"]
    data_slots = [s for s in obs if s["kind"] != "service_ptr"]

    lines: list[str] = [
        "# G15 (C101). Привязка FS (`285E`) к загрузчику кампании",
        "",
        "Отчёт и фикстура [fs-loader-audit.json](../tests/fixtures/fs-loader-audit.json) сгенерированы инструментом "
        "[fs_loader_audit.py](../tools/fs_loader_audit.py) на основе подлинного `NORWIND.EXE` (`SHA-256: "
        f"`{data['source_exe_sha256']}`), модели DPMI 0000/0007/0008 + LDT из [G8](fs-initialization-audit.md) и "
        "сквозного загрузчика [scenario-campaign-roundtrip.md](scenario-campaign-roundtrip.md).",
        "",
        "## 1. Итоги сквозного оракула Unicorn",
        "",
        f"- Цепочка без заглушек игровых служб: `{' → '.join(data['chain'])}`.",
        f"- Сценариев: **{len(rows)}** (карты `1, 2, 5, 9` из `GAME.EPI`, карта `21` из `DEMO.EPI`, карта `22` из `DEMO2.EPI`; "
        "две базы FS `0x03F00000` / `0x03F10000` и два LDT-селектора `0x001F` / `0x002F`).",
        "- Во всех 6 сценариях `285E` выделяет селектор LDT через `INT 31h` (`0000 → 0007 → 0008`, предел `0x01C3`), "
        "выполняет настоящий `MOV FS, EBX` (байт доступа LDT меняется `0xF2 → 0xF3`), заполняет 107 статических слотов, "
        "затем `2D9E` (через `2480`) и повторно `FC63` (через `2D9E → 2480`) записывают 5 динамических слотов FS, "
        "`A10B` пишет `FS:[0x13D]`, а `42BB` инкрементирует `FS:[0x010]` и исполняет реальные скрипты `ARMY__00..05.WRK` (`AH=1`).",
        f"- На первых 2 тактах `42BB` + `96CD` после `FC63` зафиксированы реальные чтения **{len(obs)}** различных слотов FS: "
        f"**{len(service_slots)}** указателей на службы LE:1 (вызовы `call dword ptr fs:[off]` из WRK в реальный LE:1) и "
        f"**{len(data_slots)}** динамических слотов данных.",
        f"- Намеренные поломки: **{sum(1 for x in sab if x['detected'])}/{len(sab)}** обнаружены при штатном завершении (`RET`).",
        "",
        "## 2. Прогоны по картам и базам FS",
        "",
        "| Сценарий | Карта / EPI | FS база / селектор | LDT access | Записей `285E/2D9E/FC63/A10B/42BB` | Чтений `42BB` | SHA-256 FS (после тика) |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        pc = r["phase_event_counts"]
        w_str = f"{pc.get('285E:W',0)}/{pc.get('2D9E:W',0)}/{pc.get('FC63:W',0)}/{pc.get('A10B:W',0)}/{pc.get('42BB:W',0)}"
        lines.append(
            f"| `{r['name']}` | {r['map']} (`{r['episode']}`) | `{r['fs_base']}` / `{r['fs_selector']}` | "
            f"`{r['ldt_descriptor']['access']}` | `{w_str}` | {pc.get('42BB:R',0)} | `{r['fs_sha_after_tick'][:12]}…` |"
        )

    lines.extend([
        "",
        "## 3. Какие слоты и службы FS вызывают первые процедуры после `FC63`",
        "",
        "### 3.1. Динамические слоты состояния FS (записываются не в `285E`)",
        "",
        "| Слот FS | Размер | Кто пишет в оригинале | Источник / смысл |",
        "|---|---|---|---|",
    ])
    for d in cs["dynamic_runtime_slots_outside_285e"]:
        lines.append(f"| `{d['fs_offset']}` | {d['size']} B | `{d['writer']}` | {d['source']} |")

    lines.extend([
        "",
        "### 3.2. Все слоты FS, реально прочитанные в `42BB` / `96CD` на 6 картах",
        "",
        "| Слот FS | Тип | Цель / значение | Чтений | Карты | Кто читает (WRK / LE:1) | Примечание |",
        "|---|---|---|---|---|---|---|",
    ])
    for s in obs:
        maps_s = ",".join(str(m) for m in s["maps"])
        callers_s = ", ".join(f"`{c}`" for c in s["callers"])
        note_s = s["note"].replace("|", "\\|")
        lines.append(
            f"| `{s['fs_offset']}` | `{s['kind']}` | `{s['target']}` | {s['total_reads']} | {maps_s} | {callers_s} | {note_s} |"
        )

    lines.extend([
        "",
        "## 4. Сравнение таблицы FS оригинала с `OriginalBlockH285E.cs`",
        "",
        f"Проверен файл [{cs['cs_file']}](../{cs['cs_file']}) (только чтение):",
        "",
        f"- Статические записи `285E`: оригинал **{cs['orig_static_count']}**, порт **{cs['cs_static_count']}**, "
        f"совпадений по смещению и object-relative значению: **{cs['exact_match_count']}/107**.",
        f"- Лишних записей в `OriginalBlockH285E.cs`: **{len(cs['extra_in_cs'])}**; "
        f"пропущенных записей из `285E`: **{len(cs['missing_in_cs'])}**; "
        f"расхождений значений: **{len(cs['mismatched'])}**.",
        "- Позиции `2AC5` (`FS:[0x0E9] = LE:1:0x8273`) и `2C23` (`FS:[0x177] = LE:1:0x12B29`) подтверждены как обычные "
        "записи внутри `285E` (причём `FS:[0x177]` реально вызывается в `42BB` на картах "
        + ", ".join(str(m) for m in next((s["maps"] for s in obs if s["fs_offset"] == "0x177"), []))
        + ").",
        "- **Два критических отличия модели порта от x86:**",
        "  1. `OriginalBlockH285E.cs:40` присваивает `s.Seg[4] = s.G32(3) & 0xffffu`, но **не обновляет `s.SegBase[4]`** "
        f"(`cs_sets_seg4={cs['cs_sets_seg4']}`, `cs_sets_segbase4={cs['cs_sets_segbase4']}`). Если хост `INT 31h / 0007` "
        "не запишет базу из `CX:DX` в `s.SegBase[4]` (или при установке `Seg[4]` не синхронизирует базу по таблице селекторов), "
        "все 107 записей `s.M.Write32(s.SegBase[4] + off, ...)` уйдут в прежний `SegBase[4]` (при 0 — перезапишут начало DS `0x000C..0x01C2`).",
        "  2. `OriginalBlockH285E.cs` пишет **нерелоцированные** смещения (`0x81D9`, `0x1C8E`, `0x1969`). "
        "В C#-рантайме это допустимо только пока `LE:2` начинается с `0` (для `FS:[0x00C] = 0x1C8E` и `FS:[0x135] = 0x1969`), "
        "а косвенные вызовы `FS:[slot]` диспетчеризуются по object-relative смещению LE:1. Для 7 динамических слотов "
        "(`0x000, 0x004, 0x008, 0x010, 0x13D, 0x142, 0x17F`) ответственность лежит не на `285E`, а на `2480`, `42BB`, `A10B` и `9BF9`.",
        "",
        "## 5. Проверка намеренных поломок",
        "",
        "| Поломка | Обнаружена | Наблюдение |",
        "|---|---|---|",
    ])
    for item in sab:
        lines.append(f"| `{item['name']}` | {'да' if item['detected'] else 'НЕТ'} | {item['observed']} |")

    lines.extend([
        "",
        "## 6. Предложение подключения для Claude",
        "",
        "Минимальный порядок инициализации и шага кампании в C#-загрузчике (`X86State` / C101):",
        "",
        "1. **Выделить область FS (452 байта, предел `0x01C3`)** в адресном пространстве `X86State.M` и записать её линейную базу в `DS:[0x69E]` (в оригинале это делает `26F8`).",
        "2. **Реализовать в DPMI-хосте `INT 31h` три функции из G8** (используя таблицу дескрипторов `selector → (base, limit)`):",
        "   - `AX=0000h`, `CX=1`: выделить новый ненулевой селектор → `AX=sel`, `CF=0` (отказ: `CF=1`, `AX=8011h`).",
        "   - `AX=0007h`, `BX=sel`, `CX:DX=base`: сохранить `base` для `sel` (и, если `BX == s.Seg[4]` или при следующем присвоении `FS`, обновить `s.SegBase[4] = base`; при текущей кодогенерации `OriginalBlockH285E.cs:40`, где `s.Seg[4]` пишется без хука, минимально безопасно обновлять `s.SegBase[4] = base` либо в `0007h` для последнего выделенного селектора, либо через свойство-сеттер `Seg[4]` / пост-синхронизацию до записи слотов — рекомендуется обернуть вызов `F285E` так, чтобы `0007h` выставлял `s.SegBase[4]` только после проверки, или перевести `Seg[4]` на обновление `SegBase[4]` по таблице селекторов).",
        "   - `AX=0008h`, `BX=sel`, `CX:DX=limit`: проверить `limit >= 0x01C3` и сохранить `limit` → `CF=0`.",
        "3. **Вызвать `OriginalBlockH285E.F285E(s)` один раз при старте** (перед `3396` / `2D9E`), проверить `EAX == 0 && !CF`.",
        "4. **Запустить загрузку эпизода и карты:** `3396` → `2D9E` (внутри `2480` заполнит `FS:[0x000, 0x004, 0x008, 0x010, 0x142]`) → при чтении сохранения `FC63` (повторно вызовет `2D9E → 2480` с новым `DS:[0x6AA]` в `FS:[0x008]`).",
        "5. **Перед первым игровым тактом (`42BB`, `96CD`, `9BF9`):** убедиться, что `LE:3:0x4169 = 0` (нет паузы), задана скорость `LE:3:0x908E`, выполнен `A10B` (`FS:[0x13D]`), а перед `9BF9` инициализированы каналы звука `0x54C`/`0x5B0`/`0x745` (иначе `C06E/C0A4` делит на 0).",
        "6. **Оставшиеся допущения:** реальная начальная память `LE:3` и таблица характеров `OriginalAiData` (задача G16), раздельный `DS`/`LE:3` у производственного писателя `OriginalStateWriter` (сейчас используется тестовый `ScenarioCampaignWriterBridge`), и диспетчеризация вызовов WRK → LE:1 через таблицу `FS`.",
        "",
        "## 7. Команды воспроизведения",
        "",
        "```sh",
        "python3 tools/fs_loader_audit.py --game \"$NORTHWIND_GAME\" --write-fixture --write-doc",
        "NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 -m unittest tests/test_fs_loader_audit.py -v",
        "```",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True, help="Directory with original NORWIND.EXE and assets")
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--write-fixture", action="store_true")
    parser.add_argument("--write-doc", action="store_true")
    parser.add_argument("--check", action="store_true", help="Verify --fixture and --doc match byte-for-byte")
    args = parser.parse_args()

    data = generate(args.game)
    fixture_text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    doc_text = render_markdown(data)
    if args.check:
        ok = True
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != fixture_text:
            print(f"OUT OF DATE: {args.fixture}", file=sys.stderr)
            ok = False
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != doc_text:
            print(f"OUT OF DATE: {args.doc}", file=sys.stderr)
            ok = False
        if not ok:
            return 1
        print(f"OK: {args.fixture} and {args.doc} are up to date")
        return 0
    if args.write_fixture or args.fixture != DEFAULT_FIXTURE:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(fixture_text, encoding="utf-8")
        print(f"Wrote {args.fixture}")
    if args.write_doc:
        args.doc.parent.mkdir(parents=True, exist_ok=True)
        args.doc.write_text(doc_text, encoding="utf-8")
        print(f"Wrote {args.doc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
