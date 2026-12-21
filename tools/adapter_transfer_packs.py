#!/usr/bin/env python3
"""G60: Mechanical transfer packs for 5 high-impact adapters from G49.

Executes >= 100 real unpatched Unicorn x86 cases per adapter (500 total) and emits:
  - tests/fixtures/adapter-transfer-packs.json (compact case hashes + sample I/O)
  - docs/adapter-transfer-packs.md (original addresses, record fields, already-ported
    C# targets, verification commands, and 'Что сделать Claude')

No raw EXE/DAT bytes or disassembly listings are committed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import struct
import sys
from typing import Any

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc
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

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects  # noqa: E402

DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
DEFAULT_FIXTURE = ROOT / "tests/fixtures/adapter-transfer-packs.json"
DEFAULT_DOC = ROOT / "docs/adapter-transfer-packs.md"

CODE_BASE = 0x00100000
DATA_BASE = 0x00000000
POOL_BASE = 0x00200000
ROUTE_BASE = 0x00220000
DAT_BASE = 0x00240000
STACK_TOP = 0x0030F000
STOP_ADDR = 0x00400000

CASES_PER_PACK = 100


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _make_uc(le1: bytes, le2: bytes) -> Uc:
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA_BASE, 0x00010000)
    uc.mem_map(CODE_BASE, 0x00040000)
    uc.mem_map(POOL_BASE, 0x00080000)
    uc.mem_map(0x00300000, 0x00010000)
    uc.mem_map(STOP_ADDR, 0x00001000)
    uc.mem_write(DATA_BASE, le2)
    uc.mem_write(CODE_BASE, le1)
    uc.mem_write(STOP_ADDR, b"\xc3")
    return uc


def _call_range(uc: Uc, start_off: int, stop_addr: int, regs: dict[int, int] | None = None) -> None:
    uc.mem_write(STACK_TOP, struct.pack("<I", STOP_ADDR))
    uc.reg_write(UC_X86_REG_ESP, STACK_TOP)
    uc.reg_write(UC_X86_REG_EFLAGS, 2)
    for r, v in (regs or {}).items():
        uc.reg_write(r, v)
    uc.emu_start(CODE_BASE + start_off, stop_addr, count=100_000)
    if uc.reg_read(UC_X86_REG_EIP) != stop_addr:
        raise RuntimeError(f"LE:1 0x{start_off:X} stopped at 0x{uc.reg_read(UC_X86_REG_EIP):X}, expected 0x{stop_addr:X}")


def _pack1_route_cursor_8120(uc: Uc, le2: bytes, rng: random.Random, sabotage: bool = False) -> dict[str, Any]:
    digest = hashlib.sha256()
    samples: list[dict[str, Any]] = []
    for i in range(CASES_PER_PACK):
        uc.mem_write(DATA_BASE, le2)
        uc.mem_write(0x06B6, struct.pack("<I", ROUTE_BASE))
        init_pool = bytearray([0x11 + (k % 0x70) for k in range(0x800)])
        uc.mem_write(ROUTE_BASE, bytes(init_pool))
        cursor = 0xFFFFFFFF if i % 10 == 0 else (0 if i == 1 else rng.randrange(0, 0x400))
        if sabotage and cursor == 0:
            cursor = 0x80  # shifts cleared block from 0x00 to 0x40
        rec = bytearray(0x40)
        struct.pack_into("<I", rec, 0x28, cursor)
        uc.mem_write(POOL_BASE, bytes(rec))
        _call_range(uc, 0x8120, STOP_ADDR, {UC_X86_REG_ESI: POOL_BASE})
        after_pool = bytes(uc.mem_read(ROUTE_BASE, 0x800))
        after_cursor = struct.unpack("<I", bytes(uc.mem_read(POOL_BASE + 0x28, 4)))[0]
        cleared_offsets = [k for k in range(0x800) if after_pool[k] != init_pool[k]]
        digest.update(struct.pack("<I", after_cursor))
        for off in cleared_offsets[:4]:
            digest.update(struct.pack("<I", off))
        digest.update(bytes([len(cleared_offsets)]))
        if i < 4:
            samples.append({
                "case": i,
                "cursor_in": f"0x{cursor:08X}",
                "cursor_out": f"0x{after_cursor:08X}",
                "cleared_block_offset": cleared_offsets[0] if cleared_offsets else None,
            })
    return {
        "id": "pack1_route_cursor_8120",
        "adapter": "scripts/Skirmish.cs (RebuildRoute / OriginalWalkEnd) & scripts/SkirmishRoute.cs (Clear)",
        "le1_addr": "LE:1 0x8120..0x813D",
        "ported_target": "OriginalRoutePool.Release (scripts/OriginalRoutePool.cs)",
        "inputs": "ESI=record ptr, record[+28]=cursor u32, [0x6B6]=route pool base",
        "outputs": "if cursor!=FFFFFFFFh: pool[(cursor>>1)&~3Fh]=FFh, record[+28]=FFFFFFFFh",
        "case_count": CASES_PER_PACK,
        "sha256": digest.hexdigest(),
        "samples": samples,
    }


def _pack2_population_step_d40c(uc: Uc, le2: bytes, rng: random.Random) -> dict[str, Any]:
    digest = hashlib.sha256()
    samples: list[dict[str, Any]] = []
    for i in range(CASES_PER_PACK):
        uc.mem_write(DATA_BASE, le2)
        n_parts = rng.randint(1, 4)
        clock = rng.randrange(0, 2048)
        uc.mem_write(0x06C6, bytes([n_parts]))
        uc.mem_write(0x1CA9, struct.pack("<I", clock))
        part_in = []
        for p in range(n_parts):
            idle = rng.randrange(0, 120)
            busy = rng.randrange(0, 120)
            farms = rng.randrange(0, 140)
            cap = rng.randrange(0, 200)
            base = 0x097A + p * 0xF5
            uc.mem_write(base + 0x24, struct.pack("<IIII", idle, busy, farms, cap))
            part_in.append((idle, busy, farms, cap))
        _call_range(uc, 0xD40C, STOP_ADDR)
        part_out = []
        for p in range(n_parts):
            base = 0x097A + p * 0xF5
            vals = struct.unpack("<IIII", bytes(uc.mem_read(base + 0x24, 16)))
            part_out.append(vals)
            digest.update(struct.pack("<IIII", *vals))
        if i < 4:
            samples.append({
                "case": i,
                "clock": clock,
                "participants": n_parts,
                "p0_in_24_30": list(part_in[0]),
                "p0_out_24": part_out[0][0],
            })
    return {
        "id": "pack2_population_step_d40c",
        "adapter": "scripts/SkirmishPopulation.cs (PopulationStep)",
        "le1_addr": "LE:1 0xD40C..0xD452",
        "ported_target": "OriginalParticipantStats.Step (scripts/OriginalParticipantStats.cs)",
        "inputs": "[0x6C6]=count, [0x1CA9]=clock, participant[+24]=idle, [+28]=busy, [+2C]=support, [+30]=cap",
        "outputs": "mask = (0x3FF >> (min(support,100) >> 5)) | 1; if (clock & mask)==0 and idle+busy<cap: idle++",
        "case_count": CASES_PER_PACK,
        "sha256": digest.hexdigest(),
        "samples": samples,
    }


def _pack3_selection_switch_6a73(uc: Uc, le2: bytes, rng: random.Random) -> dict[str, Any]:
    # Intercept UI sinks DF2A, 670F, 6EB2, DEE4, D182 cleanly so pure state transitions execute unpatched.
    sinks = {CODE_BASE + off for off in (0xDF2A, 0x670F, 0x6EB2, 0xDEE4, 0xD182)}

    def on_sink(cpu: Uc, addr: int, _sz: int, _ud: Any) -> None:
        if addr in sinks:
            sp = cpu.reg_read(UC_X86_REG_ESP)
            ret_addr = struct.unpack("<I", bytes(cpu.mem_read(sp, 4)))[0]
            cpu.reg_write(UC_X86_REG_ESP, sp + 4)
            cpu.reg_write(UC_X86_REG_EIP, ret_addr)

    hook = uc.hook_add(UC_HOOK_CODE, on_sink)
    digest = hashlib.sha256()
    samples: list[dict[str, Any]] = []
    try:
        for i in range(CASES_PER_PACK):
            uc.mem_write(DATA_BASE, le2)
            prev_1c87 = rng.randrange(0, 256)
            prev_1c89 = rng.randrange(0, 2)
            prev_1a1b = rng.randrange(0, 2)
            uc.mem_write(0x1C87, bytes([prev_1c87]))
            uc.mem_write(0x1C89, bytes([prev_1c89]))
            uc.mem_write(0x1A1B, bytes([prev_1a1b]))
            uc.mem_write(0x1969, struct.pack("<I", POOL_BASE))
            uc.mem_write(POOL_BASE, bytes(0x40))
            if i % 2 == 0:
                _call_range(uc, 0x6A73, STOP_ADDR)
                mode = "single_6a73"
            else:
                _call_range(uc, 0x6ACD, STOP_ADDR)
                mode = "group_6acd"
            out = (
                bytes(uc.mem_read(0x1C87, 1))[0],
                bytes(uc.mem_read(0x1C89, 1))[0],
                bytes(uc.mem_read(0x1A1B, 1))[0],
                struct.unpack("<I", bytes(uc.mem_read(0x1969, 4)))[0],
            )
            digest.update(struct.pack("<BBBI", *out))
            if i < 4:
                samples.append({
                    "case": i,
                    "mode": mode,
                    "in_1c87_1c89": [prev_1c87, prev_1c89],
                    "out_1c87_1c89_1a1b": [out[0], out[1], out[2]],
                    "out_1969_is_zero": out[3] == 0,
                })
    finally:
        uc.hook_del(hook)
    return {
        "id": "pack3_selection_switch_6a73",
        "adapter": "scripts/SkirmishMain.cs (IssueOrder / selection switch)",
        "le1_addr": "LE:1 0x6A73 / 0x6ACD",
        "ported_target": "OriginalUnitActions.F6A73 / F6ACD (scripts/OriginalUnitActions.cs)",
        "inputs": "[0x1C87], [0x1C89], [0x1A1B], [0x1969]",
        "outputs": "6A73: [1C89]=0,[1A1B]=1; 6ACD: [1C89]=1,[1969]=0,[1A1B]=1 (preserves [1C87])",
        "case_count": CASES_PER_PACK,
        "sha256": digest.hexdigest(),
        "samples": samples,
    }


def _pack4_template_lookup_6885(uc: Uc, le2: bytes, dat2: bytes, rng: random.Random) -> dict[str, Any]:
    uc.mem_write(DAT_BASE, dat2[2:])
    n_templates = struct.unpack_from("<H", dat2, 0)[0] // 171
    digest = hashlib.sha256()
    samples: list[dict[str, Any]] = []
    for i in range(CASES_PER_PACK):
        uc.mem_write(DATA_BASE, le2)
        army = rng.randrange(0, 6)
        tmpl = rng.randrange(0, n_templates)
        uc.mem_write(0x06CE + army * 0x56, struct.pack("<I", DAT_BASE))
        rec = bytearray(0x40)
        rec[0] = army
        rec[0x0E] = tmpl
        uc.mem_write(POOL_BASE, bytes(rec))
        _call_range(uc, 0x6885, STOP_ADDR, {UC_X86_REG_ESI: POOL_BASE})
        edi = uc.reg_read(UC_X86_REG_EDI)
        expected = DAT_BASE + tmpl * 171
        if edi != expected:
            raise ValueError(f"6885 mismatch: got 0x{edi:X}, expected 0x{expected:X}")
        digest.update(struct.pack("<I", edi - DAT_BASE))
        if i < 4:
            samples.append({"case": i, "army": army, "template": tmpl, "dat_offset": edi - DAT_BASE})
    return {
        "id": "pack4_template_lookup_6885",
        "adapter": "scripts/SkirmishActionWorld.cs / scripts/OriginalUnitActions.cs",
        "le1_addr": "LE:1 0x6885..0x689F",
        "ported_target": "OriginalUnitActions.TemplateOffset (scripts/OriginalUnitActions.cs)",
        "inputs": "ESI=record ptr, record[+00]=army (0..5), record[+0E]=template, [0x6CE+army*56h]=DAT base",
        "outputs": "EDI = DAT_base + template * 171",
        "case_count": CASES_PER_PACK,
        "sha256": digest.hexdigest(),
        "samples": samples,
    }


def _pack5_step_admission_7c63(uc: Uc, le2: bytes, dat2: bytes, rng: random.Random) -> dict[str, Any]:
    uc.mem_write(DAT_BASE, dat2[2:])
    n_templates = struct.unpack_from("<H", dat2, 0)[0] // 171
    digest = hashlib.sha256()
    samples: list[dict[str, Any]] = []
    for i in range(CASES_PER_PACK):
        uc.mem_write(DATA_BASE, le2)
        army = rng.randrange(0, 6)
        owner = rng.randrange(0, 4)
        tmpl = rng.randrange(0, n_templates)
        layer = rng.randrange(0, 3)
        map_w = rng.choice([24, 32, 48, 64])
        map_h = rng.choice([24, 32, 48, 64])
        uc.mem_write(0x06CE + army * 0x56, struct.pack("<I", DAT_BASE))
        uc.mem_write(0x098C + owner * 0xF5, struct.pack("<I", 0x100 + owner))
        uc.mem_write(0x18CE, struct.pack("<III", 0x260000, 0x270000, 0x280000))
        uc.mem_write(0x18DE, struct.pack("<II", map_w, map_h))
        rec = bytearray(0x40)
        rec[0] = army
        rec[3] = owner
        rec[0x0D] = layer
        rec[0x0E] = tmpl
        uc.mem_write(POOL_BASE, bytes(rec))
        _call_range(uc, 0x7C63, CODE_BASE + 0x7CE1, {UC_X86_REG_ESI: POOL_BASE, UC_X86_REG_EAX: i & 1})
        out = (
            bytes(uc.mem_read(0x2753, 1))[0],
            struct.unpack("<I", bytes(uc.mem_read(0x1C49, 4)))[0] - DAT_BASE,
            struct.unpack("<I", bytes(uc.mem_read(0x2798, 4)))[0],
            bytes(uc.mem_read(0x2741, 1))[0],
            bytes(uc.mem_read(0x2750, 1))[0],
            bytes(uc.mem_read(0x273F, 1))[0],
            bytes(uc.mem_read(0x2740, 1))[0],
            bytes(uc.mem_read(0x2748, 1))[0],
            bytes(uc.mem_read(0x2749, 1))[0],
        )
        digest.update(struct.pack("<BIIBBBBBB", *out))
        if i < 4:
            samples.append({
                "case": i,
                "army": army,
                "owner": owner,
                "template": tmpl,
                "layer": layer,
                "map": [map_w, map_h],
                "out_w_h_273f_2740": [out[5], out[6]],
                "out_bounds_2748_2749": [out[7], out[8]],
            })
    return {
        "id": "pack5_step_admission_7c63",
        "adapter": "scripts/Skirmish.cs (StepAdmission)",
        "le1_addr": "LE:1 0x7C63..0x7CE0 (prefix)",
        "ported_target": "OriginalMovementAdmission / OriginalPathfinder (scripts/OriginalPathfinder.cs)",
        "inputs": "AL=flag, ESI=record ptr, [0x6CE+army*56h], [0x98C+owner*F5h], [0x18CE..18E5]",
        "outputs": "[2753]=AL, [1C49]=DAT_rec, [2798]=hostiles, [2741]=DAT[+3F], [2750]=layer, [273F..2740]=W/H, [2748..2749]=maxY/maxX",
        "case_count": CASES_PER_PACK,
        "sha256": digest.hexdigest(),
        "samples": samples,
    }


def build_report(game_dir: Path, sabotage_pack1: bool = False) -> dict[str, Any]:
    exe = (game_dir / "NORWIND.EXE").read_bytes()
    exe_sha = sha256_hex(exe)
    if exe_sha != EXE_SHA256:
        raise ValueError(f"Unexpected NORWIND.EXE sha256: {exe_sha}")
    _, objects = read_le_objects(exe, INNER_MZ)
    le1 = next(o["payload"] for o in objects if o["index"] == 1)
    le2 = next(o["payload"] for o in objects if o["index"] == 2)
    dat2 = (game_dir / "ARMY__02.DAT").read_bytes()

    uc = _make_uc(le1, le2)
    rng = random.Random(0x60A0)
    packs = [
        _pack1_route_cursor_8120(uc, le2, rng, sabotage=sabotage_pack1),
        _pack2_population_step_d40c(uc, le2, rng),
        _pack3_selection_switch_6a73(uc, le2, rng),
        _pack4_template_lookup_6885(uc, le2, dat2, rng),
        _pack5_step_admission_7c63(uc, le2, dat2, rng),
    ]
    return {
        "format_version": 1,
        "task": "G60",
        "exe_sha256": exe_sha,
        "pack_count": len(packs),
        "total_cases": sum(p["case_count"] for p in packs),
        "packs": packs,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# G60. Пакеты переноса для пяти главных адаптеров",
        "",
        "Генератор: [adapter_transfer_packs.py](../tools/adapter_transfer_packs.py), "
        "фикстура: [adapter-transfer-packs.json](../tests/fixtures/adapter-transfer-packs.json), "
        "тест: [test_adapter_transfer_packs.py](../tests/test_adapter_transfer_packs.py).",
        "",
        f"Всего пакетов: **{report['pack_count']}**, всего реальных Unicorn-случаев (непатченный `LE:1`): **{report['total_cases']}** (по **{CASES_PER_PACK}** на адаптер).",
        "",
        "## Сводная таблица",
        "",
        "| Пакет | Адаптер C# | Адрес `LE:1` | Перенесённая цель | Случаев | `SHA-256` |",
        "|---|---|---|---|---:|---|",
    ]
    for p in report["packs"]:
        lines.append(f"| `{p['id']}` | `{p['adapter']}` | `{p['le1_addr']}` | `{p['ported_target']}` | {p['case_count']} | `{p['sha256'][:12]}…` |")

    lines.extend(["", "## Контракты входов и выходов", ""])
    for p in report["packs"]:
        lines.extend([
            f"### `{p['id']}` (`{p['le1_addr']}`)",
            "",
            f"- **Адаптер:** `{p['adapter']}`",
            f"- **Перенесённая цель:** `{p['ported_target']}`",
            f"- **Входы:** {p['inputs']}",
            f"- **Выходы:** {p['outputs']}",
            f"- **Unicorn-случаев:** **{p['case_count']}**, `SHA-256`: `{p['sha256']}`",
            "",
        ])

    lines.extend([
        "## Что сделать Claude",
        "",
        "- **Файлы:** `scripts/Skirmish.cs`, `scripts/SkirmishPopulation.cs`, `scripts/SkirmishMain.cs`, `scripts/SkirmishActionWorld.cs`.",
        "- **Точное изменение:** последовательно заменить 5 перечисленных адаптеров вызовами уже перенесённых целей из столбца «Перенесённая цель», сверяя результаты по `tests/fixtures/adapter-transfer-packs.json` (`100` случаев на каждый адаптер).",
        "- **Чем проверить:** `NORTHWIND_GAME=\"$GAME\" python3 tools/adapter_transfer_packs.py --game \"$GAME\" --check` и `NORTHWIND_GAME=\"$GAME\" python3 -m unittest tests/test_adapter_transfer_packs.py`.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build 5 mechanical adapter transfer packs with 100 Unicorn cases each (G60).")
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    report = build_report(args.game)
    ftext = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    dtext = render_markdown(report)
    if args.write:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(ftext, encoding="utf-8")
        args.doc.write_text(dtext, encoding="utf-8")
        print(f"Wrote {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} ({report['pack_count']} packs, {report['total_cases']} cases)")
        return 0
    if args.check:
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != ftext:
            raise SystemExit(f"Fixture out of date: {args.fixture}")
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != dtext:
            raise SystemExit(f"Document out of date: {args.doc}")
        print(f"OK: G60 verified ({report['pack_count']} packs, {report['total_cases']} Unicorn cases)")
        return 0
    print(ftext, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
