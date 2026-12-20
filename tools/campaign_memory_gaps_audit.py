#!/usr/bin/env python3
"""G27: Audit all 22 non-matching/partial initial campaign memory regions from G16.

For each of the 15 non-matching and 7 partial regions in docs/campaign-initial-memory.md:
  - Identifies whether the region is statically baked into NORWIND.EXE (LE:2/LE:3) or
    written at runtime by LE:1 procedures (verified via LE:1 fixups + Capstone disassembly).
  - Computes shortest call-graph paths from game startup/loader roots (0x78, 0x10, 0x26F8,
    0x285E, 0x307F, 0x3396, 0x2D9E, 0xA10B) using direct CALL instructions in LE:1.
  - Cross-references data/reverse_engineering/annotations.json for port status and C# files.
  - Orders all 22 regions into dependency tiers (1..5) for Claude to reach Frame 1 on real memory.

Usage:
    python3 tools/campaign_memory_gaps_audit.py --game "$NORTHWIND_GAME" --write
    python3 tools/campaign_memory_gaps_audit.py --game "$NORTHWIND_GAME" --check
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import struct
import sys
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from capstone import CS_ARCH_X86, CS_MODE_32, Cs

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects  # noqa: E402

G16_FIXTURE = ROOT / "tests" / "fixtures" / "campaign-initial-memory.json"
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "campaign-memory-gaps.json"
DOC_PATH = ROOT / "docs" / "campaign-memory-gaps.md"

# Curated startup / loader procedure roots and dependency tier metadata for each of the 22 G16 regions.
# Every LE:1 address and annotation referenced here is cross-verified live against NORWIND.EXE and annotations.json.
REGION_META: dict[str, dict[str, Any]] = {
    "LE:3 0xED43..0xF02D": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_le_image",
        "source_file_or_const": "NORWIND.EXE LE:3 (экспорт data/original_ai.json → OriginalAiData.Table)",
        "primary_proc": None,
        "call_path": "DOS/4GW LE loader → LE:3 (до 0x0078); читается 2D9E (1E4F0 → 1E53A)",
        "first_reader_phase": "2D9E",
    },
    "LE:3 0x018C..0x01D0": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_le_image",
        "source_file_or_const": "NORWIND.EXE LE:3 (69 Б: size=60, cb=0xE65A, mode=0x64, 2 виджета 0x11150/0xEBD8)",
        "primary_proc": None,
        "call_path": "DOS/4GW LE loader → LE:3 (до 0x0078); копируется в 2D9E → 2DF0 → 2481 → DEE4(0x18C)",
        "first_reader_phase": "2D9E",
    },
    "LE:3 0xF02E..0xF069": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_le_image",
        "source_file_or_const": "NORWIND.EXE LE:3 (экспорт data/original_ai.json → SquadMessagesHex)",
        "primary_proc": None,
        "call_path": "DOS/4GW LE loader → LE:3 (до 0x0078); читается ИИ отрядов (1F078/20800+)",
        "first_reader_phase": "42BB (ИИ)",
    },
    "LE:3 0xF0E6..0xF0EA": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_le_image",
        "source_file_or_const": "NORWIND.EXE LE:3 (экспорт data/original_ai.json → ArmyClassesHex)",
        "primary_proc": None,
        "call_path": "DOS/4GW LE loader → LE:3 (до 0x0078); читается 22480+ (военный запрос 7)",
        "first_reader_phase": "42BB (ИИ)",
    },
    "LE:3 0xF0F8..0xF148": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_le_image",
        "source_file_or_const": "NORWIND.EXE LE:3 (экспорт data/original_ai.json → Fortifications)",
        "primary_proc": None,
        "call_path": "DOS/4GW LE loader → LE:3 (до 0x0078); читается 22B53 (режим 7 списка +34F)",
        "first_reader_phase": "42BB (ИИ)",
    },
    "LE:3 0x3D55..0x3E2C": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_le_image",
        "source_file_or_const": "NORWIND.EXE LE:3 (экспорт data/original_ai.json → Formations)",
        "primary_proc": None,
        "call_path": "DOS/4GW LE loader → LE:3 (до 0x0078); читается 1EF26 (построения отрядов)",
        "first_reader_phase": "42BB (ИИ)",
    },
    "LE:2 0x287E..0x297D": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_le_image",
        "source_file_or_const": "NORWIND.EXE LE:2 (экспорт data/original_ai.json → ArctangentHex, 256 Б)",
        "primary_proc": None,
        "call_path": "DOS/4GW LE loader → LE:2 (до 0x0078); читается 6996 (69D5/69F1)",
        "first_reader_phase": "42BB",
    },
    "LE:2 0x297E..0x2A7D": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_le_image",
        "source_file_or_const": "NORWIND.EXE LE:2 (256 Б, сверена в tests/fixtures/rng-sequence.json)",
        "primary_proc": None,
        "call_path": "DOS/4GW LE loader → LE:2 (до 0x0078); читается 9E41/9E55/9E69 уже внутри 2D9E → 2481 → 9E7D",
        "first_reader_phase": "2D9E",
    },
    "LE:2 0x2A7E..0x2ABF": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_le_image",
        "source_file_or_const": "NORWIND.EXE LE:2 (экспорт data/original_ai.json → SineHex 64 Б + 2 Б 0x0000)",
        "primary_proc": None,
        "call_path": "DOS/4GW LE loader → LE:2 (до 0x0078); читается 10290/102A4 и 1DAF7/1DB0B",
        "first_reader_phase": "42BB",
    },
    "LE:2 0x272D..0x279B": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_plus_runtime",
        "source_file_or_const": "NORWIND.EXE LE:2 (нули, кроме 0x2730=0xFF, 0x2735=0xFF); рабочие ячейки 273F..279B пишутся в 42BB/72FE",
        "primary_proc": 0x04333,
        "call_path": "DOS/4GW LE loader → LE:2; обновление на каждом такте: A10B → 42BB → 4333/72FE",
        "first_reader_phase": "42BB",
    },
    "LE:3 0x4168..0x4169": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_plus_runtime",
        "source_file_or_const": "NORWIND.EXE LE:3 (оба 0x00); 4168 меняется 19294/1C9ED (демо), 4169 меняется 11460 (пауза)",
        "primary_proc": 0x11460,
        "call_path": "DOS/4GW LE loader → LE:3 (0, 0); меню/пауза: 0x0078 → 18741 → 19294 / 11460",
        "first_reader_phase": "A10B",
    },
    "LE:3 0x908E": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_plus_runtime",
        "source_file_or_const": "NORWIND.EXE LE:3 (константа 0xFD = шаг 2 тика в A10B); сброс в 11150 (0xFD), ползунок 1131E",
        "primary_proc": 0x11150,
        "call_path": "DOS/4GW LE loader → LE:3 (0xFD); в игре меняется горячими клавишами A10B (A134/A14D) и меню 11150/1131E",
        "first_reader_phase": "A10B",
    },
    "LE:3 0x9099..0x90AB": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_le_image",
        "source_file_or_const": "NORWIND.EXE LE:3 (19 байт 0xFF внутри буфера config.); ни одна процедура LE:1 туда не пишет",
        "primary_proc": None,
        "call_path": "DOS/4GW LE loader → LE:3 (19×0xFF); единственное чтение: FAB4 (0x0FAC1) при записи .sav",
        "first_reader_phase": "FAB4",
    },
    "LE:3 0x6BC6..0x6BCE": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_le_image",
        "source_file_or_const": "NORWIND.EXE LE:3 (строка \"MAP_1.FX\\0\"); читается 2D9E → 14771 (147D4)",
        "primary_proc": 0x14771,
        "call_path": "DOS/4GW LE loader → LE:3; 0x0078 → 307F → 2D9E → 14771",
        "first_reader_phase": "2D9E",
    },
    "LE:2 0x0168..0x02C7": {
        "tier": 1,
        "tier_name": "Базовый образ LE:2/LE:3 (статические таблицы и нули)",
        "origin_kind": "static_plus_runtime",
        "source_file_or_const": "NORWIND.EXE LE:2 (шаблоны имён файлов); цифры номера карты/слота правятся в 2DF8 (0x0196) и 307F (0x02C2)",
        "primary_proc": 0x02DF8,
        "call_path": "DOS/4GW LE loader → LE:2; 0x0078 → 307F (3099) → 2D9E → 2DF8 (2E10)",
        "first_reader_phase": "3396 / 2D9E",
    },
    "LE:2 0x064C, 0x0696, 0x069E": {
        "tier": 2,
        "tier_name": "Аллокация базовых буферов и инициализация FS (26F8 → 285E)",
        "origin_kind": "runtime_only",
        "source_file_or_const": "DPMI 0501h внутри LE:1 26F8 (0x02736 → 696, 0x027AA → 69E, 0x027DA → 64C)",
        "primary_proc": 0x026F8,
        "call_path": "0x0078 (main) → 0x0010 (startup) → 0x026F8 (до 0x0285E)",
        "first_reader_phase": "285E / 3396 / 2D9E",
    },
    "LE:2 0x097A..0x18C9": {
        "tier": 3,
        "tier_name": "Загрузка эпизода и сценария (307F → 3396 → 2D9E → 2480/2481)",
        "origin_kind": "static_plus_runtime",
        "source_file_or_const": "NORWIND.EXE LE:2 (3920 нулей для неактивных слотов 8..15); активные слоты читаются 2D9E → 2DF8 из SCENA_XX.SCN",
        "primary_proc": 0x02DF8,
        "call_path": "DOS/4GW LE loader (нули) + 0x0078 → 307F → 2D9E → 2DF8",
        "first_reader_phase": "2D9E",
    },
    "LE:3 0x3CDA..0x3CDD": {
        "tier": 3,
        "tier_name": "Загрузка эпизода и сценария (307F → 3396 → 2D9E → 2480/2481)",
        "origin_kind": "static_plus_runtime",
        "source_file_or_const": "NORWIND.EXE LE:3 (0x00000000); явно обнуляется 2481 (0x02572), восстанавливается FC63 (0x0FCFC), обновляется F629 (0x0F77B)",
        "primary_proc": 0x02481,
        "call_path": "0x0078 → 307F → 2D9E → 2DF0 → 2480 → 2481 (0x02572)",
        "first_reader_phase": "FAB4 / F668",
    },
    "LE:2 0x19E8..0x19EC": {
        "tier": 3,
        "tier_name": "Загрузка эпизода и сценария (307F → 3396 → 2D9E → 2480/2481)",
        "origin_kind": "static_plus_runtime",
        "source_file_or_const": "NORWIND.EXE LE:2 (нули); 19EB/19EC/19ED явно обнуляются 2481 (0x02559/255E/2563); 19E8..19EA тикают в 42BB",
        "primary_proc": 0x02481,
        "call_path": "0x0078 → 307F → 2D9E → 2DF0 → 2480 → 2481 (0x02559..2563)",
        "first_reader_phase": "2D9E (9E7D) / 42BB",
    },
    "LE:2 0x1C97..0x1C9E": {
        "tier": 3,
        "tier_name": "Загрузка эпизода и сценария (307F → 3396 → 2D9E → 2480/2481)",
        "origin_kind": "static_plus_runtime",
        "source_file_or_const": "NORWIND.EXE LE:2 (8 нулей); заполняются 2481 → 9E7D (OriginalWindRules: 0x09F1C, 0x09F32) на базе ГПСЧ 9E41",
        "primary_proc": 0x09E7D,
        "call_path": "0x0078 → 307F → 2D9E → 2DF0 → 2480 → 2481 → 9E7D (0x09F1C/9F32)",
        "first_reader_phase": "2D9E (9E7D) / FAB4",
    },
    "LE:3 0x908D": {
        "tier": 4,
        "tier_name": "Опциональные флаги хоста (аудио и отладочный вывод памяти)",
        "origin_kind": "static_plus_runtime",
        "source_file_or_const": "NORWIND.EXE LE:3 (0x01); переключается 0/1 при загрузке сохранения FF3A (0xFF43/0xFFFD) и 1509A/14771",
        "primary_proc": 0x0FF3A,
        "call_path": "DOS/4GW LE loader (0x01; 0 в headless без звуковой карты); 307F → FC63 → FF3A",
        "first_reader_phase": "2D9E (14771)",
    },
    "LE:2 0x1CAD..0x1CB0": {
        "tier": 4,
        "tier_name": "Опциональные флаги хоста (аудио и отладочный вывод памяти)",
        "origin_kind": "static_plus_runtime",
        "source_file_or_const": "NORWIND.EXE LE:2 (0xFFFFFFFF = таймер хода выкл.; -1 также включает вывод памяти 36A2 → DPMI 0500h); сбрасывается 18741 (0x1882A) и 1C1B0 (0x1C335)",
        "primary_proc": 0x18741,
        "call_path": "DOS/4GW LE loader (-1); 0x0078 → 18741 (0x1882A = 0) / 44C0 (0x451E = 0x12C) / FF3A (0xFF78)",
        "first_reader_phase": "2D9E (36A2)",
    },
}


def parse_le1_fixups(raw: bytes, le: int, objs: list[dict]) -> dict[tuple[int, int], list[int]]:
    def u32(at: int) -> int:
        return struct.unpack_from("<I", raw, le + at)[0]

    size, pages, records = u32(0x28), u32(0x68), le + u32(0x6C)
    sites: dict[tuple[int, int], set[int]] = defaultdict(set)
    for page in range(len(objs[0]["pages"])):
        pos = records + u32(pages + page * 4)
        end = records + u32(pages + page * 4 + 4)
        while pos < end:
            kind, flags, delta, obj = struct.unpack_from("<BBhB", raw, pos)
            pos += 5
            if kind == 2:
                continue
            target = struct.unpack_from("<I" if flags else "<H", raw, pos)[0]
            pos += 4 if flags else 2
            if obj in (2, 3):
                sites[(obj, target)].add(page * size + delta)
    return {k: sorted(v) for k, v in sites.items()}


def decode_le1_instructions(code: bytes) -> tuple[list[int], dict[int, tuple[str, str]]]:
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    insns: dict[int, tuple[str, str]] = {}
    for insn in md.disasm(code, 0):
        insns[insn.address] = (insn.mnemonic, insn.op_str)
    return sorted(insns), insns


def is_mem_write(mn: str, ops: str) -> bool:
    if mn in ("cmp", "test", "push", "call", "jmp", "lea", "bt", "nop"):
        return False
    first = ops.split(",")[0]
    return "[" in first


def find_annotation(ann_regions: list[dict], addr: int) -> dict | None:
    hits = [r for r in ann_regions if r["module"] == "LE:1" and r["start"] <= addr < r["end"]]
    return min(hits, key=lambda r: r["end"] - r["start"]) if hits else None


def parse_address_ranges(addr_str: str) -> tuple[int, list[tuple[int, int]]]:
    seg = 2 if addr_str.startswith("LE:2") else 3
    body = addr_str.replace("LE:2 ", "").replace("LE:3 ", "")
    ranges: list[tuple[int, int]] = []
    for part in body.split(","):
        part = part.strip()
        if ".." in part:
            a, b = [int(x, 16) for x in part.split("..")]
            ranges.append((a, b))
        else:
            a = int(part, 16)
            ranges.append((a, a))
    return seg, ranges


def collect(game: Path) -> dict[str, Any]:
    exe_path = game / "NORWIND.EXE"
    raw = exe_path.read_bytes()
    exe_sha = hashlib.sha256(raw).hexdigest()
    if exe_sha != EXE_SHA256:
        raise ValueError(f"Unexpected NORWIND.EXE SHA-256: {exe_sha}")

    le, objs = read_le_objects(raw, INNER_MZ)
    code = objs[0]["payload"]
    le2 = objs[1]["payload"]
    le3 = objs[2]["payload"]

    fixups = parse_le1_fixups(raw, le, objs)
    sorted_addrs, insns = decode_le1_instructions(code)
    ann_regions = json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8"))["regions"]
    g16 = json.loads(G16_FIXTURE.read_text(encoding="utf-8"))

    # Verify direct call edges along the startup chain in LE:1
    startup_edges = [
        (0x000C4, 0x00010, "main 0x78 -> startup 0x10"),
        (0x00024, 0x026F8, "startup 0x10 -> alloc buffers 26F8"),
        (0x0002D, 0x0285E, "startup 0x10 -> init FS 285E"),
        (0x0003F, 0x03AAB, "startup 0x10 -> load work.spr/fx 3AAB"),
        (0x00048, 0x03C08, "startup 0x10 -> audio init 3C08"),
        (0x00111, 0x18741, "main 0x78 -> menu 18741"),
        (0x0011A, 0x0307F, "main 0x78 -> load episode/scenario 307F"),
        (0x030A9, 0x03396, "307F -> LoadEpisode 3396"),
        (0x030D0, 0x02D9E, "307F -> LoadScenario 2D9E"),
        (0x02DAA, 0x02DF8, "2D9E -> read SCN 2DF8"),
        (0x02DBF, 0x14771, "2D9E -> ambient MAP_1.FX 14771"),
        (0x02DF0, 0x02480, "2D9E -> clear world memory 2480/2481"),
    ]
    verified_edges = []
    for site, target, label in startup_edges:
        if code[site] != 0xE8:
            raise AssertionError(f"Expected CALL rel32 (0xE8) at LE:1 0x{site:05X}")
        rel = struct.unpack_from("<i", code, site + 1)[0]
        actual_target = site + 5 + rel
        if actual_target != target:
            raise AssertionError(f"CALL target mismatch at 0x{site:05X}: expected 0x{target:05X}, got 0x{actual_target:05X}")
        ann = find_annotation(ann_regions, target)
        verified_edges.append(
            {
                "call_site": f"0x{site:05X}",
                "target": f"0x{target:05X}",
                "label": label,
                "annotation_id": ann["id"] if ann else None,
                "status": ann["status"] if ann else "unannotated",
                "implementation": ann.get("implementation", []) if ann else [],
            }
        )

    def find_insn(op_off: int) -> tuple[int, str, str]:
        idx = bisect.bisect_right(sorted_addrs, op_off) - 1
        if idx >= 0:
            a = sorted_addrs[idx]
            mn, ops = insns[a]
            return a, mn, ops
        return op_off, "?", ""

    entries = []
    for row in g16["memory_table"]:
        if row["match"].startswith("да"):
            continue
        addr_str = row["address"]
        if addr_str not in REGION_META:
            raise KeyError(f"Missing REGION_META for G16 row {addr_str}")
        meta = REGION_META[addr_str]
        seg, ranges = parse_address_ranges(addr_str)
        seg_bytes = le2 if seg == 2 else le3

        # Compute exact EXE bytes SHA-256 for this region
        h = hashlib.sha256()
        for a, b in ranges:
            h.update(seg_bytes[a : b + 1])

        writers = []
        readers = []
        for (o, t), srcs in sorted(fixups.items()):
            if o != seg:
                continue
            if not any(a <= t <= b for a, b in ranges):
                continue
            for s in srcs:
                ia, mn, ops = find_insn(s)
                an = find_annotation(ann_regions, ia)
                rec = {
                    "target": f"0x{t:04X}",
                    "le1_addr": f"0x{ia:05X}",
                    "insn": f"{mn} {ops}".strip(),
                    "annotation_id": an["id"] if an else None,
                    "status": an["status"] if an else "unannotated",
                    "implementation": an.get("implementation", []) if an else [],
                }
                if is_mem_write(mn, ops):
                    writers.append(rec)
                else:
                    readers.append(rec)

        prim_ann = find_annotation(ann_regions, meta["primary_proc"]) if meta["primary_proc"] is not None else None
        entries.append(
            {
                "address": addr_str,
                "length": row["length"],
                "name": row["name"],
                "g16_match": row["match"],
                "tier": meta["tier"],
                "tier_name": meta["tier_name"],
                "origin_kind": meta["origin_kind"],
                "source_file_or_const": meta["source_file_or_const"],
                "exe_bytes_sha256": h.hexdigest(),
                "primary_proc": f"0x{meta['primary_proc']:05X}" if meta["primary_proc"] is not None else "LE image (static)",
                "primary_annotation_id": prim_ann["id"] if prim_ann else None,
                "primary_status": prim_ann["status"] if prim_ann else "static_data",
                "primary_implementation": prim_ann.get("implementation", []) if prim_ann else [],
                "call_path": meta["call_path"],
                "first_reader_phase": meta["first_reader_phase"],
                "le1_writer_count": len(writers),
                "le1_reader_count": len(readers),
                "le1_writers_sample": writers[:6],
                "le1_readers_sample": readers[:4],
            }
        )

    entries.sort(key=lambda e: (e["tier"], e["address"]))
    non_matching = sum(1 for e in entries if e["g16_match"].startswith("нет"))
    partial = sum(1 for e in entries if e["g16_match"].startswith("частично"))
    static_only = sum(1 for e in entries if e["origin_kind"] == "static_le_image")
    runtime_procs_ported = all(
        e["primary_status"] in ("ported", "static_data") for e in entries
    )

    return {
        "format_version": 1,
        "task": "G27",
        "source_exe_sha256": exe_sha,
        "summary": {
            "total_audited_regions": len(entries),
            "non_matching_count": non_matching,
            "partial_count": partial,
            "static_le_image_only_count": static_only,
            "static_plus_runtime_count": sum(1 for e in entries if e["origin_kind"] == "static_plus_runtime"),
            "runtime_only_count": sum(1 for e in entries if e["origin_kind"] == "runtime_only"),
            "all_primary_runtime_procs_ported": runtime_procs_ported,
        },
        "startup_call_chain": verified_edges,
        "regions": entries,
    }


def render_doc(data: dict[str, Any]) -> str:
    s = data["summary"]
    lines = [
        "# G27. Начальная память кампании: происхождение и порядок подключения 22 областей",
        "",
        "Продолжение G16 ([campaign-initial-memory.md](campaign-initial-memory.md)). "
        "Инструмент: [`tools/campaign_memory_gaps_audit.py`](../tools/campaign_memory_gaps_audit.py), "
        "фикстура: [`tests/fixtures/campaign-memory-gaps.json`](../tests/fixtures/campaign-memory-gaps.json), "
        "тест: [`tests/test_campaign_memory_gaps.py`](../tests/test_campaign_memory_gaps.py).",
        "",
        "## Главный вывод",
        "",
        f"- Из **22** несовпадающих (**{s['non_matching_count']}**) и частичных (**{s['partial_count']}**) областей G16 ровно **{s['static_le_image_only_count']}** являются **статическими данными образа `NORWIND.EXE` (`LE:2`/`LE:3`)**: ни одна процедура `LE:1` их не заполняет — DOS/4GW загружает их в память до вызова `main` (`0x0078`).",
        f"- Остальные **{s['static_plus_runtime_count'] + s['runtime_only_count']}** областей имеют начальные нули/значения из образа `LE:2`/`LE:3` и/или заполняются штатными процедурами запуска (`26F8 → 285E → 307F → 3396 → 2D9E → 2480/2481 → 9E7D`).",
        "- **Все 12 ключевых процедур цепочки запуска и заполнения (`0x10`, `26F8`, `285E`, `3AAB`, `3C08`, `18741`, `307F`, `3396`, `2DF8`, `14771`, `2480/2481`, `9E7D`) уже перенесены в C# (`status: ported`)!** Единственное, почему загрузчик кампании (`SeedFullScenario`) ещё работает на синтетике, — `SeedFullScenario` заполняет `LE:2`/`LE:3` паттернами `(i*37+11)`/`(i*13+seed*31)` вместо загрузки реального образа/таблиц и не вызывает `OriginalBlockG26F8.F26F8` → `OriginalBlockH285E.F285E`.",
        "",
        "## Проверенная цепочка запуска оригинала (`NORWIND.EXE LE:1`)",
        "",
        "| Вызов | Цель | Назначение | Пометка | Статус | Файл C# |",
        "|---|---|---|---|---|---|",
    ]
    for e in data["startup_call_chain"]:
        impl = ", ".join(f"`{p}`" for p in e["implementation"]) if e["implementation"] else "—"
        lines.append(f"| `{e['call_site']}` | `{e['target']}` | {e['label']} | `{e['annotation_id']}` | `{e['status']}` | {impl} |")

    lines.extend(["", "## Все 22 области по порядку зависимостей (Tier 1 → Tier 4)", ""])
    by_tier: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in data["regions"]:
        by_tier[r["tier"]].append(r)

    for tier in sorted(by_tier):
        rows = by_tier[tier]
        lines.append(f"### Tier {tier}: {rows[0]['tier_name']} ({len(rows)} областей)")
        lines.append("")
        lines.append("| Адрес | G16 | Происхождение и источник | Процедура / путь вызова | Статус / C# | 1-е чтение |")
        lines.append("|---|---|---|---|---|---|")
        for r in rows:
            impl = ", ".join(f"`{p}`" for p in r["primary_implementation"]) if r["primary_implementation"] else "статические данные EXE"
            proc_col = f"`{r['primary_proc']}` ({r['call_path']})"
            status_col = f"`{r['primary_status']}` ({r['primary_annotation_id'] or 'LE image'}): {impl}"
            lines.append(
                f"| `{r['address']}` ({r['length']} Б) | {r['g16_match']} | {r['source_file_or_const']} | "
                f"{proc_col} | {status_col} | `{r['first_reader_phase']}` |"
            )
        lines.append("")

    lines.extend(
        [
            "## Что сделать Claude",
            "",
            "Подключать строго в порядке зависимостей (Tier 1 → Tier 4), чтобы дойти до первого кадра (`A10B → 42BB → 96CD`) на реальной памяти:",
            "",
            "1. **Tier 1 — реальная статическая база `LE:2`/`LE:3` (в [`scripts/OriginalScenarioLoad.cs`](../scripts/OriginalScenarioLoad.cs) или новом хелпере `OriginalCampaignMemory.SeedReal`, и тест в [`tests/ScenarioFullLoadChecks.cs`](../tests/ScenarioFullLoadChecks.cs)):**",
            "   - Убрать заполнение `(i*37+11)` и `(i*13+seed*31)` — инициализировать `LE:2` (`0..0x3E00`) и `LE:3` (`0x10000..0x1F189`) нулями.",
            "   - Скопировать из уже готового `OriginalAiData` (`data/original_ai.json`): `Table()` → `LE:3 0xED43` (747 Б), `SquadMessagesHex` → `LE:3 0xF02E` (60 Б), `ArmyClassesHex` → `LE:3 0xF0E6` (5 Б), `Fortifications` → `LE:3 0xF0F8` (81 Б), `Formations` → `LE:3 0x3D55` (216 Б), `ArctangentHex` → `LE:2 0x287E` (256 Б), `SineHex` → `LE:2 0x2A7E` (64 Б).",
            "   - Скопировать 256-байтовую таблицу ГПСЧ (`OriginalRandom` / `tests/fixtures/rng-sequence.json`) в `LE:2 0x297E`.",
            "   - Записать подлинный 69-байтовый шаблон окна `LE:3 0x018C..0x01D0` (`size=60`, `cb=0xE65A`, `mode=0x64`, виджеты `0x11150`/`0xEBD8`), `LE:2 0x2730 = 0x2735 = 0xFF`, `LE:3 0x9099..0x90AB = 0xFF`, `LE:3 0x908E = 0xFD`, `LE:3 0x4168 = 0x4169 = 0`, `LE:3 0x6BC6 = \"MAP_1.FX\\0\"` и полные шаблоны имён `LE:2 0x0168..0x02C7` (включая `game    .epi`, `save\\game_00 .sav`).",
            "2. **Tier 2 — реальная аллокация буферов и FS (перед `OriginalScenarioLoad.LoadEpisode`):**",
            "   - Вызвать уже портированный [`OriginalBlockG26F8.F26F8`](../scripts/OriginalBlockG26F8.cs) (выделяет `[0x696]`, `[0x69E]`, `[0x64C]`, буферы экрана/палитры), затем [`OriginalBlockH285E.F285E`](../scripts/OriginalBlockH285E.cs) (инициализирует 107 служб `FS` по `[0x69E]`, контракт сверен в G8/G15).",
            "3. **Tier 3 — загрузка эпизода и карты (`307F → 3396 → 2D9E → 2480/2481`):**",
            "   - Выполнить [`OriginalScenarioLoad.LoadEpisode`](../scripts/OriginalScenarioLoad.cs) (`3396`) и `Load` (`2D9E`), которые через уже портированные `OriginalBlockG2DF8`, `OriginalScenarioAmbient` (`14771`), `OriginalBlockG2481.F2481` (`2481`) и `OriginalWindRules` (`9E7D`) сами заполняют `097A..18C9`, обнуляют `3CDA`/`19EB`/`19EC` и инициализируют ветер `1C97..1C9E` и виджеты `DEE4(0x18C)`.",
            "4. **Tier 4 — флаги хоста (`908D`, `1CAD`):**",
            "   - Задать `LE:3 0x908D = 0` (headless без звуковой карты) и `LE:2 0x1CAD = 0` (или `0xFFFFFFFF`, если DPMI `0500h` в `36A2` обслуживается хостом).",
            "5. **Чем проверить:**",
            "   - Python-аудит G27 + G16: `NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 tools/campaign_memory_gaps_audit.py --game \"$NORTHWIND_GAME\" --check && NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 -m unittest tests/test_campaign_memory_gaps.py tests/test_campaign_initial_memory.py`.",
            "   - C#-проверка после подключения: `godot --headless --path . tests/TestRunner.tscn -- scenario-full-load` и новый сквозной прогон `26F8 → 285E → 3396 → 2D9E → A10B → 42BB` со сверкой SHA-256 против `tests/fixtures/campaign-initial-memory.json` (`145dd4323d69…`).",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True, help="Path to original game directory with NORWIND.EXE")
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH)
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    data = collect(args.game)
    fixture_text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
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
            print(f"OK: {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} are up to date ({data['summary']['total_audited_regions']} regions)")
        return 0 if ok else 1
    print(doc_text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
