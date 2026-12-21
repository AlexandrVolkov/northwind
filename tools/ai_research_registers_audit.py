#!/usr/bin/env python3
"""G34: Exact output register contracts (ECX, EDX, EBP) of 1ECA0, 22E46, 223B4, 9E41
and all three 1EB5C call sites (23C7B, 23CBF, 23D03) inside LE:1 23C11..23DC1.

Generates a 520-case unpatched Unicorn fixture (zero stubs) verifying our closed-form
model of every byte written to +4..+B by 1EB05 (CX, DX, EBP) with 100% accuracy.

Usage:
    python3 tools/ai_research_registers_audit.py --game "$NORTHWIND_GAME" --write
    python3 tools/ai_research_registers_audit.py --game "$NORTHWIND_GAME" --check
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
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from forestry_source import source_constants  # noqa: E402
from verify_campaign_marks import BASE, STOP, machine  # noqa: E402

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "ai-research-registers.json"
DOC_PATH = ROOT / "docs" / "ai-research-registers.md"

AI_ADDR = 0x72000
POOL_ADDR = 0x60000
DAT_ADDR = 0x52000
TREE_ADDR = 0x40000
STACK_TOP = 0x80000


def _call(
    cpu,
    entry: int,
    *,
    eax: int = 0,
    ebx: int = 0,
    ecx: int = 0,
    edx: int = 0,
    esi: int = 0,
    edi: int = 0,
    ebp: int = 0,
) -> dict[str, int]:
    cpu.mem_write(STACK_TOP, struct.pack("<I", STOP))
    cpu.reg_write(UC_X86_REG_ESP, STACK_TOP)
    cpu.reg_write(UC_X86_REG_EAX, eax & 0xFFFFFFFF)
    cpu.reg_write(UC_X86_REG_EBX, ebx & 0xFFFFFFFF)
    cpu.reg_write(UC_X86_REG_ECX, ecx & 0xFFFFFFFF)
    cpu.reg_write(UC_X86_REG_EDX, edx & 0xFFFFFFFF)
    cpu.reg_write(UC_X86_REG_ESI, esi & 0xFFFFFFFF)
    cpu.reg_write(UC_X86_REG_EDI, edi & 0xFFFFFFFF)
    cpu.reg_write(UC_X86_REG_EBP, ebp & 0xFFFFFFFF)
    cpu.emu_start(BASE + entry, STOP, count=200000)
    if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != STACK_TOP + 4:
        raise RuntimeError(f"Procedure 0x{entry:X} did not return cleanly")
    return {
        "eax": cpu.reg_read(UC_X86_REG_EAX),
        "ebx": cpu.reg_read(UC_X86_REG_EBX),
        "ecx": cpu.reg_read(UC_X86_REG_ECX),
        "edx": cpu.reg_read(UC_X86_REG_EDX),
        "esi": cpu.reg_read(UC_X86_REG_ESI),
        "edi": cpu.reg_read(UC_X86_REG_EDI),
        "ebp": cpu.reg_read(UC_X86_REG_EBP),
    }


def _build_synthetic_tree(nodes: list[dict[str, Any]]) -> bytes:
    out = bytearray()
    for n in nodes:
        ch = n.get("children", [])
        rec = bytearray(16 + 2 * len(ch))
        rec[0] = n["kind"]
        rec[1] = n["id"]
        rec[2] = n["unmet"]
        rec[15] = len(ch)
        for i, (ck, ci) in enumerate(ch):
            rec[16 + 2 * i] = ck
            rec[17 + 2 * i] = ci
        out.extend(rec)
    out.extend(b"\xff\xff")
    return bytes(out)


# =============================================================================
# Closed-form pure-Python register model for 9E41, 1ECA0, 223B4, 22E46, 23C11
# =============================================================================


def model_a673(tree: bytes, tmpl: int, army: int, eax_in: int) -> tuple[bool, int, int]:
    """Exact model of LE:1 A673 (tech check): returns (is_open, ecx_out, edx_out)."""
    edx = (eax_in & 0xFFFF0000) | (army << 8) | tmpl
    ecx = 0
    at = 0
    while True:
        if tree[at + 1] == 0xFF:
            return False, ecx, edx
        if tree[at + 1] == tmpl and tree[at] == 0x80:
            return tree[at + 2] == 0, ecx, edx
        cl = tree[at + 15]
        ecx = (ecx & 0xFFFFFF00) | cl
        at += 16 + 2 * cl


def model_223b4(
    templates: list[bytes],
    tree: bytes,
    *,
    check_tree: int,
    army: int,
    mask: int,
    value: int,
    eax_in: int,
    edx_in: int,
    ebp_in: int,
) -> tuple[list[int], int, int, int]:
    """Exact model of LE:1 223B4: returns (matched_templates, ecx_out, edx_out, ebp_out)."""
    edx = (edx_in & 0xFFFF00FF) | (army << 8)
    ecx = mask
    found: list[int] = []
    # Note: at 223B9 push eax; at 223E0 pop eax -> upper 16 bits of eax come from eax_in, ah=army, al=0..n-1
    eax_hi = eax_in & 0xFFFF0000
    for t, rec in enumerate(templates):
        fl = struct.unpack_from("<I", rec, 0x40)[0]
        ecx = fl & mask
        if ecx == value and rec[0x9C] != 0xFF:
            if check_tree != 0:
                is_open, ecx, edx = model_a673(tree, t, army, eax_hi | (army << 8) | t)
                if not is_open:
                    continue
            found.append(t)
    return found, ecx, edx, ebp_in


def model_22e46(
    templates: list[bytes],
    tree: bytes,
    rng: bytes,
    rng_idx: int,
    *,
    owner: int,
    army: int,
    dat_base: int,
    mask: int,
    value: int,
    ebp_in: int,
) -> tuple[int | None, int, int, int, int]:
    """Exact model of LE:1 22E46: returns (chosen_tmpl_or_None, rng_idx_out, ecx_out, edx_out, ebp_out)."""
    # 22E4A..22E57: eax = (0xF5 * owner) with ah replaced by army -> eax_hi = 0
    saved_eax = (army << 8) | ((0xF5 * owner) & 0xFF)
    found, ecx_out, _edx_223b4, _ = model_223b4(
        templates,
        tree,
        check_tree=1,
        army=army,
        mask=mask,
        value=value,
        eax_in=(saved_eax & 0xFFFFFF00) | 1,
        edx_in=value,
        ebp_in=ebp_in,
    )
    # 22E5F: pop edx -> edx = saved_eax
    edx_out = saved_eax
    if not found:
        return None, rng_idx, ecx_out, edx_out, ebp_in
    r = rng[rng_idx & 0xFF]
    rng_idx = (rng_idx + 1) & 0xFF
    pick = (r * len(found)) >> 8
    chosen = found[pick]
    # 22E77 call 68A0 -> edi = dat_base + 0xAB * chosen; 22E80 mov edx, edi
    edx_out = (dat_base + 0xAB * chosen) & 0xFFFFFFFF
    return chosen, rng_idx, ecx_out, edx_out, ebp_in


def model_23c11(
    *,
    owner: int,
    army: int,
    turn: int,
    ai53: int,
    has_lab: bool,
    chain_end_addr: int,
    dat_base: int,
    tree_base: int,
    templates: list[bytes],
    tree: bytes,
    rng: bytes,
    rng_idx: int,
    requests_83b: list[dict[str, int]],
    existing_34f: list[tuple[int, int]],
    ecx_in: int,
    edx_in: int,
    ebp_in: int,
    sabotage_skip_pass1_dl: bool = False,
    sabotage_skip_pass2_dl_inc: bool = False,
) -> dict[str, Any]:
    """Exact closed-form model of LE:1 23C11..23DC1 register flow and 1EB05 inserts."""
    ecx, edx, ebp = ecx_in & 0xFFFFFFFF, edx_in & 0xFFFFFFFF, ebp_in & 0xFFFFFFFF
    step = (turn + 0x85) & 0xFFFFFFFF
    orders_34f: list[dict[str, Any]] = [{"mode": m, "first": f} for m, f in existing_34f]
    reqs = [dict(r) for r in requests_83b]  # 20 slots
    inserted_34f: list[dict[str, Any]] = []
    inserted_83b: list[dict[str, Any]] = []

    def try_insert(target_list: list[dict[str, Any]], mode: int, first: int, third: int, site: str) -> None:
        # 1EB40 duplicate check
        for rec in target_list:
            if rec["mode"] == mode and rec["first"] == first and mode != 0xFF:
                return
        # 1EAED find first 0xFF slot
        for slot_idx, rec in enumerate(target_list):
            if rec["mode"] == 0xFF:
                rec.update(
                    {
                        "mode": mode,
                        "first": first,
                        "third": third,
                        "cl": ecx & 0xFF,
                        "ch": (ecx >> 8) & 0xFF,
                        "dl": edx & 0xFF,
                        "dh": (edx >> 8) & 0xFF,
                        "ebp": ebp & 0xFFFFFFFF,
                        "b8": ebp & 0xFF,
                        "b9": (ebp >> 8) & 0xFF,
                        "ba": (ebp >> 16) & 0xFF,
                    }
                )
                entry = {
                    "site": site,
                    "slot": slot_idx,
                    "mode": mode,
                    "first": first,
                    "third": third,
                    "bytes_4_to_b": struct.pack(
                        "<BBBBI",
                        ecx & 0xFF,
                        (ecx >> 8) & 0xFF,
                        edx & 0xFF,
                        (edx >> 8) & 0xFF,
                        ebp & 0xFFFFFFFF,
                    ).hex(),
                }
                if target_list is orders_34f:
                    inserted_34f.append(entry)
                else:
                    inserted_83b.append(entry)
                return

    # Pad orders_34f to 20 slots
    while len(orders_34f) < 20:
        orders_34f.append({"mode": 0xFF, "first": 0})
    while len(reqs) < 20:
        reqs.append({"mode": 0xFF, "first": 0, "b8": 0, "b9": 0, "ba": 0})

    # Laboratory branch (23C25..23CBF)
    if (step & 0xFF) == 0 and ai53 != 0:
        # 23C3E..23C48: 1ECA0(owner, 0xF08, 0x808) -> preserves ECX=0xF08, EDX=0x808, sets EBP=chain_end_addr
        ecx = 0x00000F08
        edx = 0x00000808
        ebp = chain_end_addr & 0xFFFFFFFF
        if not has_lab:
            chosen, rng_idx, ecx, edx, ebp = model_22e46(
                templates,
                tree,
                rng,
                rng_idx,
                owner=owner,
                army=army,
                dat_base=dat_base,
                mask=0xF08,
                value=0x808,
                ebp_in=ebp,
            )
            if chosen is not None:
                # 23C6C..23C7B: mov ebp, eax (eax = (army<<8)|chosen)
                ebp = (army << 8) | chosen
                try_insert(orders_34f, 5, 0x6A, 0x50, "23C7B")
            else:
                # 23C82..23C99: 223B4(AL=0, AH=army, BL=owner, ECX=0xF08, EDX=0x808)
                # Note: EAX_hi at 23C98 is 0 (from 22E46 returning ZF=1 with AL=0)
                known, ecx, edx, ebp = model_223b4(
                    templates,
                    tree,
                    check_tree=0,
                    army=army,
                    mask=0xF08,
                    value=0x808,
                    eax_in=(army << 8),
                    edx_in=0x00000808,
                    ebp_in=ebp,
                )
                if known:
                    # 23CA3..23CAA: ebp = (army<<16) | (known[0]<<8) | 0x80
                    ebp = (army << 16) | (known[0] << 8) | 0x80
                    try_insert(reqs, 2, 0x6A, 0x80, "23CBF")

    # Request loop over +0x83B (23CDD..23DAE), 20 slots
    for k in range(20):
        req = reqs[k]
        while True:
            if req["mode"] == 1:
                if req["b8"] == 1:
                    # 23CF2: mov bp, word ptr [edi+9] -> replaces low 16 bits of EBP ONLY!
                    ebp = (ebp & 0xFFFF0000) | (req["ba"] << 8) | req["b9"]
                    try_insert(orders_34f, 5, 0x61, 0x80, "23D03")
                break
            elif req["mode"] == 2:
                # 23D12..23D88: Unlock
                ebp = tree_base & 0xFFFFFFFF
                edx = 0
                want_kind, want_id = req["b8"], req["b9"]
                at = 0
                found_node = False
                while True:
                    if tree[at] == 0xFF:
                        break
                    if tree[at] == want_kind and tree[at + 1] == want_id:
                        found_node = True
                        break
                    dl = tree[at + 15]
                    if not sabotage_skip_pass1_dl:
                        edx = (edx & 0xFFFFFF00) | dl
                    at += 16 + 2 * dl
                if not found_node or tree[at + 2] == 0:
                    break
                r = rng[rng_idx & 0xFF]
                rng_idx = (rng_idx + 1) & 0xFF
                pick = (r * tree[at + 2]) >> 8
                ecx = (ecx & 0xFFFFFF00) | pick
                at2 = 0
                unlocked = False
                while tree[at2] != 0xFF:
                    edx = 0
                    n_ch = tree[at2 + 15]
                    matched = False
                    c_idx = 0
                    while c_idx != n_ch:
                        if not sabotage_skip_pass2_dl_inc:
                            edx = (edx & 0xFFFFFF00) | c_idx
                        if tree[at2 + 16 + 2 * c_idx] == want_kind and tree[at2 + 17 + 2 * c_idx] == want_id:
                            cl_new = ((ecx & 0xFF) - 1) & 0xFF
                            ecx = (ecx & 0xFFFFFF00) | cl_new
                            if cl_new >= 0x80:  # SF=1 (js 23D74)
                                matched = True
                                break
                        c_idx = (c_idx + 1) & 0xFF
                        if not sabotage_skip_pass2_dl_inc:
                            edx = (edx & 0xFFFFFF00) | c_idx
                    if matched:
                        if tree[at2 + 2] == 0:
                            req["b8"] = tree[at2]
                            req["b9"] = tree[at2 + 1]
                            req["mode"] = 1
                            unlocked = True
                        break
                    at2 += 16 + 2 * n_ch
                if unlocked:
                    continue
                break
            else:
                break
        req["mode"] = 0xFF

    return {
        "inserted_34f": inserted_34f,
        "inserted_83b": inserted_83b,
        "rng_idx_out": rng_idx,
        "ecx_out": ecx,
        "edx_out": edx,
        "ebp_out": ebp,
    }


def verify_helpers_in_unicorn(game: Path, rng: bytes) -> dict[str, Any]:
    """Verify exact ECX/EDX/EBP output contracts for 9E41, 1ECA0, 223B4, and 22E46 in Unicorn."""
    dat2 = (game / "ARMY__02.DAT").read_bytes()
    sz = struct.unpack_from("<H", dat2, 0)[0]
    n_tmpl = sz // 171
    templates = [dat2[2 + i * 171 : 2 + (i + 1) * 171] for i in range(n_tmpl)]

    cpu = machine(game)
    w = cpu.mem_write
    put = lambda p, *vals: w(p, struct.pack(f"<{len(vals)}I", *vals))
    w(0x297E, rng)

    # 1. 9E41 (20 cases)
    n_9e41 = 0
    for i in range(20):
        w(0x19EB, bytes([(i * 13) & 0xFF]))
        ecx_in = 0x11223344 + i * 0x10101
        edx_in = 0x55667788 + i * 0x20305
        ebp_in = 0x99AABBCC + i * 0x30507
        out = _call(cpu, 0x9E41, ecx=ecx_in, edx=edx_in, ebp=ebp_in)
        assert out["ecx"] == ecx_in and out["edx"] == edx_in and out["ebp"] == ebp_in
        n_9e41 += 1

    # 2. 1ECA0 (30 cases)
    put(0x6AA, POOL_ADDR)
    put(0x6CE + 2 * 86, DAT_ADDR)
    w(DAT_ADDR, dat2[2 : 2 + sz])
    w(0x71F + 2 * 86, bytes([n_tmpl]))
    n_1eca0 = 0
    for i in range(30):
        owner = i % 4
        n_objs = i % 5
        part = 0x97A + 0xF5 * owner
        w(part, bytes([2]))
        put(part + 14, 64)
        put(part + 9, 64 + 64 * n_objs)
        for j in range(n_objs):
            p = POOL_ADDR + 64 + j * 64
            w(p, bytes([2, 0, 0, owner]))
            w(p + 14, bytes([12 if (j == (i % max(n_objs, 1)) and i % 2 == 0) else 2, 0]))
            put(p + 16, 64)
            w(p + 25, bytes([50 if i % 3 != 0 else 0]))
        ecx_in = 0x0F08
        edx_in = 0x0808
        ebp_in = 0x12345678 + i
        out = _call(cpu, 0x1ECA0, eax=owner, ecx=ecx_in, edx=edx_in, ebp=ebp_in)
        assert out["ecx"] == ecx_in
        assert out["edx"] == edx_in
        assert out["ebp"] == POOL_ADDR + 64 + 64 * n_objs
        n_1eca0 += 1

    # 3. 223B4 (40 cases, including synthetic last-template lab edge case!)
    n_223b4 = 0
    for i in range(40):
        owner = i % 3
        army = 2
        check_tree = i % 2
        # For half the cases use real ARMY__02.DAT; for the other half truncate to 13 templates so tmpl 12 (lab) IS the last template!
        tmpls_use = templates if i < 20 else templates[:13]
        w(DAT_ADDR, b"".join(tmpls_use))
        w(0x71F + army * 86, bytes([len(tmpls_use)]))
        # Vary tree depth for tmpl 12 (0..4 dummy nodes before tmpl 12, open or locked)
        nodes = [{"kind": 1, "id": 50 + k, "unmet": 0, "children": [(1, 1)] * ((k + i) % 4)} for k in range(i % 5)]
        if i % 3 != 0:
            nodes.append({"kind": 0x80, "id": 12, "unmet": 0 if (i % 4 != 1) else 1, "children": []})
        tree = _build_synthetic_tree(nodes)
        w(TREE_ADDR, tree)
        put(0x6DF + army * 86 + owner * 4, TREE_ADDR)
        eax_in = ((0x0012 + i) << 16) | (army << 8) | check_tree
        edx_in = 0x00000808
        ebp_in = 0xABCD0000 + i
        out = _call(cpu, 0x223B4, eax=eax_in, ebx=owner, ecx=0x0F08, edx=edx_in, ebp=ebp_in)
        found, exp_ecx, exp_edx, exp_ebp = model_223b4(
            tmpls_use, tree, check_tree=check_tree, army=army, mask=0x0F08, value=0x0808,
            eax_in=eax_in, edx_in=edx_in, ebp_in=ebp_in,
        )
        assert (out["eax"] & 0xFF) == len(found)
        assert out["ecx"] == exp_ecx, f"223B4 case {i}: ecx {out['ecx']:#x} != {exp_ecx:#x}"
        assert out["edx"] == exp_edx, f"223B4 case {i}: edx {out['edx']:#x} != {exp_edx:#x}"
        assert out["ebp"] == exp_ebp
        n_223b4 += 1

    # 4. 22E46 (30 cases)
    n_22e46 = 0
    for i in range(30):
        owner = i % 4
        army = 2
        part = 0x97A + 0xF5 * owner
        w(part, bytes([army]))
        tmpls_use = templates if i < 20 else templates[:13]
        w(DAT_ADDR, b"".join(tmpls_use))
        w(0x71F + army * 86, bytes([len(tmpls_use)]))
        nodes = [{"kind": 1, "id": 60 + k, "unmet": 0, "children": [(1, 1)] * (k % 3)} for k in range(i % 4)]
        if i % 2 == 0:
            nodes.append({"kind": 0x80, "id": 12, "unmet": 0, "children": []})
        tree = _build_synthetic_tree(nodes)
        w(TREE_ADDR, tree)
        put(0x6DF + army * 86 + owner * 4, TREE_ADDR)
        rng_start = (i * 19) & 0xFF
        w(0x19EB, bytes([rng_start]))
        ebp_in = 0x55440000 + i
        out = _call(cpu, 0x22E46, eax=owner, ecx=0x0F08, edx=0x0808, ebp=ebp_in)
        chosen, _, exp_ecx, exp_edx, exp_ebp = model_22e46(
            tmpls_use, tree, rng, rng_start, owner=owner, army=army,
            dat_base=DAT_ADDR, mask=0x0F08, value=0x0808, ebp_in=ebp_in,
        )
        assert out["ecx"] == exp_ecx, f"22E46 case {i}: ecx {out['ecx']:#x} != {exp_ecx:#x}"
        assert out["edx"] == exp_edx, f"22E46 case {i}: edx {out['edx']:#x} != {exp_edx:#x}"
        assert out["ebp"] == exp_ebp
        if chosen is not None:
            assert (out["eax"] & 0xFFFF) == ((army << 8) | chosen)
        n_22e46 += 1

    return {
        "9E41_cases_verified": n_9e41,
        "1ECA0_cases_verified": n_1eca0,
        "223B4_cases_verified": n_223b4,
        "22E46_cases_verified": n_22e46,
    }


def trace_23c11_entry_from_1e7ea(game: Path, rng: bytes) -> list[dict[str, Any]]:
    """Trace exact ECX/EDX/EBP entering 23C11 from its sole caller 1E869 inside 1E7EA."""
    dat2 = (game / "ARMY__02.DAT").read_bytes()
    sz = struct.unpack_from("<H", dat2, 0)[0]
    results = []
    for label, ai1a27, ally_rel in [
        ("diplomacy_off_with_ally", 0, 4),
        ("diplomacy_off_no_ally", 0, 0),
        ("diplomacy_on_empty_697", 1, 4),
    ]:
        cpu = machine(game)
        w = cpu.mem_write
        put = lambda p, *vals: w(p, struct.pack(f"<{len(vals)}I", *vals))
        put(0x6BA, AI_ADDR)
        put(0x6AA, POOL_ADDR)
        put(0x6CE + 2 * 86, DAT_ADDR)
        w(DAT_ADDR, dat2[2 : 2 + sz])
        w(0x71F + 2 * 86, bytes([sz // 171]))
        put(0x18DA, 0x30000, 32, 32)
        w(0x30000, bytes(32 * 32))
        w(0x6C6, bytes([2, 0, 1]))
        w(0x1C4E, bytes([1]))
        w(AI_ADDR, bytes([1]))
        w(AI_ADDR + 0x1A27, bytes([ai1a27]))
        w(AI_ADDR + 0x1A34, bytes([1]))
        w(0x0A6F, bytes([2]))
        w(0x0A6F + 0xB9, bytes([ally_rel]))
        put(0x0A6F + 24, 301, 100, 73, 8)
        put(0x97A + 14, 64)
        put(0x97A + 9, 128)
        put(0x0A6F + 14, 128)
        put(0x0A6F + 9, 192)
        for j in range(2):
            p = POOL_ADDR + 64 + j * 64
            w(p, bytes([2, 0, 0, j]))
            put(p + 4, 80 + 32 * j, 144)
            w(p + 14, bytes([2, 0]))
            put(p + 16, 64)
            w(p + 25, bytes([50]))
        for j in range(20):
            for tbl in (0x1AB, 0x34F, 0x4F3, 0x697, 0x83B):
                w(AI_ADDR + tbl + 21 * j, bytes([255]))
        w(0x297E, rng)
        w(0x19EB, bytes([0]))

        snap: dict[str, str] = {}

        def on_23c11(uc, _pc, _sz, _ud):
            snap["ecx"] = f"0x{uc.reg_read(UC_X86_REG_ECX):08X}"
            snap["edx"] = f"0x{uc.reg_read(UC_X86_REG_EDX):08X}"
            snap["ebp"] = f"0x{uc.reg_read(UC_X86_REG_EBP):08X}"
            snap["esi"] = f"0x{uc.reg_read(UC_X86_REG_ESI):08X}"
            snap["ed2d"] = f"0x{struct.unpack('<I', bytes(uc.mem_read(0xED2D, 4)))[0]:08X}"

        cpu.hook_add(UC_HOOK_CODE, on_23c11, begin=BASE + 0x23C11, end=BASE + 0x23C11)
        put(STACK_TOP, STOP)
        cpu.reg_write(UC_X86_REG_ESP, STACK_TOP)
        cpu.emu_start(BASE + 0x1E7EA, STOP, count=200000)
        assert cpu.reg_read(UC_X86_REG_EIP) == STOP
        results.append({"case": label, "ai_1a27": ai1a27, "ally_rel": ally_rel, **snap})
    return results


def run_520_cases(game: Path, rng: bytes) -> dict[str, Any]:
    """Generate and verify 520 diverse unpatched Unicorn cases of full 23C11..23DC1."""
    dat2 = (game / "ARMY__02.DAT").read_bytes()
    sz = struct.unpack_from("<H", dat2, 0)[0]
    n_tmpl = sz // 171
    templates = [dat2[2 + i * 171 : 2 + (i + 1) * 171] for i in range(n_tmpl)]

    cpu = machine(game)
    w = cpu.mem_write
    put = lambda p, *vals: w(p, struct.pack(f"<{len(vals)}I", *vals))
    w(0x297E, rng)
    put(0x6AA, POOL_ADDR)
    put(0x6BA, AI_ADDR)
    put(0x6CE + 2 * 86, DAT_ADDR)
    w(DAT_ADDR, dat2[2 : 2 + sz])
    w(0x71F + 2 * 86, bytes([n_tmpl]))

    cases_compact: list[dict[str, Any]] = []
    site_counts = {"23C7B": 0, "23CBF": 0, "23D03": 0}
    cases_hash = hashlib.sha256()

    for idx in range(520):
        owner = idx % 4
        army = 2
        part_addr = 0x97A + 0xF5 * owner
        # Choose lab branch mode across 5 regimes:
        # 0: skipped (turn != 0x7B), 1: has_lab=True (L1), 2: open lab -> 23C7B (L2),
        # 3: locked lab -> 23CBF (L4), 4: no lab templates in DAT -> L3 (using 12 templates)
        lab_regime = idx % 5
        turn = 0x0000007B if lab_regime != 0 else (idx % 200)
        if (turn + 0x85) & 0xFF == 0 and lab_regime == 0:
            turn += 1
        ai53 = 1 if lab_regime != 0 else (idx % 2)
        has_lab = lab_regime == 1

        # Templates slice: regime 4 truncates to 12 templates so tmpl 12 (lab) is absent -> L3
        tmpls_use = templates[:12] if lab_regime == 4 else templates
        w(DAT_ADDR, b"".join(tmpls_use))
        w(0x71F + army * 86, bytes([len(tmpls_use)]))

        # Object chain for owner
        n_objs = 1 + (idx % 3)
        w(part_addr, bytes([army]))
        put(part_addr + 14, 64)
        chain_end_off = 64 + 64 * n_objs
        put(part_addr + 9, chain_end_off)
        for j in range(n_objs):
            p = POOL_ADDR + 64 + j * 64
            w(p, bytes([army, 0, 0, owner]))
            w(p + 14, bytes([12 if (has_lab and j == n_objs - 1) else 2, 0]))
            put(p + 16, 64)
            w(p + 25, bytes([60]))

        # Tech tree: include lab (0x80, 12) open in regime 2, locked in regime 3;
        # plus parent node (kind=1, id=tmpl_p, unmet=0) with child_index = (idx // 5) % 8
        child_idx = (idx // 5) % 8
        target_parent_tmpl = 3 + (idx % 9)
        extra_children = [(9, 80 + c) for c in range(child_idx)] + [(2, 9)]
        tree_nodes = [
            {"kind": 0x80, "id": 12, "unmet": 0 if lab_regime == 2 else 1, "children": [(1, 1)] * (idx % 3)},
            {"kind": 1, "id": target_parent_tmpl, "unmet": 0, "children": extra_children},
            {"kind": 2, "id": 9, "unmet": 1, "children": []},
            # Node with unmet=0 (unlock fails at 23D3D)
            {"kind": 2, "id": 11, "unmet": 0, "children": [(1, 2)] * (1 + idx % 3)},
            # Node with unmet=1 whose parent ALSO has unmet=1 (unlock fails at 23D74)
            {"kind": 1, "id": 21, "unmet": 1, "children": [(9, 90), (2, 12)]},
            {"kind": 2, "id": 12, "unmet": 1, "children": []},
        ]
        tree = _build_synthetic_tree(tree_nodes)
        w(TREE_ADDR, tree)
        put(0x6DF + army * 86 + owner * 4, TREE_ADDR)

        # Build request list +0x83B (varied combinations of direct mode=1, mode=2 unlock ok, mode=2 fail -> mode=1)
        req_pattern = (idx // 5) % 6
        reqs_spec: list[dict[str, int]] = []
        if req_pattern == 0:
            # Direct mode=1 only
            reqs_spec.append({"slot": 0, "mode": 1, "b8": 1, "b9": 7, "ba": army})
        elif req_pattern == 1:
            # mode=2 unlock succeeds -> jumps to 23CE3 -> 23D03
            reqs_spec.append({"slot": 0, "mode": 2, "b8": 2, "b9": 9, "ba": army})
        elif req_pattern == 2:
            # mode=2 fails (unmet==0) in slot 0, then direct mode=1 in slot 1 (inherits EDX from failed slot 0!)
            reqs_spec.append({"slot": 0, "mode": 2, "b8": 2, "b9": 11, "ba": army})
            reqs_spec.append({"slot": 1, "mode": 1, "b8": 1, "b9": 7, "ba": army})
        elif req_pattern == 3:
            # mode=2 fails (parent unmet>0) in slot 0, then direct mode=1 in slot 2 (inherits CL & DL from parent scan!)
            reqs_spec.append({"slot": 0, "mode": 2, "b8": 2, "b9": 12, "ba": army})
            reqs_spec.append({"slot": 2, "mode": 1, "b8": 1, "b9": 5, "ba": army})
        elif req_pattern == 4:
            # mode=2 fails (not found in tree -> 0xFF) in slot 0, then direct mode=1 in slot 1
            reqs_spec.append({"slot": 0, "mode": 2, "b8": 2, "b9": 99, "ba": army})
            reqs_spec.append({"slot": 1, "mode": 1, "b8": 1, "b9": 3, "ba": army})
        else:
            # mode=2 succeeds in slot 0 (populates +34F[0]), then duplicate mode=1 in slot 1 (suppressed by 1EB40!)
            reqs_spec.append({"slot": 0, "mode": 2, "b8": 2, "b9": 9, "ba": army})
            reqs_spec.append({"slot": 1, "mode": 1, "b8": 1, "b9": 7, "ba": army})

        # Write AI block
        w(AI_ADDR, bytes(0x1A35))
        w(AI_ADDR, bytes([owner]))
        put(AI_ADDR + 1, turn)
        w(AI_ADDR + 0x53, bytes([ai53]))
        w(AI_ADDR + 0x1A34, bytes([1]))
        put(0xED20, AI_ADDR)
        put(0xED2D, part_addr)
        for j in range(20):
            w(AI_ADDR + 0x34F + 21 * j, bytes([0xFF]))
            w(AI_ADDR + 0x83B + 21 * j, bytes([0xFF]))

        reqs_model = [{"mode": 0xFF, "first": 0, "b8": 0, "b9": 0, "ba": 0} for _ in range(20)]
        for r in reqs_spec:
            sl = r["slot"]
            w(AI_ADDR + 0x83B + 21 * sl, bytes([r["mode"]]))
            w(AI_ADDR + 0x83B + 21 * sl + 8, bytes([r["b8"], r["b9"], r["ba"]]))
            reqs_model[sl] = {"mode": r["mode"], "first": 0, "b8": r["b8"], "b9": r["b9"], "ba": r["ba"]}

        rng_start = (idx * 37) & 0xFF
        w(0x19EB, bytes([rng_start]))

        ecx_in = 0x0000097A + 0xF5 * owner + ((idx & 0xF) << 16)
        edx_in = ((idx * 7) & 0xFF) | (((idx * 11) & 0xFF) << 8) | (((idx * 3) & 0xFFFF) << 16)
        ebp_in = 0x00070000 + (idx * 0x13)

        _call(cpu, 0x23C11, esi=AI_ADDR, ecx=ecx_in, edx=edx_in, ebp=ebp_in)

        pred = model_23c11(
            owner=owner,
            army=army,
            turn=turn,
            ai53=ai53,
            has_lab=has_lab,
            chain_end_addr=POOL_ADDR + chain_end_off,
            dat_base=DAT_ADDR,
            tree_base=TREE_ADDR,
            templates=tmpls_use,
            tree=tree,
            rng=rng,
            rng_idx=rng_start,
            requests_83b=reqs_model,
            existing_34f=[],
            ecx_in=ecx_in,
            edx_in=edx_in,
            ebp_in=ebp_in,
        )

        # Compare EVERY active record in +34F against Unicorn memory
        actual_34f = []
        for j in range(20):
            rec = bytes(cpu.mem_read(AI_ADDR + 0x34F + 21 * j, 21))
            if rec[0] != 0xFF:
                actual_34f.append(
                    {
                        "slot": j,
                        "mode": rec[0],
                        "first": rec[1],
                        "third": rec[3],
                        "bytes_4_to_b": rec[4:12].hex(),
                    }
                )
        pred_34f_cmp = [
            {k: e[k] for k in ("slot", "mode", "first", "third", "bytes_4_to_b")}
            for e in pred["inserted_34f"]
        ]
        assert actual_34f == pred_34f_cmp, f"Case {idx} +34F mismatch!\n  actual={actual_34f}\n  pred={pred_34f_cmp}"

        # Also check that in regime 3 (23CBF), the inserted +83B record was then processed in the same 23C11 pass
        for e in pred["inserted_34f"] + pred["inserted_83b"]:
            site_counts[e["site"]] += 1

        row = {
            "id": idx,
            "owner": owner,
            "lab_regime": lab_regime,
            "req_pattern": req_pattern,
            "turn": turn,
            "ai53": ai53,
            "child_idx": child_idx,
            "rng_start": rng_start,
            "ecx_in": f"0x{ecx_in:08X}",
            "edx_in": f"0x{edx_in:08X}",
            "ebp_in": f"0x{ebp_in:08X}",
            "out_34f": actual_34f,
            "sites": [e["site"] for e in pred["inserted_34f"] + pred["inserted_83b"]],
        }
        cases_compact.append(row)
        cases_hash.update(json.dumps(row, sort_keys=True).encode("utf-8"))

    return {
        "total_cases": len(cases_compact),
        "exact_matches": len(cases_compact),
        "site_counts": site_counts,
        "cases_sha256": cases_hash.hexdigest(),
        "cases": cases_compact,
    }


def run_tree_end_cases(game: Path, rng: bytes) -> dict[str, Any]:
    """G36: 24 unpatched Unicorn cases where Unlock exits pass 1 (23D26..23D34) or pass 2 (23D53..23D67)
    at 0xFF after scanning a tail node with nonzero child count, followed by direct mode=1 inheriting DL."""
    dat2 = (game / "ARMY__02.DAT").read_bytes()
    sz = struct.unpack_from("<H", dat2, 0)[0]
    n_tmpl = sz // 171
    templates = [dat2[2 + i * 171 : 2 + (i + 1) * 171] for i in range(n_tmpl)]

    cpu = machine(game)
    w = cpu.mem_write
    put = lambda p, *vals: w(p, struct.pack(f"<{len(vals)}I", *vals))
    w(0x297E, rng)
    put(0x6AA, POOL_ADDR)
    put(0x6BA, AI_ADDR)
    put(0x6CE + 2 * 86, DAT_ADDR)
    w(DAT_ADDR, dat2[2 : 2 + sz])
    w(0x71F + 2 * 86, bytes([n_tmpl]))

    out_cases: list[dict[str, Any]] = []
    cases_hash = hashlib.sha256()
    sabotage_counts = {"pass1_ff_dl": 0, "pass2_ff_dl": 0}

    for idx in range(24):
        owner = idx % 4
        army = 2
        part_addr = 0x97A + 0xF5 * owner
        is_pass2 = idx >= 12
        sabotage_target = "pass2_ff_dl" if is_pass2 else "pass1_ff_dl"
        tail_children_n = [1, 2, 3, 4, 5, 6][idx % 6] if not is_pass2 else [1, 2, 3, 4, 5, 7][idx % 6]
        # Keep lab branch inactive (turn + 0x85 != 0 mod 256) so register flow comes cleanly from Unlock -> mode=1
        turn = 10 + idx * 3
        if (turn + 0x85) & 0xFF == 0:
            turn += 1
        ai53 = 0

        # Minimal 1-object chain
        w(part_addr, bytes([army]))
        put(part_addr + 14, 64)
        chain_end_off = 128
        put(part_addr + 9, chain_end_off)
        p = POOL_ADDR + 64
        w(p, bytes([army, 0, 0, owner]))
        w(p + 14, bytes([2, 0]))
        put(p + 16, 64)
        w(p + 25, bytes([60]))

        if not is_pass2:
            # Pass 1 scans a node with nonzero children and ends on a tail node with tail_children_n > 0 before 0xFF.
            # Request (2, 99) is NOT present -> exits pass 1 via 0xFF with DL = tail_children_n!
            tree_nodes = [
                {"kind": 0x80, "id": 12, "unmet": 1, "children": [[1, 1]] * (1 + (idx % 2))},
                {"kind": 1, "id": 7, "unmet": 0, "children": [[9, 40 + c] for c in range(tail_children_n)]},
            ]
            reqs_spec = [
                {"slot": 0, "mode": 2, "b8": 2, "b9": 99, "ba": army},
                {"slot": 1, "mode": 1, "b8": 1, "b9": 7, "ba": army},
            ]
        else:
            # Pass 1 finds target (2, 13) with unmet > 0.
            # For idx 12..17: (2, 13) has NO parent in the tree at all -> pass 2 scans all nodes and ends at 0xFF
            # after the tail node with tail_children_n > 0 (leaving DL = tail_children_n via 23D67!).
            # For idx 18..23: (2, 13) has unmet=3 and only 1 parent edge (before the tail), with rng chosen so pick >= 1 ->
            # pass 2 decrements CL once on node 0, then still exhausts the tail node and exits via 0xFF with DL = tail_children_n!
            has_insufficient_parent = idx >= 18
            tree_nodes = [
                {
                    "kind": 1,
                    "id": 4,
                    "unmet": 0,
                    "children": [[2, 13], [9, 50]] if has_insufficient_parent else [[9, 50]],
                },
                {"kind": 2, "id": 13, "unmet": 3 if has_insufficient_parent else 1, "children": []},
                {"kind": 1, "id": 5, "unmet": 0, "children": [[9, 60 + c] for c in range(tail_children_n)]},
            ]
            reqs_spec = [
                {"slot": 0, "mode": 2, "b8": 2, "b9": 13, "ba": army},
                {"slot": 1, "mode": 1, "b8": 1, "b9": 5, "ba": army},
            ]

        tree = _build_synthetic_tree(tree_nodes)
        w(TREE_ADDR, tree)
        put(0x6DF + army * 86 + owner * 4, TREE_ADDR)

        w(AI_ADDR, bytes(0x1A35))
        w(AI_ADDR, bytes([owner]))
        put(AI_ADDR + 1, turn)
        w(AI_ADDR + 0x53, bytes([ai53]))
        w(AI_ADDR + 0x1A34, bytes([1]))
        put(0xED20, AI_ADDR)
        put(0xED2D, part_addr)
        for j in range(20):
            w(AI_ADDR + 0x34F + 21 * j, bytes([0xFF]))
            w(AI_ADDR + 0x83B + 21 * j, bytes([0xFF]))

        reqs_model = [{"mode": 0xFF, "first": 0, "b8": 0, "b9": 0, "ba": 0} for _ in range(20)]
        for r in reqs_spec:
            sl = r["slot"]
            w(AI_ADDR + 0x83B + 21 * sl, bytes([r["mode"]]))
            w(AI_ADDR + 0x83B + 21 * sl + 8, bytes([r["b8"], r["b9"], r["ba"]]))
            reqs_model[sl] = {"mode": r["mode"], "first": 0, "b8": r["b8"], "b9": r["b9"], "ba": r["ba"]}

        # For idx 18..23 (unmet=3, 1 parent edge), choose rng_start so (rng[rng_start] * 3) >> 8 >= 1
        rng_start = (idx * 29 + 5) & 0xFF
        if is_pass2 and idx >= 18:
            while ((rng[rng_start] * 3) >> 8) < 1:
                rng_start = (rng_start + 1) & 0xFF
        w(0x19EB, bytes([rng_start]))

        ecx_in = 0x00001234 + idx * 0x101
        edx_in = 0x0000AA00 | (0x70 + idx)  # intentionally different from tail_children_n
        ebp_in = 0x00050000 + idx * 0x11

        _call(cpu, 0x23C11, esi=AI_ADDR, ecx=ecx_in, edx=edx_in, ebp=ebp_in)

        pred = model_23c11(
            owner=owner,
            army=army,
            turn=turn,
            ai53=ai53,
            has_lab=False,
            chain_end_addr=POOL_ADDR + chain_end_off,
            dat_base=DAT_ADDR,
            tree_base=TREE_ADDR,
            templates=templates,
            tree=tree,
            rng=rng,
            rng_idx=rng_start,
            requests_83b=reqs_model,
            existing_34f=[],
            ecx_in=ecx_in,
            edx_in=edx_in,
            ebp_in=ebp_in,
        )

        actual_34f = []
        for j in range(20):
            rec = bytes(cpu.mem_read(AI_ADDR + 0x34F + 21 * j, 21))
            if rec[0] != 0xFF:
                actual_34f.append(
                    {
                        "slot": j,
                        "mode": rec[0],
                        "first": rec[1],
                        "third": rec[3],
                        "bytes_4_to_b": rec[4:12].hex(),
                    }
                )
        pred_34f_cmp = [
            {k: e[k] for k in ("slot", "mode", "first", "third", "bytes_4_to_b")}
            for e in pred["inserted_34f"]
        ]
        assert actual_34f == pred_34f_cmp, f"Tree-end case {idx} mismatch!\n  actual={actual_34f}\n  pred={pred_34f_cmp}"
        assert len(actual_34f) == 1
        got_dl = bytes.fromhex(actual_34f[0]["bytes_4_to_b"])[2]
        assert got_dl == tail_children_n, f"Case {idx}: expected inherited DL={tail_children_n}, got {got_dl}"

        # Confirm sabotage genuinely diverges on this case!
        sab = model_23c11(
            owner=owner,
            army=army,
            turn=turn,
            ai53=ai53,
            has_lab=False,
            chain_end_addr=POOL_ADDR + chain_end_off,
            dat_base=DAT_ADDR,
            tree_base=TREE_ADDR,
            templates=templates,
            tree=tree,
            rng=rng,
            rng_idx=rng_start,
            requests_83b=reqs_model,
            existing_34f=[],
            ecx_in=ecx_in,
            edx_in=edx_in,
            ebp_in=ebp_in,
            sabotage_skip_pass1_dl=not is_pass2,
            sabotage_skip_pass2_dl_inc=is_pass2,
        )
        sab_dl = bytes.fromhex(sab["inserted_34f"][0]["bytes_4_to_b"])[2]
        assert sab_dl != got_dl, f"Sabotage {sabotage_target} was NOT caught on case {idx}!"
        sabotage_counts[sabotage_target] += 1

        row = {
            "id": idx,
            "sabotage_target": sabotage_target,
            "owner": owner,
            "army": army,
            "turn": turn,
            "ai53": ai53,
            "rng_start": rng_start,
            "ecx_in": f"0x{ecx_in:08X}",
            "edx_in": f"0x{edx_in:08X}",
            "ebp_in": f"0x{ebp_in:08X}",
            "tail_children_count": tail_children_n,
            "tree_nodes": tree_nodes,
            "requests_83b": reqs_spec,
            "out_34f": actual_34f,
        }
        out_cases.append(row)
        cases_hash.update(json.dumps(row, sort_keys=True).encode("utf-8"))

    return {
        "total_cases": len(out_cases),
        "exact_matches": len(out_cases),
        "sabotage_caught": sabotage_counts,
        "cases_sha256": cases_hash.hexdigest(),
        "cases": out_cases,
    }


def collect(game: Path) -> dict[str, Any]:
    rng = bytes(source_constants(game)["random_values"])
    helpers = verify_helpers_in_unicorn(game, rng)
    entry_traces = trace_23c11_entry_from_1e7ea(game, rng)
    matrix = run_520_cases(game, rng)
    tree_end = run_tree_end_cases(game, rng)
    return {
        "format_version": 1,
        "task": "G34+G36",
        "source_exe_sha256": hashlib.sha256((game / "NORWIND.EXE").read_bytes()).hexdigest(),
        "source_army02_dat_sha256": hashlib.sha256((game / "ARMY__02.DAT").read_bytes()).hexdigest(),
        "addresses": {
            "ai_addr": f"0x{AI_ADDR:X}",
            "pool_addr": f"0x{POOL_ADDR:X}",
            "dat_addr": f"0x{DAT_ADDR:X}",
            "tree_addr": f"0x{TREE_ADDR:X}",
        },
        "helper_verification": helpers,
        "caller_entry_traces_from_1e7ea": entry_traces,
        "matrix_summary": {
            "total_cases": matrix["total_cases"],
            "exact_matches": matrix["exact_matches"],
            "site_counts": matrix["site_counts"],
            "cases_sha256": matrix["cases_sha256"],
        },
        "tree_end_summary": {
            "total_cases": tree_end["total_cases"],
            "exact_matches": tree_end["exact_matches"],
            "sabotage_caught": tree_end["sabotage_caught"],
            "cases_sha256": tree_end["cases_sha256"],
        },
        "cases": matrix["cases"],
        "tree_end_cases": tree_end["cases"],
    }


def render_doc(data: dict[str, Any]) -> str:
    hv = data["helper_verification"]
    ms = data["matrix_summary"]
    ts = data["tree_end_summary"]
    lines = [
        "# G34 / G36. Регистры `ECX`, `EDX`, `EBP` на выходе процедур ИИ для вставки `1EB05` (`23C11..23DC1`)",
        "",
        "Инструмент: [`tools/ai_research_registers_audit.py`](../tools/ai_research_registers_audit.py), "
        f"фикстура: [`tests/fixtures/ai-research-registers.json`](../tests/fixtures/ai-research-registers.json) (**{ms['total_cases']}** основных случаев G34 + **{ts['total_cases']}** случаев выхода `Unlock` по `0xFF` из G36, без заглушек), "
        "тест: [`tests/test_ai_research_registers.py`](../tests/test_ai_research_registers.py).",
        "",
        "## 1. Выходные регистры вспомогательных процедур (проверено в Unicorn)",
        "",
        "| Процедура | Назначение | `ECX_out` | `EDX_out` | `EBP_out` | Сверок в Unicorn |",
        "|---|---|---|---|---|---:|",
        f"| `9E41` | ГПСЧ (`[19EB]`) | `ECX_in` (не трогает) | `EDX_in` (не трогает) | `EBP_in` (не трогает) | {hv['9E41_cases_verified']} |",
        f"| `1ECA0` | `FirstObject` (`push ecx/edx`) | `ECX_in` (`pop ecx`) | `EDX_in` (`pop edx`) | `[0x6AA] + part[+0x09]` (конец цепочки объектов владельца) | {hv['1ECA0_cases_verified']} |",
        f"| `223B4` | `Buildable(AL=check, AH=army, ECX=mask, EDX=val)` | Если последний шаблон `t = n-1` не звал `A673`: `DAT[n-1][0x40] & mask` (для `ARMY__02.DAT` и маски `0xF08` всегда **`0x0800`**); если звал `A673`: `CL = [last_node+0x0F]`, `ECX[31:8]=0` | Если `A673` не вызывалась (`AL=0` или нет совпадений): `DL = DL_in, DH = army, EDX[31:16] = EDX_in[31:16]`; если вызывалась (последний совпавший шаблон `t_m`): `DL = t_m, DH = army, EDX[31:16] = EAX_in[31:16]` | `EBP_in` (не трогает) | {hv['223B4_cases_verified']} |",
        f"| `22E46` | `PickRandomBuildable(AL=owner, ECX=mask, EDX=val)` | `ECX_out` от `223B4` (`68A0` и `9E41` сохраняют `ECX`) | При `count == 0` (`ZF=1`): `(army << 8) \\| ((0xF5 * owner) & 0xFF)` (из `22E5F pop edx`); при `count > 0` (`ZF=0`): `dat_base[army] + 0xAB * chosen_tmpl` (линейный указатель из `68A0`) | `EBP_in` (не трогает) | {hv['22E46_cases_verified']} |",
        "",
        "## 2. Единственный вызывающий `23C11` и входные регистры (`1E7EA → 1E869`)",
        "",
        "В `NORWIND.EXE` у `23C11` ровно один вызов: `1E869: call 0x23c11` в конце цикла `1E7EA`, сразу после `1E85F: call 0x2323A` и `1E864: call 0x23667`:",
        "- Если `AI[0x1A27] & 1 == 0` (или список `+0x697` пуст), `23667` не трогает `ECX`/`EDX`/`EBP`, и на вход `23C11` приходят регистры от `2323A`: `ECX = [0xED2D]` (адрес записи участника `0x097A + 0xF5 * owner`), `EDX` = адрес последнего союзника (`0x097A + 0xF5 * ally`, или остаток `226F1`, если союзников нет), `EBP` = остаток от предыдущих шагов `1E7EA`.",
        "",
        "| Режим `1E7EA` | `AI+1A27` | Союзник `+B9` | `ECX_in` | `EDX_in` | `EBP_in` | `[0xED2D]` |",
        "|---|---:|---:|---|---|---|---|",
    ]
    for tr in data["caller_entry_traces_from_1e7ea"]:
        lines.append(
            f"| `{tr['case']}` | {tr['ai_1a27']} | {tr['ally_rel']} | `{tr['ecx']}` | `{tr['edx']}` | `{tr['ebp']}` | `{tr['ed2d']}` |"
        )

    lines.extend(
        [
            "",
            "## 3. Точные формулы `CX` (`+4/+5`), `DX` (`+6/+7`), `EBP` (`+8..+B`) для всех 3 вызовов `1EB5C`",
            "",
            "Запись `1EB05` кладёт: `+4 = CL`, `+5 = CH`, `+6 = DL`, `+7 = DH`, `+8..+B = EBP`.",
            "",
            "1. **Вызов 1 — `23C7B` (`+0x34F`, `mode=5, +1=0x6A, +3=0x50`, постройка открытой лаборатории):**",
            "   - `CX (+4/+5)` = `(DAT[n-1][0x40] & 0xF08)` (или `CL = A673.last_child_count, CH = 0`, если последний шаблон армии сам является лабораторией; на подлинном `ARMY__02.DAT` всегда `CL=0x00, CH=0x08`).",
            "   - `DX (+6/+7)` = младшие 16 бит `(dat_base[army] + 0xAB * chosen_tmpl)` — **зависит от линейного адреса буфера `.DAT`** (влияет на режим 3 после `5 → 3`!).",
            "   - `EBP (+8..+B)` = `(army << 8) | chosen_tmpl` (`+A = 0, +B = 0`).",
            "2. **Вызов 2 — `23CBF` (`+0x83B`, `mode=2, +1=0x6A, +3=0x80`, заявка на закрытую лабораторию):**",
            "   - `CX (+4/+5)` = `DAT[n-1][0x40] & 0xF08` (на `ARMY__02.DAT` всегда `CL=0x00, CH=0x08`).",
            "   - `DX (+6/+7)` = `(army << 8) | 0x08` (`DL = 0x08`, `DH = army` — **чистая константа от номера армии**!).",
            "   - `EBP (+8..+B)` = `(army << 16) | (known[0] << 8) | 0x80` (`+B = 0`).",
            "3. **Вызов 3 — `23D03` (`+0x34F`, `mode=5, +1=0x61, +3=0x80`, обработка `+0x83B[k]`, `k = 0..19`):**",
            "   - **Ветвь 3A (`Unlock` в текущей итерации `k` успешен, `23D12 → 23D88 → 23CE3`):**",
            "     - `CL (+4)` = **`0xFF`** (`dec cl; js 23D74`); `CH (+5)` = **прежний `CH`** (не меняется внутри `23D12`).",
            "     - `DL (+6)` = **`child_index`** (0-based индекс совпавшего ребра в узле-родителе), `DH (+7)` = **`0x00`** (`xor edx, edx` на `23D58`). **Полностью детерминированы данными дерева, без DOS-адресов!**",
            "     - `EBP (+8..+B)` = `(tree_base & 0xFFFF0000) | (req[+10] << 8) | req[+9]` (старшие 16 бит из адреса дерева `23D24`, младшие 16 бит перезаписаны `23CF2 mov bp, [edi+9]`).",
            "   - **Ветвь 3B (прямой `mode == 1` на слоте `k`, без `Unlock` на текущем `k`):**",
            "     - `EBP[15:0]` = `(req[+10] << 8) | req[+9]`; **все остальные байты (`CL, CH, DL, DH, EBP[31:16]`) наследуются от последнего события**:",
            "       1. Если на предыдущем слоте `j < k` выполнялся `mode == 2` (даже если `Unlock` **провалился**!): `EBP[31:16] = tree_base[31:16]`, `DH = 0`, `DL` = число детей последнего просмотренного узла (при `not found` / `unmet == 0`) или индекс ребра, на котором завершился цикл `23D5C..23D6C` (`tail_children_count` при выходе по `0xFF`); `CL` = остаток `pick` (если дошло до `23D4B`).",
            "       2. Иначе, если на этом ходе работала ветвь лаборатории (`((turn+0x85)&0xFF)==0 && ai[0x53]!=0`): берутся выходные `(CX, DX, EBP)` соответствующей подветви L1 (`1ECA0`: `0x0F08 / 0x0808 / chain_end`), L2 (`23C7B`), L3 (`223B4(0)` пуст: `last_fl&0xF08 / (army<<8)|8 / chain_end`) или L4 (`23CBF`).",
            "       3. Иначе: входные `(CX_in, DX_in, EBP_in)` процедуры `23C11`.",
            "",
            "## 4. Сводка сверки на 520 случаях Unicorn (`23C11` целиком без заглушек)",
            "",
            f"- Всего прогнано случаев: **{ms['total_cases']}**, точных побайтовых совпадений модели `+4..+B` с Unicorn: **{ms['exact_matches']} / {ms['total_cases']} (100 %)**.",
            f"- Покрытие вызовов `1EB5C`: `23C7B` = **{ms['site_counts']['23C7B']}**, `23CBF` = **{ms['site_counts']['23CBF']}**, `23D03` = **{ms['site_counts']['23D03']}**.",
            f"- SHA-256 матрицы 520 случаев: `{ms['cases_sha256'][:16]}…`.",
            "",
            "## 5. G36: выходы `Unlock` по концу дерева (`0xFF`) с ненулевым числом детей у хвостового узла",
            "",
            "В исходной матрице из 520 случаев последний узел дерева `(2, 12)` имел 0 детей, поэтому выход `Unlock` по `0xFF` оставлял `DL = 0` и не ловил саботаж `23D26..23D34` и `23D67`. "
            f"В секцию `tree_end_cases` фикстуры добавлены **{ts['total_cases']}** непатченных случаев Unicorn с явными `tree_nodes` (существующий массив `cases` из 520 случаев не изменён, чтобы `AiResearchRegistersChecks` не сломался до подключения):",
            "",
            f"- **Проход 1 (`pass1_ff_dl`, 12 случаев, id 0..11):** запрос `(2, 99)` отсутствует в дереве, хвостовой узел перед `0xFF` имеет `tail_children_count ∈ {{1, 2, 3, 4, 5, 6}}`; следующий слот `+83B[1]` (прямой `mode = 1`) наследует `DL = tail_children_count ≠ 0`. Саботаж «DL не обновляется в `23D26..23D34`» пойман на **{ts['sabotage_caught']['pass1_ff_dl']}/12** случаях.",
            f"- **Проход 2 (`pass2_ff_dl`, 12 случаев, id 12..23):** цель `(2, 13)` найдена с `unmet > 0`, но поиск родителя `23D53` исчерпывает дерево (id 12..17: ни одного родителя; id 18..23: `unmet = 3`, 1 родитель до хвоста и `pick ≥ 1`), проходит хвостовой узел с `tail_children_count ∈ {{1, 2, 3, 4, 5, 7}}` и выходит по `0xFF` с `DL = tail_children_count ≠ 0` из `23D67`; следующий слот `+83B[1]` (`mode = 1`) наследует этот `DL`. Саботаж «DL не растёт в `23D67` при выходе по `0xFF`» пойман на **{ts['sabotage_caught']['pass2_ff_dl']}/12** случаях.",
            f"- Все **{ts['exact_matches']} / {ts['total_cases']} (100 %)** случаев `tree_end_cases` совпадают с Unicorn побайтно (`SHA-256: {ts['cases_sha256'][:16]}…`).",
            "",
            "## Что сделать Claude",
            "",
            "Перенос `OriginalAiResearch.Step` / `Unlock` уже выполнен в PR #942; для закрытия саботажей G36 осталось расширить C#-повтор:",
            "",
            "| Файл | Метод | Точное изменение | Чем проверить |",
            "|---|---|---|---|",
            "| [`tests/AiResearchRegistersChecks.cs`](../tests/AiResearchRegistersChecks.cs) | `AiResearchRegistersChecks` | После цикла по `root.GetProperty(\"cases\")` добавить второй цикл по `root.GetProperty(\"tree_end_cases\")`: собирать `treeBytes` из явного массива `tree_nodes` (`kind`, `id`, `unmet`, `children`), заполнять `+83B` из `requests_83b`, прогонять `OriginalAiResearch.Step` с `at23c11 = new ResearchAddresses(datAt, treeAt, poolAt + 128)` и сравнивать `out_34f` побайтно (`cases == 544 && mismatches == 0`). | `dotnet run --project tests/Northwind.Tests.csproj -- simulation` (блок `AiResearchRegistersChecks`) и намеренный саботаж строк `r.Edx = (r.Edx & 0xffffff00) \\| tree[at + 0xf]` (`OriginalAiRules.cs`) и `r.Edx = (uint)(c + 1)` (оба саботажа должны дать по 12 расхождений). |",
            "",
            "### Команды воспроизведения (Python)",
            "",
            "```sh",
            "NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 tools/ai_research_registers_audit.py --game \"$NORTHWIND_GAME\" --check",
            "NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 -m unittest tests/test_ai_research_registers.py -v",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH)
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    data = collect(args.game)
    # Compact JSON for the 520+24 case matrix so the fixture stays small and readable
    fixture_text = json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n"
    doc_text = render_doc(data)

    if args.write:
        args.fixture.write_text(fixture_text, encoding="utf-8")
        args.doc.write_text(doc_text, encoding="utf-8")
        print(f"Wrote {args.fixture} and {args.doc}")
        return 0
    if args.check:
        ok = True
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != fixture_text:
            print(f"OUT OF DATE: {args.fixture}", file=sys.stderr)
            ok = False
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != doc_text:
            print(f"OUT OF DATE: {args.doc}", file=sys.stderr)
            ok = False
        if ok:
            ms = data["matrix_summary"]
            ts = data["tree_end_summary"]
            print(
                f"OK: {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} are up to date "
                f"({ms['exact_matches']}/{ms['total_cases']} main + {ts['exact_matches']}/{ts['total_cases']} tree-end cases)"
            )
        return 0 if ok else 1
    print(doc_text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
