#!/usr/bin/env python3
"""Independent Unicorn audit of LE:1 285E..2CDA (FS initialization & DPMI 0000/0007/0008 contract, G8).

Executes the genuine relocated x86 machine code of LE:1 285E..2CDA from NORWIND.EXE
in 32-bit protected mode with real GDT/LDT descriptors and genuine MOV FS, EBX.
Outputs:
  - tests/fixtures/fs-initialization-audit.json (no raw EXE bytes or disassembly)
  - docs/fs-initialization-audit.md (reproducible report & service table)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_HOOK_INTR, UC_HOOK_MEM_WRITE, UC_MODE_32, Uc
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
    UC_X86_REG_GS,
    UC_X86_REG_LDTR,
    UC_X86_REG_SS,
)

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects

ROOT = TOOLS_DIR.parent
DEFAULT_FIXTURE = ROOT / "tests" / "fixtures" / "fs-initialization-audit.json"
DEFAULT_DOC = ROOT / "docs" / "fs-initialization-audit.md"

PROC_START = 0x285E
PROC_END = 0x2CDA  # exclusive; RET is at 0x2CD9
PROC_RET = 0x2CD9
FS_LIMIT_EXPECTED = 0x01C3
FS_REGION_SIZE = FS_LIMIT_EXPECTED + 1  # inclusive 0x000..0x1C3 = 452 bytes
GUARD_BYTES = 64

# Fixed linear layout for protected-mode descriptor tables, stack and return sentinel.
GDT_ADDR = 0x00100000
LDT_ADDR = 0x00101000
GDT_LIMIT = 0x0FFF
LDT_LIMIT = 0x0FFF
STACK_BASE = 0x00300000
STACK_SIZE = 0x00010000
STACK_INIT_ESP = STACK_BASE + STACK_SIZE - 0x100
RETURN_SENTINEL = 0x00400000
RETURN_PAGE_SIZE = 0x1000

# Flat Ring-0 GDT selectors + LDT system descriptor.
SEL_CS = 0x0008
SEL_DS = 0x0010
SEL_LDT_SYS = 0x0018

# Known documented roles for non-LE:1 slots & unwritten gaps (verified from repo docs).
KNOWN_SLOT_NOTES: dict[int, str] = {
    0x00C: "LE:2 0x1C8E (data pointer in DS; saved/restored by FAB4/FC63, docs/state-record.md)",
    0x135: "LE:2 0x1969 (pointer to selected-object global in DS; docs/tech.md)",
    0x0E9: "LE:1 0x8273 (written at LE:1 0x2AC5 — instruction inside 285E, not a separate entry)",
    0x177: "LE:1 0x12B29 (written at LE:1 0x2C23 — instruction inside 285E, not a separate entry)",
}

KNOWN_GAP_NOTES: dict[tuple[int, int], str] = {
    (0x000, 0x00C): "12-byte header prefix before FS:[0x0C]; untouched by 285E",
    (0x010, 0x011): "1-byte tick/frame counter low byte (FS:10, docs/world.md); untouched by 285E",
    (0x02D, 0x031): "4-byte gap between FS:[0x29] and FS:[0x31]; untouched by 285E",
    (0x13D, 0x13E): "1-byte speed gate field (FS:13D, FA10B, docs/tech.md); untouched by 285E",
    (0x142, 0x143): "1-byte gap between FS:[0x13E] and FS:[0x143]; untouched by 285E",
    (0x17F, 0x183): "4-byte gap between FS:[0x17B] and FS:[0x183]; untouched by 285E",
    (0x1C3, 0x1C4): "Byte 0x1C3 inside inclusive limit 0x01C3 (452 B); 26F8 advances [0x69E] by +0x1C3 to [0x1926], 285E stops at 0x1C2",
}


@dataclass(frozen=True)
class FixupRecord:
    site: int       # LE:1 byte offset of the 4-byte address operand
    target_obj: int # LE object index (1=LE:1, 2=LE:2, 3=LE:3)
    target_off: int # object-relative offset


@dataclass(frozen=True)
class ScenarioSpec:
    name: str
    description: str
    le1_base: int
    le2_base: int
    fs_base: int
    initial_fs_base: int
    initial_ldt_index: int
    alloc_ldt_index: int
    fail_func: int | None = None
    fail_error_ax: int = 0x8011


def make_descriptor(base: int, limit: int, access: int, gran: int) -> bytes:
    """Encode an 8-byte IA-32 segment/system descriptor."""
    return struct.pack(
        "<HHBBBB",
        limit & 0xFFFF,
        base & 0xFFFF,
        (base >> 16) & 0xFF,
        access & 0xFF,
        ((gran & 0xF0) | ((limit >> 16) & 0x0F)) & 0xFF,
        (base >> 24) & 0xFF,
    )


def decode_descriptor(raw: bytes) -> dict[str, Any]:
    """Decode an 8-byte IA-32 segment descriptor into canonical fields."""
    if len(raw) != 8:
        raise ValueError("Descriptor must be 8 bytes")
    lim_lo, base_lo, base_mid, access, gran_lim, base_hi = struct.unpack("<HHBBBB", raw)
    base = base_lo | (base_mid << 16) | (base_hi << 24)
    limit = lim_lo | ((gran_lim & 0x0F) << 16)
    granularity_4k = bool(gran_lim & 0x80)
    default_32bit = bool(gran_lim & 0x40)
    dpl = (access >> 5) & 3
    present = bool(access & 0x80)
    return {
        "raw_hex": raw.hex(),
        "base": f"0x{base:08X}",
        "limit": f"0x{limit:05X}",
        "access": f"0x{access:02X}",
        "dpl": dpl,
        "present": present,
        "default_32bit": default_32bit,
        "granularity_4k": granularity_4k,
    }


def ldt_selector(index: int, rpl: int = 3) -> int:
    """Return an IA-32 LDT selector: (index << 3) | TI(4) | RPL."""
    if index <= 0 or index >= (LDT_LIMIT + 1) // 8:
        raise ValueError(f"Invalid LDT index {index}")
    return (index << 3) | 4 | (rpl & 3)


def sentinel_bytes(length: int, seed: int = 0) -> bytes:
    """Deterministic non-zero sentinel pattern so every untouched byte is uniquely identifiable."""
    out = bytearray(length)
    for i in range(length):
        b = (0xA5 ^ ((i * 37 + 13 + seed * 53) & 0xFF)) & 0xFF
        out[i] = b if b != 0 else 0x5A
    return bytes(out)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_verified_exe(game_dir: Path) -> tuple[bytes, int, list[dict[str, Any]]]:
    """Locate NORWIND.EXE in game_dir, verify EXE_SHA256, and return (raw, le_off, objects)."""
    if not game_dir.is_dir():
        raise FileNotFoundError(f"Game directory not found: {game_dir}")
    files = {p.name.upper(): p for p in game_dir.iterdir() if p.is_file()}
    exe_path = files.get("NORWIND.EXE")
    if exe_path is None:
        raise FileNotFoundError(f"NORWIND.EXE not found in {game_dir}")
    raw = exe_path.read_bytes()
    actual_sha = sha256_hex(raw)
    if actual_sha != EXE_SHA256:
        raise ValueError(f"NORWIND.EXE SHA-256 mismatch: expected {EXE_SHA256}, got {actual_sha}")
    le, objects = read_le_objects(raw, INNER_MZ)
    return raw, le, objects


def extract_le1_fixups(
    raw: bytes, le: int, objects: list[dict[str, Any]], start: int = PROC_START, end: int = PROC_END
) -> list[FixupRecord]:
    """Parse all LE fixups in LE:1 covering [start, end) across all target objects (LE:1, LE:2, LE:3)."""

    def u32(at: int) -> int:
        return struct.unpack_from("<I", raw, le + at)[0]

    page_size = u32(0x28)
    fixup_page_tbl = u32(0x68)
    fixup_records = le + u32(0x6C)
    if page_size != 4096:
        raise ValueError(f"Unexpected LE page size: {page_size}")

    code = objects[0]["payload"]
    obj_sizes = {obj["index"]: obj["size"] for obj in objects}
    sites: dict[tuple[int, int, int], set[int]] = defaultdict(set)

    for page in range(len(objects[0]["pages"])):
        pos = fixup_records + u32(fixup_page_tbl + page * 4)
        page_end = fixup_records + u32(fixup_page_tbl + page * 4 + 4)
        if not fixup_records <= pos <= page_end <= len(raw):
            raise ValueError("Invalid LE fixup page bounds")
        while pos < page_end:
            kind, flags, delta, obj = struct.unpack_from("<BBhB", raw, pos)
            if (kind, flags, obj) not in {(2, 0, 2), (7, 0, 1), (7, 16, 1), (7, 0, 2), (7, 0, 3)}:
                raise ValueError(f"Unexpected LE fixup record ({kind}, {flags}, {obj}) at 0x{pos:X}")
            pos += 5
            if kind == 2:
                continue
            target = struct.unpack_from("<I" if flags else "<H", raw, pos)[0]
            pos += 4 if flags else 2
            source = page * page_size + delta
            if not -3 <= delta < page_size or source < 0 or target >= obj_sizes[obj]:
                raise ValueError(f"Invalid fixup target LE:{obj}:0x{target:X} at LE:1:0x{source:X}")
            if code[source : source + 4] != struct.pack("<I", target):
                raise ValueError(f"Unrelocated operand mismatch at LE:1:0x{source:X}")
            if page in sites[(source, obj, target)]:
                raise ValueError(f"Duplicate fixup on page {page} at LE:1:0x{source:X}")
            sites[(source, obj, target)].add(page)
        if pos != page_end:
            raise ValueError("Truncated LE fixup page")

    result: list[FixupRecord] = []
    for (source, obj, target), pages_seen in sorted(sites.items()):
        expected_pages = {source // page_size, (source + 3) // page_size}
        if pages_seen != expected_pages:
            raise ValueError(f"Incomplete page-straddling fixup at LE:1:0x{source:X}")
        if start <= source < end:
            result.append(FixupRecord(site=source, target_obj=obj, target_off=target))
    return result


def analyze_procedure_structure(code: bytes, fixups: list[FixupRecord]) -> dict[str, Any]:
    """Verify exact machine-code structure, CFG boundaries, callers, and 107 FS writes of 285E..2CDA."""
    # Direct E8 rel32 callers of 0x285E across all of LE:1
    callers = []
    for i in range(len(code) - 5):
        if code[i] == 0xE8:
            rel = struct.unpack_from("<i", code, i + 1)[0]
            if i + 5 + rel == PROC_START:
                callers.append(f"0x{i:04X}")

    # Verify the prologue/DPMI sequence in 285E..28A9 and epilogue 2CD7..2CDA structurally.
    # Each jb target is computed from its 32-bit relative displacement and checked to land on 0x2CD9.
    def check_jb_to_ret(at: int) -> None:
        if code[at : at + 2] != b"\x0f\x82":
            raise ValueError(f"Expected near JB at 0x{at:04X}")
        rel32 = struct.unpack_from("<i", code, at + 2)[0]
        if at + 6 + rel32 != PROC_RET:
            raise ValueError(f"JB at 0x{at:04X} targets 0x{at + 6 + rel32:04X}, expected 0x{PROC_RET:04X}")

    if code[0x285E:0x2860] != b"\x33\xc0" or code[0x2860:0x2862] != b"\x66\xb9":
        raise ValueError("Unexpected DPMI 0000 setup at 0x285E")
    if struct.unpack_from("<H", code, 0x2862)[0] != 1 or code[0x2864:0x2866] != b"\xcd\x31":
        raise ValueError("Unexpected DPMI 0000 count/INT 31h at 0x2862")
    if code[0x2866:0x2869] != b"\x8b\xd8\xb8" or struct.unpack_from("<I", code, 0x2869)[0] != 6:
        raise ValueError("Unexpected DPMI 0000 result/error-code setup at 0x2866")
    check_jb_to_ret(0x286D)

    if code[0x2873:0x2875] != b"\x8b\x15" or struct.unpack_from("<I", code, 0x2875)[0] != 0x069E:
        raise ValueError("Unexpected [0x69E] load at 0x2873")
    if code[0x2879:0x2880] != b"\x8b\xca\xc1\xe9\x10\x66\xb8" or struct.unpack_from("<H", code, 0x2880)[0] != 7:
        raise ValueError("Unexpected DPMI 0007 setup at 0x2879")
    if code[0x2882:0x2884] != b"\xcd\x31":
        raise ValueError("Expected INT 31h at 0x2882")
    if code[0x2884] != 0xB8 or struct.unpack_from("<I", code, 0x2885)[0] != 6:
        raise ValueError("Unexpected DPMI 0007 error code setup at 0x2884")
    check_jb_to_ret(0x2889)

    if code[0x288F:0x2894] != b"\x66\x33\xc9\x66\xba" or struct.unpack_from("<H", code, 0x2894)[0] != FS_LIMIT_EXPECTED:
        raise ValueError("Unexpected DPMI 0008 limit setup at 0x288F")
    if code[0x2896:0x2898] != b"\x66\xb8" or struct.unpack_from("<H", code, 0x2898)[0] != 8:
        raise ValueError("Unexpected DPMI 0008 AX setup at 0x2896")
    if code[0x289A:0x289C] != b"\xcd\x31":
        raise ValueError("Expected INT 31h at 0x289A")
    if code[0x289C] != 0xB8 or struct.unpack_from("<I", code, 0x289D)[0] != 6:
        raise ValueError("Unexpected DPMI 0008 error code setup at 0x289C")
    check_jb_to_ret(0x28A1)

    if code[0x28A7:0x28A9] != b"\x8e\xe3":
        raise ValueError("Expected MOV FS, EBX at 0x28A7")
    if code[0x2CD7:0x2CDA] != b"\x33\xc0\xc3":
        raise ValueError("Expected XOR EAX, EAX; RET at 0x2CD7")

    # Verify the 26F8 cross-check: LE:1 0x27AA..0x27B5 stores [0x69E] and adds 0x1C3 before [0x1926]
    alloc_26f8_stride = None
    if code[0x27AA:0x27AC] == b"\x89\x1d" and struct.unpack_from("<I", code, 0x27AC)[0] == 0x069E and code[0x27B0:0x27B2] == b"\x81\xc3":
        alloc_26f8_stride = struct.unpack_from("<I", code, 0x27B2)[0]

    fixup_by_site = {f.site: f for f in fixups}
    fs_writes = []
    for idx, off in enumerate(range(0x28A9, 0x2CD7, 10)):
        if code[off : off + 4] != b"\x64\x67\xc7\x06":
            raise ValueError(f"Expected 10-byte MOV dword ptr fs:[disp16], imm32 at 0x{off:04X}")
        slot, imm = struct.unpack_from("<HI", code, off + 4)
        fx = fixup_by_site.get(off + 6)
        if fx is None or fx.target_off != imm:
            raise ValueError(f"Missing or mismatched LE fixup for FS write at 0x{off:04X}")
        fs_writes.append(
            {
                "write_order": idx,
                "insn_offset": f"0x{off:04X}",
                "fixup_site": f"0x{off + 6:04X}",
                "fs_offset": slot,
                "fs_offset_hex": f"0x{slot:03X}",
                "target_obj": f"LE:{fx.target_obj}",
                "target_offset": imm,
                "target_offset_hex": f"0x{imm:05X}" if imm >= 0x10000 else f"0x{imm:04X}",
            }
        )

    fixup_counts = {
        "LE:1": sum(1 for f in fixups if f.target_obj == 1),
        "LE:2": sum(1 for f in fixups if f.target_obj == 2),
        "LE:3": sum(1 for f in fixups if f.target_obj == 3),
    }

    return {
        "proc_start": f"0x{PROC_START:04X}",
        "proc_end_exclusive": f"0x{PROC_END:04X}",
        "ret_offset": f"0x{PROC_RET:04X}",
        "byte_length": PROC_END - PROC_START,
        "instruction_count": 20 + len(fs_writes) + 2,  # 20 prologue/DPMI/MOV FS + 107 FS writes + xor eax,eax + ret = 129
        "direct_callers_in_le1": callers,
        "calls_inside_proc": 0,
        "int31_sites": ["0x2864", "0x2882", "0x289A"],
        "error_branch_sites": ["0x286D", "0x2889", "0x28A1"],
        "mov_fs_site": "0x28A7",
        "fs_write_count": len(fs_writes),
        "fs_limit_constant": f"0x{FS_LIMIT_EXPECTED:04X}",
        "fs_region_bytes": FS_REGION_SIZE,
        "alloc_26f8_fs_stride": f"0x{alloc_26f8_stride:04X}" if alloc_26f8_stride is not None else None,
        "internal_positions_verified_not_entries": {
            "0x2AC5": "mov dword ptr fs:[0x0E9], LE:1:0x8273 (write #54 inside 285E)",
            "0x2C23": "mov dword ptr fs:[0x177], LE:1:0x12B29 (write #89 inside 285E)",
        },
        "fixup_counts": fixup_counts,
        "non_le1_fixups": [
            {
                "site": f"0x{f.site:04X}",
                "target": f"LE:{f.target_obj}:0x{f.target_off:04X}",
                "role": (
                    "Memory operand [0x69E] (linear FS base pointer)"
                    if f.site == 0x2875
                    else ("Immediate written to FS:[0x00C]" if f.site == 0x2A03 else "Immediate written to FS:[0x135]")
                ),
            }
            for f in fixups
            if f.target_obj != 1
        ],
        "fs_writes": fs_writes,
    }


def build_relocated_code(
    code: bytes,
    fixups: list[FixupRecord],
    le1_base: int,
    le2_base: int,
    le3_base: int = 0,
    code_patches: dict[int, bytes] | None = None,
) -> bytes:
    """Copy LE:1 [285E..2CDA), apply real LE fixups for (le1_base, le2_base), then apply optional sabotage patches."""
    buf = bytearray(code[PROC_START:PROC_END])
    obj_bases = {1: le1_base, 2: le2_base, 3: le3_base}
    for fx in fixups:
        rel = fx.site - PROC_START
        relocated = (fx.target_off + obj_bases[fx.target_obj]) & 0xFFFFFFFF
        struct.pack_into("<I", buf, rel, relocated)
    if code_patches:
        for abs_off, patch_bytes in code_patches.items():
            rel = abs_off - PROC_START
            if rel < 0 or rel + len(patch_bytes) > len(buf):
                raise ValueError(f"Code patch at 0x{abs_off:04X} outside 285E..2CDA")
            buf[rel : rel + len(patch_bytes)] = patch_bytes
    return bytes(buf)


def page_align_down(addr: int) -> int:
    return addr & ~0xFFF


def page_align_up(size: int) -> int:
    return (size + 0xFFF) & ~0xFFF


def normalize_fs_region(
    raw_fs: bytes,
    fs_writes: list[dict[str, Any]],
    le1_base: int,
    le2_base: int,
) -> bytes:
    """Normalize only the 107 fixed-up pointer slots (105 LE:1 + 2 LE:2); leave all other 24 bytes untouched."""
    if len(raw_fs) != FS_REGION_SIZE:
        raise ValueError(f"Expected {FS_REGION_SIZE} bytes for FS region, got {len(raw_fs)}")
    out = bytearray(raw_fs)
    for item in fs_writes:
        slot = item["fs_offset"]
        val = struct.unpack_from("<I", out, slot)[0]
        base = le1_base if item["target_obj"] == "LE:1" else le2_base
        struct.pack_into("<I", out, slot, (val - base) & 0xFFFFFFFF)
    return bytes(out)


def run_unicorn_scenario(
    code: bytes,
    le2_payload: bytes,
    fixups: list[FixupRecord],
    fs_writes: list[dict[str, Any]],
    spec: ScenarioSpec,
    code_patches: dict[int, bytes] | None = None,
    fs_base_override: int | None = None,
) -> dict[str, Any]:
    """Execute genuine relocated LE:1 285E..2CDA in Unicorn 32-bit protected mode until RET."""
    uc = Uc(UC_ARCH_X86, UC_MODE_32)

    # Map GDT + LDT, stack, return sentinel page, code page, LE:2 page, target FS + guards, and initial FS page.
    uc.mem_map(GDT_ADDR, 0x2000)
    uc.mem_map(STACK_BASE, STACK_SIZE)
    uc.mem_map(RETURN_SENTINEL, RETURN_PAGE_SIZE)

    code_map_start = page_align_down(spec.le1_base + PROC_START)
    code_map_end = page_align_up(spec.le1_base + PROC_END - code_map_start)
    uc.mem_map(code_map_start, code_map_end)

    le2_map_size = page_align_up(len(le2_payload))
    uc.mem_map(spec.le2_base, le2_map_size)

    effective_fs_base = spec.fs_base if fs_base_override is None else fs_base_override
    fs_window_start = spec.fs_base - GUARD_BYTES
    fs_window_len = GUARD_BYTES + FS_REGION_SIZE + GUARD_BYTES
    # Map generous range covering both spec.fs_base and any sabotage fs_base_override
    map_fs_lo = page_align_down(min(fs_window_start, effective_fs_base - GUARD_BYTES))
    map_fs_hi = page_align_up(max(spec.fs_base, effective_fs_base) + FS_REGION_SIZE + GUARD_BYTES + 0x100 - map_fs_lo)
    uc.mem_map(map_fs_lo, map_fs_hi)

    init_fs_map_lo = page_align_down(spec.initial_fs_base)
    uc.mem_map(init_fs_map_lo, 0x2000)

    # Populate GDT:
    # 0x08: flat 32-bit Ring-0 code (base=0, limit=0xFFFFF, 4K gran)
    # 0x10: flat 32-bit Ring-0 data (base=0, limit=0xFFFFF, 4K gran)
    # 0x18: LDT system descriptor pointing to LDT_ADDR, limit=0x0FFF
    gdt = bytearray(0x1000)
    gdt[0x08:0x10] = make_descriptor(0, 0xFFFFF, 0x9A, 0xCF)
    gdt[0x10:0x18] = make_descriptor(0, 0xFFFFF, 0x92, 0xCF)
    gdt[0x18:0x20] = make_descriptor(LDT_ADDR, LDT_LIMIT, 0x82, 0x00)
    uc.mem_write(GDT_ADDR, bytes(gdt))

    # Populate LDT with pre-existing initial FS descriptor so we can prove FS is preserved on error.
    ldt = bytearray(0x1000)
    init_fs_sel = ldt_selector(spec.initial_ldt_index, rpl=3)
    init_desc_off = spec.initial_ldt_index * 8
    ldt[init_desc_off : init_desc_off + 8] = make_descriptor(spec.initial_fs_base, 0x0FFF, 0xF2, 0x40)
    uc.mem_write(LDT_ADDR, bytes(ldt))

    uc.reg_write(UC_X86_REG_GDTR, (0, GDT_ADDR, GDT_LIMIT, 0))
    uc.reg_write(UC_X86_REG_LDTR, (SEL_LDT_SYS, LDT_ADDR, LDT_LIMIT, 0x82))
    uc.reg_write(UC_X86_REG_CS, SEL_CS)
    uc.reg_write(UC_X86_REG_DS, SEL_DS)
    uc.reg_write(UC_X86_REG_ES, SEL_DS)
    uc.reg_write(UC_X86_REG_SS, SEL_DS)
    uc.reg_write(UC_X86_REG_GS, SEL_DS)
    uc.reg_write(UC_X86_REG_FS, init_fs_sel)

    # Write relocated LE:1 285E..2CDA code & LE:2 data with [0x69E] = effective_fs_base.
    relocated = build_relocated_code(code, fixups, spec.le1_base, spec.le2_base, code_patches=code_patches)
    uc.mem_write(spec.le1_base + PROC_START, relocated)
    uc.mem_write(spec.le2_base, le2_payload)
    uc.mem_write(spec.le2_base + 0x069E, struct.pack("<I", effective_fs_base))

    # Pre-fill FS target window (64B pre-guard + 452B FS + 64B post-guard) and initial FS page with sentinels.
    pre_guard_init = sentinel_bytes(GUARD_BYTES, seed=1)
    fs_region_init = sentinel_bytes(FS_REGION_SIZE, seed=2)
    post_guard_init = sentinel_bytes(GUARD_BYTES, seed=3)
    init_fs_page_before = sentinel_bytes(FS_REGION_SIZE, seed=4)

    uc.mem_write(spec.fs_base - GUARD_BYTES, pre_guard_init)
    uc.mem_write(spec.fs_base, fs_region_init)
    uc.mem_write(spec.fs_base + FS_REGION_SIZE, post_guard_init)
    uc.mem_write(spec.initial_fs_base, init_fs_page_before)

    # Stack setup: push RETURN_SENTINEL so genuine RET at 2CD9 lands on RETURN_SENTINEL.
    uc.mem_write(RETURN_SENTINEL, b"\x90" * 16)
    uc.reg_write(UC_X86_REG_ESP, STACK_INIT_ESP)
    uc.mem_write(STACK_INIT_ESP, struct.pack("<I", RETURN_SENTINEL))

    # Non-zero initial registers to confirm which registers 285E overwrites vs preserves.
    uc.reg_write(UC_X86_REG_EAX, 0xDEADBEEF)
    uc.reg_write(UC_X86_REG_EBX, 0xCAFEBABE)
    uc.reg_write(UC_X86_REG_ECX, 0x11223344)
    uc.reg_write(UC_X86_REG_EDX, 0x55667788)
    uc.reg_write(UC_X86_REG_ESI, 0x13572468)
    uc.reg_write(UC_X86_REG_EDI, 0x24681357)
    uc.reg_write(UC_X86_REG_EBP, 0x0BADF00D)
    uc.reg_write(UC_X86_REG_EFLAGS, 0x00000202)  # IF=1, reserved bit 1=1, CF=0

    # Minimal DPMI host state (only 0000h, 0007h, 0008h)
    allocated: dict[int, dict[str, Any]] = {}
    next_ldt_index = spec.alloc_ldt_index
    dpmi_calls: list[dict[str, Any]] = []
    executed_insns = 0
    mov_fs_executed = False
    fs_before_mov_fs: int | None = None
    fs_after_mov_fs: int | None = None
    capture_post_mov_fs = False
    fs_write_events = 0
    fs_written_offsets: set[int] = set()
    ldt_accessed_writes = 0
    outside_fs_write_addrs: list[int] = []

    def write_ldt_entry(selector: int, base: int, limit: int) -> bytes:
        idx = selector >> 3
        if limit <= 0xFFFFF:
            gran = 0x40  # G=0 (byte granularity), B=1 (32-bit)
            lim_field = limit
        else:
            gran = 0xC0  # G=1 (4K granularity), B=1 (32-bit)
            lim_field = limit >> 12
        desc = make_descriptor(base, lim_field, 0xF2, gran)  # P=1, DPL=3, S=1, Data R/W
        uc.mem_write(LDT_ADDR + idx * 8, desc)
        return desc

    def hook_mem_write(emu: Uc, _access: int, address: int, size: int, _value: int, _user_data: Any) -> None:
        nonlocal fs_write_events, ldt_accessed_writes
        if STACK_BASE <= address < STACK_BASE + STACK_SIZE:
            return
        if LDT_ADDR <= address and address + size <= LDT_ADDR + LDT_LIMIT + 1:
            ldt_accessed_writes += 1
            return
        in_fs = False
        outside = False
        for addr in range(address, address + size):
            if spec.fs_base <= addr < spec.fs_base + FS_REGION_SIZE:
                fs_written_offsets.add(addr - spec.fs_base)
                in_fs = True
            else:
                outside = True
        if in_fs and not outside:
            fs_write_events += 1
        if outside:
            outside_fs_write_addrs.append(address)

    def hook_code(emu: Uc, address: int, size: int, _user_data: Any) -> None:
        nonlocal executed_insns, mov_fs_executed, fs_before_mov_fs, fs_after_mov_fs, capture_post_mov_fs
        if address == RETURN_SENTINEL:
            return
        if capture_post_mov_fs:
            fs_after_mov_fs = emu.reg_read(UC_X86_REG_FS)
            capture_post_mov_fs = False
        executed_insns += 1
        rel = address - spec.le1_base
        if rel == 0x28A7:
            mov_fs_executed = True
            fs_before_mov_fs = emu.reg_read(UC_X86_REG_FS)
            capture_post_mov_fs = True

    def hook_intr(emu: Uc, intno: int, _user_data: Any) -> None:
        nonlocal next_ldt_index
        if intno != 0x31:
            raise RuntimeError(f"Unexpected interrupt 0x{intno:02X} at EIP=0x{emu.reg_read(UC_X86_REG_EIP):08X}")

        eax = emu.reg_read(UC_X86_REG_EAX)
        ebx = emu.reg_read(UC_X86_REG_EBX)
        ecx = emu.reg_read(UC_X86_REG_ECX)
        edx = emu.reg_read(UC_X86_REG_EDX)
        eflags = emu.reg_read(UC_X86_REG_EFLAGS)
        eip = emu.reg_read(UC_X86_REG_EIP)
        func = eax & 0xFFFF

        entry: dict[str, Any] = {
            "call_index": len(dpmi_calls),
            "site_le1": f"0x{eip - spec.le1_base - 2:04X}",
            "func": f"0x{func:04X}",
            "in": {
                "eax": f"0x{eax:08X}",
                "ebx": f"0x{ebx:08X}",
                "ecx": f"0x{ecx:08X}",
                "edx": f"0x{edx:08X}",
                "fs": f"0x{emu.reg_read(UC_X86_REG_FS):04X}",
            },
        }

        if spec.fail_func == func:
            new_eax = (eax & 0xFFFF0000) | (spec.fail_error_ax & 0xFFFF)
            emu.reg_write(UC_X86_REG_EAX, new_eax)
            emu.reg_write(UC_X86_REG_EFLAGS, eflags | 1)  # CF = 1
            entry["outcome"] = "fail"
            entry["out"] = {
                "eax": f"0x{new_eax:08X}",
                "cf": 1,
                "fs": f"0x{emu.reg_read(UC_X86_REG_FS):04X}",
            }
            dpmi_calls.append(entry)
            return

        if func == 0x0000:
            count = ecx & 0xFFFF
            if count != 1:
                raise RuntimeError(f"Minimal DPMI host expects CX=1 for 0000h, got {count}")
            sel = ldt_selector(next_ldt_index, rpl=3)
            next_ldt_index += 1
            desc_bytes = write_ldt_entry(sel, base=0, limit=0)
            allocated[sel] = {
                "selector": f"0x{sel:04X}",
                "ldt_index": sel >> 3,
                "base": 0,
                "limit": 0,
                "base_set": False,
                "limit_set": False,
                "descriptor": decode_descriptor(desc_bytes),
            }
            new_eax = (eax & 0xFFFF0000) | sel
            emu.reg_write(UC_X86_REG_EAX, new_eax)
            emu.reg_write(UC_X86_REG_EFLAGS, eflags & ~1)  # CF = 0
            entry["outcome"] = "ok"
            entry["allocated_selector"] = f"0x{sel:04X}"
            entry["out"] = {
                "eax": f"0x{new_eax:08X}",
                "cf": 0,
                "fs": f"0x{emu.reg_read(UC_X86_REG_FS):04X}",
            }
        elif func == 0x0007:
            sel = ebx & 0xFFFF
            if sel not in allocated:
                raise RuntimeError(f"DPMI 0007h on unallocated selector 0x{sel:04X}")
            base = ((ecx & 0xFFFF) << 16) | (edx & 0xFFFF)
            desc_bytes = write_ldt_entry(sel, base=base, limit=allocated[sel]["limit"])
            allocated[sel]["base"] = base
            allocated[sel]["base_set"] = True
            allocated[sel]["descriptor"] = decode_descriptor(desc_bytes)
            emu.reg_write(UC_X86_REG_EFLAGS, eflags & ~1)
            entry["outcome"] = "ok"
            entry["selector"] = f"0x{sel:04X}"
            entry["linear_base"] = f"0x{base:08X}"
            entry["out"] = {
                "eax": f"0x{eax:08X}",
                "cf": 0,
                "fs": f"0x{emu.reg_read(UC_X86_REG_FS):04X}",
            }
        elif func == 0x0008:
            sel = ebx & 0xFFFF
            if sel not in allocated:
                raise RuntimeError(f"DPMI 0008h on unallocated selector 0x{sel:04X}")
            limit = ((ecx & 0xFFFF) << 16) | (edx & 0xFFFF)
            desc_bytes = write_ldt_entry(sel, base=allocated[sel]["base"], limit=limit)
            allocated[sel]["limit"] = limit
            allocated[sel]["limit_set"] = True
            allocated[sel]["descriptor"] = decode_descriptor(desc_bytes)
            emu.reg_write(UC_X86_REG_EFLAGS, eflags & ~1)
            entry["outcome"] = "ok"
            entry["selector"] = f"0x{sel:04X}"
            entry["segment_limit"] = f"0x{limit:08X}"
            entry["out"] = {
                "eax": f"0x{eax:08X}",
                "cf": 0,
                "fs": f"0x{emu.reg_read(UC_X86_REG_FS):04X}",
            }
        else:
            raise RuntimeError(f"Unexpected DPMI function AX=0x{func:04X} at LE:1:0x{eip - spec.le1_base - 2:04X}")

        dpmi_calls.append(entry)

    uc.hook_add(UC_HOOK_MEM_WRITE, hook_mem_write)
    uc.hook_add(UC_HOOK_CODE, hook_code)
    uc.hook_add(UC_HOOK_INTR, hook_intr)

    uc.emu_start(spec.le1_base + PROC_START, RETURN_SENTINEL, count=1000)

    final_eip = uc.reg_read(UC_X86_REG_EIP)
    reached_ret = final_eip == RETURN_SENTINEL
    final_esp = uc.reg_read(UC_X86_REG_ESP)
    final_eax = uc.reg_read(UC_X86_REG_EAX)
    final_ebx = uc.reg_read(UC_X86_REG_EBX)
    final_ecx = uc.reg_read(UC_X86_REG_ECX)
    final_edx = uc.reg_read(UC_X86_REG_EDX)
    final_esi = uc.reg_read(UC_X86_REG_ESI)
    final_edi = uc.reg_read(UC_X86_REG_EDI)
    final_ebp = uc.reg_read(UC_X86_REG_EBP)
    final_fs = uc.reg_read(UC_X86_REG_FS)
    final_eflags = uc.reg_read(UC_X86_REG_EFLAGS)

    # Read back memory regions
    pre_guard_after = bytes(uc.mem_read(spec.fs_base - GUARD_BYTES, GUARD_BYTES))
    fs_region_after = bytes(uc.mem_read(spec.fs_base, FS_REGION_SIZE))
    post_guard_after = bytes(uc.mem_read(spec.fs_base + FS_REGION_SIZE, GUARD_BYTES))
    init_fs_page_after = bytes(uc.mem_read(spec.initial_fs_base, FS_REGION_SIZE))

    # Exact CPU-written offsets inside FS [0x000..0x1C3], cross-checked against sentinel preservation.
    modified_offsets = sorted(fs_written_offsets)
    preserved_offsets = [i for i in range(FS_REGION_SIZE) if i not in fs_written_offsets]
    unwritten_sentinel_intact = all(fs_region_after[i] == fs_region_init[i] for i in preserved_offsets)
    if not unwritten_sentinel_intact:
        raise RuntimeError(f"Unwritten byte inside FS unexpectedly changed in {spec.name}")

    # Group contiguous preserved offsets into half-open gaps [start, end)
    preserved_gaps: list[dict[str, Any]] = []
    for off in preserved_offsets:
        if preserved_gaps and preserved_gaps[-1]["end"] == off:
            preserved_gaps[-1]["end"] = off + 1
            preserved_gaps[-1]["length"] += 1
        else:
            preserved_gaps.append({"start": off, "end": off + 1, "length": 1})
    for g in preserved_gaps:
        g["range_hex"] = f"0x{g['start']:03X}..0x{g['end']:03X}"

    # Normalized FS region (subtract le1_base/le2_base ONLY on the 107 fixed-up slots, when success)
    normalized_fs_sha256: str | None = None
    observed_slots: list[dict[str, Any]] | None = None
    if final_eax == 0 and (final_eflags & 1) == 0 and spec.fail_func is None:
        normalized_fs = normalize_fs_region(fs_region_after, fs_writes, spec.le1_base, spec.le2_base)
        normalized_fs_sha256 = sha256_hex(normalized_fs)
        observed_slots = []
        for item in sorted(fs_writes, key=lambda x: x["fs_offset"]):
            slot = item["fs_offset"]
            raw_val = struct.unpack_from("<I", fs_region_after, slot)[0]
            norm_val = struct.unpack_from("<I", normalized_fs, slot)[0]
            observed_slots.append(
                {
                    "fs_offset": item["fs_offset_hex"],
                    "raw_value": f"0x{raw_val:08X}",
                    "normalized_target": f"{item['target_obj']}:0x{norm_val:05X}"
                    if norm_val >= 0x10000
                    else f"{item['target_obj']}:0x{norm_val:04X}",
                }
            )

    host_descriptors = []
    for sel, d in sorted(allocated.items()):
        live_raw = bytes(uc.mem_read(LDT_ADDR + d["ldt_index"] * 8, 8))
        host_descriptors.append(
            {
                "selector": d["selector"],
                "ldt_index": d["ldt_index"],
                "base": f"0x{d['base']:08X}",
                "limit": f"0x{d['limit']:08X}",
                "base_set": d["base_set"],
                "limit_set": d["limit_set"],
                "descriptor_after_cpu": decode_descriptor(live_raw),
            }
        )

    return {
        "name": spec.name,
        "description": spec.description,
        "params": {
            "le1_base": f"0x{spec.le1_base:08X}",
            "le2_base": f"0x{spec.le2_base:08X}",
            "fs_base_slot_69e": f"0x{effective_fs_base:08X}",
            "expected_fs_base": f"0x{spec.fs_base:08X}",
            "initial_fs_selector": f"0x{init_fs_sel:04X}",
            "initial_fs_base": f"0x{spec.initial_fs_base:08X}",
            "alloc_ldt_index": spec.alloc_ldt_index,
            "fail_func": f"0x{spec.fail_func:04X}" if spec.fail_func is not None else None,
        },
        "execution": {
            "reached_ret": reached_ret,
            "stack_balanced_ret4": final_esp == STACK_INIT_ESP + 4,
            "executed_instructions": executed_insns,
            "mov_fs_executed": mov_fs_executed,
            "ldt_accessed_writes": ldt_accessed_writes,
            "fs_before_mov_fs": f"0x{fs_before_mov_fs:04X}" if fs_before_mov_fs is not None else None,
            "fs_after_mov_fs": f"0x{fs_after_mov_fs:04X}" if fs_after_mov_fs is not None else None,
        },
        "final_state": {
            "eax": f"0x{final_eax:08X}",
            "ebx": f"0x{final_ebx:08X}",
            "ecx": f"0x{final_ecx:08X}",
            "edx": f"0x{final_edx:08X}",
            "esi_preserved": final_esi == 0x13572468,
            "edi_preserved": final_edi == 0x24681357,
            "ebp_preserved": final_ebp == 0x0BADF00D,
            "fs": f"0x{final_fs:04X}",
            "fs_changed": final_fs != init_fs_sel,
            "cf": final_eflags & 1,
            "zf": (final_eflags >> 6) & 1,
            "sf": (final_eflags >> 7) & 1,
            "pf": (final_eflags >> 2) & 1,
            "of": (final_eflags >> 11) & 1,
        },
        "dpmi_calls": dpmi_calls,
        "host_descriptors_after": host_descriptors,
        "memory": {
            "fs_write_events": fs_write_events,
            "outside_fs_write_count": len(outside_fs_write_addrs),
            "modified_byte_count": len(modified_offsets),
            "preserved_byte_count": len(preserved_offsets),
            "modified_min_offset": f"0x{min(modified_offsets):03X}" if modified_offsets else None,
            "modified_max_offset": f"0x{max(modified_offsets):03X}" if modified_offsets else None,
            "preserved_gaps": preserved_gaps,
            "pre_guard_unchanged": pre_guard_after == pre_guard_init,
            "post_guard_unchanged": post_guard_after == post_guard_init,
            "initial_fs_page_unchanged": init_fs_page_after == init_fs_page_before,
            "hashes": {
                "pre_guard_sha256": sha256_hex(pre_guard_after),
                "post_guard_sha256": sha256_hex(post_guard_after),
                "initial_fs_page_sha256": sha256_hex(init_fs_page_after),
                "fs_region_init_sha256": sha256_hex(fs_region_init),
                "fs_region_raw_sha256": sha256_hex(fs_region_after),
                "fs_region_normalized_sha256": normalized_fs_sha256,
            },
        },
        "_observed_slots": observed_slots,  # stripped before serializing fixture; used for cross-checks
    }


DEFAULT_SCENARIOS: tuple[ScenarioSpec, ...] = (
    ScenarioSpec(
        name="success_a",
        description="Nominal success with C101 FS linear base 0x03F00000 and LDT selector 0x000F",
        le1_base=0x01000000,
        le2_base=0x02000000,
        fs_base=0x03F00000,
        initial_fs_base=0x03E00000,
        initial_ldt_index=3,
        alloc_ldt_index=1,
    ),
    ScenarioSpec(
        name="success_b",
        description="Relocated success with non-page-aligned FS base 0x04123400, LDT selector 0x0017, and shifted LE:1/LE:2 bases",
        le1_base=0x01400000,
        le2_base=0x02500000,
        fs_base=0x04123400,
        initial_fs_base=0x03E10000,
        initial_ldt_index=4,
        alloc_ldt_index=2,
    ),
    ScenarioSpec(
        name="fail_dpmi_0000",
        description="DPMI 0000h fails (CF=1, AX=0x8011): early RET with EAX=6, CF=1, 0 descriptors, FS and memory untouched",
        le1_base=0x01000000,
        le2_base=0x02000000,
        fs_base=0x03F00000,
        initial_fs_base=0x03E00000,
        initial_ldt_index=3,
        alloc_ldt_index=1,
        fail_func=0x0000,
        fail_error_ax=0x8011,
    ),
    ScenarioSpec(
        name="fail_dpmi_0007",
        description="DPMI 0007h fails (CF=1, AX=0x8022): early RET with EAX=6, CF=1, leaked allocated selector (base=0, limit=0), FS and memory untouched",
        le1_base=0x01000000,
        le2_base=0x02000000,
        fs_base=0x03F00000,
        initial_fs_base=0x03E00000,
        initial_ldt_index=3,
        alloc_ldt_index=1,
        fail_func=0x0007,
        fail_error_ax=0x8022,
    ),
    ScenarioSpec(
        name="fail_dpmi_0008",
        description="DPMI 0008h fails (CF=1, AX=0x8021): early RET with EAX=6, CF=1, leaked selector with base already set (limit=0), FS and memory untouched",
        le1_base=0x01000000,
        le2_base=0x02000000,
        fs_base=0x03F00000,
        initial_fs_base=0x03E00000,
        initial_ldt_index=3,
        alloc_ldt_index=1,
        fail_func=0x0008,
        fail_error_ax=0x8021,
    ),
)


def run_sabotage_suite(
    code: bytes,
    le2_payload: bytes,
    fixups: list[FixupRecord],
    fs_writes: list[dict[str, Any]],
    baseline_a: dict[str, Any],
    baseline_fail_0007: dict[str, Any],
) -> list[dict[str, Any]]:
    """Run 5 deliberate mutations that all cleanly reach RET and produce distinct observable outputs."""
    base_spec = DEFAULT_SCENARIOS[0]
    fail7_spec = DEFAULT_SCENARIOS[3]

    # 1. Service target mutation: LE:1 0x28A9 writes FS:[0x01D] = le1_base + 0x81D9; bump +1 -> 0x81DA
    patched_target = struct.pack("<I", (base_spec.le1_base + 0x81D9 + 1) & 0xFFFFFFFF)
    r_target = run_unicorn_scenario(
        code, le2_payload, fixups, fs_writes, base_spec, code_patches={0x28AF: patched_target}
    )

    # 2. FS offset mutation: LE:1 0x28A9 writes FS:[0x01D]; shift disp16 to 0x001C
    r_offset = run_unicorn_scenario(
        code, le2_payload, fixups, fs_writes, base_spec, code_patches={0x28AD: struct.pack("<H", 0x001C)}
    )

    # 3. Descriptor limit mutation: LE:1 0x2892 `mov dx, 0x01C3` -> `mov dx, 0x01C2`
    r_limit = run_unicorn_scenario(
        code, le2_payload, fixups, fs_writes, base_spec, code_patches={0x2894: struct.pack("<H", 0x01C2)}
    )

    # 4. Descriptor base mutation: shift [LE:2:0x69E] from 0x03F00000 -> 0x03F00010
    r_base = run_unicorn_scenario(
        code, le2_payload, fixups, fs_writes, base_spec, fs_base_override=base_spec.fs_base + 0x10
    )

    # 5. Failure branch mutation: LE:1 0x2884 `mov eax, 6` -> `mov eax, 7` on fail_dpmi_0007
    r_fail = run_unicorn_scenario(
        code, le2_payload, fixups, fs_writes, fail7_spec, code_patches={0x2885: struct.pack("<I", 7)}
    )

    checks = [
        {
            "name": "sabotage_service_target",
            "mutation": "LE:1 0x28AF immediate for FS:[0x01D]: 0x81D9 -> 0x81DA",
            "reached_ret": r_target["execution"]["reached_ret"],
            "final_eax": r_target["final_state"]["eax"],
            "final_cf": r_target["final_state"]["cf"],
            "baseline_normalized_sha256": baseline_a["memory"]["hashes"]["fs_region_normalized_sha256"],
            "mutated_normalized_sha256": r_target["memory"]["hashes"]["fs_region_normalized_sha256"],
            "detected": (
                r_target["execution"]["reached_ret"]
                and r_target["memory"]["hashes"]["fs_region_normalized_sha256"]
                != baseline_a["memory"]["hashes"]["fs_region_normalized_sha256"]
            ),
            "observable_diff": "Normalized FS SHA-256 and FS:[0x01D] target changed (0x81D9 -> 0x81DA)",
        },
        {
            "name": "sabotage_fs_offset",
            "mutation": "LE:1 0x28AD disp16 for first FS write: 0x001D -> 0x001C",
            "reached_ret": r_offset["execution"]["reached_ret"],
            "final_eax": r_offset["final_state"]["eax"],
            "final_cf": r_offset["final_state"]["cf"],
            "baseline_raw_sha256": baseline_a["memory"]["hashes"]["fs_region_raw_sha256"],
            "mutated_raw_sha256": r_offset["memory"]["hashes"]["fs_region_raw_sha256"],
            "baseline_modified_bytes": baseline_a["memory"]["modified_byte_count"],
            "mutated_modified_bytes": r_offset["memory"]["modified_byte_count"],
            "detected": (
                r_offset["execution"]["reached_ret"]
                and r_offset["memory"]["hashes"]["fs_region_raw_sha256"]
                != baseline_a["memory"]["hashes"]["fs_region_raw_sha256"]
                and r_offset["memory"]["preserved_gaps"] != baseline_a["memory"]["preserved_gaps"]
            ),
            "observable_diff": "FS raw SHA-256 and modified/preserved byte map changed (0x01C overwritten, 0x020 untouched)",
        },
        {
            "name": "sabotage_segment_limit",
            "mutation": "LE:1 0x2894 DPMI 0008h DX immediate: 0x01C3 -> 0x01C2",
            "reached_ret": r_limit["execution"]["reached_ret"],
            "final_eax": r_limit["final_state"]["eax"],
            "final_cf": r_limit["final_state"]["cf"],
            "baseline_limit": baseline_a["host_descriptors_after"][0]["limit"],
            "mutated_limit": r_limit["host_descriptors_after"][0]["limit"],
            "detected": (
                r_limit["execution"]["reached_ret"]
                and r_limit["host_descriptors_after"][0]["limit"]
                != baseline_a["host_descriptors_after"][0]["limit"]
                and r_limit["dpmi_calls"][2]["segment_limit"] != baseline_a["dpmi_calls"][2]["segment_limit"]
            ),
            "observable_diff": "DPMI 0008h CX:DX and LDT descriptor limit changed (0x000001C3 -> 0x000001C2)",
        },
        {
            "name": "sabotage_fs_base_value",
            "mutation": "LE:2 [0x069E] linear base: 0x03F00000 -> 0x03F00010",
            "reached_ret": r_base["execution"]["reached_ret"],
            "final_eax": r_base["final_state"]["eax"],
            "final_cf": r_base["final_state"]["cf"],
            "baseline_base": baseline_a["host_descriptors_after"][0]["base"],
            "mutated_base": r_base["host_descriptors_after"][0]["base"],
            "post_guard_unchanged": r_base["memory"]["post_guard_unchanged"],
            "detected": (
                r_base["execution"]["reached_ret"]
                and r_base["host_descriptors_after"][0]["base"] != baseline_a["host_descriptors_after"][0]["base"]
                and not r_base["memory"]["post_guard_unchanged"]
                and r_base["memory"]["hashes"]["fs_region_raw_sha256"]
                != baseline_a["memory"]["hashes"]["fs_region_raw_sha256"]
            ),
            "observable_diff": "DPMI 0007h base, LDT descriptor base, FS SHA-256 and trailing guard bytes all changed",
        },
        {
            "name": "sabotage_error_code_branch",
            "mutation": "LE:1 0x2885 error code on DPMI 0007h failure: EAX 6 -> 7",
            "reached_ret": r_fail["execution"]["reached_ret"],
            "final_eax": r_fail["final_state"]["eax"],
            "final_cf": r_fail["final_state"]["cf"],
            "baseline_eax": baseline_fail_0007["final_state"]["eax"],
            "mutated_eax": r_fail["final_state"]["eax"],
            "detected": (
                r_fail["execution"]["reached_ret"]
                and r_fail["final_state"]["cf"] == 1
                and r_fail["final_state"]["eax"] != baseline_fail_0007["final_state"]["eax"]
            ),
            "observable_diff": "Early-exit return code on DPMI 0007h failure changed (0x00000006 -> 0x00000007)",
        },
    ]

    for c in checks:
        if not c["reached_ret"] or not c["detected"]:
            raise RuntimeError(f"Sabotage check failed: {c['name']}")
    return checks


def run_audit(game_dir: Path) -> dict[str, Any]:
    """Run the full Unicorn FS initialization audit and return the fixture JSON structure."""
    raw, le, objects = load_verified_exe(game_dir)
    code = objects[0]["payload"]
    le2_payload = objects[1]["payload"]

    fixups = extract_le1_fixups(raw, le, objects, PROC_START, PROC_END)
    structure = analyze_procedure_structure(code, fixups)
    fs_writes = structure["fs_writes"]

    scenarios: dict[str, dict[str, Any]] = {}
    for spec in DEFAULT_SCENARIOS:
        res = run_unicorn_scenario(code, le2_payload, fixups, fs_writes, spec)
        if not res["execution"]["reached_ret"]:
            raise RuntimeError(f"Scenario {spec.name} did not reach RET")
        scenarios[spec.name] = res

    # Cross-check success_a vs success_b: raw hashes MUST differ (relocation), normalized MUST match!
    sa = scenarios["success_a"]
    sb = scenarios["success_b"]
    for sname, sr in (("success_a", sa), ("success_b", sb)):
        if (
            sr["final_state"]["eax"] != "0x00000000"
            or sr["final_state"]["cf"] != 0
            or sr["execution"]["ldt_accessed_writes"] != 1
            or sr["host_descriptors_after"][0]["descriptor_after_cpu"]["access"] != "0xF3"
            or sr["memory"]["fs_write_events"] != 107
            or sr["memory"]["outside_fs_write_count"] != 0
            or sr["memory"]["modified_byte_count"] != 428
            or sr["memory"]["preserved_byte_count"] != 24
        ):
            raise RuntimeError(f"Success contract invariant broken in {sname}")
    if sa["memory"]["hashes"]["fs_region_raw_sha256"] == sb["memory"]["hashes"]["fs_region_raw_sha256"]:
        raise RuntimeError("Relocation check failed: success_a and success_b raw FS hashes unexpectedly match")
    if sa["memory"]["hashes"]["fs_region_normalized_sha256"] != sb["memory"]["hashes"]["fs_region_normalized_sha256"]:
        raise RuntimeError("Normalization check failed: success_a and success_b normalized FS hashes differ")
    if sa["_observed_slots"] != sb["_observed_slots"]:
        # Compare only normalized_target (raw_value intentionally differs)
        sa_norm = [(x["fs_offset"], x["normalized_target"]) for x in sa["_observed_slots"]]
        sb_norm = [(x["fs_offset"], x["normalized_target"]) for x in sb["_observed_slots"]]
        if sa_norm != sb_norm:
            raise RuntimeError("Normalized slot table mismatch between success_a and success_b")

    # Verify all 3 failure cases leave FS, LDT Accessed bit, and memory completely untouched
    for fname in ("fail_dpmi_0000", "fail_dpmi_0007", "fail_dpmi_0008"):
        fr = scenarios[fname]
        if (
            fr["final_state"]["eax"] != "0x00000006"
            or fr["final_state"]["cf"] != 1
            or fr["final_state"]["fs_changed"]
            or fr["execution"]["ldt_accessed_writes"] != 0
            or fr["memory"]["fs_write_events"] != 0
            or fr["memory"]["outside_fs_write_count"] != 0
            or fr["memory"]["modified_byte_count"] != 0
            or not fr["memory"]["pre_guard_unchanged"]
            or not fr["memory"]["post_guard_unchanged"]
            or not fr["memory"]["initial_fs_page_unchanged"]
        ):
            raise RuntimeError(f"Failure contract invariant broken in {fname}")
        if fr["host_descriptors_after"] and fr["host_descriptors_after"][0]["descriptor_after_cpu"]["access"] != "0xF2":
            raise RuntimeError(f"Unexpected Accessed bit set on failed scenario {fname}")

    sabotage = run_sabotage_suite(
        code, le2_payload, fixups, fs_writes, sa, scenarios["fail_dpmi_0007"]
    )

    # Strip internal helper field before building canonical fixture
    clean_scenarios = []
    for spec in DEFAULT_SCENARIOS:
        entry = {k: v for k, v in scenarios[spec.name].items() if not k.startswith("_")}
        clean_scenarios.append(entry)

    service_table = [
        {
            "fs_offset": item["fs_offset_hex"],
            "target_obj": item["target_obj"],
            "target_offset": item["target_offset_hex"],
            "insn_offset": item["insn_offset"],
            "fixup_site": item["fixup_site"],
            "write_order": item["write_order"],
            "note": KNOWN_SLOT_NOTES.get(item["fs_offset"], ""),
        }
        for item in sorted(fs_writes, key=lambda x: x["fs_offset"])
    ]

    return {
        "format_version": 1,
        "source_sha256": EXE_SHA256,
        "procedure": {k: v for k, v in structure.items() if k != "fs_writes"},
        "normalization_rule": {
            "description": (
                "Subtract le1_base (mod 2^32) from the 105 LE:1-relocated 32-bit slots and "
                "subtract le2_base (mod 2^32) from the 2 LE:2-relocated 32-bit slots (FS:[0x00C], FS:[0x135]); "
                "leave all 24 unwritten bytes inside 0x000..0x1C3 and all 64+64 surrounding guard bytes untouched."
            ),
            "le1_slot_count": 105,
            "le2_slots": ["0x00C", "0x135"],
            "le3_slots": [],
            "unmodified_byte_count_in_fs_region": 24,
            "guard_bytes_each_side": GUARD_BYTES,
        },
        "service_table": service_table,
        "unwritten_gaps": [
            {
                "range": g["range_hex"],
                "length": g["length"],
                "note": KNOWN_GAP_NOTES.get((g["start"], g["end"]), ""),
            }
            for g in sa["memory"]["preserved_gaps"]
        ],
        "scenarios": clean_scenarios,
        "sabotage_checks": sabotage,
    }


def render_markdown(audit: dict[str, Any]) -> str:
    """Render the reproducible Markdown report docs/fs-initialization-audit.md from audit results."""
    proc = audit["procedure"]
    norm = audit["normalization_rule"]
    scenarios_by_name = {s["name"]: s for s in audit["scenarios"]}
    sa = scenarios_by_name["success_a"]
    sb = scenarios_by_name["success_b"]
    f0 = scenarios_by_name["fail_dpmi_0000"]
    f7 = scenarios_by_name["fail_dpmi_0007"]
    f8 = scenarios_by_name["fail_dpmi_0008"]

    lines: list[str] = [
        "# G8. Аудит инициализации FS (`LE:1 285E..2CDA`) и контракта DPMI",
        "",
        "Документ сгенерирован автоматически инструментом [fs_initialization_audit.py](../tools/fs_initialization_audit.py) "
        "по оригинальному `NORWIND.EXE` (`SHA-256`: `" + audit["source_sha256"] + "`) и фикстуре "
        "[fs-initialization-audit.json](../tests/fixtures/fs-initialization-audit.json). "
        "Исходные байты EXE и листинг дизассемблера в репозиторий не добавляются.",
        "",
        "## 1. Граф управления и границы `LE:1 285E..2CDA`",
        "",
        f"- **Диапазон:** `LE:1 {proc['proc_start']}..{proc['proc_end_exclusive']}` "
        f"({proc['byte_length']} байт, {proc['instruction_count']} инструкций, единственный `RET` по `{proc['ret_offset']}`).",
        f"- **Точка входа и вызывающие:** единственный прямой вызов в `LE:1` — `{', '.join(proc['direct_callers_in_le1'])}` "
        "(стартовая последовательность `LE:1 0010`: сразу после `0024: call 26F8`, выделяющего буфер и записывающего `[LE:2:0x069E]`).",
        f"- **Внутренние вызовы:** `CALL` внутри `285E..2CDA` — **{proc['calls_inside_proc']}**; "
        f"три вызова `INT 31h` (`{', '.join(proc['int31_sites'])}`), "
        f"три условных ранних выхода по `CF=1` (`jb 2CD9` в `{', '.join(proc['error_branch_sites'])}`), "
        f"одна загрузка сегментного регистра `MOV FS, EBX` (`{proc['mov_fs_site']}`) и "
        f"**{proc['fs_write_count']}** четырёхбайтовых записей `mov dword ptr fs:[disp16], imm32` (`28A9..2CD6`), "
        "завершающихся `xor eax, eax; ret` (`2CD7..2CD9`).",
        "- **Позиции `0x2AC5` и `0x2C23` не являются самостоятельными входами:**",
        f"  - `0x2AC5`: `{proc['internal_positions_verified_not_entries']['0x2AC5']}`.",
        f"  - `0x2C23`: `{proc['internal_positions_verified_not_entries']['0x2C23']}`.",
        "",
        "## 2. Восстановленный контракт DPMI (`INT 31h`: `0000h`, `0007h`, `0008h`)",
        "",
        "Проверка по машинному коду `NORWIND.EXE` подтверждает: `285E` использует **только** DPMI `0000h`, `0007h` и `0008h`. "
        "Вызов `0001h` (Free LDT Descriptor) в `285E..2CDA` отсутствует; при отказе `0007h` или `0008h` процедура **не освобождает** уже выделенный селектор.",
        "",
        "| Шаг | Сайт `LE:1` | Функция `INT 31h` | Входные регистры | Успех (`CF=0`) | Отказ (`CF=1`) и частичные последствия |",
        "|---|---|---|---|---|---|",
        "| 1 | `0x2864` | **`0000h`** (Allocate LDT Descriptors) | `EAX=0` (`AX=0000h`), `CX=1` | `AX = selector`; далее `EBX = EAX`, `EAX = 6` (`MOV` сохраняет `CF=0`) | `jb 2CD9`: возврат `EAX=6, CF=1`, `EBX` = сырой `EAX` после `INT 31h`; `FS` не меняется; **0** дескрипторов выделено; **0** байт памяти изменено |",
        "| 2 | `0x2882` | **`0007h`** (Set Segment Base Address) | `AX=0007h` (верхние 16 бит `EAX=0`), `BX=selector`, `CX:DX = dword [LE:2:0x069E]` (`CX = base >> 16`, `DX = base & 0xFFFF`) | База дескриптора `BX` = `[0x069E]`; далее `EAX = 6` | `jb 2CD9`: возврат `EAX=6, CF=1`; `FS` не меняется; **0** байт памяти изменено; **частичное последствие:** селектор `BX` остаётся выделен в LDT хоста (база=0, предел=0) |",
        "| 3 | `0x289A` | **`0008h`** (Set Segment Limit) | `AX=0008h`, `BX=selector`, `CX=0`, `DX=0x01C3` (32-битный предел **`0x000001C3`** = 451) | Предел дескриптора `BX` = `0x01C3` (включительно `0x000..0x1C3`, 452 байта); далее `EAX = 6` | `jb 2CD9`: возврат `EAX=6, CF=1`; `FS` не меняется; **0** байт памяти изменено; **частичное последствие:** селектор `BX` остаётся выделен **и** его база уже установлена в `[0x069E]` (предел=0) |",
        "| 4 | `0x28A7` | `MOV FS, EBX` | `BX = selector` (после успеха всех трёх `INT 31h`) | Загружает селектор и теневой дескриптор `FS`; далее выполняются 107 записей `FS:[disp16]` | Не выполняется ни при одном отказе DPMI |",
        "| 5 | `0x2CD7` | `XOR EAX, EAX; RET` | — | Возврат **`EAX=0, CF=0, ZF=1, PF=1, SF=0, OF=0`**; `ESI/EDI/EBP` сохранены | — |",
        "",
        "- **Сырой `EAX` успеха/отказа:** успех = `0x00000000` (`CF=0`), любой отказ DPMI = **`0x00000006`** (`CF=1`). "
        "В вызывающем `LE:1 000D4` ненулевой код `EDX = EAX` индексирует таблицу сообщений `LE:2 [EDX*4 + 0x0314]`: "
        "индекс `6` (`LE:2:0x032C`) указывает на строку `LE:2:0x00A0` (`\"DPMI error! (INT 31h)\\n\"`).",
        f"- **Проверка предела `0x01C3` против `26F8`:** `285E` передаёт в DPMI `0008h` `CX:DX = 0x000001C3` "
        "(байтовая гранулярность `G=0`, допустимые смещения `0x000..0x1C3` включительно — **452 байта**). "
        f"При этом распределитель памяти `LE:1 26F8` (`LE:1 0x27AA..0x27B6`) после записи `[0x069E]` прибавляет к указателю **`{proc['alloc_26f8_fs_stride']}`** (451 байт) перед записью следующего буфера `[0x1926]`. "
        "Сама `285E` заканчивает запись на `FS:[0x1BF]..FS:[0x1C2]` (451-й байт включительно) и байт `0x1C3` не трогает, поэтому соседний буфер `[0x1926]` в оригинале не повреждается.",
        "",
        "## 3. Модель GDT/LDT в Unicorn и ограничения селекторов",
        "",
        "- **Почему выбрана реальная LDT (`TI=1`, `RPL=3`, `DPL=3`):** по спецификации DPMI 0.9 вызов `INT 31h AX=0000h` выделяет дескрипторы именно в **LDT** (`TI=1`, бит 2 = 1). "
        "В 32-битном защищённом режиме DOS/4GW прикладной код работает на кольце 3, поэтому хост выдаёт селекторы вида `(index << 3) | 4 | 3` (`0x000F`, `0x0017`, `0x001F`, …) и дескрипторы с `DPL=3`, `P=1`, `S=1`, data R/W (`access=0xF2`), `B=1, G=0` (`gran=0x40`).",
        "- **Настройка Unicorn:** заданы реальные таблицы `GDTR` (`0x00100000`, предел `0x0FFF`: плоские `CS=0x0008`, `DS/ES/SS/GS=0x0010`, системный дескриптор LDT `0x0018` с `access=0x82`) и `LDTR` (`0x0018`, база `0x00101000`, предел `0x0FFF`). "
        "В Unicorn CPU стартует с `CPL=0`; при выполнении настоящего `MOV FS, EBX` (`8E E3`) проверяется `max(CPL, RPL) <= DPL` (`max(0, 3) <= 3` — проходит; контрольный прогон с `DPL=0, RPL=3` вызывает аппаратное исключение `#GP`), CPU загружает базу сегмента напрямую из 8-байтной записи LDT и выставляет аппаратный бит `Accessed` (`access: 0xF2 → 0xF3`, 1 запись в LDT в `success_a`/`success_b`, 0 записей и прежний `0xF2` при отказах `fail_dpmi_0007`/`fail_dpmi_0008`).",
        "- **Ограничения допустимых селекторов:**",
        "  - `TI = 1` (бит 2 = 1) — селектор должен ссылаться на LDT;",
        "  - `index >= 1` и `index * 8 + 7 <= LDT_LIMIT` (нулевой индекс LDT оставлен зарезервированным, чтобы селектор никогда не пересекался с нулевым селектором);",
        "  - `P = 1`, `S = 1`, записываемый сегмент данных (`type` = `0010b`/`0011b`), `DPL >= max(CPL, RPL)`;",
        "  - прежний `FS` до вызова `285E` указывает на отдельный валидный LDT-дескриптор (`0x001F` / `0x0027`) с собственной контрольной страницей, что позволяет доказать неизменность `FS` при отказах DPMI.",
        "- **Известное ограничение движка Unicorn 2.1.4 (QEMU TCG):** в 32-битном режиме Unicorn корректно загружает **базу** сегмента из GDT/LDT при `MOV FS, EBX`, но **не генерирует `#GP` при обращении за байтовый предел сегмента** (`> 0x01C3`). "
        "Поэтому соблюдение предела `0x01C3` проверяется тремя независимыми способами: (1) входными регистрами `CX:DX` вызова DPMI `0008h`, (2) фактическими 8 байтами дескриптора в памяти LDT, (3) 64-байтными контрольными зонами до `FS_BASE` и после `FS_BASE + 0x1C4` плюс неизменным байтом `0x1C3`.",
        "",
        "## 4. Загрузочные поправки LE (`LE:1` / `LE:2` / `LE:3`) и правило нормализации",
        "",
        f"В диапазоне `LE:1 {proc['proc_start']}..{proc['proc_end_exclusive']}` таблица поправок LE содержит **{sum(proc['fixup_counts'].values())}** записей:",
        f"- **`LE:1`:** {proc['fixup_counts']['LE:1']} поправок — адреса процедур/служб кода, записываемые в 105 слотов `FS`.",
        f"- **`LE:2`:** {proc['fixup_counts']['LE:2']} поправки (**важная находка** — два слота `FS` содержат указатели на данные в `DS/LE:2`, а не в `LE:1`!):",
    ]

    for fx in proc["non_le1_fixups"]:
        lines.append(f"  - сайт `LE:1:{fx['site']}` → `{fx['target']}` — {fx['role']};")

    lines.extend([
        f"- **`LE:3`:** {proc['fixup_counts']['LE:3']} поправок (в `285E..2CDA` обращений и поправок `LE:3` нет).",
        "",
        "**Правило нормализации области `FS` (`0x000..0x1C3`, 452 байта):**",
        f"- Из {norm['le1_slot_count']} слотов с поправкой `LE:1` вычитается `le1_base` (по модулю 2³²).",
        f"- Из 2 слотов с поправкой `LE:2` (`{'`, `'.join(norm['le2_slots'])}`) вычитается `le2_base` (по модулю 2³²).",
        f"- Все остальные **{norm['unmodified_byte_count_in_fs_region']} незаписанных байта** внутри `0x000..0x1C3`, "
        f"а также **{norm['guard_bytes_each_side']} контрольных байт до `FS_BASE`** и **{norm['guard_bytes_each_side']} контрольных байт после `FS_BASE + 0x1C4`** сравниваются **без изменений**.",
        "",
        "## 5. Результаты прогонов Unicorn (успех, отказы DPMI и намеренные поломки)",
        "",
        "### 5.1. Пять базовых сценариев",
        "",
        "| Сценарий | База `FS` (`[0x69E]`) | Селектор `FS` (до → после) | `EAX` / `CF` | Вызовов DPMI | Дескрипторов в LDT после | Изменено байт `FS` | `pre`/`post`/`init` стражи | Raw `FS` SHA-256 (префикс) | Norm `FS` SHA-256 (префикс) |",
        "|---|---|---|---|---:|---:|---:|---|---|---|",
    ])

    for s in audit["scenarios"]:
        guards_ok = (
            "OK"
            if (
                s["memory"]["pre_guard_unchanged"]
                and s["memory"]["post_guard_unchanged"]
                and s["memory"]["initial_fs_page_unchanged"]
            )
            else "FAIL"
        )
        raw_h = s["memory"]["hashes"]["fs_region_raw_sha256"][:16]
        norm_h = s["memory"]["hashes"]["fs_region_normalized_sha256"]
        norm_str = f"`{norm_h[:16]}`" if norm_h else "—"
        lines.append(
            f"| `{s['name']}` | `{s['params']['fs_base_slot_69e']}` | "
            f"`{s['params']['initial_fs_selector']}` → `{s['final_state']['fs']}` | "
            f"`{s['final_state']['eax']}` / `{s['final_state']['cf']}` | "
            f"{len(s['dpmi_calls'])} | {len(s['host_descriptors_after'])} | "
            f"{s['memory']['modified_byte_count']} | {guards_ok} | `{raw_h}` | {norm_str} |"
        )

    lines.extend([
        "",
        f"- **Сверка релокации (`success_a` vs `success_b`):** сырые SHA-256 области `FS` различаются "
        f"(`{sa['memory']['hashes']['fs_region_raw_sha256'][:16]}…` ≠ `{sb['memory']['hashes']['fs_region_raw_sha256'][:16]}…`), "
        f"а нормализованные совпадают побайтово (`{sa['memory']['hashes']['fs_region_normalized_sha256']}`). "
        f"В `success_b` невыровненная база `0x04123400` дополнительно подтверждает корректность разбиения `CX=0x0412`, `DX=0x3400` в DPMI `0007h`.",
        f"- **Сверка частичных последствий отказов:** "
        f"`fail_dpmi_0000` оставляет 0 дескрипторов; "
        f"`fail_dpmi_0007` оставляет `{f7['host_descriptors_after'][0]['selector']}` (`base={f7['host_descriptors_after'][0]['base']}`, `limit={f7['host_descriptors_after'][0]['limit']}`); "
        f"`fail_dpmi_0008` оставляет `{f8['host_descriptors_after'][0]['selector']}` (`base={f8['host_descriptors_after'][0]['base']}`, `limit={f8['host_descriptors_after'][0]['limit']}`). "
        f"Во всех трёх отказах `FS` остаётся `{f0['final_state']['fs']}`, `EAX=0x00000006`, `CF=1`, `modified_byte_count=0`.",
        "",
        "### 5.2. Намеренные поломки (все завершаются штатным `RET`)",
        "",
        "| Поломка | Мутация | `RET` | `EAX` / `CF` | Наблюдаемое расхождение |",
        "|---|---|---|---|---|",
    ])

    for sab in audit["sabotage_checks"]:
        lines.append(
            f"| `{sab['name']}` | {sab['mutation']} | {'OK' if sab['reached_ret'] else 'FAIL'} | "
            f"`{sab['final_eax']}` / `{sab['final_cf']}` | {sab['observable_diff']} |"
        )

    lines.extend([
        "",
        "### 5.3. Незаписанные промежутки внутри `FS 0x000..0x1C3` (24 байта, сохранены полностью)",
        "",
        "| Диапазон `FS` | Байт | Примечание |",
        "|---|---:|---|",
    ])

    for gap in audit["unwritten_gaps"]:
        lines.append(f"| `{gap['range']}` | {gap['length']} | {gap['note']} |")

    lines.extend([
        "",
        "## 6. Полная таблица записей `FS` (`смещение FS → цель LE:1 / LE:2`, 107 слотов)",
        "",
        "Таблица отсортирована по смещению `FS` (все 107 записей не пересекаются, занимают ровно **428 байт** в `0x00C..0x1C2`).",
        "",
        "| `FS` смещение | Объект | Цель | Инструкция `LE:1` | Сайт поправки | Порядок записи | Примечание |",
        "|---|---|---|---|---|---:|---|",
    ])

    for row in audit["service_table"]:
        lines.append(
            f"| `{row['fs_offset']}` | `{row['target_obj']}` | `{row['target_offset']}` | "
            f"`{row['insn_offset']}` | `{row['fixup_site']}` | {row['write_order']} | {row['note']} |"
        )

    lines.extend([
        "",
        "## 7. Сопоставление с C# (`X86State.Seg`, `SegBase[4]`) и предложение для C101 (Codex)",
        "",
        "### 7.1. Текущее состояние C#-перевода и загрузчика C101",
        "",
        "- [OriginalBlockH285E.cs](../scripts/OriginalBlockH285E.cs) (`F285E`, строки 18–151) уже точно переводит все 129 инструкций `285E..2CDA`, включая три вызова `s.W.Int(0x31, s)` (`0000h`, `0007h`, `0008h`) и 107 записей `s.M.Write32(unchecked(s.SegBase[4] + slot), imm)`.",
        "- **Ключевой разрыв №1 (`MOV FS, EBX` не обновляет `SegBase[4]`):** в `OriginalBlockH285E.cs:40` транслятор записал `s.Seg[4] = (s.G32(3)) & 0xffffu;`. "
        "Поскольку `X86State.Seg` и `X86State.SegBase` в [X86Runtime.cs](../scripts/X86Runtime.cs) — два независимых массива `uint[6]`, запись селектора в `s.Seg[4]` **не обновляет `s.SegBase[4]`**. "
        "Если `F285E` вызвать при `s.SegBase[4] == 0` (или старой базе), все 107 записей пойдут по старому `SegBase[4]` вместо базы `[LE:2:0x069E]`!",
        "- **Ключевой разрыв №2 (отсутствие DPMI `0000`/`0007`/`0008` в `Bridge`):** в [OriginalScenarioObjects.cs](../scripts/OriginalScenarioObjects.cs) `Bridge.Int(0x31, s)` сейчас реализует только DPMI `0501h` (выделение) и `0600h` (блокировка). Вызов `0000h`/`0007h`/`0008h` бросит `InvalidOperationException`.",
        "- **Ключевой разрыв №3 (момент обновления `SegBase[4]` при частичном отказе):** нельзя обновлять `s.SegBase[4]` прямо внутри обработчика DPMI `0007h`, потому что при последующем отказе `0008h` процедура `F285E` выходит до `MOV FS, EBX`, и прежние `FS` и `SegBase[4]` обязаны сохраниться.",
        "- **Соглашение указателей (`LE:1` vs `LE:2`):** `OriginalBlockH285E.cs` записывает в `FS` нерелоцированные смещения относительно начала объекта: 105 смещений `LE:1` и **2 смещения `LE:2`** (`FS:[0x00C] = 0x1C8E`, `FS:[0x135] = 0x1969`). "
        "В модели C101 (`OriginalScenarioLoad.cs`) `LE:2` лежит по смещению `0` массива `ds` (и адреса `0x069E`, `0x1969`, `0x1C8E`, `fsBase = 0x3F00000` не перенаправляются функцией `Map` в `l3Base`), поэтому оба указателя `LE:2` в `FS` сразу валидны как плоские адреса `ds`, а 105 значений `LE:1` — канонические адреса для `Bridge.Call(target, s)`.",
        "",
        "### 7.2. Минимальный способ подключения для Codex",
        "",
        "1. **Рекомендуемый чистый вариант (минимальное расширение `X86Runtime.cs` + `OriginalScenarioObjects.cs`):**",
        "   - Добавить в `OriginalScenarioObjects.Bridge` (или общий DPMI-хост C101) небольшую таблицу дескрипторов `Dictionary<uint, (uint Base, uint Limit)>` для `INT 31h`: `0000h` (выдавать LDT-селектор `(idx << 3) | 4 | 3`, например от `0x000F`), `0007h` (сохранить `Base = (CX << 16) | DX`), `0008h` (сохранить `Limit = (CX << 16) | DX`), с возможностью проброса отказа хоста (для тестов отказов, аналогично `IScenarioMemoryLock`).",
        "   - Добавить опциональный интерфейс `IX86SegmentWorld` (или метод `X86State.SetSeg(int seg, uint selector)` с обращением к `s.W as IX86SegmentWorld`) и заменить в `OriginalBlockH285E.cs:40` (и в `tools/xlate_x86.py` для `MOV seg, r/m`) `s.Seg[4] = ...` на `s.SetSeg(4, s.G32(3) & 0xffffu);`. "
        "Тогда `SegBase[4]` обновляется **ровно на инструкции `MOV FS, EBX`** (проверяя `ds.AsSpan(base, limit + 1)`), прежний `FS`/`SegBase[4]` гарантированно сохраняется при любом отказе `0000h`/`0007h`/`0008h`, а существующие тесты `BlockPortChecks` (где `s.W` не реализует `IX86SegmentWorld`) не затрагиваются.",
        "   - В [OriginalScenarioLoad.cs](../scripts/OriginalScenarioLoad.cs) перед `2D9E`/`FC63` (или отдельным шагом инициализации перед циклом загрузки) записать линейную базу `fsBase` в `ds[0x069E..0x06A1]`, вызвать `OriginalBlockH285E.F285E` (проверив `Error == 0 && !Carry`), и убрать ручное предварительное присваивание `s.SegBase[4] = fsBase` там, где его должна устанавливать `F285E`.",
        "2. **Ограничения и открытые допущения для C101:**",
        "   - `F285E` **не инициализирует** 24 незаписанных байта `FS` (включая `FS:[0x10]` — тик и `FS:[0x13D]` — ворота скорости): буфер `[0x069E]` должен быть подготовлен вызывающим кодом (в оригинале `26F8` выделяет блок, а игровые циклы сами обновляют `FS:[0x10]`/`FS:[0x13D]`).",
        "   - Код ошибки `6` при отказе DPMI требует, чтобы вызывающий код C101 трактовал `(Error=6, Carry=true)` как отказ `INT 31h` (а не как DOS-код файла).",
        "   - В `OriginalScenarioLoad.cs:23` резервируется `0x1000` байт от `fsBase`, что безопасно покрывает и предел `0x01C3` (452 байта), и отступ `0x1C3` из `26F8`.",
        "   - Если в дальнейшем C101 подключит вызовы служб через таблицу `FS` (из WRK-скриптов или `LE:1`), важно помнить: из 107 слотов `FS` вызывать как процедуры `LE:1` можно только **105**, а `FS:[0x00C]` (`LE:2:0x1C8E`) и `FS:[0x135]` (`LE:2:0x1969`) — это **указатели данных в `DS`**, а не функции.",
        "   - Недостающие службы для полного жизненного цикла `FS` за рамками `285E`: выделение блока памяти в `26F8` (установка `[0x069E]` и соседних буферов `[0x1926]`/`[0x192A]`/`[0x686]`/`[0x64C]`) и освобождение при завершении в `27E9` (если понадобится полный старт/выход).",
        "",
        "## 8. Команды воспроизведения",
        "",
        "```sh",
        "python3 tools/fs_initialization_audit.py --game \"$NORTHWIND_GAME\" --write-fixture --write-doc",
        "NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 -m unittest tests/test_fs_initialization_audit.py -v",
        "```",
        "",
    ])

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True, help="Directory containing original NORWIND.EXE")
    parser.add_argument(
        "--fixture",
        type=Path,
        default=DEFAULT_FIXTURE,
        help="Path to JSON fixture (default: tests/fixtures/fs-initialization-audit.json)",
    )
    parser.add_argument(
        "--doc",
        type=Path,
        default=DEFAULT_DOC,
        help="Path to Markdown report (default: docs/fs-initialization-audit.md)",
    )
    parser.add_argument("--write-fixture", action="store_true", help="Write JSON fixture to --fixture")
    parser.add_argument("--write-doc", action="store_true", help="Write Markdown report to --doc")
    parser.add_argument("--check", action="store_true", help="Verify --fixture and --doc match byte-for-byte")
    args = parser.parse_args()

    audit = run_audit(args.game)
    fixture_text = json.dumps(audit, ensure_ascii=False, indent=2) + "\n"
    doc_text = render_markdown(audit)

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

    if args.write_fixture:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(fixture_text, encoding="utf-8")
    if args.write_doc:
        args.doc.parent.mkdir(parents=True, exist_ok=True)
        args.doc.write_text(doc_text, encoding="utf-8")

    if not args.write_fixture and not args.write_doc:
        print(
            f"Verified LE:1 285E..2CDA: {len(audit['service_table'])} FS slots "
            f"(105 LE:1 + 2 LE:2), {len(audit['scenarios'])} Unicorn scenarios, "
            f"{len(audit['sabotage_checks'])} sabotage mutations OK."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
