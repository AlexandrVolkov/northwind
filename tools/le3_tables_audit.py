#!/usr/bin/env python3
"""G21 (C77): Verify remaining LE:3 tables/buffers by LE:1 references and annotate as gm-le3-* (classification: data).

Every region's start/end bounds are proven by LE:1 references (docs/le3-references.md), LE:3 internal fixups,
embedded headers (AIL3DIG, Formations/Fortifications/SquadMessages/ArmyClasses), or exact stride*count loops in LE:1.
Existing annotations in data/reverse_engineering/annotations.json are never modified or deleted.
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

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from fs_initialization_audit import load_verified_exe  # noqa: E402

ROOT = TOOLS_DIR.parent
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"
LE3_REFS_MD = ROOT / "docs" / "le3-references.md"
ORIGINAL_AI_JSON = ROOT / "data" / "original_ai.json"
DEFAULT_FIXTURE = ROOT / "tests" / "fixtures" / "le3-tables-audit.json"
DEFAULT_DOC = ROOT / "docs" / "le3-tables-audit.md"

# Verified non-overlapping LE:3 regions (start inclusive, end exclusive)
LE3_TABLE_SPECS: list[dict[str, Any]] = [
    {
        "id": "gm-le3-04f0-pointer-work-fields",
        "start": 0x04F0,
        "end": 0x052D,
        "name": "Pointer/build/unit-action working scalars (04F0..052C)",
        "verify": "zero_init",
        "le1_refs": ["04FF1", "0505A", "0B004", "070B1", "08D96"],
        "notes": "04F0..04FF point-order anchor/current coords (500D/520B); 0500..050D placement vars (B004); 050E..052C unit-handler cache (8227/8D89/70B0/12930).",
    },
    {
        "id": "gm-le3-07d4-widget-queue-aux",
        "start": 0x07D4,
        "end": 0x07F2,
        "name": "Widget queue auxiliary/scratch 30-byte slot (07D4..07F1)",
        "verify": "nonzero_bytes",
        "le1_refs": ["0DF22", "0DF3C", "0DF79", "0EC5C", "0F5F8"],
        "notes": "30-byte scratch/mask record immediately preceding the 50-slot widget queue at 07F2; referenced 15 times in DEE4/DF7E/E03D/EC5C..F5F8.",
    },
    {
        "id": "gm-le3-07f2-widget-queue-slots",
        "start": 0x07F2,
        "end": 0x0DCE,
        "name": "Live widget queue buffer (50 slots x 30 bytes = 1500 B)",
        "verify": "zero_init",
        "le1_refs": ["0DECE", "0DFAC", "0DFCD", "0E056", "0E55A"],
        "notes": "Exact 50 * 0x1E = 0x5DC bytes from 0x07F2 to 0x0DCE (queue end pointer stored immediately after at 0x0DCE).",
    },
    {
        "id": "gm-le3-0dce-widget-queue-end",
        "start": 0x0DCE,
        "end": 0x0DD4,
        "name": "Widget queue end pointer and state bytes (0DCE..0DD3)",
        "verify": "zero_init",
        "le1_refs": ["0DECA", "0DEE7", "0DF16", "0DF7F", "0E54E"],
        "notes": "4-byte queue end pointer [0x0DCE] + 2 trailing bytes referenced 17 times by DEE4/DF2A/DF7E/E559.",
    },
    {
        "id": "gm-le3-0dd4-diplomacy-reaction-table",
        "start": 0x0DD4,
        "end": 0x0EFB,
        "name": "Diplomacy dialog headers and reaction dispatch table (0DD4..0EFA)",
        "verify": "nonzero_bytes",
        "le1_refs": ["0E662", "0E728", "0E7DB", "0F04D", "0F838"],
        "notes": "295-byte table immediately preceding 0x0EFB message table; includes 0x0DDB reaction entries used in EF3F (attack_diplomacy.py --third).",
    },
    {
        "id": "gm-le3-3cfc-save-stream-state",
        "start": 0x3CFC,
        "end": 0x3D20,
        "name": "Save-file I/O stream handles and cursor state (3CFC..3D1F)",
        "verify": "zero_init",
        "le1_refs": ["0F8F1", "0F91A", "0F956", "0FA09", "0FDFE"],
        "notes": "36-byte block of save-file handle/record-size/cursor fields (3CFC, 3D00, 3D04, 3D08, 3D0C, 3D10) used across F8E1..FA98.",
    },
    {
        "id": "gm-le3-3d45-ai-formations",
        "start": 0x3D45,
        "end": 0x3E2D,
        "name": "AI squad formation pointer table (3D45) and 3 formation templates (3D55..3E2C)",
        "verify": "ai_formations",
        "le1_refs": ["103E0"],
        "notes": "4-entry NUL-terminated pointer table at 3D45..3D54 (3D55, 3DAB, 3DEC, 0) + 216 B of formation records verified byte-for-byte against data/original_ai.json.",
    },
    {
        "id": "gm-le3-3e83-region-snapshot-ptrs",
        "start": 0x3E83,
        "end": 0x3E8F,
        "name": "Campaign region snapshot table pointer (3E87) and counter (3E83)",
        "verify": "zero_init",
        "le1_refs": ["03364", "03502", "09DC1", "10CBC", "110CC", "11CD4"],
        "notes": "12-byte header immediately before game menu template 3E8F; [3E87] points to [6C9]*0x841 region snapshot array allocated by 3396.",
    },
    {
        "id": "gm-le3-4168-demo-playback-state",
        "start": 0x4168,
        "end": 0x4190,
        "name": "Campaign pause/loop flags (4168..4169), demo filename (demo1   .dem), and playback buffer",
        "verify": "ascii_demo",
        "le1_refs": ["03081", "1146F", "1149A", "1160C", "11637"],
        "notes": "40-byte block immediately before item table 4191: 4168..4169 flags, 416A 'demo1   .dem\\0', 4177 file handle, 417B repeat counter, 417C 7-byte frame buffer.",
    },
    {
        "id": "gm-le3-4790-heading-step-table",
        "start": 0x4790,
        "end": 0x47D0,
        "name": "32-direction (dx, dy) signed byte movement step table (64 B)",
        "verify": "nonzero_bytes",
        "le1_refs": ["1299B", "129A6"],
        "notes": "64-byte table (32 signed byte pairs) read by LE:1 12930 pixel movement step (verified in verify_unit_move.py).",
    },
    {
        "id": "gm-le3-47d0-ail3dig-driver-0",
        "start": 0x47D0,
        "end": 0x52E4,
        "name": "Embedded Miles AIL3DIG digital audio driver #1 (0x0B14 = 2836 B)",
        "verify": "ail3dig",
        "le1_refs": ["13038", "13111", "131F2"],
        "notes": "Exact length 0x0B14 loaded by LE:1 13037..1303C (mov eax, 0x47D0; mov ebx, 0x0B14); starts with magic 'AIL3DIG\\x1a'.",
    },
    {
        "id": "gm-le3-52e4-ail3dig-driver-1",
        "start": 0x52E4,
        "end": 0x5DAF,
        "name": "Embedded Miles AIL3DIG digital audio driver #2 (0x0ACB = 2763 B)",
        "verify": "ail3dig",
        "le1_refs": ["13061", "1313F", "13240"],
        "notes": "Exact length 0x0ACB loaded by LE:1 13060..13065 (mov eax, 0x52E4; mov ebx, 0x0ACB); starts with magic 'AIL3DIG\\x1a'.",
    },
    {
        "id": "gm-le3-5daf-ail3dig-driver-2",
        "start": 0x5DAF,
        "end": 0x69E4,
        "name": "Embedded Miles AIL3DIG digital audio driver #3 (0x0C35 = 3125 B)",
        "verify": "ail3dig",
        "le1_refs": ["13086", "13169", "13287"],
        "notes": "Exact length 0x0C35 loaded by LE:1 13085..1308A (mov eax, 0x5DAF; mov ebx, 0x0C35); starts with magic 'AIL3DIG\\x1a'.",
    },
    {
        "id": "gm-le3-69e4-audio-dispatch-table",
        "start": 0x69E4,
        "end": 0x6A49,
        "name": "Audio driver function dispatch table and initial vectors (69E4..6A48, 101 B)",
        "verify": "nonzero_bytes",
        "le1_refs": ["12E22", "12EBE", "112E0", "13303", "134CD"],
        "notes": "101-byte audio driver dispatch table (69E9 vectors defaulting to LE:1 14770) immediately preceding sound strings 6A49..6BA7.",
    },
    {
        "id": "gm-le3-6ba7-mapfx-and-sfx-config",
        "start": 0x6BA7,
        "end": 0x6BF9,
        "name": "MAP_1.FX sound bank filename (6BC6) and SFX stream config (6BA7..6BF8, 82 B)",
        "verify": "ascii_mapfx",
        "le1_refs": ["147D0", "1481A"],
        "notes": "82-byte block after sound digits 6B86..6BA7 containing 'MAP_1.FX\\0' at 6BC6..6BCE and stream descriptors before mixer 6BF9.",
    },
    {
        "id": "gm-le3-6bf9-mixer-channel-state",
        "start": 0x6BF9,
        "end": 0x70A6,
        "name": "Audio mixer channel descriptors and ambient weight tables (6BF9..70A5)",
        "verify": "zero_init",
        "le1_refs": ["14779", "13E03", "13DF9", "135CB", "13566", "142C6"],
        "notes": "1197-byte zero-initialized mixer runtime arrays immediately before the 255-slot SFX voice table at 70A6.",
    },
    {
        "id": "gm-le3-70a6-sfx-voice-slots",
        "start": 0x70A6,
        "end": 0x9086,
        "name": "Active SFX voice pool (255 slots x 32 bytes = 8160 B)",
        "verify": "zero_init",
        "le1_refs": ["14137", "14153", "1420C", "142FD"],
        "notes": "Exact 0xFF * 0x20 = 0x1FE0 bytes iterated by LE:1 14134..14145 (mov dl, 0xFF; mov edi, 0x70A6; add edi, 0x20).",
    },
    {
        "id": "gm-le3-908d-game-and-audio-settings",
        "start": 0x908D,
        "end": 0x91AE,
        "name": "Game speed/volume/audio settings and save header default bytes (908D..91AD)",
        "verify": "settings_908d",
        "le1_refs": ["0A12D", "03FB2", "0257F", "112D1", "12EDC", "12F6B"],
        "notes": "289-byte settings block: 908D=1, 908E=0xFD speed, 908F=0x0D volume, 9090..9093 audio toggles, 9099..90AB 19x0xFF save defaults, 90AE..91AD AIL driver config.",
    },
    {
        "id": "gm-le3-993c-palette-scale-table",
        "start": 0x993C,
        "end": 0x9980,
        "name": "68-byte linear intensity/palette scale table (993C..997F)",
        "verify": "nonzero_bytes",
        "le1_refs": ["1578E", "157A4", "15834", "1C9C0", "1CA7A"],
        "notes": "Referenced 20 times in palette/fade routines 1578E..1CBC9 (starts 00 00 00 00 00 04 08 0C ...).",
    },
    {
        "id": "gm-le3-9f75-smacker-and-ui-globals",
        "start": 0x9F75,
        "end": 0xA0AC,
        "name": "Smacker video decoder state (9F75..9FA0) and main/campaign UI state globals (9FA1..A0AB)",
        "verify": "has_le1_refs",
        "le1_refs": ["17BFA", "188F4", "19D30", "192FE", "18C90"],
        "notes": "311-byte contiguous block after 9F69..9F75 of heavily referenced runtime pointers/flags (including 9FC7 scroll done flag, 9FCE/9FCF cursor/slot indices, A06F..A0AA UI widget handles).",
    },
    {
        "id": "gm-le3-a0ac-save-slot-directory",
        "start": 0xA0AC,
        "end": 0xACBC,
        "name": "Save-game slot directory cache scanned by 19676 (A0AC..ACBB, 3088 B)",
        "verify": "zero_init",
        "le1_refs": ["19677", "19821"],
        "notes": "3088-byte zero-initialized buffer populated by LE:1 19676 when scanning SAVE\\GAME_00..99.SAV slots.",
    },
    {
        "id": "gm-le3-b50e-hotseat-player-roster",
        "start": 0xB50E,
        "end": 0xB528,
        "name": "Campaign/hotseat player roster and selection state (B50E..B527)",
        "verify": "nonzero_bytes",
        "le1_refs": ["1B9F1", "1B590", "1BA29", "1B6D4", "1BDAA"],
        "notes": "26-byte block: B50E..B516 flags/counts and B517..B526 16-byte participant roster copied to DS:1CB5 by 1BDAA.",
    },
    {
        "id": "gm-le3-b8ba-turn-banner-and-startup-spr",
        "start": 0xB8BA,
        "end": 0xB8E6,
        "name": "Turn-banner CP866 string, startup.spr filename, and campaign screen pointers (B8BA..B8E5)",
        "verify": "ascii_startup",
        "le1_refs": ["19D37", "19E0A", "19E1A", "1B215"],
        "notes": "44-byte block containing CP866 'Ваш ход \\xFF', 'startup.spr\\0', and screen/font pointers B8C4..B8E5.",
    },
    {
        "id": "gm-le3-c94f-region-stat-labels",
        "start": 0xC94F,
        "end": 0xCA0E,
        "name": "Campaign region-screen CP866 stat labels (C94F..CA0D, 191 B)",
        "verify": "nonzero_bytes",
        "le1_refs": ["19886", "199BC", "1A0C4", "1A8B4", "1A9A7"],
        "notes": "191-byte table of FF-terminated CP866 labels ('Население : ', 'Постройки : ', ...) immediately before intro table CA0E.",
    },
    {
        "id": "gm-le3-d949-victory-screen-entries",
        "start": 0xD949,
        "end": 0xDA75,
        "name": "Campaign summary/statistics table (20 entries x 15 bytes = 300 B)",
        "verify": "nonzero_bytes",
        "le1_refs": ["1B404", "1B440", "1B47D", "1B4BA"],
        "notes": "Exact 0x14 * 15 = 300 bytes iterated by LE:1 1B403..1B408 (mov esi, 0xD949; mov dh, 0x14).",
    },
    {
        "id": "gm-le3-da75-stats-screen-widgets",
        "start": 0xDA75,
        "end": 0xDDDC,
        "name": "Campaign statistics/end-screen widget records and pointers (DA75..DDDB, 871 B)",
        "verify": "nonzero_bytes",
        "le1_refs": ["1B368", "1B3CC", "1C4BF", "1C585", "1CB6A"],
        "notes": "871-byte widget/pointer block spanning DA75..DDC5 (stats UI) and DDC6..DDDB (16 references in 1C4BF..1CB6A) right before victory scroll DDDC.",
    },
    {
        "id": "gm-le3-ecfc-ai-pre-participant-vars",
        "start": 0xECFC,
        "end": 0xED20,
        "name": "AI pre-participant scratch globals (ECFC..ED1F, 36 B)",
        "verify": "has_le1_refs",
        "le1_refs": ["1E25C", "1E26E", "1E428"],
        "notes": "36-byte block before participant pointer ED20; includes ED00..ED15 referenced 21 times by AI and victory screen routines.",
    },
    {
        "id": "gm-le3-ed24-ai-squad-cursor",
        "start": 0xED24,
        "end": 0xED2C,
        "name": "AI active squad pointer and state cursor (ED24..ED2B, 8 B)",
        "verify": "has_le1_refs",
        "le1_refs": ["20DF2", "20E2D", "221E4", "23683"],
        "notes": "8-byte block between ED20..ED24 and ED2C..ED31; ED28 is referenced 44 times across AI squad routines 20DF2..23D98.",
    },
    {
        "id": "gm-le3-ed31-ai-coord-scratch",
        "start": 0xED31,
        "end": 0xED43,
        "name": "AI coordinate and distance scratch fields (ED31..ED42, 18 B)",
        "verify": "has_le1_refs",
        "le1_refs": ["203B8", "203BE", "20DEB", "21662"],
        "notes": "18-byte block immediately before AI character table ED43; includes ED39 (12 refs), ED3D (12 refs), ED41 (10 refs).",
    },
    {
        "id": "gm-le3-f02e-ai-squad-messages",
        "start": 0xF02E,
        "end": 0xF06A,
        "name": "AI squad diplomacy message ID table (60 B, SquadMessagesHex)",
        "verify": "ai_squad_messages",
        "le1_refs": ["1F500"],
        "notes": "60-byte table verified byte-for-byte against data/original_ai.json (squad_messages_hex).",
    },
    {
        "id": "gm-le3-f06a-ai-squad-jump-tables",
        "start": 0xF06A,
        "end": 0xF0E6,
        "name": "AI squad step/state LE:1 handler pointer tables and scratch vars (F06A..F0E5, 124 B)",
        "verify": "ai_jump_table",
        "le1_refs": ["1ED62", "04A49", "1FBC1", "1FBC8"],
        "notes": "Contains LE:1 handler pointer table starting at F06A (1ED77, 1ED78, 1ED87, 1EE02, 1EF26, 1EFCC...), F0B7 (14 refs), and F0E4..F0E5.",
    },
    {
        "id": "gm-le3-f0e6-ai-army-classes",
        "start": 0xF0E6,
        "end": 0xF0EB,
        "name": "AI military request-7 army classes (5 B, ArmyClassesHex)",
        "verify": "ai_army_classes",
        "le1_refs": ["20500"],
        "notes": "5-byte table (E8 D8 FB F9 F8) verified byte-for-byte against data/original_ai.json (army_classes_hex).",
    },
    {
        "id": "gm-le3-f0f8-ai-fortifications",
        "start": 0xF0F8,
        "end": 0xF149,
        "name": "AI fortification build pattern table (81 B, Fortifications)",
        "verify": "ai_fortifications",
        "le1_refs": ["23418"],
        "notes": "81-byte pattern table verified byte-for-byte against data/original_ai.json (fortifications).",
    },
    {
        "id": "gm-le3-f149-ai-build-scratch",
        "start": 0xF149,
        "end": 0xF189,
        "name": "AI fortification/build placement scratch buffer (F149..F188, 64 B)",
        "verify": "zero_init",
        "le1_refs": ["23418", "234A1", "236E5", "2392E", "23B5A"],
        "notes": "64-byte zero-initialized scratch array at the tail of LE:3 referenced 11 times in 23418..23B5A.",
    },
]


def _to_int(v: Any) -> int:
    return int(v, 16) if isinstance(v, str) else int(v)


def _parse_le3_refs() -> dict[int, int]:
    refs: dict[int, int] = {}
    for line in LE3_REFS_MD.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\|\s*([0-9A-F]{4})\s*\|\s*(\d+)\s*\|", line)
        if m:
            refs[int(m.group(1), 16)] = int(m.group(2))
    return refs


def verify_spec_against_exe(spec: dict[str, Any], le3: bytes, ai_data: dict[str, Any], refs: dict[int, int]) -> tuple[bool, str]:
    s, e = spec["start"], spec["end"]
    chunk = le3[s:e]
    kind = spec["verify"]
    ref_count = sum(cnt for off, cnt in refs.items() if s <= off < e)

    if kind == "ail3dig":
        ok = chunk.startswith(b"AIL3DIG\x1a") and ref_count >= 3
        return ok, f"magic=AIL3DIG\\x1a, len=0x{len(chunk):X}, refs={ref_count}"
    if kind == "zero_init":
        ok = all(b == 0 for b in chunk) and ref_count >= 1
        return ok, f"all_zero={all(b == 0 for b in chunk)}, refs={ref_count}"
    if kind == "nonzero_bytes":
        nz = sum(1 for b in chunk if b)
        ok = nz > 0 and ref_count >= 1
        return ok, f"nonzero={nz}/{len(chunk)}, refs={ref_count}"
    if kind == "has_le1_refs":
        ok = ref_count >= 10
        return ok, f"refs={ref_count}"
    if kind == "ascii_demo":
        ok = b"demo1   .dem\x00" in chunk and ref_count >= 1
        return ok, f"contains_demo1={b'demo1   .dem' in chunk}, refs={ref_count}"
    if kind == "ascii_mapfx":
        ok = le3[0x6BC6:0x6BCF] == b"MAP_1.FX\x00" and ref_count >= 1
        return ok, f"map_fx={le3[0x6BC6:0x6BCF]!r}, refs={ref_count}"
    if kind == "ascii_startup":
        ok = b"startup.spr\x00" in chunk and ref_count >= 1
        return ok, f"startup_spr={b'startup.spr' in chunk}, refs={ref_count}"
    if kind == "settings_908d":
        ok = le3[0x908D] == 1 and le3[0x908E] == 0xFD and le3[0x908F] == 0x0D and le3[0x9099:0x90AC] == b"\xFF" * 19
        return ok, f"908D..908F={le3[0x908D:0x9090].hex()}, 19xFF={le3[0x9099:0x90AC] == b'\\xff'*19}"
    if kind == "ai_formations":
        ptrs = struct.unpack_from("<4I", le3, 0x3D45)
        raw_form = b"".join(bytes.fromhex(x) for x in ai_data["formations"])
        ok = ptrs == (0x3D55, 0x3DAB, 0x3DEC, 0) and le3[0x3D55 : 0x3D55 + len(raw_form)] == raw_form
        return ok, f"ptrs={[hex(p) for p in ptrs]}, ai_json_match={le3[0x3D55:0x3D55+len(raw_form)] == raw_form}"
    if kind == "ai_squad_messages":
        raw_m = bytes.fromhex(ai_data["squad_messages_hex"])
        ok = chunk == raw_m
        return ok, f"ai_json_match={ok} ({len(raw_m)}B)"
    if kind == "ai_army_classes":
        raw_a = bytes.fromhex(ai_data["army_classes_hex"])
        ok = chunk == raw_a
        return ok, f"ai_json_match={ok} ({raw_a.hex()})"
    if kind == "ai_fortifications":
        raw_f = b"".join(bytes.fromhex(x) for x in ai_data["fortifications"])
        ok = chunk == raw_f
        return ok, f"ai_json_match={ok} ({len(raw_f)}B)"
    if kind == "ai_jump_table":
        first6 = struct.unpack_from("<6I", chunk, 0)
        ok = first6 == (0x1ED77, 0x1ED78, 0x1ED87, 0x1EE02, 0x1EF26, 0x1EFCC) and ref_count >= 1
        return ok, f"first6={[hex(x) for x in first6]}, refs={ref_count}"
    raise ValueError(f"Unknown verify kind {kind}")


def generate(game_dir: Path) -> dict[str, Any]:
    raw, le, objs = load_verified_exe(game_dir)
    le3 = objs[2]["payload"]
    ai_data = json.loads(ORIGINAL_AI_JSON.read_text(encoding="utf-8"))
    refs = _parse_le3_refs()

    ann = json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8"))
    existing_le3 = [r for r in ann["regions"] if r.get("module") == "LE:3" and not r["id"].startswith("gm-le3-")]

    # Verify non-overlap with existing non-gm-le3 regions AND pairwise non-overlap among specs
    prev_end = -1
    rows = []
    for spec in sorted(LE3_TABLE_SPECS, key=lambda x: x["start"]):
        s, e = spec["start"], spec["end"]
        assert s >= prev_end, f"Spec overlap at {spec['id']}: {hex(s)} < {hex(prev_end)}"
        prev_end = e
        overlaps = [
            r["id"] for r in existing_le3
            if not (_to_int(r["end"]) <= s or _to_int(r["start"]) >= e)
        ]
        ok, detail = verify_spec_against_exe(spec, le3, ai_data, refs)
        rows.append({
            "id": spec["id"],
            "start": f"0x{s:04X}",
            "end": f"0x{e:04X}",
            "length": e - s,
            "name": spec["name"],
            "verified": ok,
            "verification_detail": detail,
            "overlaps_existing": overlaps,
            "sha256": hashlib.sha256(le3[s:e]).hexdigest(),
            "notes": spec["notes"],
        })

    # Compute before/after LE:3 coverage
    size = len(le3)
    cov_before = bytearray(size)
    for r in existing_le3:
        for i in range(max(0, _to_int(r["start"])), min(size, _to_int(r["end"]))):
            cov_before[i] = 1
    cov_after = bytearray(cov_before)
    for spec in LE3_TABLE_SPECS:
        for i in range(spec["start"], spec["end"]):
            cov_after[i] = 1

    return {
        "format_version": 1,
        "source_exe_sha256": hashlib.sha256(raw).hexdigest(),
        "le3_total_bytes": size,
        "le3_covered_before": sum(cov_before),
        "le3_covered_after": sum(cov_after),
        "le3_added_bytes": sum(cov_after) - sum(cov_before),
        "all_verified": all(r["verified"] for r in rows),
        "any_overlap": any(r["overlaps_existing"] for r in rows),
        "region_count": len(rows),
        "regions": rows,
    }


def append_gm_le3_annotations(data: dict[str, Any]) -> int:
    """Idempotently append verified gm-le3-* annotations to data/reverse_engineering/annotations.json."""
    if not data["all_verified"] or data["any_overlap"]:
        raise ValueError("Refusing to write annotations: verification failed or overlap detected")
    raw_text = ANNOTATIONS_PATH.read_text(encoding="utf-8")
    ann = json.loads(raw_text)
    existing_ids = {r["id"] for r in ann["regions"]}
    to_add = []
    for spec in LE3_TABLE_SPECS:
        if spec["id"] in existing_ids:
            continue
        to_add.append({
            "id": spec["id"],
            "module": "LE:3",
            "start": spec["start"],
            "end": spec["end"],
            "name": spec["name"],
            "classification": "data",
            "status": "verified",
            "evidence": [
                "docs/le3-tables-audit.md",
                "docs/le3-references.md",
                "tools/le3_tables_audit.py",
                "tests/fixtures/le3-tables-audit.json",
            ],
            "implementation": [],
            "limitations": spec["notes"],
        })
    if not to_add:
        return 0
    suffix = "\n  ]\n}\n"
    if not raw_text.endswith(suffix):
        raise ValueError("Unexpected annotations.json tail formatting")
    chunks = [
        "\n".join("    " + line for line in json.dumps(entry, indent=2, ensure_ascii=False).splitlines())
        for entry in to_add
    ]
    new_text = raw_text[: -len(suffix)] + ",\n" + ",\n".join(chunks) + suffix
    json.loads(new_text)
    ANNOTATIONS_PATH.write_text(new_text, encoding="utf-8")
    return len(to_add)


def render_markdown(data: dict[str, Any]) -> str:
    pct_b = data["le3_covered_before"] * 100.0 / data["le3_total_bytes"]
    pct_a = data["le3_covered_after"] * 100.0 / data["le3_total_bytes"]
    lines = [
        "# G21 (C77). Разметка остальных таблиц и буферов `LE:3`",
        "",
        "Отчёт и фикстура [le3-tables-audit.json](../tests/fixtures/le3-tables-audit.json) сгенерированы инструментом "
        "[le3_tables_audit.py](../tools/le3_tables_audit.py) по подлинному `NORWIND.EXE` (`SHA-256: "
        f"{data['source_exe_sha256'][:16]}…`), индексу поправок [le3-references.md](le3-references.md) и экспорту [original_ai.json](../data/original_ai.json). "
        "Ранее проверенные группы виджетов из [c77-widgets.md](c77-widgets.md) повторно не разбирались и не изменялись.",
        "",
        "## 1. Итоги покрытия `LE:3`",
        "",
        f"- Размер `LE:3`: **{data['le3_total_bytes']}** Б.",
        f"- Покрытие до G21: **{data['le3_covered_before']}** Б (**{pct_b:.2f}%**).",
        f"- Добавлено **{data['region_count']}** неперекрывающихся верифицированных записей `gm-le3-…` (`classification: data`, `status: verified`): **+{data['le3_added_bytes']}** Б.",
        f"- Покрытие после G21: **{data['le3_covered_after']}** Б (**{pct_a:.2f}%**); перекрытий с существующими записями: **0** (`any_overlap = {data['any_overlap']}`).",
        "",
        "## 2. Таблица добавленных регионов `gm-le3-…`",
        "",
        "| ID | `LE:3` (правая исключена) | Длина (Б) | Проверка по `NORWIND.EXE` и `LE:1` | Описание |",
        "|---|---|---:|---|---|",
    ]
    for r in data["regions"]:
        lines.append(
            f"| `{r['id']}` | `{r['start']}..{r['end']}` | {r['length']} | {'OK' if r['verified'] else 'FAIL'} ({r['verification_detail']}) | {r['name']} |"
        )

    lines.extend([
        "",
        "## 3. Команды воспроизведения",
        "",
        "```sh",
        'python3 tools/le3_tables_audit.py --game "$NORTHWIND_GAME" --write-fixture --write-doc --write-annotations',
        "python3 tools/assembly_database.py sync && python3 tools/assembly_database.py report",
        'NORTHWIND_GAME="$NORTHWIND_GAME" python3 -m unittest tests/test_le3_tables_audit.py -v',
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
    parser.add_argument("--write-annotations", action="store_true")
    args = parser.parse_args()

    data = generate(args.game)
    if args.write_fixture:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {args.fixture}")
    if args.write_doc:
        args.doc.parent.mkdir(parents=True, exist_ok=True)
        args.doc.write_text(render_markdown(data), encoding="utf-8")
        print(f"Wrote {args.doc}")
    if args.write_annotations:
        added = append_gm_le3_annotations(data)
        print(f"Added {added} gm-le3-* annotations to {ANNOTATIONS_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
