#!/usr/bin/env python3
"""G23 (C95): Audit the 3-byte AI oracle divergence (+353h, +354h, +359h) and
adjacent register-leftover bytes (+355h/+356h) in LE:1 1EB05..1EB19 / 227C7..22E45 / 23C11..23DC1.

Usage:
    python3 tools/ai_divergence_audit.py --game "$NORTHWIND_GAME" --write
    python3 tools/ai_divergence_audit.py --game "$NORTHWIND_GAME" --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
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
    UC_X86_REG_EBP,
    UC_X86_REG_EIP,
    UC_X86_REG_ESP,
)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from forestry_source import source_constants  # noqa: E402
from verify_campaign_marks import BASE, STOP, machine  # noqa: E402

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "ai-divergence-audit.json"
DOC_PATH = ROOT / "docs" / "ai-divergence-audit.md"

AI_ADDR = 0x72000
POOL_ADDR = 0x60000
ME_ADDR = 0x0A6F

# Verified LE:1 addresses of 1EB05..1EB19 writer and 227C7..22E45 (+34F dispatcher) field accesses
EXPECTED_BYTES = {
    0x1EB0D: bytes.fromhex("884f04"),          # mov byte ptr [edi + 4], cl
    0x1EB10: bytes.fromhex("886f05"),          # mov byte ptr [edi + 5], ch
    0x1EB13: bytes.fromhex("885706"),          # mov byte ptr [edi + 6], dl
    0x1EB16: bytes.fromhex("887707"),          # mov byte ptr [edi + 7], dh
    0x1EB19: bytes.fromhex("896f08"),          # mov dword ptr [edi + 8], ebp
    0x2323E: bytes.fromhex("8b0d2ded0000"),    # mov ecx, dword ptr [0xed2d]
    0x23CF2: bytes.fromhex("668b6f09"),        # mov bp, word ptr [edi + 9]
    0x23D03: bytes.fromhex("e854aeffff"),      # call 0x1eb5c
    0x23D24: bytes.fromhex("8beb"),            # mov ebp, ebx
    0x23D63: bytes.fromhex("fec9"),            # dec cl
    0x23D67: bytes.fromhex("fec2"),            # inc dl
    0x22A33: bytes.fromhex("884f04"),          # Mode 5->3 Convert: mov byte ptr [edi + 4], cl
    0x22A36: bytes.fromhex("886f05"),          # Mode 5->3 Convert: mov byte ptr [edi + 5], ch
    0x22B10: bytes.fromhex("884f04"),          # Mode 5->4 Fallback: mov byte ptr [edi + 4], cl
    0x22B13: bytes.fromhex("886f05"),          # Mode 5->4 Fallback: mov byte ptr [edi + 5], ch
    0x22B16: bytes.fromhex("885706"),          # Mode 5->4 Fallback: mov byte ptr [edi + 6], dl
    0x22B19: bytes.fromhex("887707"),          # Mode 5->4 Fallback: mov byte ptr [edi + 7], dh
    0x2293D: bytes.fromhex("8a4704"),          # Mode 3 linear cost: mov al, byte ptr [edi + 4]
    0x22940: bytes.fromhex("2a4706"),          # Mode 3 linear cost: sub al, byte ptr [edi + 6]
    0x22947: bytes.fromhex("8a6705"),          # Mode 3 linear cost: mov ah, byte ptr [edi + 5]
    0x2294A: bytes.fromhex("2a6707"),          # Mode 3 linear cost: sub ah, byte ptr [edi + 7]
    0x229C3: bytes.fromhex("8a4f04"),          # Mode 3 Build: mov cl, byte ptr [edi + 4]
    0x229C6: bytes.fromhex("8a6f05"),          # Mode 3 Build: mov ch, byte ptr [edi + 5]
    0x229C9: bytes.fromhex("8a5706"),          # Mode 3 Build: mov dl, byte ptr [edi + 6]
    0x229CC: bytes.fromhex("8a7707"),          # Mode 3 Build: mov dh, byte ptr [edi + 7]
    0x229CF: bytes.fromhex("e8ae050000"),      # Mode 3 Build: call 0x22f82
}

# Static inventory of every mode in LE:1 227C7..22E45 (+34F dispatcher) and which +4..+B bytes it reads/writes
DISPATCHER_MODE_AUDIT = [
    {
        "mode": 1,
        "le1_range": "2281B..228B6",
        "reads_4_5": False,
        "reads_6_7": True,
        "reads_8_9": True,
        "reads_a_b": True,
        "writes_4_5": False,
        "writes_6_7": False,
        "notes": "Reads +6 (class mask/val at 22838/2283E) and full dword +8..+B (strength budget sub at 228AD).",
    },
    {
        "mode": 2,
        "le1_range": "228BB..228F6",
        "reads_4_5": True,
        "reads_6_7": False,
        "reads_8_9": True,
        "reads_a_b": True,
        "writes_4_5": False,
        "writes_6_7": False,
        "notes": "Reads +4 (template at 228CD/228E5), +5 (army at 228D0), and full dword +8..+B (dec at 228ED).",
    },
    {
        "mode": 3,
        "le1_range": "228FB..229D4",
        "reads_4_5": True,
        "reads_6_7": True,
        "reads_8_9": True,
        "reads_a_b": False,
        "writes_4_5": False,
        "writes_6_7": False,
        "notes": "Reads +8/+9 (2291E/22921/229AD/229B0/229C0), +4/+5/+6/+7 in linear cost (2293D..2294A if DAT[40]&80h) and unconditionally in Build 22F82 (229C3..229CC). Never reads +A/+B.",
    },
    {
        "mode": 4,
        "le1_range": "229D9..22A45",
        "reads_4_5": True,
        "reads_6_7": True,
        "reads_8_9": True,
        "reads_a_b": False,
        "writes_4_5": True,
        "writes_6_7": False,
        "notes": "Reads +4..+7 (rect via 229F8/229FB, only dl/dh used from 229FB) and +8/+9 (22A18/22A1B); Convert 22A2B overwrites +4/+5 and switches to mode 3. Never reads +A/+B.",
    },
    {
        "mode": 5,
        "le1_range": "22A4A..22B2A",
        "reads_4_5": False,
        "reads_6_7": False,
        "reads_8_9": True,
        "reads_a_b": False,
        "writes_4_5": True,
        "writes_6_7": "path_5b_only",
        "notes": "Reads ONLY +8/+9 (22AE2/22AE5). Path 5A (22A2B->mode 3) overwrites +4/+5 ONLY (preserving +6/+7 leftovers into mode 3!). Path 5B (22AFA->mode 4) overwrites +4..+7. Timeout (22A67) sets [edi]=0xFF. Never reads +4/+5/+A/+B.",
    },
    {
        "mode": 6,
        "le1_range": "22B2F..22B4E",
        "reads_4_5": False,
        "reads_6_7": False,
        "reads_8_9": False,
        "reads_a_b": False,
        "writes_4_5": False,
        "writes_6_7": False,
        "notes": "Ignores +4..+B; inserts mode 7 with ebp=0, cl=[esi+61], ch=[esi+62] and frees slot.",
    },
    {
        "mode": 7,
        "le1_range": "22B53..22BD6",
        "reads_4_5": True,
        "reads_6_7": False,
        "reads_8_9": True,
        "reads_a_b": True,
        "writes_4_5": False,
        "writes_6_7": False,
        "notes": "Reads full dword +8..+B (fortification index at 22B71) and +4/+5 (anchor at 22B9F/22BA4).",
    },
    {
        "mode": 8,
        "le1_range": "22BDB..22C40",
        "reads_4_5": False,
        "reads_6_7": False,
        "reads_8_9": True,
        "reads_a_b": False,
        "writes_4_5": True,
        "writes_6_7": False,
        "notes": "Reads ONLY +8/+9 (22C2D/22C30); Convert 22A2B overwrites +4/+5 ONLY (preserving +6/+7) and enters mode 3.",
    },
    {
        "mode": 9,
        "le1_range": "22C45..22C48",
        "reads_4_5": False,
        "reads_6_7": False,
        "reads_8_9": False,
        "reads_a_b": False,
        "writes_4_5": False,
        "writes_6_7": False,
        "notes": "Empty stub (jne 22C4A falls directly through to mode 10 check -> freed at 22E18).",
    },
    {
        "mode": 10,
        "le1_range": "22C4A..22E16",
        "reads_4_5": True,
        "reads_6_7": True,
        "reads_8_9": False,
        "reads_a_b": False,
        "writes_4_5": True,
        "writes_6_7": True,
        "notes": "Reads +4..+7 (search rect), overwrites +4..+7 and +8/+9 (22DDC..22E10), switches to mode 3. Never reads +A/+B.",
    },
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_le1_instructions(cpu) -> dict[str, str]:
    verified = {}
    for off, expected in EXPECTED_BYTES.items():
        actual = bytes(cpu.mem_read(BASE + off, len(expected)))
        if actual != expected:
            raise AssertionError(
                f"LE:1 byte mismatch at 0x{off:05X}: expected {expected.hex()}, got {actual.hex()}"
            )
        verified[f"0x{off:05X}"] = actual.hex()
    return verified


def trace_baseline_turn1(game: Path) -> dict[str, Any]:
    """Reproduce Turn 1 of tools/make_ai_oracle.py and capture exact origins of CL, CH, DL, DH, EBP."""
    cpu = machine(game)
    w = cpu.mem_write

    def put(p: int, *values: int) -> None:
        w(p, struct.pack(f"<{len(values)}I", *values))

    put(0x6BA, AI_ADDR)
    put(0x6AA, POOL_ADDR)
    put(0x6CE + 2 * 86, 0x52000)
    put(0x18DA, 0x30000, 32, 32)
    w(0x30000, bytes(range(256)) * 4)
    w(0x52000, (game / "ARMY__02.DAT").read_bytes()[2 : 2 + 171 * 11])
    w(0x6C6, bytes([2, 0, 1]))
    w(0x1C4E, bytes([1]))
    w(AI_ADDR, bytes([1]))
    w(AI_ADDR + 0x1A34, bytes([1]))
    w(ME_ADDR + 0xB9, bytes([4]))
    put(ME_ADDR + 24, 301, 100, 73, 8)
    put(0x97A + 14, 64)
    put(0x97A + 9, 128)
    put(ME_ADDR + 14, 128)
    put(ME_ADDR + 9, 320)
    for j, kind in enumerate((0, 2, 10, 10)):
        p = POOL_ADDR + 64 + j * 64
        w(p, bytes([2, 0, 0, int(j > 0)]))
        put(p + 4, 80 + 32 * j, 144)
        w(p + 14, bytes([kind, 2]))
        put(p + 16, 64)
        w(p + 25, bytes([110 if j == 1 else 5]))
    tree = bytearray(53)
    for offset, ident in [(0, 3), (18, 7)]:
        tree[offset : offset + 2] = bytes([1, ident])
        tree[offset + 15 : offset + 18] = bytes([1, 2, 9])
    tree[36:39] = bytes([2, 9, 2])
    tree[52] = 255
    put(0x6DF + 2 * 86 + 4, 0x40000)
    w(0x40000, bytes(tree))
    for j in range(20):
        for table in (0x34F, 0x83B):
            w(AI_ADDR + table + 21 * j, bytes([255]))
    rng = bytes(source_constants(game)["random_values"])
    w(0x297E, rng)
    w(0x19EB, bytes([250]))
    w(AI_ADDR + 0x1A14, bytes([1]))
    w(AI_ADDR + 0x83B, bytes([2]))
    w(AI_ADDR + 0x843, bytes([2, 9, 2]))

    last_writers: dict[str, dict[str, Any]] = {}
    prev_regs = {"cl": None, "ch": None, "dl": None, "dh": None, "ebp_hi": None}
    prev_pc = [None]
    snap_1eb05: dict[str, int] = {}

    def hook(uc, pc, _size, _ud):
        off = pc - BASE
        ecx = uc.reg_read(UC_X86_REG_ECX)
        edx = uc.reg_read(UC_X86_REG_EDX)
        ebp = uc.reg_read(UC_X86_REG_EBP)
        cur = {
            "cl": ecx & 0xFF,
            "ch": (ecx >> 8) & 0xFF,
            "dl": edx & 0xFF,
            "dh": (edx >> 8) & 0xFF,
            "ebp_hi": (ebp >> 16) & 0xFFFF,
        }
        if prev_pc[0] is not None:
            for k, v in cur.items():
                if v != prev_regs[k]:
                    last_writers[k] = {"writer_le1": f"0x{prev_pc[0]:05X}", "value": v}
                    prev_regs[k] = v
        else:
            for k, v in cur.items():
                prev_regs[k] = v
        if off == 0x1EB05:
            snap_1eb05.update(
                eax=uc.reg_read(UC_X86_REG_EAX),
                ebx=uc.reg_read(UC_X86_REG_EBX),
                ecx=ecx,
                edx=edx,
                ebp=ebp,
                edi=uc.reg_read(UC_X86_REG_EDI),
                origins={k: dict(v) for k, v in last_writers.items()},
            )
        prev_pc[0] = off

    cpu.hook_add(UC_HOOK_CODE, hook, begin=BASE, end=BASE + 0x30000)
    put(0x80000, STOP)
    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
    cpu.emu_start(BASE + 0x1E7EA, STOP, count=200000)
    assert cpu.reg_read(UC_X86_REG_EIP) == STOP
    assert cpu.reg_read(UC_X86_REG_ESP) == 0x80004
    rec = bytes(cpu.mem_read(AI_ADDR + 0x34F, 21))
    return {
        "record_hex": rec.hex(),
        "diverging_bytes": {
            "0x353_rec+4_cl": {"exe": rec[4], "csharp": 0, "origin": snap_1eb05["origins"]["cl"]},
            "0x354_rec+5_ch": {"exe": rec[5], "csharp": 0, "origin": snap_1eb05["origins"]["ch"]},
            "0x359_rec+A_ebp_hi_lo": {
                "exe": rec[10],
                "csharp": 0,
                "origin": snap_1eb05["origins"]["ebp_hi"],
            },
        },
        "adjacent_leftover_bytes": {
            "0x355_rec+6_dl": {"exe": rec[6], "csharp": 0, "origin": snap_1eb05["origins"].get("dl")},
            "0x356_rec+7_dh": {"exe": rec[7], "csharp": 0, "origin": snap_1eb05["origins"].get("dh")},
            "0x35A_rec+B_ebp_hi_hi": {"exe": rec[11], "csharp": 0},
        },
        "regs_at_1EB05": {
            k: f"0x{snap_1eb05[k]:08X}" for k in ("eax", "ebx", "ecx", "edx", "ebp", "edi")
        },
    }


def run_mode5_lifecycle(
    game: Path,
    *,
    tmpl: int,
    producer_tmpl: int,
    child_index: int = 0,
    direct_mode1: bool = False,
    nearby_building: bool = True,
    gold: int = 400,
    wood: int = 400,
    ore: int = 800,
    pop: int = 10,
    rng_start: int = 10,
    override_bytes: dict[int, int] | None = None,
    patch_le1: dict[int, bytes] | None = None,
    turn_init: int = 0,
    ai53: int = 0,
) -> dict[str, Any]:
    """Run Turn 1 (23C11 inserts Mode 5 into +34F) and Turn 2 (227C7 executes Mode 5 -> Mode 3/4)."""
    cpu = machine(game)
    w = cpu.mem_write
    if patch_le1:
        for off, code in patch_le1.items():
            w(BASE + off, code)

    def put(p: int, *values: int) -> None:
        w(p, struct.pack(f"<{len(values)}I", *values))

    dat2 = (game / "ARMY__02.DAT").read_bytes()
    wrk2 = (game / "ARMY__02.WRK").read_bytes()
    sz = struct.unpack_from("<H", dat2, 0)[0]
    n_tmpl = sz // 171

    put(0x6BA, AI_ADDR)
    put(0x6AA, POOL_ADDR)
    w(0x52000, dat2[2 : 2 + sz])
    w(0x90000, wrk2)
    slot2 = 0x6CA + 2 * 86
    put(slot2 + 4, 0x52000)
    put(slot2 + 9, 0x90000)
    w(0x71F + 2 * 86, bytes([n_tmpl]))

    # 32x32 flat map with terrain class accepted by tmpl
    put(0x18DA, 0x30000, 32, 32)
    w(0x30000, bytes(32 * 32))
    put(0x18EE, 0x31000)
    w(0x31000, bytes(32 * 32 * 4))
    put(0x18FE, 0x33000)
    rec_t = dat2[2 + tmpl * 171 : 2 + (tmpl + 1) * 171]
    allowed_cls = next(c for c in range(8) if rec_t[0x58 + c] != 0)
    w(0x33000, bytes([allowed_cls, 0, 0, 0, 0, 0, 0, 0]))
    put(0x18CE, 0x34000, 0x35000, 0x36000)
    w(0x34000, bytes(32 * 32 * 4))
    w(0x35000, bytes(32 * 32 * 4))
    w(0x36000, bytes(32 * 32 * 4))

    w(0x6C6, bytes([2, 0, 1]))
    w(0x1C4E, bytes([1]))
    w(ME_ADDR, bytes([2]))
    w(ME_ADDR + 0xB9, bytes([0]))
    put(ME_ADDR + 24, gold, wood, ore, pop)

    w(AI_ADDR, bytes([1]))
    put(AI_ADDR + 1, turn_init)
    w(AI_ADDR + 0x53, bytes([ai53]))
    w(AI_ADDR + 0x1A15, bytes([1]))  # Enable 227C7 (OriginalAiOrders)
    w(AI_ADDR + 0x1A34, bytes([1]))  # Enable 23C11 (OriginalAiResearch)
    w(AI_ADDR + 0x61, bytes([10, 10]))

    put(0x97A + 14, 64)
    put(0x97A + 9, 128)
    objs = [(0, 0, 2, 2, 5)]
    if nearby_building:
        objs.append((1, 2, 10, 10, 120))
    objs.append((1, producer_tmpl, 12, 10, 120))
    put(ME_ADDR + 14, 128)
    put(ME_ADDR + 9, 64 * (len(objs) + 1))
    for idx, (own, kind, tx, ty, hp) in enumerate(objs):
        p = POOL_ADDR + 64 * (idx + 1)
        w(p, bytes([2, 0, 0, own]))
        put(p + 4, tx * 32, ty * 32)
        w(p + 14, bytes([kind, 4]))  # WorkFlags bit 2 set
        w(p + 0x14, bytes([1]))      # state 1 (ready)
        put(p + 16, 64)
        w(p + 25, bytes([hp]))

    # Tech tree at 0x40000
    n_ch = child_index + 1
    node0 = bytearray(16 + 2 * n_ch)
    node0[0] = 1
    node0[1] = tmpl
    node0[2] = 0
    node0[15] = n_ch
    for c in range(child_index):
        node0[16 + 2 * c] = 9
        node0[17 + 2 * c] = 99 + c
    node0[16 + 2 * child_index] = 2
    node0[17 + 2 * child_index] = 9
    node1 = bytearray(16)
    node1[0] = 2
    node1[1] = 9
    node1[2] = 1
    node1[15] = 0
    tree = bytes(node0) + bytes(node1) + b"\xff"
    put(0x6DF + 2 * 86 + 4, 0x40000)
    w(0x40000, tree)

    for j in range(20):
        for tbl in (0x1AB, 0x34F, 0x4F3, 0x697, 0x83B):
            w(AI_ADDR + tbl + 21 * j, bytes([255]))

    if direct_mode1:
        w(AI_ADDR + 0x83B, bytes([1]))
        w(AI_ADDR + 0x83B + 8, bytes([1, tmpl, 2]))
    else:
        w(AI_ADDR + 0x83B, bytes([2]))
        w(AI_ADDR + 0x83B + 8, bytes([2, 9, 2]))

    rng = bytes(source_constants(game)["random_values"])
    w(0x297E, rng)
    w(0x19EB, bytes([rng_start]))
    # Stub AF07 (building footprint placement check) to return ZF=1 (allowed)
    w(BASE + 0xAF07, b"\x31\xc0\xc3")

    # Turn 1: 23C11 inserts Mode 5 into +34F
    put(0x80000, STOP)
    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
    cpu.emu_start(BASE + 0x1E7EA, STOP, count=200000)
    assert cpu.reg_read(UC_X86_REG_EIP) == STOP
    rec_after_t1 = bytes(cpu.mem_read(AI_ADDR + 0x34F, 21))

    if override_bytes:
        for off, val in override_bytes.items():
            w(AI_ADDR + 0x34F + off, bytes([val]))

    rec_before_t2 = bytes(cpu.mem_read(AI_ADDR + 0x34F, 21))

    # Turn 2: 227C7 processes the +34F Mode 5 record
    put(0x80000, STOP)
    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
    cpu.emu_start(BASE + 0x1E7EA, STOP, count=200000)
    assert cpu.reg_read(UC_X86_REG_EIP) == STOP
    rec_after_t2 = bytes(cpu.mem_read(AI_ADDR + 0x34F, 21))
    rng_after_t2 = cpu.mem_read(0x19EB, 1)[0]

    objects_out = []
    for idx in range(len(objs)):
        b = bytes(cpu.mem_read(POOL_ADDR + 64 * (idx + 1), 64))
        objects_out.append(
            {
                "template": b[0x0E],
                "cmd": f"0x{b[0x14]:02X}",
                "build_template": b[0x22],
                "coords_29_2f": list(struct.unpack_from("<4H", b, 0x29)),
            }
        )
    return {
        "rec_after_t1": rec_after_t1.hex(),
        "rec_before_t2": rec_before_t2.hex(),
        "rec_after_t2": rec_after_t2.hex(),
        "order_completed": rec_after_t2[0] == 0xFF,
        "rng_index_after_t2": rng_after_t2,
        "objects": objects_out,
        "ai_block_sha256_excluding_dead_359": hashlib.sha256(
            bytes(cpu.mem_read(AI_ADDR, 0x359))
            + b"\x00"
            + bytes(cpu.mem_read(AI_ADDR + 0x35A, 0x1A35 - 0x35A))
        ).hexdigest(),
    }


def collect(game: Path) -> dict[str, Any]:
    cpu_check = machine(game)
    le1_verified = verify_le1_instructions(cpu_check)

    baseline = trace_baseline_turn1(game)

    # Scenario 1: Exact 3 diverging bytes (+4, +5, +A) on Path 5A (Mode 5 -> Mode 3)
    s1_exe = run_mode5_lifecycle(game, tmpl=7, producer_tmpl=15, child_index=0, nearby_building=True, gold=400, wood=400, ore=800)
    s1_cs = run_mode5_lifecycle(game, tmpl=7, producer_tmpl=15, child_index=0, nearby_building=True, gold=400, wood=400, ore=800, override_bytes={4: 0, 5: 0, 10: 0})
    assert s1_exe["objects"] == s1_cs["objects"]
    assert s1_exe["order_completed"] == s1_cs["order_completed"] is True
    assert s1_exe["ai_block_sha256_excluding_dead_359"] == s1_cs["ai_block_sha256_excluding_dead_359"]

    # Scenario 2: Exact 3 diverging bytes (+4, +5, +A) on Path 5B (Mode 5 -> Mode 4 -> Mode 3)
    # Note: without castle (nearby_building=False), producer_tmpl=10 (worker, not a building DAT[40]&0x68!=8) triggers Path 5B!
    s2_exe = run_mode5_lifecycle(game, tmpl=7, producer_tmpl=10, child_index=0, nearby_building=False, gold=400, wood=400, ore=800)
    s2_cs = run_mode5_lifecycle(game, tmpl=7, producer_tmpl=10, child_index=0, nearby_building=False, gold=400, wood=400, ore=800, override_bytes={4: 0, 5: 0, 10: 0})
    assert s2_exe["objects"] == s2_cs["objects"]
    assert s2_exe["ai_block_sha256_excluding_dead_359"] == s2_cs["ai_block_sha256_excluding_dead_359"]
    # Verify Mode 4 overwrote +4..+7 identically on both runs
    assert s2_exe["rec_after_t2"][8:16] == s2_cs["rec_after_t2"][8:16]

    # Scenario 3: Adjacent leftover +6 (DL=5 from child_index=5) on non-linear tmpl 3 (builder +2D differs!)
    s3_exe = run_mode5_lifecycle(game, tmpl=3, producer_tmpl=10, child_index=5, nearby_building=True, gold=500, wood=500, ore=1000)
    s3_cs = run_mode5_lifecycle(game, tmpl=3, producer_tmpl=10, child_index=5, nearby_building=True, gold=500, wood=500, ore=1000, override_bytes={4: 0, 5: 0, 6: 0, 7: 0, 10: 0})
    assert s3_exe["objects"][1]["cmd"] == "0x59" and s3_cs["objects"][1]["cmd"] == "0x59"
    assert s3_exe["objects"][1]["coords_29_2f"] == [480, 320, 160, 0]
    assert s3_cs["objects"][1]["coords_29_2f"] == [480, 320, 0, 0]

    # Scenario 4: Decision flip! Adjacent leftover +6 (DL=5 from child_index=5) on linear tmpl 7 (DAT[40]&80h)
    s4_exe = run_mode5_lifecycle(game, tmpl=7, producer_tmpl=15, child_index=5, nearby_building=True, gold=300, wood=300, ore=600)
    s4_cs = run_mode5_lifecycle(game, tmpl=7, producer_tmpl=15, child_index=5, nearby_building=True, gold=300, wood=300, ore=600, override_bytes={4: 0, 5: 0, 6: 0, 7: 0, 10: 0})
    assert s4_exe["order_completed"] is True and s4_exe["objects"][2]["cmd"] == "0x59"
    assert s4_cs["order_completed"] is False and s4_cs["objects"][2]["cmd"] == "0x01"

    # Scenario 5: Direct mode 1 in +83B (bypassing 23D0D) with lab branch (23C82..23C91) leaving DL=08, DH=02!
    s5_exe = run_mode5_lifecycle(
        game, tmpl=7, producer_tmpl=15, direct_mode1=True, nearby_building=True,
        gold=300, wood=300, ore=600, turn_init=0x7A, ai53=1,
    )
    s5_cs = run_mode5_lifecycle(
        game, tmpl=7, producer_tmpl=15, direct_mode1=True, nearby_building=True,
        gold=300, wood=300, ore=600, turn_init=0x7A, ai53=1,
        override_bytes={4: 0, 5: 0, 6: 0, 7: 0, 10: 0},
    )
    assert s5_exe["order_completed"] is True and s5_exe["objects"][2]["cmd"] == "0x59"
    assert s5_cs["order_completed"] is False and s5_cs["objects"][2]["cmd"] == "0x01"

    # Linear building templates in ARMY__00..05.DAT (DAT[0x40] & 0x80)
    linear_templates: dict[str, list[dict[str, Any]]] = {}
    for i in range(6):
        dat = (game / f"ARMY__0{i}.DAT").read_bytes()
        n = struct.unpack_from("<H", dat, 0)[0] // 171
        entries = []
        for t in range(n):
            rec = dat[2 + t * 171 : 2 + (t + 1) * 171]
            flags = struct.unpack_from("<I", rec, 0x40)[0]
            if flags & 0x80:
                entries.append(
                    {
                        "template": t,
                        "flags_40": f"0x{flags:X}",
                        "size": [rec[3], rec[4]],
                        "costs": list(struct.unpack_from("<4I", rec, 0x7C)),
                    }
                )
        if entries:
            linear_templates[f"ARMY__0{i}.DAT"] = entries

    return {
        "format_version": 1,
        "task": "G23 (C95)",
        "source_sha256": {
            "NORWIND.EXE": sha256_file(game / "NORWIND.EXE"),
            "ARMY__02.DAT": sha256_file(game / "ARMY__02.DAT"),
            "ARMY__02.WRK": sha256_file(game / "ARMY__02.WRK"),
        },
        "le1_verified_instructions": le1_verified,
        "dispatcher_mode_audit": DISPATCHER_MODE_AUDIT,
        "linear_building_templates": linear_templates,
        "baseline_turn1_leftover_origin": baseline,
        "scenarios": {
            "three_bytes_path_5a_mode5_to_mode3": {
                "description": "Path 5A (nearby building -> Convert 22A2B -> Mode 3) on tmpl 7; toggles ONLY +4/+5/+A (FF,0A,04 vs 00,00,00).",
                "behavioral_divergence": False,
                "exe": s1_exe,
                "csharp_zeroed": s1_cs,
            },
            "three_bytes_path_5b_mode5_to_mode4_to_mode3": {
                "description": "Path 5B (no nearby building -> 22AFA overwrites +4..+7 -> Mode 4 -> Mode 3); toggles ONLY +4/+5/+A.",
                "behavioral_divergence": False,
                "exe": s2_exe,
                "csharp_zeroed": s2_cs,
            },
            "dl_leftover_nonlinear_builder_coords": {
                "description": "Adjacent leftover +6 (DL=5 from child_index=5) on non-linear tmpl 3 via Path 5A -> Mode 3 -> 22F82.",
                "behavioral_divergence": True,
                "divergence_summary": "Builder +2Dh (x1) = 160 px in EXE vs 0 px in C#.",
                "exe": s3_exe,
                "csharp_zeroed": s3_cs,
            },
            "dl_leftover_linear_decision_flip": {
                "description": "Adjacent leftover +6 (DL=5 from child_index=5) on linear tmpl 7 (DAT[40]&80h) with resources (300,300,600).",
                "behavioral_divergence": True,
                "divergence_summary": "EXE computes count=max(|17-5|,|10-0|)/2=6 (cost 300/300/600 -> BUILDS, cmd=0x59, order freed); C# computes count=max(17,10)/2=8 (cost 400/400/800 -> REFUSES, cmd=0x01, order stays Mode 3).",
                "exe": s4_exe,
                "csharp_zeroed": s4_cs,
            },
            "direct_mode1_edx_leftover_decision_flip": {
                "description": "Direct mode 1 request in +83B on lab-check turn (turn=0x7A, AI+53=1) leaves DL=8, DH=2 from 23C91 -> Mode 5 Path 5A -> Mode 3 decision flip on linear tmpl 7.",
                "behavioral_divergence": True,
                "divergence_summary": "EXE uses x1=8, y1=2 -> count=max(|17-8|,|10-2|)/2=4 (cost 200/200/400 -> BUILDS, cmd=0x59, coords=(544,320,256,64)); C# uses x1=0, y1=0 -> count=8 (cost 400/400/800 -> REFUSES).",
                "exe": s5_exe,
                "csharp_zeroed": s5_cs,
            },
        },
        "summary": {
            "three_reported_bytes_dead_on_all_gameplay_paths": True,
            "adjacent_dl_dh_bytes_can_alter_ai_decisions": True,
            "total_scenarios": 5,
            "scenarios_with_behavioral_divergence": 3,
        },
    }


def render_doc(data: dict[str, Any]) -> str:
    base = data["baseline_turn1_leftover_origin"]
    d = base["diverging_bytes"]
    s1 = data["scenarios"]["three_bytes_path_5a_mode5_to_mode3"]
    s2 = data["scenarios"]["three_bytes_path_5b_mode5_to_mode4_to_mode3"]
    s3 = data["scenarios"]["dl_leftover_nonlinear_builder_coords"]
    s4 = data["scenarios"]["dl_leftover_linear_decision_flip"]
    s5 = data["scenarios"]["direct_mode1_edx_leftover_decision_flip"]

    lines = [
        "# G23 (C95). Влияние расхождения трёх байтов оракула ИИ",
        "",
        "Источник: [ai-oracle.md](ai-oracle.md), инструмент [`tools/ai_divergence_audit.py`](../tools/ai_divergence_audit.py), фикстура [`tests/fixtures/ai-divergence-audit.json`](../tests/fixtures/ai-divergence-audit.json), тест [`tests/test_ai_divergence_audit.py`](../tests/test_ai_divergence_audit.py). Код ИИ (`scripts/OriginalAi*.cs`) не изменялся.",
        "",
        "## Главный вывод",
        "",
        "1. **Три конкретных расходящихся байта из [ai-oracle.md](ai-oracle.md) (`+353h`, `+354h`, `+359h` в первой записи списка `+34F`, режим `5`) полностью мертвы на всех игровых путях**: ни одна инструкция `LE:1` не читает их до безусловной перезаписи или удаления записи (`0xFF`). Единственное место, где они наблюдаемы в оригинале, — сырые дампы памяти и сырая сериализация блока ИИ `0x1A35` в сохранении (`FAB4` → `FC34`, пока приказ режима `5` не выполнился).",
        "2. **Однако допущение в [`OriginalAiRules.cs`](../scripts/OriginalAiRules.cs) о безопасности обнуления всех «остаточных» байтов `+4..+7` неверно для соседних байтов `+6` (`+355h`, `DL`) и `+7` (`+356h`, `DH`)**: при переходе режима `5` по ветви 5A (`22ABA..22AF5` → `22A2B Convert` → режим `3`) перезаписываются только `+4` и `+5`, а `+6`/`+7` попадают в режим `3` (`22940`/`2294A` и `229C9`/`229CC` → `22F82`). Если `DL`/`DH ≠ 0` (например, совпавший потомок в дереве технологий имеет индекс `> 0` или заявка `+83B` пришла сразу в режиме `1`), это меняет координаты `x1/y1` строителя (`+2Dh/+2Fh`), а для линейных построек (`DAT[40h] & 80h`, например `ARMY__02` шаблоны `5, 7, 25`) — **меняет само решение ИИ строить или отказаться от постройки**.",
        "",
        "## Происхождение трёх байтов в `ai-scenario-oracle.json` (ход 1)",
        "",
        f"Запись `+34F` после хода 1: `{base['record_hex']}` (`1EB05`: `EAX={base['regs_at_1EB05']['eax']}`, `EBX={base['regs_at_1EB05']['ebx']}`, `ECX={base['regs_at_1EB05']['ecx']}`, `EDX={base['regs_at_1EB05']['edx']}`, `EBP={base['regs_at_1EB05']['ebp']}`).",
        "",
        "| Смещение блока | Поле записи `+34F` | EXE | C# | Инструкция записи | Точный источник значения в EXE | Влияет на решения ИИ? |",
        "|---|---|---|---|---|---|---|",
        f"| `0x353` | `+4` (`CL`) | `0x{d['0x353_rec+4_cl']['exe']:02X}` | `0x00` | `1EB0D mov [edi+4], cl` | `{d['0x353_rec+4_cl']['origin']['writer_le1']}` (`dec cl; js 23D74`: `0 → 0xFF` в `Unlock`) | **Нет** (режим `5` не читает `+4`; перезаписывается на `22A33` и `22B10`) |",
        f"| `0x354` | `+5` (`CH`) | `0x{d['0x354_rec+5_ch']['exe']:02X}` | `0x00` | `1EB10 mov [edi+5], ch` | `{d['0x354_rec+5_ch']['origin']['writer_le1']}` (`mov ecx, [0xed2d]`: байт 1 DS-адреса участника `0x0A6F`) | **Нет** (режим `5` не читает `+5`; перезаписывается на `22A36` и `22B13`) |",
        f"| `0x359` | `+0xA` (`EBP[23:16]`) | `0x{d['0x359_rec+A_ebp_hi_lo']['exe']:02X}` | `0x00` | `1EB19 mov [edi+8], ebp` | `{d['0x359_rec+A_ebp_hi_lo']['origin']['writer_le1']}` (`mov ebp, ebx` адрес дерева `0x00040000`; `23CF2 mov bp, [edi+9]` меняет только младшие 16 бит) | **Нет** (режимы `3, 4, 5, 8` читают только байты `+8` и `+9`) |",
        "| `0x355` (соседний) | `+6` (`DL`) | `0x00` в C95, `≠0` при `child_index>0` или `mode=1` | `0x00` | `1EB13 mov [edi+6], dl` | `23D67 inc dl` (индекс дочернего ребра) или `23C91 mov edx, 0x808` | **Да!** Сохраняется в `22A2B`, читается в `22940` и `229C9→22F82` |",
        "| `0x356` (соседний) | `+7` (`DH`) | `0x00` в C95, `≠0` при `mode=1` | `0x00` | `1EB16 mov [edi+7], dh` | Остаток `EDX` до `23CE3` (напр. `23C91`/`22E46`) | **Да!** Сохраняется в `22A2B`, читается в `2294A` и `229CC→22F82` |",
        "",
        "## Полный аудит чтений полей `+4..+0xB` в диспетчере `+34F` (`LE:1 227C7..22E45`)",
        "",
        "Список `+34F` используется только в `1EB33` (очистка), `1EB40` (поиск дубликата по `+0/+1`), `1EB5C`/`1EAED` (вставка), `227C7..22E45` (диспетчер приказов) и сыром сохранении/загрузке всего блока ИИ (`FAB4` на `FC34`, `FC63` на `FE93`).",
        "",
        "| Режим | Диапазон LE:1 | Читает `+4/+5` | Читает `+6/+7` | Читает `+8/+9` | Читает `+A/+B` | Пишет `+4/+5` | Пишет `+6/+7` | Назначение |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for m in data["dispatcher_mode_audit"]:
        lines.append(
            f"| `{m['mode']}` | `{m['le1_range']}` | {m['reads_4_5']} | {m['reads_6_7']} | {m['reads_8_9']} | {m['reads_a_b']} | {m['writes_4_5']} | {m['writes_6_7']} | {m['notes']} |"
        )

    lines.extend([
        "",
        "## Почему три байта не успели даже перезаписаться в `ai-scenario-oracle.json`",
        "",
        "В [`tools/make_ai_oracle.py`](../tools/make_ai_oracle.py) флаг `AI + 0x1A15` оставлен равным `0`, поэтому диспетчер `227C7` немедленно выходит на `227CE je 22E3F`, и запись режима `5` в `+34F` лежит нетронутой все 384 хода (и блокирует повторную вставку `1EB40` по паре `(5, 0x61)`).",
        "",
        "## Дополнительные сценарии оракула Unicorn (реальный `1E7EA` с `AI+0x1A15 = 1`)",
        "",
        "| Сценарий | Вход | EXE (`1E7EA`) | C# (нули в остатках) | Расхождение поведения? |",
        "|---|---|---|---|---|",
        f"| 1. Три байта, ветвь 5A (`5 → 3`) | `tmpl=7`, замок `(10,10)`, строитель `tmpl=15`, `res=(400,400,800)`, `child_index=0` | `completed={s1['exe']['order_completed']}`, `cmd={s1['exe']['objects'][2]['cmd']}`, `coords={s1['exe']['objects'][2]['coords_29_2f']}` | `completed={s1['csharp_zeroed']['order_completed']}`, `cmd={s1['csharp_zeroed']['objects'][2]['cmd']}`, `coords={s1['csharp_zeroed']['objects'][2]['coords_29_2f']}` | **Нет** (SHA-256 блока ИИ без мёртвого `+359` совпадает) |",
        f"| 2. Три байта, ветвь 5B (`5 → 4 → 3`) | `tmpl=7`, без зданий рядом, `res=(400,400,800)`, `child_index=0` | `rec_t2={s2['exe']['rec_after_t2'][:20]}…` (`+4..+7` перезаписаны `22B10..22B19`) | `rec_t2={s2['csharp_zeroed']['rec_after_t2'][:20]}…` | **Нет** (SHA-256 блока ИИ без мёртвого `+359` совпадает) |",
        f"| 3. Соседний `+6` (`DL=5`), обычное здание | `tmpl=3` (нелинейное), `child_index=5`, `res=(500,500,1000)` | `cmd={s3['exe']['objects'][1]['cmd']}`, `coords={s3['exe']['objects'][1]['coords_29_2f']}` (`x1=160`) | `cmd={s3['csharp_zeroed']['objects'][1]['cmd']}`, `coords={s3['csharp_zeroed']['objects'][1]['coords_29_2f']}` (`x1=0`) | **Да** (`builder +2Dh` отличается на 160 px) |",
        f"| 4. **Смена решения ИИ**: `+6` (`DL=5`), линейное здание | `tmpl=7` (`DAT[40]=0xFE`), `child_index=5`, `res=(300,300,600)` | **Строит**: `completed={s4['exe']['order_completed']}`, `cmd={s4['exe']['objects'][2]['cmd']}`, `coords={s4['exe']['objects'][2]['coords_29_2f']}` (`count=6`, цена `300/300/600`) | **Отказ**: `completed={s4['csharp_zeroed']['order_completed']}`, `cmd={s4['csharp_zeroed']['objects'][2]['cmd']}` (`count=8`, цена `400/400/800`) | **Да (решение ИИ перевернулось!)** |",
        f"| 5. **Смена решения ИИ**: прямой `mode=1` в `+83B` (`DL=8, DH=2`) | `tmpl=7`, `turn=0x7A`, `AI+53=1`, `res=(300,300,600)` | **Строит**: `completed={s5['exe']['order_completed']}`, `cmd={s5['exe']['objects'][2]['cmd']}`, `coords={s5['exe']['objects'][2]['coords_29_2f']}` (`count=4`, цена `200/200/400`) | **Отказ**: `completed={s5['csharp_zeroed']['order_completed']}`, `cmd={s5['csharp_zeroed']['objects'][2]['cmd']}` (`count=8`, цена `400/400/800`) | **Да (решение ИИ перевернулось!)** |",
        "",
        "Линейные постройки (`DAT[0x40] & 0x80`), подверженные сценариям 4–5 в оригинальных DAT:",
        "",
    ])
    for army_file, items in data["linear_building_templates"].items():
        desc = ", ".join(
            f"шаблон `{it['template']}` (`flags={it['flags_40']}`, размер `{it['size'][0]}x{it['size'][1]}`, цена `{it['costs']}`)"
            for it in items
        )
        lines.append(f"- `{army_file}`: {desc}")

    lines.extend([
        "",
        "## Предложение исправления для Claude",
        "",
        "1. **По трём байтам `+353h`, `+354h`, `+359h` (`OriginalAiResearch.Add` в [`scripts/OriginalAiRules.cs`](../scripts/OriginalAiRules.cs) и [`tests/AiScenarioOracleChecks.cs`](../tests/AiScenarioOracleChecks.cs)):**",
        "   - **Не эмулировать** DOS-остатки регистров (`CH = 0x0A` из DS-указателя `0x0A6F` и `EBP_hi = 0x0004` из линейного адреса дерева `0x00040000`) в игровом коде C# — они доказанно мертвы на всех игровых путях.",
        "   - Оставить `OriginalAiResearch.Add` обнуляющим `+4/+5/+A/+B` и закрыть пункт «Расхождение для Claude» в [`docs/ai-oracle.md`](ai-oracle.md) со ссылкой на это доказательство (в [`tests/AiScenarioOracleChecks.cs`](../tests/AiScenarioOracleChecks.cs) допуск именно этих 3 мёртвых байтов обоснован и достаточен; аналогично [`tests/OriginalAiSquadStateChecks.cs`](../tests/OriginalAiSquadStateChecks.cs) уже очищает мёртвые байты `+5..+B`).",
        "2. **По реальному поведенческому риску в `+6`/`+7` (`OriginalAiOrders.Convert` в [`scripts/OriginalAiSquads.cs`](../scripts/OriginalAiSquads.cs)):**",
        "   - Для режима `world.Improved` в `OriginalAiOrders.Convert(r, x, y)` (строка 1832) задавать `r[6] = x; r[7] = y;` (при переходе из режимов `5` и `8`), чтобы линейная постройка, разблокированная через `23C11` или заказанная через `22890`/`22198`/`23657`, строилась в выбранной точке `(x, y)`, а не тянулась до угла карты `(0, 0)` (в C#) или случайного мусора `DL/DH` (баг оригинального EXE).",
        "   - Уточнить комментарий над `OriginalAiResearch` в [`scripts/OriginalAiRules.cs`](../scripts/OriginalAiRules.cs) (строка 518): безопасно обнуляются `+4`, `+5`, `+0xA`, `+0xB`, тогда как `+6`/`+7` читаются в режиме `3` (`22940`/`2294A` и `229C9`/`229CC` → `22F82`) после перехода `5 → 3` через `22A2B`.",
        "",
        "## Воспроизведение",
        "",
        "```bash",
        'NORTHWIND_GAME=/path/to/Program_Executable_Files python3 tools/ai_divergence_audit.py --game "$NORTHWIND_GAME" --check',
        'NORTHWIND_GAME=/path/to/Program_Executable_Files python3 -m unittest tests/test_ai_divergence_audit.py',
        "```",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="G23 (C95) AI 3-byte divergence audit")
    parser.add_argument("--game", type=Path, required=True, help="Path to Program_Executable_Files")
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH)
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--write-fixture", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    data = collect(args.game)
    fixture_text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    doc_text = render_doc(data)

    if args.write_fixture and not args.write:
        args.fixture.write_text(fixture_text, encoding="utf-8")
        print(f"Wrote {args.fixture}")
        return 0

    if args.write:
        args.fixture.write_text(fixture_text, encoding="utf-8")
        args.doc.write_text(doc_text, encoding="utf-8")
        print(f"Wrote {args.fixture} and {args.doc}")
        return 0

    if args.check:
        if json.loads(args.fixture.read_text(encoding="utf-8")) != data:
            print("ERROR: fixture out of date", file=sys.stderr)
            return 1
        if args.doc.read_text(encoding="utf-8") != doc_text:
            print("ERROR: doc out of date", file=sys.stderr)
            return 1
        print("OK: fixture and doc match live Unicorn audit")
        return 0

    print(fixture_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
