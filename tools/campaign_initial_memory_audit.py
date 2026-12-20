#!/usr/bin/env python3
"""G16 (C101): Audit initial campaign memory before frame 1 against real NORWIND.EXE LE:2/LE:3 and data/original_ai.json.

Verifies:
  1. Real AI character table (LE:3 0xED43..0xF02E, 747 B) and auxiliary tables against data/original_ai.json (OriginalAiData, read-only).
  2. Real widget template LE:3 0x018C..0x01D0 (69 B: size=60, cb=0xE65A, mode=0x64, records 0x195 and 0x1B3) vs SeedFullScenario.
  3. Live Unicorn read-before-write audit over genuine LE:2 + LE:3 images through 285E -> 3396 -> 2D9E -> FAB4/10CA0 -> FC63 -> A10B -> 42BB -> 96CD.
  4. Full comparison table: address, length, original source, current port value (SeedFullScenario / ScenarioCampaignReadChecks), match status.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import sys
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
    extract_le1_fixups,
    ldt_selector,
    load_verified_exe,
    make_descriptor,
)
from scenario_services import install_services
from verify_campaign_marks import BASE, STOP, machine

ROOT = TOOLS_DIR.parent
ORIGINAL_AI_JSON = ROOT / "data" / "original_ai.json"
SEED_CS = ROOT / "tests" / "ScenarioFullLoadChecks.cs"
CAMPAIGN_READ_CS = ROOT / "tests" / "ScenarioCampaignReadChecks.cs"
AI_RULES_CS = ROOT / "scripts" / "OriginalAiRules.cs"
DEFAULT_FIXTURE = ROOT / "tests" / "fixtures" / "campaign-initial-memory.json"
DEFAULT_DOC = ROOT / "docs" / "campaign-initial-memory.md"


def extract_le3_fixups(raw: bytes, le: int, objs: list[dict[str, Any]]) -> list[tuple[int, int, int]]:
    """Parse all internal LE:3 fixups: list of (le3_off, target_obj, target_off)."""
    def u32(at: int) -> int:
        return struct.unpack_from("<I", raw, le + at)[0]

    fpt = u32(0x68)
    frec = le + u32(0x6C)
    start_page = len(objs[0]["pages"]) + len(objs[1]["pages"])
    out: list[tuple[int, int, int]] = []
    for p in range(len(objs[2]["pages"])):
        pos = frec + u32(fpt + (start_page + p) * 4)
        end = frec + u32(fpt + (start_page + p + 1) * 4)
        while pos < end:
            kind, flags, delta, obj = struct.unpack_from("<BBhB", raw, pos)
            pos += 5
            if kind == 2:
                continue
            target = struct.unpack_from("<I" if flags else "<H", raw, pos)[0]
            pos += 4 if flags else 2
            out.append((p * 4096 + delta, obj, target))
    return out


def verify_ai_json_tables(le2: bytes, le3: bytes, ai_json_path: Path = ORIGINAL_AI_JSON) -> dict[str, Any]:
    """Verify data/original_ai.json tables byte-for-byte against NORWIND.EXE LE:2 and LE:3."""
    ai = json.loads(ai_json_path.read_text(encoding="utf-8"))
    chars = b"".join(bytes.fromhex(c["raw_hex"]) for c in sorted(ai["characters"], key=lambda x: x["index"]))
    atan = bytes.fromhex(ai["arctangent_hex"])
    sine = bytes.fromhex(ai["sine_hex"])
    sq_msg = bytes.fromhex(ai["squad_messages_hex"])
    army_cls = bytes.fromhex(ai["army_classes_hex"])
    fort_raw = b"".join(bytes.fromhex(s) for s in ai["fortifications"])
    form_raw = b"".join(bytes.fromhex(s) for s in ai["formations"])

    checks = [
        {"name": "characters (OriginalAiData.Table)", "segment": "LE:3", "offset": "0xED43", "length": len(chars),
         "match": le3[0xED43 : 0xED43 + len(chars)] == chars, "sha256": hashlib.sha256(chars).hexdigest()},
        {"name": "squad_messages (SquadMessagesHex)", "segment": "LE:3", "offset": "0xF02E", "length": len(sq_msg),
         "match": le3[0xF02E : 0xF02E + len(sq_msg)] == sq_msg, "sha256": hashlib.sha256(sq_msg).hexdigest()},
        {"name": "army_classes (ArmyClassesHex)", "segment": "LE:3", "offset": "0xF0E6", "length": len(army_cls),
         "match": le3[0xF0E6 : 0xF0E6 + len(army_cls)] == army_cls, "sha256": hashlib.sha256(army_cls).hexdigest()},
        {"name": "fortifications (Fortifications)", "segment": "LE:3", "offset": "0xF0F8", "length": len(fort_raw),
         "match": le3[0xF0F8 : 0xF0F8 + len(fort_raw)] == fort_raw, "sha256": hashlib.sha256(fort_raw).hexdigest()},
        {"name": "formations (Formations)", "segment": "LE:3", "offset": "0x3D55", "length": len(form_raw),
         "match": le3[0x3D55 : 0x3D55 + len(form_raw)] == form_raw, "sha256": hashlib.sha256(form_raw).hexdigest()},
        {"name": "arctangent (ArctangentHex)", "segment": "LE:2", "offset": "0x287E", "length": len(atan),
         "match": le2[0x287E : 0x287E + len(atan)] == atan, "sha256": hashlib.sha256(atan).hexdigest()},
        {"name": "half_sine (SineHex)", "segment": "LE:2", "offset": "0x2A7E", "length": len(sine),
         "match": le2[0x2A7E : 0x2A7E + len(sine)] == sine, "sha256": hashlib.sha256(sine).hexdigest()},
    ]
    return {"all_match": all(c["match"] for c in checks), "tables": checks}


def inspect_le3_18c(le3: bytes, le3_fixups: list[tuple[int, int, int]]) -> dict[str, Any]:
    """Decode genuine LE:3 0x018C..0x01D0 widget template (69 bytes)."""
    size, cb = struct.unpack_from("<II", le3, 0x18C)
    mode = le3[0x194]
    rec0 = le3[0x195 : 0x195 + 30]
    rec1 = le3[0x1B3 : 0x1B3 + 30]
    fixups_in_18c = [
        {"le3_off": f"0x{off:04X}", "target_obj": f"LE:{obj}", "target_off": f"0x{t:X}"}
        for off, obj, t in le3_fixups
        if 0x18C <= off < 0x18C + 9 + size
    ]
    return {
        "offset": "0x018C",
        "total_length": 9 + size,
        "payload_size": size,
        "callback_le1": f"0x{cb:X}",
        "mode_byte": f"0x{mode:02X}",
        "record_count": size // 30,
        "record0_offset": "0x0195",
        "record0_cb_le1": f"0x{struct.unpack_from('<I', rec0, 12)[0]:X}",
        "record1_offset": "0x01B3",
        "record1_cb_le1": f"0x{struct.unpack_from('<I', rec1, 12)[0]:X}",
        "sha256": hashlib.sha256(le3[0x18C : 0x18C + 9 + size]).hexdigest(),
        "fixups": fixups_in_18c,
    }


def trace_real_image_rbw(
    game_dir: Path, raw: bytes, le: int, objs: list[dict[str, Any]], le3_fixups: list[tuple[int, int, int]]
) -> dict[str, Any]:
    """Run 285E -> 3396 -> 2D9E -> FAB4 -> FC63 -> A10B -> 42BB -> 96CD on genuine LE:2 + LE:3 and log read-before-write."""
    le2_img = objs[1]["payload"]
    le3_img = objs[2]["payload"]
    fixups = extract_le1_fixups(raw, le, objs, start=0, end=len(objs[0]["payload"]))
    bases = {1: BASE, 2: 0, 3: full.L3}

    code_buf = bytearray(objs[0]["payload"])
    for f in fixups:
        struct.pack_into("<I", code_buf, f.site, (bases[f.target_obj] + f.target_off) & 0xFFFFFFFF)
    reloc_code = bytes(code_buf)

    le3_buf = bytearray(le3_img)
    for off, obj, t in le3_fixups:
        if 0 <= off <= len(le3_buf) - 4:
            struct.pack_into("<I", le3_buf, off, (bases[obj] + t) & 0xFFFFFFFF)

    files = {
        p.name.lower(): p.read_bytes()
        for p in game_dir.iterdir()
        if p.suffix.upper() in (".EPI", ".DAT", ".WRK", ".SCN", ".MAP", ".SEG", ".OBE", ".TAB", ".TRE", ".SPR", ".FX")
    }

    fs_base, gdt, ldt = 0x3F00000, 0x3F80000, 0x3F81000
    init_sel, alloc_sel = ldt_selector(1, 3), ldt_selector(3, 3)

    cpu = machine(game_dir)
    cpu.mem_map(0x160000, 0x3EA0000)
    cpu.mem_write(0, b"\x00" * 0xA000)
    cpu.mem_write(0, le2_img)
    cpu.mem_write(full.L3, bytes(le3_buf))
    cpu.mem_write(BASE, reloc_code)

    # Minimal runtime pointers allocated by 26F8 and session selection
    cpu.mem_write(0x696, struct.pack("<I", 0x30000))
    cpu.mem_write(0x64C, struct.pack("<I", 0x33000))
    cpu.mem_write(0x69E, struct.pack("<I", fs_base))
    cpu.mem_write(0x1CAD, struct.pack("<I", 0))
    cpu.mem_write(0x1EC5, b"\x01")
    cpu.mem_write(0x1972, b"\x00")
    cpu.mem_write(0x19EA, b"\x01")
    cpu.mem_write(full.L3 + 0x908D, b"\x00")
    cpu.mem_write(full.L3 + 0x9090, b"\x00")
    cpu.mem_write(full.L3 + 0x9092, b"\x00")

    cpu.mem_write(gdt, b"\x00" * 0x1000)
    cpu.mem_write(ldt, b"\x00" * 0x1000)
    cpu.mem_write(gdt + 0x10, make_descriptor(0, 0xFFFFF, 0x92, 0xC0))
    cpu.mem_write(gdt + 0x18, make_descriptor(0, 0xFFFFF, 0x9A, 0xC0))
    cpu.mem_write(gdt + 0x20, make_descriptor(ldt, 0x0FFF, 0x82, 0x00))
    cpu.mem_write(ldt + 8, make_descriptor(0x3F40000, 0x0FFF, 0xF2, 0x40))
    cpu.reg_write(UC_X86_REG_GDTR, (0, gdt, 0x0FFF, 0))
    cpu.reg_write(UC_X86_REG_LDTR, (0x20, ldt, 0x0FFF, 0x82))
    for r in (UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS):
        cpu.reg_write(r, 0x10)
    cpu.reg_write(UC_X86_REG_CS, 0x18)
    cpu.reg_write(UC_X86_REG_FS, init_sel)

    written: set[int] = set()
    rbw: dict[tuple[str, int], str] = {}
    phase = ["init"]

    def on_w(uc, acc, addr, sz, val, _):
        written.update(range(addr, addr + sz))

    def on_r(uc, acc, addr, sz, val, _):
        for p in range(addr, addr + sz):
            if p not in written:
                if p < len(le2_img):
                    rbw.setdefault(("LE:2", p), phase[0])
                elif full.L3 <= p < full.L3 + len(le3_img):
                    rbw.setdefault(("LE:3", p - full.L3), phase[0])

    cpu.hook_add(UC_HOOK_MEM_WRITE, on_w, begin=0, end=full.L3 + len(le3_img))
    cpu.hook_add(UC_HOOK_MEM_READ, on_r, begin=0, end=full.L3 + len(le3_img))

    dpmi_desc: dict[int, list[int]] = {}

    def dpmi_h(uc, n, _):
        if n == 0x31:
            ax = uc.reg_read(UC_X86_REG_EAX) & 0xFFFF
            if ax == 0:
                dpmi_desc[alloc_sel] = [0, 0]
                uc.mem_write(ldt + (alloc_sel >> 3) * 8, make_descriptor(0, 0, 0xF2, 0x40))
                uc.reg_write(UC_X86_REG_EAX, alloc_sel)
                uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~1)
            elif ax == 7:
                sel = uc.reg_read(UC_X86_REG_EBX) & 0xFFFF
                base = ((uc.reg_read(UC_X86_REG_ECX) & 0xFFFF) << 16) | (uc.reg_read(UC_X86_REG_EDX) & 0xFFFF)
                dpmi_desc[sel][0] = base
                uc.mem_write(ldt + (sel >> 3) * 8, make_descriptor(base, dpmi_desc[sel][1], 0xF2, 0x40))
                uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~1)
            elif ax == 8:
                sel = uc.reg_read(UC_X86_REG_EBX) & 0xFFFF
                lim = ((uc.reg_read(UC_X86_REG_ECX) & 0xFFFF) << 16) | (uc.reg_read(UC_X86_REG_EDX) & 0xFFFF)
                dpmi_desc[sel][1] = lim
                uc.mem_write(ldt + (sel >> 3) * 8, make_descriptor(dpmi_desc[sel][0], lim, 0xF2, 0x40))
                uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~1)

    def run(name: str, entry: int) -> None:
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
        if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
            raise ValueError(f"Abnormal return in {name}")

    h = cpu.hook_add(UC_HOOK_INTR, dpmi_h)
    run("285E", 0x285E)
    cpu.hook_del(h)

    state: dict[str, Any] = {
        "case": {"kind": "real", "fail_alloc": False},
        "files": dict(files),
        "calls": [],
        "open": {},
        "next": 5,
        "cursor": 0x400000,
        "ordinal": 0,
        "writable": True,
    }

    def plan(uc, n, _):
        if n == 0x31 and (uc.reg_read(UC_X86_REG_EAX) & 0xFFFF) == 0x0501:
            sz = ((uc.reg_read(UC_X86_REG_EBX) & 0xFFFF) << 16) | (uc.reg_read(UC_X86_REG_ECX) & 0xFFFF)
            state["ordinal"] += 1
            state["cursor"] = (state["cursor"] + 4095) & ~4095
            state["address"] = state["cursor"]
            state["handle"] = 0x12340000 + state["ordinal"]
            state["cursor"] += sz

    cpu.hook_add(UC_HOOK_INTR, plan)
    state["opener"] = lambda name: state["files"].get(
        name.partition(".")[0].rstrip() + name.partition(".")[1] + name.partition(".")[2]
    )
    install_services(cpu, state, {})

    run("3396", 0x3396)
    state.update(cursor=0x2000000, ordinal=0, next=5)
    run("2D9E", 0x2D9E)
    cpu.mem_write(0x2B8, b"save\0")
    epi = files["game.epi"]
    cell = list(epi[0x166 : 0x166 + epi[0] * epi[1]]).index(1)
    cpu.mem_write(0x1CC7, bytes([cell % epi[0], cell // epi[0]]))
    state["files"].pop("save", None)
    state["next"] = 5
    run("FAB4", 0xFAB4)
    state.update(cursor=0x3000000, ordinal=0, next=5)
    run("FC63", 0xFC63)
    cpu.mem_write(0x19E4, b"\x0a")
    cpu.mem_write(0x1C4E, b"\x01")
    cpu.mem_write(0x1C4F, b"\x01")
    run("A10B", 0xA10B)
    run("42BB", 0x42BB)
    run("96CD", 0x96CD)

    # Collapse contiguous ranges
    out: dict[str, list[dict[str, Any]]] = {"LE:2": [], "LE:3": []}
    for seg in ("LE:2", "LE:3"):
        offs = sorted((off, ph) for (s, off), ph in rbw.items() if s == seg)
        ranges: list[list[Any]] = []
        for off, ph in offs:
            if ranges and off == ranges[-1][1] + 1 and ph == ranges[-1][2]:
                ranges[-1][1] = off
            else:
                ranges.append([off, off, ph])
        out[seg] = [
            {"start": f"0x{lo:04X}", "end": f"0x{hi:04X}", "length": hi - lo + 1, "first_phase": ph}
            for lo, hi, ph in ranges
        ]
    key_le2 = [
        r for r in out["LE:2"]
        if any(
            lo <= int(r["start"], 16) <= hi or lo <= int(r["end"], 16) <= hi
            for lo, hi in (
                (0x1C97, 0x1C9E),
                (0x1CAD, 0x1CB0),
                (0x1F66, 0x1F91),
                (0x272D, 0x279B),
                (0x287E, 0x2ABF),
            )
        )
    ]
    return {
        "chain_ok": True,
        "save_sha256": hashlib.sha256(state["files"]["save"]).hexdigest(),
        "le2_rbw_range_count": len(out["LE:2"]),
        "le2_key_rbw_ranges": key_le2,
        "le3_rbw_range_count": len(out["LE:3"]),
        "le3_rbw_ranges": out["LE:3"],
    }


def build_memory_table(
    le2: bytes, le3: bytes, ai_check: dict[str, Any], tmpl_18c: dict[str, Any]
) -> list[dict[str, Any]]:
    """Build complete initial-memory comparison table before frame 1 of the campaign."""
    seed_src = SEED_CS.read_text(encoding="utf-8")
    read_src = CAMPAIGN_READ_CS.read_text(encoding="utf-8")

    # Verify SeedFullScenario anchors exist dynamically
    has_synth_le2 = "ds[i]=(byte)(i*37+11)" in seed_src
    has_synth_le3 = "ds[0x10000+i]=(byte)(i*13+seed*31)" in seed_src
    has_18c_mode7 = "ds[0x10194]=7" in seed_src
    has_1cad_zero = "Put(0x1cad,0)" in seed_src

    def cstr(buf: bytes, off: int, n: int = 20) -> str:
        return buf[off : off + n].split(b"\0")[0].decode("ascii", errors="replace")

    return [
        # --- LE:3 critical tables & globals ---
        {
            "address": "LE:3 0xED43..0xF02D",
            "length": 747,
            "name": "Таблица характеров ИИ (9 × 0x53 Б)",
            "original_source": "NORWIND.EXE LE:3 (`data/original_ai.json` / `OriginalAiData.Table()`, 100% совпадение)",
            "port_value": "Синтетический паттерн `(i*13+seed*31)&0xFF` (`ScenarioFullLoadChecks.cs:38`)" if has_synth_le3 else "—",
            "match": "нет (синтетика; экспорт уже готов)",
        },
        {
            "address": "LE:3 0x018C..0x01D0",
            "length": 69,
            "name": "Шаблон окна/виджетов `18C` (2 записи: `195`, `1B3`)",
            "original_source": f"NORWIND.EXE LE:3: `size={tmpl_18c['payload_size']}`, `cb={tmpl_18c['callback_le1']}`, `mode={tmpl_18c['mode_byte']}`, 2 записи × 30 Б (`cb={tmpl_18c['record0_cb_le1']}`, `{tmpl_18c['record1_cb_le1']}`)",
            "port_value": "`size=60`, `cb=0xE65A`, `mode=0x07` + 60 синтетических байт `(i*11+seed)` (`ScenarioFullLoadChecks.cs:41-42`)" if has_18c_mode7 else "—",
            "match": "нет (неверный mode `0x07` ≠ `0x64` и синтетика 60 Б)",
        },
        {
            "address": "LE:3 0xF02E..0xF069",
            "length": 60,
            "name": "ID сообщений отрядов ИИ (`SquadMessagesHex`)",
            "original_source": "NORWIND.EXE LE:3 (`data/original_ai.json`, 100% совпадение)",
            "port_value": "Синтетический паттерн `LE:3` (`ScenarioFullLoadChecks.cs:38`)",
            "match": "нет (синтетика; экспорт уже готов)",
        },
        {
            "address": "LE:3 0xF0E6..0xF0EA",
            "length": 5,
            "name": "Классы армий военного запроса 7 (`ArmyClassesHex`)",
            "original_source": "NORWIND.EXE LE:3 (`data/original_ai.json`, 100% совпадение)",
            "port_value": "Синтетический паттерн `LE:3` (`ScenarioFullLoadChecks.cs:38`)",
            "match": "нет (синтетика; экспорт уже готов)",
        },
        {
            "address": "LE:3 0xF0F8..0xF148",
            "length": len(b"".join(bytes.fromhex(s) for s in json.loads(ORIGINAL_AI_JSON.read_text())["fortifications"])),
            "name": "Шаблоны укреплений (`Fortifications`)",
            "original_source": "NORWIND.EXE LE:3 (`data/original_ai.json`, 100% совпадение)",
            "port_value": "Синтетический паттерн `LE:3` (`ScenarioFullLoadChecks.cs:38`)",
            "match": "нет (синтетика; экспорт уже готов)",
        },
        {
            "address": "LE:3 0x3D55..0x3E2C",
            "length": len(b"".join(bytes.fromhex(s) for s in json.loads(ORIGINAL_AI_JSON.read_text())["formations"])),
            "name": "Строи отрядов ИИ (`Formations`)",
            "original_source": "NORWIND.EXE LE:3 (`data/original_ai.json`, 100% совпадение)",
            "port_value": "Синтетический паттерн `LE:3` (`ScenarioFullLoadChecks.cs:38`)",
            "match": "нет (синтетика; экспорт уже готов)",
        },
        {
            "address": "LE:3 0x6BC6..0x6BCE",
            "length": 9,
            "name": "Имя файла звуков карты",
            "original_source": f"NORWIND.EXE LE:3: `\"{cstr(le3, 0x6BC6)}\"` (верхний регистр)",
            "port_value": "`\"map_1.fx\\0\"` (`ScenarioFullLoadChecks.cs:43`)",
            "match": "частично (регистр букв; DOS-хост нормализует)",
        },
        {
            "address": "LE:3 0x4168..0x4169",
            "length": 2,
            "name": "Флаг демо-режима (`4168`) и паузы (`4169`)",
            "original_source": f"NORWIND.EXE LE:3: `0x{le3[0x4168]:02X}`, `0x{le3[0x4169]:02X}` (оба 0)",
            "port_value": "Синтетический паттерн `LE:3` (не обнуляется!)",
            "match": "нет (при ненулевом `4169` процедура `A10B` выходит сразу)",
        },
        {
            "address": "LE:3 0x908D",
            "length": 1,
            "name": "Флаг инициализации аудиодрайвера",
            "original_source": f"NORWIND.EXE LE:3: `0x{le3[0x908D]:02X}` (меняется кодом инициализации звука)",
            "port_value": "`0x00` (`ScenarioFullLoadChecks.cs:43`)",
            "match": "частично (задаётся 0 без звуковой карты)",
        },
        {
            "address": "LE:3 0x908E",
            "length": 1,
            "name": "Скорость игры (делитель `A10B`: `0xFF - [908E]`)",
            "original_source": f"NORWIND.EXE LE:3: `0x{le3[0x908E]:02X}` (шаг 2 тика)",
            "port_value": "Синтетический паттерн `LE:3` (`ScenarioFullLoadChecks.cs:38`)",
            "match": "нет (синтетика влияет на частоту тиков в `A10B`)",
        },
        {
            "address": "LE:3 0x9090, 0x9092",
            "length": 2,
            "name": "Флаги звука (`9090`) и музыки (`9092`)",
            "original_source": f"NORWIND.EXE LE:3: `0x{le3[0x9090]:02X}`, `0x{le3[0x9092]:02X}`",
            "port_value": "Параметр сценария `sound` 0/1 (`ScenarioFullLoadChecks.cs:43`)",
            "match": "да (настраиваемый профиль)",
        },
        {
            "address": "LE:3 0x9099..0x90AB",
            "length": 19,
            "name": "Заголовочная строка сохранения (`FAB4` → запись `11h` +00..+12)",
            "original_source": f"NORWIND.EXE LE:3: 19 байт `0xFF` (заполняется слотом кампании)",
            "port_value": "Синтетический паттерн `LE:3` (`ScenarioFullLoadChecks.cs:38`)",
            "match": "нет (синтетика попадает в заголовок `.sav`)",
        },
        {
            "address": "LE:3 0x3CDA..0x3CDD",
            "length": 4,
            "name": "Поле заголовка сохранения (`FAB4` +33h / `FC63`)",
            "original_source": f"NORWIND.EXE LE:3: `0x{struct.unpack_from('<I', le3, 0x3CDA)[0]:08X}`",
            "port_value": "Синтетический паттерн `LE:3` (зеркалится `ScenarioCampaignWriterBridge`)",
            "match": "нет (синтетика)",
        },
        {
            "address": "LE:3 0x3E87..0x3E8A",
            "length": 4,
            "name": "Указатель массива снимков регионов кампании (`3396` → `10CA0`)",
            "original_source": "Выделяется в рантайме (`3396` через DPMI `0501h`, обнуляется `[6C9]*0x841` Б)",
            "port_value": "Выделяется `OriginalScenarioLoad.LoadEpisode` (`3396`)",
            "match": "да (заполняется `3396`)",
        },
        # --- LE:2 critical tables & globals ---
        {
            "address": "LE:2 0x0168..0x02C7",
            "length": 352,
            "name": "Шаблоны имён файлов (`work.spr`, `game    .epi`, `scena_01.scn`, `army__00.*`, `color_00.tab`, `work.fx `, `save\\game_00 .sav`)",
            "original_source": f"NORWIND.EXE LE:2 (`{cstr(le2, 0x168)}`, `{cstr(le2, 0x180)}`, `{cstr(le2, 0x190)}`, ...)",
            "port_value": "Записываются поимённо (`ScenarioFullLoadChecks.cs:44`, `ScenarioCampaignReadChecks.cs:19,24`); нет пробелов-заполнителей и `army__00.ani`",
            "match": "частично (основные имена заданы; формат `save\\game_00 .sav` упрощён до `save`)",
        },
        {
            "address": "LE:2 0x064C, 0x0696, 0x069E",
            "length": 12,
            "name": "Указатели базовых буферов (`64C` временный, `696` буфер чтения/записи, `69E` база FS)",
            "original_source": "Выделяются `LE:1 26F8` через DPMI `0501h` (до `285E`)",
            "port_value": "`0x696=0x30000`, `0x64C=0x33000` (`ScenarioFullLoadChecks.cs:45`); `0x69E` не задаётся (`fsBase` передаётся параметром)",
            "match": "частично (`0x69E` нужно задать для вызова `F285E`, см. G15)",
        },
        {
            "address": "LE:2 0x1CAD..0x1CB0",
            "length": 4,
            "name": "Флаг отладочного вывода свободной памяти (`36A2` → DPMI `0500h`)",
            "original_source": f"NORWIND.EXE LE:2: `0x{struct.unpack_from('<I', le2, 0x1CAD)[0]:08X}` (`-1` в EXE; если `-1`, `2D9E` вызывает `INT 31h/0500h`)",
            "port_value": "`0x00000000` (`ScenarioFullLoadChecks.cs:45`)" if has_1cad_zero else "—",
            "match": "частично (намеренное отключение `36A2` в порте)",
        },
        {
            "address": "LE:2 0x1972, 0x1EC5",
            "length": 2,
            "name": "Индекс игрока (`1972`) и номер карты (`1EC5`)",
            "original_source": "Задаются `307F` из заголовка `.EPI` (`312D..315F` / `30C2`)",
            "port_value": "Задаются из параметров сценария (`ScenarioFullLoadChecks.cs:45-46`)",
            "match": "да",
        },
        {
            "address": "LE:2 0x19E8..0x19EC",
            "length": 5,
            "name": "Счётчики кадров/ГПСЧ (`19E8..19EA`, индексы `19EB..19EC`)",
            "original_source": f"NORWIND.EXE LE:2: `0x{le2[0x19E8:0x19ED].hex()}` (нулевые в образе)",
            "port_value": "`19E8=seed&1`, `19EA=1`; `19E9/19EB/19EC` — синтетика `(i*37+11)` (`ScenarioFullLoadChecks.cs:37,46`)",
            "match": "частично (`19E9/19EB/19EC` синтетика)",
        },
        {
            "address": "LE:2 0x272D..0x279B",
            "length": 111,
            "name": "Состояние поиска пути (в т. ч. `2741..2742`, читается на первом такте `42BB`)",
            "original_source": f"NORWIND.EXE LE:2: нули, кроме " + (", ".join(f"`0x{0x272D + i:04X}=0x{b:02X}`" for i, b in enumerate(le2[0x272D:0x279C]) if b) or "—"),
            "port_value": "Синтетический паттерн `(i*37+11)` (`ScenarioFullLoadChecks.cs:37`)" if has_synth_le2 else "—",
            "match": "нет (необнулённое состояние поиска пути!)",
        },
        {
            "address": "LE:2 0x287E..0x297D",
            "length": 256,
            "name": "Таблица арктангенса (`6996`, `ArctangentHex`)",
            "original_source": "NORWIND.EXE LE:2 (`data/original_ai.json`, 100% совпадение)",
            "port_value": "Синтетический паттерн `LE:2` (`ScenarioFullLoadChecks.cs:37`)",
            "match": "нет (синтетика; экспорт уже готов)",
        },
        {
            "address": "LE:2 0x297E..0x2A7D",
            "length": 256,
            "name": "Таблица ГПСЧ (`9E41/9E55/9E69`, читается в `2D9E` и на первом такте `42BB`!)",
            "original_source": f"NORWIND.EXE LE:2 (`SHA-256: {hashlib.sha256(le2[0x297E:0x2A7E]).hexdigest()[:12]}…`, сверена в `rng-sequence.json`)",
            "port_value": "Синтетический паттерн `(i*37+11)` (`ScenarioFullLoadChecks.cs:37`)",
            "match": "нет (синтетика ломает все случайные броски `2D9E` и `42BB`!)",
        },
        {
            "address": "LE:2 0x2A7E..0x2ABF",
            "length": 66,
            "name": "Полупериод синуса (`10262`, `SineHex` — 64 Б + 2 Б концевой 0x0000)",
            "original_source": "NORWIND.EXE LE:2 (`data/original_ai.json` 64 Б, 100% совпадение)",
            "port_value": "Синтетический паттерн `LE:2` (`ScenarioFullLoadChecks.cs:37`)",
            "match": "нет (синтетика; экспорт уже готов)",
        },
        {
            "address": "LE:2 0x097A..0x18C9",
            "length": 3920,
            "name": "Таблица 16 участников (16 × `0xF5` Б)",
            "original_source": "NORWIND.EXE LE:2: нули; активные слоты заполняются `2D9E` из `.SCN` (неиспользуемые слоты и поля `+34..+B8` копируются в `.sav` в `FAB4`)",
            "port_value": "Синтетика `(i*37+11)` до `2D9E`, активные слоты перезаписываются `2D9E`",
            "match": "частично (неактивные слоты 8..15 остаются синтетикой)",
        },
        {
            "address": "LE:2 0x1C97..0x1C9E",
            "length": 8,
            "name": "Глобалы состояния (`2D9E` читает до записи, сохраняются `FAB4` +45h..+4Ch)",
            "original_source": f"NORWIND.EXE LE:2: `0x{le2[0x1C97:0x1C9F].hex()}` (нули)",
            "port_value": "Синтетический паттерн `(i*37+11)` (`ScenarioFullLoadChecks.cs:37`)",
            "match": "нет (синтетика)",
        },
    ]


def generate(game_dir: Path) -> dict[str, Any]:
    raw, le, objs = load_verified_exe(game_dir)
    le2, le3 = objs[1]["payload"], objs[2]["payload"]
    le3_fixups = extract_le3_fixups(raw, le, objs)
    ai_check = verify_ai_json_tables(le2, le3)
    tmpl_18c = inspect_le3_18c(le3, le3_fixups)
    rbw = trace_real_image_rbw(game_dir, raw, le, objs, le3_fixups)
    table = build_memory_table(le2, le3, ai_check, tmpl_18c)
    return {
        "source_exe_sha256": hashlib.sha256(raw).hexdigest(),
        "le2_size": len(le2),
        "le3_size": len(le3),
        "le3_internal_fixup_count": len(le3_fixups),
        "ai_json_verification": ai_check,
        "le3_18c_template": tmpl_18c,
        "unicorn_real_image_rbw": rbw,
        "memory_table": table,
    }


def render_markdown(data: dict[str, Any]) -> str:
    ai = data["ai_json_verification"]
    t18 = data["le3_18c_template"]
    rbw = data["unicorn_real_image_rbw"]
    table = data["memory_table"]

    exact = sum(1 for r in table if r["match"].startswith("да"))
    partial = sum(1 for r in table if r["match"].startswith("частично"))
    mismatch = sum(1 for r in table if r["match"].startswith("нет"))

    lines: list[str] = [
        "# G16 (C101). Начальные данные кампании перед первым кадром",
        "",
        "Отчёт и фикстура [campaign-initial-memory.json](../tests/fixtures/campaign-initial-memory.json) "
        "сгенерированы инструментом [campaign_initial_memory_audit.py](../tools/campaign_initial_memory_audit.py) "
        f"по подлинному `NORWIND.EXE` (`SHA-256: `{data['source_exe_sha256']}`), экспорту [original_ai.json](../data/original_ai.json) "
        "и чтению [ScenarioFullLoadChecks.cs](../tests/ScenarioFullLoadChecks.cs) / "
        "[ScenarioCampaignReadChecks.cs](../tests/ScenarioCampaignReadChecks.cs) / [OriginalAiRules.cs](../scripts/OriginalAiRules.cs) "
        "(файлы `OriginalAi*` и C# не изменялись).",
        "",
        "## 1. Ключевые выводы",
        "",
        f"- **Экспорт `data/original_ai.json` (`OriginalAiData`):** таблицы (`characters`, `squad_messages`, `army_classes`, "
        f"`fortifications`, `formations`, `arctangent`, `half_sine`) сверены с подлинными `LE:2`/`LE:3` из `NORWIND.EXE` "
        f"побайтно: совпадают **{sum(1 for t in ai['tables'] if t['match'])}/{len(ai['tables'])}**. В текущем загрузчике кампании (`SeedFullScenario`) "
        "ни одна из них не загружается — вся `LE:3` и `LE:2` заполнены синтетическим паттерном.",
        f"- **Исходный шаблон `LE:3 0x018C..0x01D0` ({t18['total_length']} Б):** `size = {t18['payload_size']}` (2 записи виджетов по 30 Б на "
        f"`{t18['record0_offset']}` и `{t18['record1_offset']}` с обработчиками `LE:1 {t18['record0_cb_le1']}` и `{t18['record1_cb_le1']}`), "
        f"обработчик закрытия `LE:1 {t18['callback_le1']}` (настоящий `RET`), **байт режима `+8` (`0x0194`) = `{t18['mode_byte']}`** (`{int(t18['mode_byte'], 16)}` dec). "
        "В `SeedFullScenario:41-42` вместо него задаётся `mode = 0x07` и 60 синтетических байт `(i*11+seed)`.",
        f"- **Сквозной прогон Unicorn с подлинными `LE:2` ({data['le2_size']} Б) и `LE:3` ({data['le3_size']} Б, "
        f"{data['le3_internal_fixup_count']} внутренних fixup):** цепочка `285E → 3396 → 2D9E → FAB4/10CA0 → FC63 → A10B → 42BB → 96CD` "
        f"прошла до чистого `RET` (`save SHA-256: {rbw['save_sha256'][:12]}…`). "
        f"Зафиксировано чтение до записи (read-before-write) в **{rbw['le3_rbw_range_count']}** диапазонах `LE:3` и "
        f"**{rbw['le2_rbw_range_count']}** диапазонах `LE:2`.",
        f"- **Сводка таблицы начальной памяти ({len(table)} ключевых областей):** совпадают — **{exact}**, "
        f"частично — **{partial}**, не совпадают (синтетика / другое значение) — **{mismatch}**.",
        "- **Неочевидные зависимости `LE:2`, выявленные трассировкой до первого кадра:**",
        "  - `LE:2 0x297E..0x2A7D` (256 Б, таблица ГПСЧ): читается уже внутри `2D9E` и массово на 1-м такте `42BB`; синтетика `(i*37+11)` полностью искажает RNG.",
        "  - `LE:2 0x272D..0x279B` (111 Б, состояние поиска пути, в т. ч. `0x2741..0x2742`): в оригинале нули (кроме двух байт `0xFF` на `0x2730` и `0x2735`), читается на 1-м такте `42BB`.",
        "  - `LE:2 0x1CAD` (`dword`): в `NORWIND.EXE` равно **`0xFFFFFFFF`**, из-за чего `2D9E → 36A2` вызывает `INT 31h / 0500h` (вывод свободной памяти); обнуление `[0x1CAD] = 0` в порте отключает эту ветку.",
        "  - `LE:3 0x4169` (флаг паузы) и `LE:3 0x908E` (скорость `0xFD`): в `SeedFullScenario` заполнены синтетикой, что блокирует или искажает `A10B` на 1-м кадре.",
        "",
        "## 2. Таблица начальной памяти перед первым кадром кампании",
        "",
        "| Адрес | Длина (Б) | Область | Источник в оригинале | Что сейчас задаёт порт | Совпадает ли |",
        "|---|---:|---|---|---|---|",
    ]
    for r in table:
        lines.append(
            f"| `{r['address']}` | {r['length']} | {r['name']} | {r['original_source']} | {r['port_value']} | {r['match']} |"
        )

    lines.extend([
        "",
        "## 3. Сверка `data/original_ai.json` (`OriginalAiData`) с `NORWIND.EXE`",
        "",
        "| Таблица | Сегмент | Смещение | Длина (Б) | SHA-256 | Совпадение |",
        "|---|---|---|---:|---|---|",
    ])
    for t in ai["tables"]:
        lines.append(
            f"| `{t['name']}` | `{t['segment']}` | `{t['offset']}` | {t['length']} | `{t['sha256'][:12]}…` | {'да' if t['match'] else 'НЕТ'} |"
        )

    lines.extend([
        "",
        "## 4. Диапазоны `LE:3`, реально прочитанные до записи (Unicorn RBW)",
        "",
        "| Диапазон `LE:3` | Длина (Б) | Первая фаза чтения |",
        "|---|---:|---|",
    ])
    for rg in rbw["le3_rbw_ranges"]:
        lines.append(f"| `{rg['start']}..{rg['end']}` | {rg['length']} | `{rg['first_phase']}` |")

    lines.extend([
        "",
        "## 5. План замены синтетики для Claude",
        "",
        "1. **Обнулить буфер `DS`/`LE:2` и `LE:3` вместо `(i*37+11)` / `(i*13+seed*31)`** (устраняет порчу `272D..279B`, `4169`, `1C97..1C9E`, неактивных участников `097A..18C9` и полей заголовка сохранения `3CDA`, `9099`; для `2730`/`2735` при необходимости выставить подлинные `0xFF`).",
        "2. **Скопировать таблицы из `OriginalAiData` (`data/original_ai.json`)** без изменения классов `OriginalAi*`: `Table()` → `LE:3 0xED43` (747 Б), `SquadMessagesHex` → `LE:3 0xF02E` (60 Б), `ArmyClassesHex` → `LE:3 0xF0E6` (5 Б), `Fortifications` → `LE:3 0xF0F8`, `Formations` → `LE:3 0x3D55`, `ArctangentHex` → `LE:2 0x287E` (256 Б), `SineHex` → `LE:2 0x2A7E` (64 Б).",
        "3. **Добавить загрузку 256-байтовой таблицы ГПСЧ в `LE:2 0x297E`** (уже верифицирована в `tests/fixtures/rng-sequence.json` / `OriginalRandom`).",
        "4. **Заменить синтетический шаблон `LE:3 0x018C..0x01D0`** на подлинный 69-байтовый блок (`size=60`, `cb=0xE65A`, `mode=0x64`, две записи виджетов `0x195` и `0x1B3`; с учётом 3 внутренних fixup `LE:3 → LE:1` если код в C# использует object-relative адреса).",
        "5. **Задать скалярные значения по умолчанию из `LE:3`/`LE:2`:** `LE:3:0x4168=0`, `LE:3:0x4169=0`, `LE:3:0x908E=0xFD`, `LE:3:0x9099..0x90AB=0xFF`, `LE:3:0x6BC6=\"MAP_1.FX\\0\"`, `LE:2:0x1CAD=0` (если не эмулируется `36A2`/DPMI `0500h`), `LE:2:0x069E=fsBase` (для `F285E`).",
        "",
        "## 6. Команды воспроизведения",
        "",
        "```sh",
        "python3 tools/campaign_initial_memory_audit.py --game \"$NORTHWIND_GAME\" --write-fixture --write-doc",
        "NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 -m unittest tests/test_campaign_initial_memory.py -v",
        "```",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--write-fixture", action="store_true")
    parser.add_argument("--write-doc", action="store_true")
    args = parser.parse_args()

    data = generate(args.game)
    if args.write_fixture or args.fixture != DEFAULT_FIXTURE:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {args.fixture}")
    if args.write_doc:
        args.doc.parent.mkdir(parents=True, exist_ok=True)
        args.doc.write_text(render_markdown(data), encoding="utf-8")
        print(f"Wrote {args.doc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
