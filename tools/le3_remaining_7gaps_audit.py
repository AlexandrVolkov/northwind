#!/usr/bin/env python3
"""Audit the 7 remaining LE:3 gaps left after G53 (G55).

Classifies every byte of the 7 gaps (4584 B total):
- Proven & annotated (253 B):
  * 0x019BE..0x01A56 (152 B): 8 x 19 B diplomacy event records (types 145..152)
    pointing directly to verified LE:3 strings and LE:1 callbacks (0xE65A, 0xF5AF).
  * 0x0B8E6..0x0B94B (101 B): 2 x 49 B campaign screen widget records + FFFFFF
    terminator entered from LE:1 0x1A0CC (mov edi, 0xB8E5; call 0x18EC5).
- Honestly unproved / left unreviewed (4331 B):
  * 0x002DC..0x0033F (99 B): UI widget continuation without direct LE:1 fixup.
  * 0x03E2D..0x03E83 (86 B): unreferenced 4th formation-like block after 3D45 table.
  * 0x04782..0x04790 (14 B): zero-fill padding without refs.
  * 0x0B94B..0x0C94F (4100 B): zero-fill tail buffer without direct LE:1 fixup.
  * 0x0D03E..0x0D04E (16 B): zero-fill padding without refs.
  * 0x0D052..0x0D062 (16 B): zero-fill padding without refs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import INNER_MZ, read_le_objects  # noqa: E402
import le3_references  # noqa: E402

DEFAULT_GAME = os.environ.get("NORTHWIND_GAME", "")
DEFAULT_FIXTURE = ROOT / "tests/fixtures/le3-remaining-7gaps.json"
DEFAULT_DOC = ROOT / "docs/le3-remaining-7gaps.md"
ANNOTATIONS_PATH = ROOT / "data/reverse_engineering/annotations.json"
STRINGS_PATH = ROOT / "data/strings.json"

G55_GAPS = (
    (0x002DC, 0x0033F),
    (0x019BE, 0x01A56),
    (0x03E2D, 0x03E83),
    (0x04782, 0x04790),
    (0x0B8E6, 0x0C94F),
    (0x0D03E, 0x0D04E),
    (0x0D052, 0x0D062),
)

PROVEN_ANNOTATIONS = (
    {
        "id": "gm-le3-019be-dip-types-145-152",
        "start": 0x019BE,
        "end": 0x01A56,
        "name": "Diplomacy event response records 145..152 (8 x 19 B, LE:3 texts + LE:1 E65A/F5AF)",
        "notes": "Eight consecutive 19-byte records matching cx-c77-dip-19ab (type 144); every text pointer resolves into data/strings.json (2EC5, 396D..3AF1) and every callback is LE:1 E65A or F5AF.",
    },
    {
        "id": "gm-le3-0b8e6-campaign-screen-widgets",
        "start": 0x0B8E6,
        "end": 0x0B94B,
        "name": "Campaign screen widget records (2 x 49 B + FFFFFF terminator after 0xB8E5)",
        "notes": "Entered at 0xB8E5 via LE:1 1A0CC (mov edi, 0xB8E5; call 0x18EC5); two 49-byte widget records referencing LE:1 18F16, 1A242, 1A236 plus 3-byte FFFFFF terminator.",
    },
)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_report(game_dir: Path, annotations_path: Path = ANNOTATIONS_PATH, strings_path: Path = STRINGS_PATH) -> dict:
    exe = (game_dir / "NORWIND.EXE").read_bytes()
    le, objects = read_le_objects(exe, INNER_MZ)
    le1 = next(o["payload"] for o in objects if o["index"] == 1)
    le3 = next(o["payload"] for o in objects if o["index"] == 3)
    refs = le3_references.references(exe, le, objects)

    strings_data = json.loads(strings_path.read_text(encoding="utf-8"))
    known_le3 = {e["offset"] for e in strings_data["strings"] if e.get("source") == "LE:3"}
    annotations = json.loads(annotations_path.read_text(encoding="utf-8"))
    ann_by_id = {r["id"]: r for r in annotations["regions"]}

    # Verify the 8 diplomacy records at 0x019BE..0x01A56
    dip_records = []
    for i in range(8):
        off = 0x019BE + i * 19
        txt_ptr, reserved, cb, flags = struct.unpack_from("<4I", le3, off)
        if txt_ptr not in known_le3 and (txt_ptr + 1) not in known_le3:
            raise ValueError(f"Dip record [{i}] @ 0x{off:05X}: text ptr 0x{txt_ptr:04X} (+1) not in data/strings.json")
        if cb not in (0x00E65A, 0x00F5AF):
            raise ValueError(f"Dip record [{i}] @ 0x{off:05X}: unexpected callback 0x{cb:06X}")
        dip_records.append({
            "index": i,
            "offset": f"0x{off:05X}",
            "le3_text_ptr": f"0x{txt_ptr:04X}",
            "le1_callback": f"0x{cb:05X}",
            "flags": f"0x{flags:08X}",
        })

    # Verify campaign screen widgets entered at 0xB8E5 (LE:1 1A0CC: mov edi, 0xB8E5)
    if le1[0x1A0CC:0x1A0D6] != bytes.fromhex("bfe5b80000e8efedffff"):
        raise ValueError("LE:1 1A0CC instruction mismatch for mov edi, 0xB8E5; call 0x18EC5")
    if 0x0B8E5 not in refs:
        raise ValueError("Missing LE:1 fixup -> LE:3 0x0B8E5")
    if le3[0x0B948:0x0B94B] != b"\xff\xff\xff":
        raise ValueError("Missing FFFFFF terminator at LE:3 0x0B948..0x0B94B")
    if any(b != 0 for b in le3[0x0B94B:0x0C94F]):
        raise ValueError("Expected 4100 zero bytes at LE:3 0x0B94B..0x0C94F")

    widget_records = []
    for i in range(2):
        off = 0x0B8E6 + i * 49
        cb1 = struct.unpack_from("<I", le3, off + 5)[0]
        cb2 = struct.unpack_from("<I", le3, off + 9)[0]
        if cb1 != 0x18F16 or cb2 not in (0x1A242, 0x1A236):
            raise ValueError(f"Campaign widget [{i}] @ 0x{off:05X}: unexpected callbacks 0x{cb1:X}, 0x{cb2:X}")
        widget_records.append({
            "index": i,
            "offset": f"0x{off:05X}",
            "cb1_le1": f"0x{cb1:05X}",
            "cb2_le1": f"0x{cb2:05X}",
        })

    # Verify the remaining 4331 B unproved items
    zero_gaps = [(0x04782, 0x04790), (0x0B94B, 0x0C94F), (0x0D03E, 0x0D04E), (0x0D052, 0x0D062)]
    for a, b in zero_gaps:
        if any(byte != 0 for byte in le3[a:b]):
            raise ValueError(f"Expected zero-fill in 0x{a:05X}..0x{b:05X}")

    unproved = [
        {"range": "0x002DC..0x0033F", "bytes": 99, "kind": "structured_unreferenced", "sha256": sha256_hex(le3[0x002DC:0x0033F]), "reason": "No direct LE:1 fixup; resembles tail of widget 0x2BE (39 B) plus two 30-byte records referencing LE:1 645B."},
        {"range": "0x03E2D..0x03E83", "bytes": 86, "kind": "structured_unreferenced", "sha256": sha256_hex(le3[0x03E2D:0x03E83]), "reason": "Immediately follows gm-le3-3d45-ai-formations (whose pointer table lists only 3D55/3DAB/3DEC); no LE:1 fixup or internal LE:3 ptr."},
        {"range": "0x04782..0x04790", "bytes": 14, "kind": "zero_pad", "sha256": None, "reason": "14 zero bytes before 4790 heading-step table; no LE:1 fixup."},
        {"range": "0x0B94B..0x0C94F", "bytes": 4100, "kind": "zero_buffer", "sha256": None, "reason": "4100 zero bytes after campaign screen widget terminator FFFFFF and before C94F stat labels; no direct LE:1 fixup."},
        {"range": "0x0D03E..0x0D04E", "bytes": 16, "kind": "zero_pad", "sha256": None, "reason": "16 zero bytes between intro line 43 and intro end pointer; no LE:1 fixup."},
        {"range": "0x0D052..0x0D062", "bytes": 16, "kind": "zero_pad", "sha256": None, "reason": "16 zero bytes between intro end pointer and intro text 0; no LE:1 fixup."},
    ]

    # Check annotation presence & non-overlap
    other_le3 = [r for r in annotations["regions"] if r["module"] == "LE:3" and r["id"] not in {p["id"] for p in PROVEN_ANNOTATIONS}]
    proven_status = []
    for p in PROVEN_ANNOTATIONS:
        for ex in other_le3:
            if max(p["start"], ex["start"]) < min(p["end"], ex["end"]):
                raise ValueError(f"Overlap between {p['id']} and {ex['id']}")
        proven_status.append({
            "id": p["id"],
            "range": f"0x{p['start']:05X}..0x{p['end']:05X}",
            "bytes": p["end"] - p["start"],
            "sha256": sha256_hex(le3[p["start"]:p["end"]]),
            "in_annotations": p["id"] in ann_by_id,
        })

    total_7gaps = sum(b - a for a, b in G55_GAPS)
    proven_bytes = sum(p["bytes"] for p in proven_status)
    unproved_bytes = sum(u["bytes"] for u in unproved)
    if proven_bytes + unproved_bytes != total_7gaps:
        raise ValueError(f"Byte total mismatch: {proven_bytes} + {unproved_bytes} != {total_7gaps}")

    return {
        "format_version": 1,
        "exe_sha256": sha256_hex(exe),
        "le3_size": len(le3),
        "g53_remaining_bytes": total_7gaps,
        "proven_bytes": proven_bytes,
        "unproved_bytes": unproved_bytes,
        "proven_annotations": proven_status,
        "dip_records": dip_records,
        "campaign_widgets": widget_records,
        "unproved_regions": unproved,
    }


def render_markdown(report: dict) -> str:
    lines = [
        "# G55. `LE:3`: разбор 7 оставшихся промежутков после G53",
        "",
        "Генератор: [le3_remaining_7gaps_audit.py](../tools/le3_remaining_7gaps_audit.py), "
        "фикстура: [le3-remaining-7gaps.json](../tests/fixtures/le3-remaining-7gaps.json), "
        "тест: [test_le3_remaining_7gaps.py](../tests/test_le3_remaining_7gaps.py).",
        "",
        "## Итог",
        "",
        f"- Всего в 7 промежутках после G53: **{report['g53_remaining_bytes']} Б**.",
        f"- Доказано и размечено пометками `gm-le3-…` (`classification: data`, `status: verified`): **{report['proven_bytes']} Б** (2 участка).",
        f"- Честно оставлено «не доказано» без догадок: **{report['unproved_bytes']} Б** (6 участков: 185 Б неадресуемых структур + 4 146 Б нулевого заполнения).",
        "",
        "## Доказанные и размеченные участки (+253 Б)",
        "",
        "| Пометка | Диапазон | Б | `SHA-256` | В `annotations.json` |",
        "|---|---|---:|---|---|",
    ]
    for p in report["proven_annotations"]:
        lines.append(f"| `{p['id']}` | `{p['range']}` | {p['bytes']} | `{p['sha256'][:12]}…` | {'да' if p['in_annotations'] else 'нет'} |")

    lines.extend([
        "",
        "### 1. `gm-le3-019be-dip-types-145-152` (8 × 19 Б = 152 Б)",
        "",
        "Продолжение `cx-c77-dip-19ab` (тип 144, тоже 19 Б). Каждый из 8 указателей текста проверен по `data/strings.json`, каждый колбэк — `LE:1 E65A` или `F5AF`.",
        "",
        "| # | Смещение | Текст `LE:3` | Колбэк `LE:1` | Флаги |",
        "|---:|---|---|---|---|",
    ])
    for d in report["dip_records"]:
        lines.append(f"| {d['index']} | `{d['offset']}` | `{d['le3_text_ptr']}` | `{d['le1_callback']}` | `{d['flags']}` |")

    lines.extend([
        "",
        "### 2. `gm-le3-0b8e6-campaign-screen-widgets` (2 × 49 Б + `FFFFFF` = 101 Б)",
        "",
        "Вход через `LE:1 1A0CC: mov edi, 0xB8E5; call 0x18EC5`, сразу за байтом-счётчиком `0xB8E5` и перед терминатором `FFFFFF` (`0xB948..0xB94B`).",
        "",
        "| # | Смещение | `cb1` (`LE:1`) | `cb2` (`LE:1`) |",
        "|---:|---|---|---|",
    ])
    for w in report["campaign_widgets"]:
        lines.append(f"| {w['index']} | `{w['offset']}` | `{w['cb1_le1']}` | `{w['cb2_le1']}` |")

    lines.extend([
        "",
        "## Не доказано (оставлено `unreviewed`, 4 331 Б)",
        "",
        "| Диапазон | Б | Класс | Причина |",
        "|---|---:|---|---|",
    ])
    for u in report["unproved_regions"]:
        lines.append(f"| `{u['range']}` | {u['bytes']} | `{u['kind']}` | {u['reason']} |")

    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "- **Файл:** `docs/assembly-coverage.json` / `docs/annotation-audit.md`.",
        "- **Точное изменение:** пересобирать ничего дополнительно не требуется — `assembly_database.py sync && report` будет выполнен сразу в G55 (`LE:3`: **`57 502 / 61 833 Б` = 93,0 %**).",
        "- **Чем проверить:** `NORTHWIND_GAME=\"$GAME\" python3 tools/le3_remaining_7gaps_audit.py --game \"$GAME\" --check` и `NORTHWIND_GAME=\"$GAME\" python3 -m unittest tests/test_le3_remaining_7gaps.py`.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit the 7 remaining LE:3 gaps after G53 (G55).")
    parser.add_argument("--game", default=DEFAULT_GAME)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    if not args.game:
        raise SystemExit("Pass --game <dir> or set NORTHWIND_GAME")

    report = build_report(Path(args.game))
    ftext = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    dtext = render_markdown(report)

    if args.write:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(ftext, encoding="utf-8")
        args.doc.write_text(dtext, encoding="utf-8")
        print(f"Wrote {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} (proven +{report['proven_bytes']} B, unproved {report['unproved_bytes']} B)")
        return 0
    if args.check:
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != ftext:
            raise SystemExit(f"Fixture out of date: {args.fixture}")
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != dtext:
            raise SystemExit(f"Document out of date: {args.doc}")
        print(f"OK: G55 verified (+{report['proven_bytes']} B proven, {report['unproved_bytes']} B honestly unproved)")
        return 0
    print(ftext, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
