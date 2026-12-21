#!/usr/bin/env python3
"""Audit remaining LE:3 tables and strings outside the 518 known entries (G53).

Verifies:
- Every newly annotated gm-le3-* region (non-overlapping with existing annotations)
  against NORWIND.EXE LE:3 bytes (SHA-256, zero-fill, or 0xFF-fill), LE:1 fixups,
  and data/strings.json.
- String completeness across all LE:1-referenced LE:3 addresses outside the 518
  addresses already tracked in data/strings.json.
- Remaining unreviewed LE:3 gaps left without guessing.

Does not commit raw EXE bytes or disassembly listings.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import INNER_MZ, read_le_objects  # noqa: E402
import le3_references  # noqa: E402

DEFAULT_GAME = os.environ.get("NORTHWIND_GAME", "")
DEFAULT_FIXTURE = ROOT / "tests/fixtures/le3-strings-remaining.json"
DEFAULT_DOC = ROOT / "docs/le3-strings-remaining.md"
ANNOTATIONS_PATH = ROOT / "data/reverse_engineering/annotations.json"
STRINGS_PATH = ROOT / "data/strings.json"


@dataclass(frozen=True)
class Le3CandidateRegion:
    ann_id: str
    start: int
    end: int
    fill_kind: str  # "zero", "ff", or "sha256"
    name: str
    required_le1_targets: tuple[int, ...]
    category: str  # "le1_fixup", "strings_json", "victory_pad"
    notes: str


# All ranges are half-open [start, end), strictly disjoint from all 632 pre-existing LE:3 annotations.
NEW_REGIONS: tuple[Le3CandidateRegion, ...] = (
    Le3CandidateRegion("gm-le3-00000-ui-flag-word", 0x00000, 0x00002, "zero", "LE:3 zero-init global word 0000..0001 (LE:1 02541)", (0x00000,), "le1_fixup", "2-byte zero-initialized global word referenced by 32 LE:1 fixups (e.g. 02541)."),
    Le3CandidateRegion("gm-le3-00004-ui-flag-byte", 0x00004, 0x00005, "zero", "LE:3 zero-init global byte 0004 (LE:1 04875)", (0x00004,), "le1_fixup", "1-byte zero-initialized global flag referenced by 39 LE:1 fixups (e.g. 04875)."),
    Le3CandidateRegion("gm-le3-0000e-ui-state-dword", 0x0000E, 0x00012, "zero", "LE:3 zero-init global dword 000E..0011 (LE:1 04E37)", (0x0000E,), "le1_fixup", "4-byte zero-initialized global dword cleared at LE:1 04E37."),
    Le3CandidateRegion("gm-le3-0004c-sound-ui-bytes", 0x0004C, 0x0004E, "zero", "LE:3 zero-init global bytes 004C..004D (LE:1 02555, 068DB)", (0x0004C, 0x0004D), "le1_fixup", "2-byte zero-initialized flags referenced at LE:1 02555 and 068DB."),
    Le3CandidateRegion("gm-le3-00438-strings-count-squad", 0x00438, 0x0044B, "sha256", "CP866 labels 'Численность ' and 'Отряд' (data/strings.json)", (), "strings_json", "Two FF-terminated CP866 UI labels already indexed in data/strings.json (1080, 1093)."),
    Le3CandidateRegion("gm-le3-004b7-string-turn-transition", 0x004B7, 0x004F0, "sha256", "CP866 label 'Переход хода ...' (data/strings.json, LE:1 fixup 04C4)", (0x004C4,), "strings_json", "57-byte FF-terminated CP866 turn-transition string indexed in data/strings.json (1207); internal fixup at 04C4."),
    Le3CandidateRegion("gm-le3-0079a-army03-obe-and-globals", 0x0079A, 0x007D4, "sha256", "Filename 'army__03.obe' (data/strings.json) and adjacent runtime fields (7 LE:1 fixups)", (0x0079A, 0x007A3, 0x007B8, 0x007BC, 0x007C0), "le1_fixup", "58-byte block holding ASCII 'army__03.obe\\0' (strings.json 1955) plus adjacent globals referenced by 7 LE:1 fixups (0C617..0CDC2)."),
    Le3CandidateRegion("gm-le3-01ffd-strings-alliance", 0x01FFD, 0x02044, "sha256", "Diplomacy alliance CP866 dialog strings (data/strings.json 8190, 8223)", (), "strings_json", "71-byte diplomacy response block (variant count byte + two FF-terminated CP866 strings in data/strings.json)."),
    Le3CandidateRegion("gm-le3-0312a-string-peace-forest", 0x0312A, 0x0314B, "sha256", "Diplomacy CP866 string fragment (data/strings.json 12586)", (), "strings_json", "33-byte FF-terminated CP866 fragment indexed in data/strings.json (12586)."),
    Le3CandidateRegion("gm-le3-03237-string-peace-kalach", 0x03237, 0x03259, "sha256", "Diplomacy CP866 string fragment (data/strings.json 12855)", (), "strings_json", "34-byte FF-terminated CP866 fragment indexed in data/strings.json (12855)."),
    Le3CandidateRegion("gm-le3-0396d-strings-campaign-events", 0x0396D, 0x03B27, "sha256", "Campaign event CP866 dialog block (7 entries in data/strings.json)", (), "strings_json", "442-byte block of 7 variant-counted FF-terminated CP866 event messages indexed in data/strings.json (14702..15090)."),
    Le3CandidateRegion("gm-le3-03b4e-string-choose-nation", 0x03B4E, 0x03B5D, "sha256", "CP866 diplomacy UI label 'Выберите народ' (data/strings.json 15182)", (), "strings_json", "15-byte FF-terminated CP866 label indexed in data/strings.json (15182)."),
    Le3CandidateRegion("gm-le3-03b84-string-their-offers", 0x03B84, 0x03B94, "sha256", "CP866 diplomacy UI label 'Их предложения:' (data/strings.json 15236)", (), "strings_json", "16-byte FF-terminated CP866 label indexed in data/strings.json (15236)."),
    Le3CandidateRegion("gm-le3-03bbb-string-our-offers", 0x03BBB, 0x03BCC, "sha256", "CP866 diplomacy UI label 'Наши предложения' (data/strings.json 15291)", (), "strings_json", "17-byte FF-terminated CP866 label indexed in data/strings.json (15291)."),
    Le3CandidateRegion("gm-le3-03bf3-string-send-reply", 0x03BF3, 0x03C01, "sha256", "CP866 diplomacy UI label 'Послать ответ' (data/strings.json 15347)", (), "strings_json", "14-byte FF-terminated CP866 label indexed in data/strings.json (15347)."),
    Le3CandidateRegion("gm-le3-03cd1-runtime-globals", 0x03CD1, 0x03CDE, "zero", "LE:3 zero-init globals 3CD1..3CDD (LE:1 0F622, 0F614, 02573)", (0x03CD1, 0x03CD9, 0x03CDA), "le1_fixup", "13-byte zero-initialized runtime block (3CDA..3CDD zeroed on campaign load, G50)."),
    Le3CandidateRegion("gm-le3-03d20-runtime-globals", 0x03D20, 0x03D45, "zero", "LE:3 zero-init globals 3D20..3D44 (10 LE:1 fixups, 10076..10136)", (0x03D20, 0x03D21, 0x03D25, 0x03D29, 0x03D35), "le1_fixup", "37-byte zero-initialized runtime block referenced by 10 LE:1 fixups in 10076..10136."),
    Le3CandidateRegion("gm-le3-04515-strings-item-names", 0x04515, 0x0466E, "sha256", "24 CP866 item/artifact names (data/strings.json 17685..18012)", (), "strings_json", "345-byte table of 24 FF-terminated CP866 artifact names ('Рукопись' ..) indexed in data/strings.json."),
    Le3CandidateRegion("gm-le3-09086-audio-runtime-bytes", 0x09086, 0x0908D, "zero", "LE:3 zero-init audio/driver globals 9086..908C (7 LE:1 fixups)", (0x09086, 0x09087, 0x09088, 0x0908C), "le1_fixup", "7-byte zero-initialized audio runtime flags referenced at LE:1 12E42, 13760..137FA."),
    Le3CandidateRegion("gm-le3-0992e-intro-smk", 0x0992E, 0x0993C, "sha256", "Padding + 'intro.smk\\0' filename (data/strings.json 39218, LE:1 15714)", (0x09932,), "le1_fixup", "14-byte block (4 zero bytes + 'intro.smk\\0') passed to intro player at LE:1 15714."),
    Le3CandidateRegion("gm-le3-09a80-video-handle", 0x09A80, 0x09A84, "zero", "LE:3 zero-init dword 9A80..9A83 (LE:1 15719)", (0x09A80,), "le1_fixup", "4-byte zero-initialized video handle/pointer written at LE:1 15719."),
    Le3CandidateRegion("gm-le3-09a98-video-runtime-state", 0x09A98, 0x09ABE, "zero", "LE:3 zero-init video/UI globals 9A98..9ABD (10 LE:1 fixups)", (0x09A98, 0x09A9C, 0x09A9D, 0x09AA2, 0x09AAA, 0x09ABA), "le1_fixup", "38-byte zero-initialized block referenced by 10 LE:1 fixups in 15751..16596."),
    Le3CandidateRegion("gm-le3-09b22-video-viewport-state", 0x09B22, 0x09B32, "zero", "LE:3 zero-init globals 9B22..9B31 (LE:1 16393..1647E)", (0x09B22, 0x09B2A, 0x09B2E), "le1_fixup", "16-byte zero-initialized block referenced at LE:1 16393, 163CD, 1647E."),
    Le3CandidateRegion("gm-le3-09b36-video-loop-state", 0x09B36, 0x09B3E, "zero", "LE:3 zero-init globals 9B36..9B3D (LE:1 16485, 16491)", (0x09B36, 0x09B3A), "le1_fixup", "8-byte zero-initialized state referenced at LE:1 16485 and 16491."),
    Le3CandidateRegion("gm-le3-09b41-video-word-fields", 0x09B41, 0x09B49, "zero", "LE:3 zero-init word fields 9B43..9B48 (LE:1 16225, 162AD, 16335)", (0x09B43, 0x09B45, 0x09B47), "le1_fixup", "8-byte zero-initialized block containing three word fields written at LE:1 16225, 162AD, 16335."),
    Le3CandidateRegion("gm-le3-0acbc-case-swap-lut", 0x0ACBC, 0x0ADBC, "sha256", "256-byte ASCII + CP866 toggle-case lookup table (LE:1 13CEA)", (0x0ACBC,), "le1_fixup", "256-byte involution table swapping ASCII A-Z <-> a-z and CP866 Cyrillic uppercase <-> lowercase (including Ё/ё, Є/є, Ї/ї, Ў/ў); indexed at LE:1 13CEA."),
    Le3CandidateRegion("gm-le3-0af69-hotseat-setup-state", 0x0AF69, 0x0B50E, "sha256", "Hotseat/network setup metadata, 27-byte UI widget tables, and timer label pointer table B4F6 (12 LE:1 fixups)", (0x0AFB7, 0x0AFB8, 0x0AFBC, 0x0AFC2, 0x0B1BC, 0x0B1C4, 0x0B2ED, 0x0B3C9, 0x0B4F6), "le1_fixup", "1445-byte block: setup metadata (AF69..AFC1), 506-byte zero buffer (AFC2..B1BB), two 27-byte widget arrays (B1C4, B3C9), and 6-dword pointer table B4F6 -> '5..30 минут'."),
    Le3CandidateRegion("gm-le3-0b528-setup-strings-and-ff-pad", 0x0B528, 0x0B75A, "sha256", "319 B FF-fill buffer, player/timer pointer table B667, CP866 setup strings, and UI glyph LUT B756 (' _ +')", (0x0B667, 0x0B70B, 0x0B70F, 0x0B711, 0x0B72F, 0x0B751, 0x0B752, 0x0B756), "le1_fixup", "562-byte block: 319 B 0xFF pad (B528..B666), pointer table B667 -> player labels, 9 CP866 labels in data/strings.json (B673..B70A), runtime state (B70B..B755), and 4-byte ASCII LUT ' _ +' at B756 (outside strings.json)."),
    Le3CandidateRegion("gm-le3-0e26b-victory-pad-10", 0x0E26B, 0x0E36A, "ff", "Victory initial text slot 10 FF-fill padding (255 B)", (), "victory_pad", "255-byte 0xFF-filled tail of fixed 256-byte victory text slot 10."),
    Le3CandidateRegion("gm-le3-0e36b-victory-pad-11", 0x0E36B, 0x0E46A, "ff", "Victory initial text slot 11 FF-fill padding (255 B)", (), "victory_pad", "255-byte 0xFF-filled tail of fixed 256-byte victory text slot 11."),
    Le3CandidateRegion("gm-le3-0e46b-victory-pad-12", 0x0E46B, 0x0E56A, "ff", "Victory initial text slot 12 FF-fill padding (255 B)", (), "victory_pad", "255-byte 0xFF-filled tail of fixed 256-byte victory text slot 12."),
    Le3CandidateRegion("gm-le3-0e577-victory-pad-13", 0x0E577, 0x0E676, "ff", "Victory initial text slot 13 FF-fill padding (255 B)", (), "victory_pad", "255-byte 0xFF-filled tail of fixed 256-byte victory text slot 13."),
    Le3CandidateRegion("gm-le3-0e677-victory-pad-14", 0x0E677, 0x0E776, "ff", "Victory initial text slot 14 FF-fill padding (255 B)", (), "victory_pad", "255-byte 0xFF-filled tail of fixed 256-byte victory text slot 14."),
    Le3CandidateRegion("gm-le3-0e78e-victory-pad-15", 0x0E78E, 0x0E88D, "ff", "Victory initial text slot 15 FF-fill padding (255 B)", (), "victory_pad", "255-byte 0xFF-filled tail of fixed 256-byte victory text slot 15."),
    Le3CandidateRegion("gm-le3-0e88e-victory-pad-16", 0x0E88E, 0x0E98D, "ff", "Victory initial text slot 16 FF-fill padding (255 B)", (), "victory_pad", "255-byte 0xFF-filled tail of fixed 256-byte victory text slot 16."),
    Le3CandidateRegion("gm-le3-0e98e-victory-pad-17", 0x0E98E, 0x0EA8D, "ff", "Victory initial text slot 17 FF-fill padding (255 B)", (), "victory_pad", "255-byte 0xFF-filled tail of fixed 256-byte victory text slot 17."),
    Le3CandidateRegion("gm-le3-0ea8e-victory-pad-18", 0x0EA8E, 0x0EB8D, "ff", "Victory initial text slot 18 FF-fill padding (255 B)", (), "victory_pad", "255-byte 0xFF-filled tail of fixed 256-byte victory text slot 18."),
    Le3CandidateRegion("gm-le3-0eb8e-victory-pad-19", 0x0EB8E, 0x0EC8D, "ff", "Victory initial text slot 19 FF-fill padding (255 B)", (), "victory_pad", "255-byte 0xFF-filled tail of fixed 256-byte victory text slot 19."),
    Le3CandidateRegion("gm-le3-0f0eb-ai-fort-ptrs", 0x0F0EB, 0x0F0F8, "sha256", "AI fortification runtime fields (F0EB..F0EF) and pointer table F0F0 -> F0F8 (LE:1 22853..22B77)", (0x0F0EB, 0x0F0EC, 0x0F0F0), "le1_fixup", "13-byte block immediately before gm-le3-f0f8-ai-fortifications: byte F0EB, dword F0EC, and 2-dword pointer table [0xF0F8, 0] at F0F0."),
)

# Remaining 7 gaps intentionally left unreviewed without guessing (no direct LE:1 fixups).
UNREVIEWED_EXPLANATIONS = {
    (0x002DC, 0x0033F): "99 B between cx-c77-fixed-2be and cx-c77-order-33f; no direct LE:1 fixup (likely inline widget/dialog payload).",
    (0x019BE, 0x01A56): "152 B between cx-c77-dip-19ab and cx-c77-dip-1a56; no direct LE:1 fixup (diplomacy table metadata/continuation).",
    (0x03E2D, 0x03E83): "86 B between gm-le3-3d45-ai-formations and gm-le3-3e83-region-snapshot-ptrs; no direct LE:1 fixup or internal LE:3 ptr.",
    (0x04782, 0x04790): "14 B zero-fill padding without direct LE:1 fixup.",
    (0x0B8E6, 0x0C94F): "4201 B after gm-le3-b8ba-turn-banner-and-startup-spr: 101 B two campaign screen widget records (B8E6..B94A) + 4100 B zero buffer; no direct LE:1 fixup.",
    (0x0D03E, 0x0D04E): "16 B zero-fill padding without direct LE:1 fixup.",
    (0x0D052, 0x0D062): "16 B zero-fill padding without direct LE:1 fixup.",
}


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def scan_unindexed_strings(le3: bytes, refs: dict[int, list[int]], known_le3_offsets: set[int], known_spans: list[tuple[int, int]]) -> list[dict]:
    extra = []
    for addr in sorted(refs):
        if addr in known_le3_offsets or any(s <= addr < e for s, e in known_spans):
            continue
        end_0 = le3.find(b"\x00", addr, min(len(le3), addr + 80))
        end_ff = le3.find(b"\xff", addr, min(len(le3), addr + 80))
        cands = [e for e in (end_0, end_ff) if e >= addr + 4]
        if not cands:
            continue
        end = min(cands)
        raw = le3[addr:end]
        good = sum(1 for b in raw if (32 <= b < 127) or (0x80 <= b <= 0xAF) or (0xE0 <= b <= 0xEF))
        letters = sum(1 for b in raw if (0x41 <= b <= 0x5A) or (0x61 <= b <= 0x7A) or (0x80 <= b <= 0xAF) or (0xE0 <= b <= 0xEF))
        if good == len(raw) and letters >= 3:
            extra.append({
                "address": f"0x{addr:05X}",
                "length": end - addr,
                "terminator": f"0x{le3[end]:02X}",
                "ref_count": len(refs[addr]),
                "first_le1_site": f"0x{refs[addr][0]:05X}",
                "text": raw.decode("cp866", errors="replace"),
            })
    return extra


def verify_and_build(game_dir: Path, annotations_path: Path = ANNOTATIONS_PATH, strings_path: Path = STRINGS_PATH) -> dict:
    exe = (game_dir / "NORWIND.EXE").read_bytes()
    le, objects = read_le_objects(exe, INNER_MZ)
    le3 = next(o["payload"] for o in objects if o["index"] == 3)
    refs = le3_references.references(exe, le, objects)

    strings_data = json.loads(strings_path.read_text(encoding="utf-8"))
    known_le3_offsets = {e["offset"] for e in strings_data["strings"] if e.get("source") == "LE:3"}
    known_spans = [(e["offset"], e["offset"] + e["length"] + 1) for e in strings_data["strings"] if e.get("source") == "LE:3"]

    annotations = json.loads(annotations_path.read_text(encoding="utf-8"))
    ann_by_id = {r["id"]: r for r in annotations["regions"]}
    preexisting_le3 = [r for r in annotations["regions"] if r["module"] == "LE:3" and r["id"] not in {c.ann_id for c in NEW_REGIONS}]

    verified_entries = []
    for reg in NEW_REGIONS:
        chunk = le3[reg.start : reg.end]
        if len(chunk) != reg.end - reg.start:
            raise ValueError(f"Out of bounds LE:3 region: {reg.ann_id}")
        if reg.fill_kind == "zero":
            if any(b != 0 for b in chunk):
                raise ValueError(f"Expected zero-fill for {reg.ann_id}")
            digest = None
        elif reg.fill_kind == "ff":
            if any(b != 0xFF for b in chunk):
                raise ValueError(f"Expected 0xFF-fill for {reg.ann_id}")
            digest = None
        else:
            digest = sha256_hex(chunk)
        for tgt in reg.required_le1_targets:
            if tgt not in refs:
                raise ValueError(f"Missing LE:1 fixup -> LE:3 0x{tgt:05X} for {reg.ann_id}")
        # Disjoint check against non-G53 LE:3 annotations
        for ex in preexisting_le3:
            if max(reg.start, ex["start"]) < min(reg.end, ex["end"]):
                raise ValueError(f"Overlap between {reg.ann_id} and {ex['id']}")
        # Confirm strings_json regions actually contain indexed strings
        str_hits = sorted(off for off in known_le3_offsets if reg.start <= off < reg.end)
        if reg.category == "strings_json" and not str_hits:
            raise ValueError(f"No data/strings.json entries inside {reg.ann_id}")
        verified_entries.append({
            "id": reg.ann_id,
            "start": reg.start,
            "end": reg.end,
            "size": reg.end - reg.start,
            "start_hex": f"0x{reg.start:05X}",
            "end_hex": f"0x{reg.end:05X}",
            "fill_kind": reg.fill_kind,
            "sha256": digest,
            "category": reg.category,
            "required_le1_targets": [f"0x{t:05X}" for t in reg.required_le1_targets],
            "strings_json_offsets": str_hits,
            "in_annotations": reg.ann_id in ann_by_id,
            "name": reg.name,
            "notes": reg.notes,
        })

    # Verify the ASCII + CP866 toggle-case involution LUT at 0xACBC..0x0ADBC explicitly
    case_lut = le3[0x0ACBC:0x0ADBC]
    if case_lut[ord("A")] != ord("a") or case_lut[ord("a")] != ord("A") or case_lut[0xF0] != 0xF1 or any(case_lut[case_lut[i]] != i for i in range(256)):
        raise ValueError("LE:3 0x0ACBC..0x0ADBC is no longer the ASCII/CP866 toggle-case LUT")

    # Verify the 4-byte ASCII UI glyph LUT outside strings.json at 0xB756..0xB75A
    glyph_lut = le3[0x0B756:0x0B75A]
    if glyph_lut != b" _ +":
        raise ValueError(f"LE:3 0x0B756..0x0B75A glyph LUT mismatch: {glyph_lut!r}")

    unindexed_long_strings = scan_unindexed_strings(le3, refs, known_le3_offsets, known_spans)

    # Check exact remaining LE:3 gaps
    covered_spans = sorted([(r["start"], r["end"]) for r in preexisting_le3] + [(r.start, r.end) for r in NEW_REGIONS])
    cur = 0
    remaining_gaps = []
    for a, b in covered_spans:
        if a > cur:
            remaining_gaps.append({
                "start": cur,
                "end": a,
                "size": a - cur,
                "start_hex": f"0x{cur:05X}",
                "end_hex": f"0x{a:05X}",
                "explanation": UNREVIEWED_EXPLANATIONS.get((cur, a), "unexplained gap"),
            })
        cur = max(cur, b)
    if cur < len(le3):
        remaining_gaps.append({
            "start": cur,
            "end": len(le3),
            "size": len(le3) - cur,
            "start_hex": f"0x{cur:05X}",
            "end_hex": f"0x{len(le3):05X}",
            "explanation": UNREVIEWED_EXPLANATIONS.get((cur, len(le3)), "unexplained gap"),
        })

    new_bytes = sum(e["size"] for e in verified_entries)
    remaining_bytes = sum(g["size"] for g in remaining_gaps)
    return {
        "format_version": 1,
        "exe_sha256": sha256_hex(exe),
        "le3_size": len(le3),
        "strings_json_total": len(strings_data["strings"]),
        "strings_json_le3": len(known_le3_offsets),
        "unindexed_code_referenced_long_strings": unindexed_long_strings,
        "short_unindexed_glyph_lut": {
            "address": "0x0B756..0x0B75A",
            "size": 4,
            "text": glyph_lut.decode("ascii"),
            "le1_site": f"0x{refs[0x0B756][0]:05X}",
            "in_strings_json": 0x0B756 in known_le3_offsets,
        },
        "new_regions_count": len(verified_entries),
        "new_regions_bytes": new_bytes,
        "by_category": {
            cat: {
                "count": sum(1 for e in verified_entries if e["category"] == cat),
                "bytes": sum(e["size"] for e in verified_entries if e["category"] == cat),
            }
            for cat in ("le1_fixup", "strings_json", "victory_pad")
        },
        "total_covered_bytes": len(le3) - remaining_bytes,
        "remaining_unreviewed_bytes": remaining_bytes,
        "remaining_gaps_count": len(remaining_gaps),
        "remaining_gaps": remaining_gaps,
        "new_regions": verified_entries,
    }


def render_markdown(report: dict) -> str:
    pct = report["total_covered_bytes"] * 100.0 / report["le3_size"]
    lines = [
        "# G53. `LE:3` и строки: остаток G21/G22",
        "",
        "Генератор: [le3_strings_remaining_audit.py](../tools/le3_strings_remaining_audit.py), "
        "фикстура: [le3-strings-remaining.json](../tests/fixtures/le3-strings-remaining.json), "
        "тест: [test_le3_strings_remaining.py](../tests/test_le3_strings_remaining.py). "
        "Существующие пометки `cx-*` и прежние `gm-le3-*` **не изменены**.",
        "",
        "## Итог полноты",
        "",
        f"- Размер `LE:3`: **{report['le3_size']} Б** (`0x00000..0x{report['le3_size']:05X}`).",
        f"- Новые проверенные пометки `gm-le3-…` (`classification: data`, `status: verified`): "
        f"**{report['new_regions_count']} участков**, **+{report['new_regions_bytes']} Б**:",
        f"  - Таблицы и глобалы с прямыми поправками `LE:1`: **{report['by_category']['le1_fixup']['count']}** "
        f"({report['by_category']['le1_fixup']['bytes']} Б).",
        f"  - Блоки строк, уже входящих в `data/strings.json`: **{report['by_category']['strings_json']['count']}** "
        f"({report['by_category']['strings_json']['bytes']} Б).",
        f"  - Хвосты `0xFF`-заполнения 10 фиксированных слотов финала (`E26B..EC8D`): "
        f"**{report['by_category']['victory_pad']['count']}** ({report['by_category']['victory_pad']['bytes']} Б).",
        f"- Итоговое покрытие `LE:3`: **{report['total_covered_bytes']} / {report['le3_size']} Б ({pct:.1f} %)**; "
        f"остаток без прямых поправок `LE:1`: **{report['remaining_unreviewed_bytes']} Б** "
        f"({report['remaining_gaps_count']} промежутков).",
        f"- Полнота строк (`data/strings.json`): всего **{report['strings_json_total']}** адресов (**{report['strings_json_le3']}** в `LE:3`). "
        f"Длинных (≥ 4 Б, NUL/FF-терминированных) строк с поправками `LE:1` **вне** 518 известных адресов: "
        f"**{len(report['unindexed_code_referenced_long_strings'])}**.",
        f"- Единственная короткая ASCII-таблица вне `data/strings.json`: **`{report['short_unindexed_glyph_lut']['address']}`** "
        f"(`{report['short_unindexed_glyph_lut']['text']}`, {report['short_unindexed_glyph_lut']['size']} Б, "
        f"`LE:1 {report['short_unindexed_glyph_lut']['le1_site']}`, `in_strings_json={report['short_unindexed_glyph_lut']['in_strings_json']}`).",
        "",
        "## Новые пометки `gm-le3-…` (`verified`)",
        "",
        "| Пометка | Диапазон | Б | Тип | Поправки `LE:1` | Проверка | Назначение |",
        "|---|---|---:|---|---|---|---|",
    ]
    for e in report["new_regions"]:
        refs_s = ", ".join(e["required_le1_targets"][:4])
        if len(e["required_le1_targets"]) > 4:
            refs_s += f" (+{len(e['required_le1_targets']) - 4})"
        if not refs_s:
            refs_s = "—"
        chk = f"`{e['sha256'][:10]}…`" if e["sha256"] else f"`{e['fill_kind']}`"
        lines.append(
            f"| `{e['id']}` | `{e['start_hex']}..{e['end_hex']}` | {e['size']} | `{e['category']}` | {refs_s} | {chk} | {e['name']} |"
        )

    lines.extend(
        [
            "",
            f"## Оставшиеся `unreviewed`-промежутки ({report['remaining_unreviewed_bytes']} Б, без догадок)",
            "",
            "| Диапазон | Б | Причина / наблюдение |",
            "|---|---:|---|",
        ]
    )
    for g in report["remaining_gaps"]:
        lines.append(f"| `{g['start_hex']}..{g['end_hex']}` | {g['size']} | {g['explanation']} |")

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. **Пересобрать сводки покрытия после принятия `annotations.json` из G53:**",
            "   - **Файлы:** [`docs/assembly-coverage.json`](assembly-coverage.json) и [`docs/annotation-audit.md`](annotation-audit.md).",
            f"   - **Точное изменение:** после принятия `data/reverse_engineering/annotations.json` пересобрать базу покрытия (`tools/assembly_database.py`) и прогнать `python3 tools/audit_annotations.py --write`, чтобы зафиксировать рост `LE:3` до **`{report['total_covered_bytes']} / {report['le3_size']} Б ({pct:.1f} %)`**.",
            "   - **Чем проверить:** `NORTHWIND_GAME=\"$GAME\" python3 tools/le3_strings_remaining_audit.py --game \"$GAME\" --check`, `NORTHWIND_GAME=\"$GAME\" python3 -m unittest tests/test_le3_strings_remaining.py tests/test_audit_annotations.py`.",
            "2. **При желании добавить `0x0B756` (`\" _ +\"`, 4 Б) в индекс строк/символов:**",
            "   - **Файл:** [`tools/game_strings.py`](../tools/game_strings.py) / [`data/strings.json`](../data/strings.json).",
            "   - **Точное изменение:** задокументировать 4-байтную ASCII-таблицу знаков `LE:3 0x0B756..0x0B75A` (читается `mov al, [eax + 0xB756]` на `LE:1 1BEC9`) — без терминатора `00`/`FF`, поэтому в 518 строковых записей не попала.",
            "   - **Чем проверить:** `python3 -m unittest tests/test_le3_strings_remaining.py`.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit remaining LE:3 tables and strings (G53).")
    parser.add_argument("--game", default=DEFAULT_GAME, help="Directory with NORWIND.EXE")
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    if not args.game:
        raise SystemExit("Pass --game <dir> or set NORTHWIND_GAME")

    report = verify_and_build(Path(args.game))
    fixture_text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    doc_text = render_markdown(report)

    if args.write:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(fixture_text, encoding="utf-8")
        args.doc.write_text(doc_text, encoding="utf-8")
        print(
            f"Wrote {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} "
            f"({report['new_regions_count']} new regions, +{report['new_regions_bytes']} B; "
            f"LE:3 {report['total_covered_bytes']}/{report['le3_size']} B)"
        )
        return 0

    if args.check:
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != fixture_text:
            raise SystemExit(f"Fixture out of date: {args.fixture}")
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != doc_text:
            raise SystemExit(f"Document out of date: {args.doc}")
        print(
            f"OK: {report['new_regions_count']} new LE:3 regions (+{report['new_regions_bytes']} B), "
            f"{len(report['unindexed_code_referenced_long_strings'])} unindexed long strings"
        )
        return 0

    print(fixture_text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
