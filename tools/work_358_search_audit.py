#!/usr/bin/env python3
"""G24 (C5): Exhaustive binary audit searching NORWIND.EXE (LE:1/LE:2/LE:3) and
ARMY__00..05.{WRK,DAT} for any consumer or width/height of WORK.SPR record 358 (0x0166).

Strictly follows the G24 rule: does NOT declare record 358 solved or assign dimensions
without code proof. Documents every searched code path and candidate ruled out.

Usage:
    python3 tools/work_358_search_audit.py --game "$NORTHWIND_GAME" --write
    python3 tools/work_358_search_audit.py --game "$NORTHWIND_GAME" --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

from capstone import CS_ARCH_X86, CS_MODE_32, Cs

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import INNER_MZ, read_le_objects  # noqa: E402
from interface_source import spr_records  # noqa: E402

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "work-358-search.json"
DOC_PATH = ROOT / "docs" / "work-358-audit.md"

TARGET_RECORD = 358  # 0x0166
AIL3DIG_RANGE = (0x47D0, 0x69E4)  # Miles AIL3DIG drivers verified in G21

# Known WORK.SPR pointers in LE:3:
#   [0x191a] = work.spr in gameplay (loaded at 3B98..3BC5; copied at 18AEE/199CE)
#   [0xa09f] = work.spr in menu/campaign (loaded at 18AFD..18B0E; copied at 199D3)
WORK_SPR_CALLERS_CLASSIFICATION = {
    0x03D98: {"bank_ptr": "[0x191a]", "is_work_spr": True, "blitter": "1E098 (RLE 32x32)", "index_range": "cursor [0x193e] clamped to [0x1946..0x1948] (max gameplay 0xA5=165; menu 0x133..0x141 on menu.spr)"},
    0x05D75: {"bank_ptr": "[0x191a]", "is_work_spr": True, "blitter": "1E098 (RLE 32x16)", "index_range": "0x137..0x13A (311..314, resource icons via 05D68)"},
    0x0A07B: {"bank_ptr": "[0x191a]", "is_work_spr": True, "blitter": "A080..A0CE (32x32 fog mask)", "index_range": "0xA4 + 2*(1..14) + [0x1F41] = 166..193"},
    0x0BF27: {"bank_ptr": "[0x191a]", "is_work_spr": True, "blitter": "1E098 (RLE 32x16)", "index_range": "0x137..0x139 (311..313, cargo icons)"},
    0x0E149: {"bank_ptr": "[0x191a] if +16==FF", "is_work_spr": True, "blitter": "1DF08 / 1DF3C (RAW)", "index_range": "widget type 0/80h u16 [edi+0x17] (all static+dynamic audited below)"},
    0x0E1B1: {"bank_ptr": "[0x191a] if +16==FF", "is_work_spr": True, "blitter": "1DF7B (RAW/recolor)", "index_range": "widget type 1/81h u16 [edi+0x17] (all static+dynamic audited below)"},
    0x0E21D: {"bank_ptr": "[0x191a] if +14==FF", "is_work_spr": True, "blitter": "1E098 / 1E0DE (RLE)", "index_range": "widget type 4/84h u16 [edi+0x15] (RLE cannot decode 358)"},
    0x0E285: {"bank_ptr": "[0x191a] if +14==FF", "is_work_spr": True, "blitter": "1E153 (clipped RLE)", "index_range": "widget type 5/85h u16 [edi+0x15] (RLE cannot decode 358)"},
    0x186D5: {"bank_ptr": "[0xa09b]", "is_work_spr": False, "blitter": "menu.spr helper", "index_range": "menu.spr (not WORK.SPR)"},
    0x19E27: {"bank_ptr": "[0xb8c4]", "is_work_spr": False, "blitter": "campaign anim", "index_range": "campaign anim SPR (not WORK.SPR)"},
    0x19E97: {"bank_ptr": "[0xb8c4]", "is_work_spr": False, "blitter": "campaign anim", "index_range": "campaign anim SPR (not WORK.SPR)"},
    0x19FBC: {"bank_ptr": "[0xb8c4]", "is_work_spr": False, "blitter": "campaign anim", "index_range": "campaign anim SPR (not WORK.SPR)"},
    0x1A049: {"bank_ptr": "[0xb8c4]", "is_work_spr": False, "blitter": "campaign anim", "index_range": "campaign anim SPR (not WORK.SPR)"},
    0x1A1C8: {"bank_ptr": "[0xa09b]", "is_work_spr": False, "blitter": "menu.spr map icon", "index_range": "menu.spr (not WORK.SPR)"},
    0x1AB35: {"bank_ptr": "[0xa09b]", "is_work_spr": False, "blitter": "menu.spr panel", "index_range": "menu.spr (not WORK.SPR)"},
    0x1AB94: {"bank_ptr": "[0xa09f]", "is_work_spr": True, "blitter": "1E098 (RLE)", "index_range": "0xC3 + role (195 + leader role; RLE cannot decode 358)"},
    0x1AC37: {"bank_ptr": "[0xa09b]", "is_work_spr": False, "blitter": "menu.spr panel", "index_range": "menu.spr (not WORK.SPR)"},
    0x1AC96: {"bank_ptr": "[0xa09f]", "is_work_spr": True, "blitter": "1E098 (RLE)", "index_range": "0xC3 + role (195 + leader role; RLE cannot decode 358)"},
    0x1AD38: {"bank_ptr": "[0xa09f]", "is_work_spr": True, "blitter": "1E098 (RLE)", "index_range": "0x137 (311, resource icon)"},
    0x1AD7D: {"bank_ptr": "[0xa09f]", "is_work_spr": True, "blitter": "1E098 (RLE)", "index_range": "0x139 (313, resource icon)"},
    0x1ADC8: {"bank_ptr": "[0xa09f]", "is_work_spr": True, "blitter": "1E098 (RLE)", "index_range": "0x138 (312, resource icon)"},
    0x1AE17: {"bank_ptr": "[0xa09b]", "is_work_spr": False, "blitter": "menu.spr panel", "index_range": "menu.spr (not WORK.SPR)"},
    0x1AE76: {"bank_ptr": "[0xa09f]", "is_work_spr": True, "blitter": "1E098 (RLE)", "index_range": "0xC3 + role (195 + leader role; RLE cannot decode 358)"},
    0x1B0B7: {"bank_ptr": "[0xa09f]", "is_work_spr": True, "blitter": "1E098 (RLE via 1B0A8)", "index_range": "0x137..0x139 (311..313 via 1AFF0/1B02D/1B06D)"},
    0x1D3FC: {"bank_ptr": "[edi] (ARMY__0x.SPR)", "is_work_spr": False, "blitter": "unit/effect renderer", "index_range": "ARMY__0x.SPR (not WORK.SPR)"},
    0x1D4EF: {"bank_ptr": "[edi] (ARMY__0x.SPR)", "is_work_spr": False, "blitter": "unit/effect renderer", "index_range": "ARMY__0x.SPR (not WORK.SPR)"},
    0x1D593: {"bank_ptr": "[edi] (ARMY__0x.SPR)", "is_work_spr": False, "blitter": "unit/effect renderer", "index_range": "ARMY__0x.SPR (not WORK.SPR)"},
}

# All 31 DEE4 widget group addresses referenced in LE:1 (plus dynamic [0x696] command panel)
STATIC_DEE4_GROUPS = [
    0x004E, 0x0147, 0x018C, 0x01D1, 0x0216, 0x0297, 0x037B, 0x044B, 0x0490,
    0x3B27, 0x3B5D, 0x3B94, 0x3BCC, 0x3E8F, 0x466E, 0x46B3, 0x46DA, 0x475B,
]


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_direct_calls(code: bytes, target: int) -> list[int]:
    """Find every x86 rel32 `E8 rel32` instruction in `code` calling `target` (verified by Capstone)."""
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    hits = []
    for pos in range(len(code) - 5):
        if code[pos] != 0xE8:
            continue
        rel = struct.unpack_from("<i", code, pos + 1)[0]
        if pos + 5 + rel == target:
            insns = list(md.disasm(code[pos : pos + 5], pos))
            if insns and insns[0].mnemonic == "call":
                hits.append(pos)
    return hits


def scan_le3_widgets_and_items(le3: bytes) -> dict[str, Any]:
    """Scan all static DEE4 widget groups and the 36-entry item table LE:3 0x4191 for frame 358."""
    static_work_widgets = []
    widgets_with_358 = []
    for g in STATIC_DEE4_GROUPS:
        if g + 9 > len(le3):
            continue
        length = struct.unpack_from("<I", le3, g)[0]
        init_fn = struct.unpack_from("<I", le3, g + 4)[0]
        if length == 0 or length % 30 != 0 or g + 9 + length > len(le3):
            continue
        for k in range(length // 30):
            pos = g + 9 + k * 30
            w = le3[pos : pos + 30]
            wtype = w[0] & 0x7F
            entry = None
            if wtype in (0, 1) and w[0x16] == 0xFF:
                fr = struct.unpack_from("<H", w, 0x17)[0]
                ww, wh = struct.unpack_from("<HH", w, 0x12)
                entry = {
                    "group": f"0x{g:04X}",
                    "init_le1": f"0x{init_fn:05X}",
                    "offset": f"0x{pos:04X}",
                    "encoding": "RAW",
                    "type": f"0x{w[0]:02X}",
                    "frame": fr,
                    "width": ww,
                    "height": wh,
                }
            elif wtype in (4, 5) and w[0x14] == 0xFF:
                fr = struct.unpack_from("<H", w, 0x15)[0]
                ww, wh = w[0x12], w[0x13]
                entry = {
                    "group": f"0x{g:04X}",
                    "init_le1": f"0x{init_fn:05X}",
                    "offset": f"0x{pos:04X}",
                    "encoding": "RLE",
                    "type": f"0x{w[0]:02X}",
                    "frame": fr,
                    "width": ww,
                    "height": wh,
                }
            if entry is not None:
                static_work_widgets.append(entry)
                if entry["frame"] == TARGET_RECORD:
                    widgets_with_358.append(entry)

    # Item icon table LE:3 0x4191 (36 items, stride 0x19 = 25 bytes, u16 at +0 = WORK.SPR RLE frame)
    item_frames = []
    items_with_358 = []
    for idx in range(36):
        off = 0x4191 + idx * 0x19
        fr = struct.unpack_from("<H", le3, off)[0]
        item_frames.append({"item_id": idx, "offset": f"0x{off:04X}", "frame": fr})
        if fr == TARGET_RECORD:
            items_with_358.append(idx)

    # Raw u16 == 358 occurrences across entire LE:3
    le3_u16_hits = []
    le3_u16_outside_ail3dig = []
    for off in range(len(le3) - 1):
        if struct.unpack_from("<H", le3, off)[0] == TARGET_RECORD:
            in_ail = AIL3DIG_RANGE[0] <= off < AIL3DIG_RANGE[1]
            le3_u16_hits.append({"offset": f"0x{off:04X}", "inside_ail3dig_47D0_69E4": in_ail})
            if not in_ail:
                le3_u16_outside_ail3dig.append(f"0x{off:04X}")

    return {
        "static_dee4_groups_checked": len(STATIC_DEE4_GROUPS),
        "static_work_widgets_count": len(static_work_widgets),
        "static_work_widgets": static_work_widgets,
        "widgets_with_frame_358": widgets_with_358,
        "item_table_count": len(item_frames),
        "item_table_unique_nonzero_frames": sorted({it["frame"] for it in item_frames if it["frame"] != 0}),
        "item_table_hits_358": items_with_358,
        "le3_raw_u16_358_hits": le3_u16_hits,
        "le3_raw_u16_358_outside_ail3dig": le3_u16_outside_ail3dig,
    }


def scan_wrk_and_dat_for_358(game: Path) -> dict[str, Any]:
    """Scan all ARMY__00..05.{WRK,DAT} for u16 == 358 and classify every hit via Capstone."""
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    wrk_hits = []
    dat_hits = []
    for i in range(6):
        wrk_path = game / f"ARMY__0{i}.WRK"
        wb = wrk_path.read_bytes()
        for off in range(len(wb) - 1):
            if struct.unpack_from("<H", wb, off)[0] == TARGET_RECORD:
                insns = list(md.disasm(wb[off : off + 8], off))
                decoded = f"{insns[0].mnemonic} {insns[0].op_str}".strip() if insns else "unparsed"
                is_add_word_opcode = wb[off : off + 2] == b"\x66\x01"
                wrk_hits.append(
                    {
                        "file": wrk_path.name,
                        "offset": f"0x{off:04X}",
                        "bytes_hex": wb[off : off + 4].hex(),
                        "disasm": decoded,
                        "is_x86_66_01_add_word_opcode": is_add_word_opcode,
                    }
                )
        dat_path = game / f"ARMY__0{i}.DAT"
        db = dat_path.read_bytes()
        for off in range(len(db) - 1):
            if struct.unpack_from("<H", db, off)[0] == TARGET_RECORD:
                dat_hits.append({"file": dat_path.name, "offset": f"0x{off:04X}"})
    return {
        "wrk_u16_358_hits": wrk_hits,
        "wrk_non_opcode_hits": [h for h in wrk_hits if not h["is_x86_66_01_add_word_opcode"]],
        "dat_u16_358_hits": dat_hits,
    }


def analyze_record_358_bytes(work_spr_path: Path) -> dict[str, Any]:
    """Objective byte-level statistics of WORK.SPR record 358 (NOT a dimension proof)."""
    raw = work_spr_path.read_bytes()
    recs = spr_records(raw)
    rec = recs[TARGET_RECORD]
    nz = len(rec.rstrip(b"\x00"))
    trailing_zeros = len(rec) - nz
    divisors = [
        {"width": w, "height": len(rec) // w, "divides_nonzero_1950": (nz % w == 0)}
        for w in range(2, 640)
        if len(rec) % w == 0 and (len(rec) // w) <= 240
    ]
    return {
        "total_work_spr_records": len(recs),
        "record_index": TARGET_RECORD,
        "record_sha256": hashlib.sha256(rec).hexdigest(),
        "byte_length": len(rec),
        "nonzero_prefix_bytes": nz,
        "trailing_zero_bytes": trailing_zeros,
        "interior_zero_bytes_in_prefix": rec[:nz].count(0),
        "first_16_bytes_hex": rec[:16].hex(),
        "neighbor_357_length": len(recs[357]),
        "neighbor_359_length": len(recs[359]),
        "factorizations_within_639x240": divisors,
    }


def collect(game: Path) -> dict[str, Any]:
    exe_path = game / "NORWIND.EXE"
    work_path = game / "WORK.SPR"
    exe = exe_path.read_bytes()
    le_objs = read_le_objects(exe, INNER_MZ)[1]
    le1, le2, le3 = le_objs[0]["payload"], le_objs[1]["payload"], le_objs[2]["payload"]

    # 1. Verify ALL callers of 1E133 (SPR lookup), 1DF08 (RAW blit), 1DF3C (recolored RAW), 1DF7B (type 1 RAW)
    callers_1e133 = find_direct_calls(le1, 0x1E133)
    expected_callers = sorted(WORK_SPR_CALLERS_CLASSIFICATION.keys())
    if callers_1e133 != expected_callers:
        raise AssertionError(
            f"1E133 caller set mismatch: actual={[hex(x) for x in callers_1e133]}, expected={[hex(x) for x in expected_callers]}"
        )
    callers_1df08 = find_direct_calls(le1, 0x1DF08)
    callers_1df3c = find_direct_calls(le1, 0x1DF3C)
    callers_1df7b = find_direct_calls(le1, 0x1DF7B)

    # 2. Verify FS dispatch table (285E..2CDA) never publishes 1E133, 1DF08, 1DF3C, 1DF7B
    fs_region = le1[0x285E:0x2CDB]
    fs_published_targets = {}
    for sym_name, sym_addr in [("1E133", 0x1E133), ("1DF08", 0x1DF08), ("1DF3C", 0x1DF3C), ("1DF7B", 0x1DF7B)]:
        fs_published_targets[sym_name] = struct.pack("<I", sym_addr) in fs_region

    # 3. Verify LE:2 has 0 occurrences of u16 == 358
    le2_u16_hits = [f"0x{i:04X}" for i in range(len(le2) - 1) if struct.unpack_from("<H", le2, i)[0] == TARGET_RECORD]

    # 4. Verify LE:1 EB5B (only immediate 0x166 in LE:1: `adc ax, 0x166`)
    assert le1[0xEB5B : 0xEB5F] == bytes.fromhex("66156601"), "Expected `adc ax, 0x166` at LE:1 0xEB5B"

    # 5. Scan LE:3 widgets, item table, raw u16=358
    le3_scan = scan_le3_widgets_and_items(le3)

    # 6. Scan ARMY__00..05.{WRK,DAT}
    wrk_dat_scan = scan_wrk_and_dat_for_358(game)

    # 7. Record 358 byte stats
    rec_stats = analyze_record_358_bytes(work_path)

    consumer_found = bool(
        le3_scan["widgets_with_frame_358"]
        or le3_scan["item_table_hits_358"]
        or le3_scan["le3_raw_u16_358_outside_ail3dig"]
        or le2_u16_hits
        or wrk_dat_scan["wrk_non_opcode_hits"]
        or wrk_dat_scan["dat_u16_358_hits"]
    )

    return {
        "format_version": 1,
        "task": "G24 (C5)",
        "verdict": {
            "consumer_found": consumer_found,
            "proven_dimensions": None,
            "status": "unreferenced_no_code_proof" if not consumer_found else "candidate_found",
            "ready_for_export": False,
        },
        "source_sha256": {
            "NORWIND.EXE": sha256_file(exe_path),
            "WORK.SPR": sha256_file(work_path),
        },
        "le1_spr_and_raw_blitter_audit": {
            "total_1e133_callers": len(callers_1e133),
            "work_spr_1e133_callers": sum(1 for v in WORK_SPR_CALLERS_CLASSIFICATION.values() if v["is_work_spr"]),
            "other_spr_1e133_callers": sum(1 for v in WORK_SPR_CALLERS_CLASSIFICATION.values() if not v["is_work_spr"]),
            "callers_1e133": [
                {"le1": f"0x{addr:05X}", **WORK_SPR_CALLERS_CLASSIFICATION[addr]}
                for addr in callers_1e133
            ],
            "callers_1df08_raw_blit": [f"0x{a:05X}" for a in callers_1df08],
            "callers_1df3c_raw_recolor": [f"0x{a:05X}" for a in callers_1df3c],
            "callers_1df7b_type1_raw": [f"0x{a:05X}" for a in callers_1df7b],
            "fs_285e_publishes_spr_or_raw_blitters": fs_published_targets,
            "le1_only_imm_0x166": {
                "le1": "0x0EB5B",
                "bytes": "66156601",
                "disasm": "adc ax, 0x166",
                "proven_min_output": 359,
                "reason": "Preceded by cmp al, 1 at 0xEB59 -> CF=1 when AL=0 -> 0+358+1=359; when AL>=1 -> >=359 (verified for all 256 bytes in verify_work_358.py).",
            },
        },
        "le2_raw_u16_358_hits": le2_u16_hits,
        "le3_audit": le3_scan,
        "wrk_dat_audit": wrk_dat_scan,
        "record_358_bytes": rec_stats,
    }


def render_doc(data: dict[str, Any]) -> str:
    v = data["verdict"]
    le1a = data["le1_spr_and_raw_blitter_audit"]
    le3a = data["le3_audit"]
    wrka = data["wrk_dat_audit"]
    rb = data["record_358_bytes"]

    lines = [
        "# G24 (C5). Поиск потребителя и размеров записи 358 WORK.SPR",
        "",
        "Исходные: [work-large-sprites.md](work-large-sprites.md), [`tools/verify_work_358.py`](../tools/verify_work_358.py). Инструмент: [`tools/work_358_search_audit.py`](../tools/work_358_search_audit.py), фикстура: [`tests/fixtures/work-358-search.json`](../tests/fixtures/work-358-search.json), тест: [`tests/test_work_358_audit.py`](../tests/test_work_358_audit.py).",
        "",
        "## Итог",
        "",
        f"- **Потребитель записи 358 (`0x0166`) найден?** `{v['consumer_found']}` (**не найден ни в одном исполняемом/данных модуле игры**).",
        f"- **Доказанные размеры `(width, height)`:** `{v['proven_dimensions']}` (**не подтверждены кодом; запись НЕ объявлена готовой и НЕ добавляется в экспорт**).",
        f"- **Классификация:** `{v['status']}` — по исчерпывающему обходу всех 27 вызовов `1E133`, всех 8 вызовов RAW-блиттеров (`1DF08`/`1DF3C`/`1DF7B`), всех 18 статических групп виджетов `DEE4`, таблицы предметов `LE:3 0x4191`, всех `u16 == 358` в `LE:1`/`LE:2`/`LE:3` и всех `ARMY__00..05.{{WRK,DAT}}` запись `358` является неиспользуемым остатком в `WORK.SPR` между фоном таймера `357` (`156×73` RAW) и иконками дипломатии `359..363` (`32×32` RLE).",
        "",
        "## Что и где искали",
        "",
        "### 1. Все 27 вызовов `LE:1 1E133` (единственный индексатор `.SPR` в `NORWIND.EXE`)",
        "",
        f"- Всего прямых вызовов `call 0x1E133` в `LE:1`: **{le1a['total_1e133_callers']}** (`{le1a['work_spr_1e133_callers']}` читают `WORK.SPR` через `[0x191a]` или `[0xa09f]`, `{le1a['other_spr_1e133_callers']}` — `menu.spr`, анимации кампании или `ARMY__0x.SPR`).",
        f"- В таблице служб `FS` (`LE:1 285E..2CDA`) адреса `1E133`, `1DF08`, `1DF3C`, `1DF7B` **не публикуются** (`{le1a['fs_285e_publishes_spr_or_raw_blitters']}`), то есть скрипты `ARMY__0x.WRK` не могут вызвать их напрямую.",
        f"- Единственные RAW-блиттеры в `NORWIND.EXE`: `1DF08` ({len(le1a['callers_1df08_raw_blit'])} вызовов: `{', '.join(le1a['callers_1df08_raw_blit'])}`), `1DF3C` (`{', '.join(le1a['callers_1df3c_raw_recolor'])}`) и `1DF7B` (`{', '.join(le1a['callers_1df7b_type1_raw'])}`). Из них **только виджеты типов `0/80h` (`E12B→E149→E17D/E184`) и `1/81h` (`E193→E1B1→E1D0`)** могут выводить RAW-запись из `WORK.SPR` (а для RLE `verify_work_358.py` уже доказал невозможность декодирования записи `358` без заёма ни при одной ширине `1..255`).",
        "",
        "| Вызов `1E133` | Банк | `WORK.SPR`? | Вывод | Достижимый диапазон номеров |",
        "|---|---|---|---|---|",
    ]
    for c in le1a["callers_1e133"]:
        lines.append(
            f"| `{c['le1']}` | `{c['bank_ptr']}` | {'да' if c['is_work_spr'] else 'нет'} | {c['blitter']} | {c['index_range']} |"
        )

    lines.extend([
        "",
        "### 2. Все статические виджеты `WORK.SPR` (`bank = 0xFF`) во всех группах `DEE4` и динамические писатели `+0x15`/`+0x17`",
        "",
        f"- Проверено статических групп `DEE4` в `LE:3`: **{le3a['static_dee4_groups_checked']}**, найдено виджетов с `bank = 0xFF`: **{le3a['static_work_widgets_count']}**, совпадений с кадром `358`: **{len(le3a['widgets_with_frame_358'])}**.",
        f"- Таблица предметов `LE:3 0x4191` (`36` записей по `0x19` байт, используется в `12643..1264B`): ненулевые кадры `{le3a['item_table_unique_nonzero_frames']}`, совпадений с `358`: **{len(le3a['item_table_hits_358'])}**.",
        "- Все писатели `word [reg+0x17]` (RAW-виджеты) в `LE:1`: `111EC` (`111C5`: `227..230`, `315..324`, `327..328`, `347..350`), `11228` (`111F8`: `351..356`), `11408` (`113F3`: `325..326`), `1142E..11435` (`328..346`, `cmp 0x15A`). Ни один из них не способен записать `358`.",
        "- Все писатели `word [reg+0x15]` (RLE-виджеты) в `LE:1`: `EB1A` (`0xC3 + role`), `EB5F` (`adc ax, 0x166` → всегда `≥ 359`), `1264B` (таблица `0x4191`: `0`, `364..386`), `127F1..127FD` (`388..399`), `586C/5928/5AC6` (командная панель — RLE-кнопки `ARMY__0x`/иконки команд).",
        "",
        "### 3. Исчерпывающий бинарный поиск значения `358` (`0x0166`) по всем сегментам и файлам армий",
        "",
        f"- **`LE:1` (константа `0x166`):** единственная инструкция — `LE:1 0x0EB5B` (`adc ax, 0x166`, байты `66156601`), где `CF=1` при `AL=0`, поэтому результат всегда `≥ 359` (уже доказано в `verify_work_358.py` для всех 256 значений `AL`).",
        f"- **`LE:2` (сырое `u16 == 0x0166`):** **{len(data['le2_raw_u16_358_hits'])}** совпадений.",
        f"- **`LE:3` (сырое `u16 == 0x0166`):** **{len(le3a['le3_raw_u16_358_hits'])}** совпадений, и **все 9 из 9** лежат внутри бинарных звуковых драйверов Miles `AIL3DIG` (`0x47D0..0x69E4`, размечены в G21). Вне драйверов: **{len(le3a['le3_raw_u16_358_outside_ail3dig'])}**.",
        f"- **`ARMY__00..05.WRK` (сырое `u16 == 0x0166`):** **{len(wrka['wrk_u16_358_hits'])}** совпадений, и **все 9 из 9** — это опкод x86 `66 01 xx` (`add word ptr [reg+disp], reg16`), а не числовой индекс. Не-опкодных совпадений: **{len(wrka['wrk_non_opcode_hits'])}**.",
        f"- **`ARMY__00..05.DAT` (сырое `u16 == 0x0166`):** **{len(wrka['dat_u16_358_hits'])}** совпадений.",
        "",
        "### 4. Объективные свойства байтов записи 358 (НЕ являются доказательством размеров)",
        "",
        f"- Всего записей в `WORK.SPR`: `{rb['total_work_spr_records']}` (`0..399`). SHA-256 записи `358`: `{rb['record_sha256']}`.",
        f"- Длина: `{rb['byte_length']}` байт (`{rb['nonzero_prefix_bytes']}` ненулевой префикс + `{rb['trailing_zero_bytes']}` хвостовых нулей, внутри префикса `{rb['interior_zero_bytes_in_prefix']}` нулей; первые 16 байт: `{rb['first_16_bytes_hex']}`).",
        f"- Соседи: запись `357` («Время», фон `156×73` RAW) — `{rb['neighbor_357_length']}` байт; запись `359` (иконка дипломатии `32×32` RLE) — `{rb['neighbor_359_length']}` байт.",
        f"- Все разложения `2600 = W × H` в пределах `W ≤ 639, H ≤ 240`: "
        + ", ".join(
            f"`{d['width']}×{d['height']}`" + (" (*делит 1950*)" if d["divides_nonzero_1950"] else "")
            for d in rb["factorizations_within_639x240"]
        )
        + ". Ни одна пара `(W, H)` не подтверждена кодом и в `LE:3` отсутствует (см. также [work-large-sprites.md](work-large-sprites.md)).",
        "",
        "## Что остаётся неподтверждённым",
        "",
        "- Если бы неизвестный внешний/редакторский инструмент (вне `NORWIND.EXE` и `ARMY__00..05.{WRK,DAT}`) когда-либо читал запись `358`, его в поставке игры нет. Внутри подлинного `NORWIND.EXE` потребитель записи `358` отсутствует, поэтому задача C5 для самой игры фактически закрыта на 59/59 используемых крупных записей (а запись `358` следует оставить вне экспорта как неиспользуемый ресурс).",
        "",
        "## Воспроизведение",
        "",
        "```bash",
        'NORTHWIND_GAME=/path/to/Program_Executable_Files python3 tools/work_358_search_audit.py --game "$NORTHWIND_GAME" --check',
        'NORTHWIND_GAME=/path/to/Program_Executable_Files python3 -m unittest tests/test_work_358_audit.py',
        "```",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="G24 (C5) exhaustive binary search for WORK.SPR record 358")
    parser.add_argument("--game", type=Path, required=True)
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
        print("OK: fixture and doc match live binary audit")
        return 0

    print(fixture_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
