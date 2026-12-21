#!/usr/bin/env python3
"""Audit the remaining ~4104 B of LE:2 outside the 74.1% annotated coverage (G56).

Classifies every remaining byte of LE:2 into:
- proven_fixup (2 B added in G56: 0x2AC0..0x2AC2 Watcom saved SS selector)
- dynamic_argv_stack_file_backed (512 B: 0x2E00..0x3000)
- dynamic_stack_zero_tail (3580 B: 0x3000..0x3DFC)
- unreferenced_padding_or_header (12 B across 5 tiny gaps with zero LE:1 fixups)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import INNER_MZ, read_le_objects  # noqa: E402
import le2_references as le2ref  # noqa: E402

DEFAULT_GAME = os.environ.get("NORTHWIND_GAME", "")
DEFAULT_FIXTURE = ROOT / "tests/fixtures/le2-remaining.json"
DEFAULT_DOC = ROOT / "docs/le2-remaining.md"
ANNOTATIONS_PATH = ROOT / "data/reverse_engineering/annotations.json"


def build_report(game_dir: Path, annotations_path: Path = ANNOTATIONS_PATH) -> dict:
    raw = (game_dir / "NORWIND.EXE").read_bytes()
    le, objects = read_le_objects(raw, INNER_MZ)
    le1 = next(o["payload"] for o in objects if o["index"] == 1)
    le2_obj = next(o for o in objects if o["index"] == 2)
    le2 = le2_obj["payload"]
    refs = le2ref.references(raw, le, objects)
    le2ref.verify_regions(raw, le, objects, refs)

    # Confirm exact Watcom SS selector save/check instructions for 0x2AC0
    if le1[0x0144:0x014B] != bytes.fromhex("668c15c02a0000"):
        raise ValueError("LE:1 0144 instruction mismatch for mov [0x2AC0], ss")
    if le1[0x0173:0x017A] != bytes.fromhex("663b05c02a0000"):
        raise ValueError("LE:1 0173 instruction mismatch for cmp ax, [0x2AC0]")

    file_backed_end = sum(p["bytes"] for p in le2_obj["pages"])
    ann = json.loads(annotations_path.read_text(encoding="utf-8"))
    le2_ann = sorted([r for r in ann["regions"] if r["module"] == "LE:2"], key=lambda r: (r["start"], r["end"]))
    covered_bytes = 0
    cur = 0
    gaps = []
    for r in le2_ann:
        if r["start"] > cur:
            gaps.append((cur, r["start"]))
        cur = max(cur, r["end"])
    if cur < len(le2):
        gaps.append((cur, len(le2)))
    unreviewed_bytes = sum(b - a for a, b in gaps)
    covered_bytes = len(le2) - unreviewed_bytes

    classified = []
    for a, b in gaps:
        chunk = le2[a:b]
        fixups = [f"0x{t:04X}" for t in sorted(refs) if a <= t < b]
        if (a, b) == (0x2E00, 0x3DFC):
            classified.append({
                "range": "0x2E00..0x3000",
                "bytes": 0x3000 - 0x2E00,
                "class": "dynamic_argv_stack_file_backed",
                "all_zero": not any(le2[0x2E00:0x3000]),
                "fixups": fixups,
                "can_annotate_static": False,
                "reason": "File-backed zero buffer holding runtime argv/_LpCmdLine/_LpPgmName (grows upward from 0x2E00 to [2AF0]). Exact split depends on launch command line.",
            })
            classified.append({
                "range": "0x3000..0x3DFC",
                "bytes": 0x3DFC - 0x3000,
                "class": "dynamic_stack_zero_tail",
                "all_zero": not any(le2[0x3000:0x3DFC]),
                "fixups": [],
                "can_annotate_static": False,
                "reason": "LE virtual zero-fill tail (no bytes in EXE) used as stack growing downward from 0x3E00 (top 4 B already in cx-c78-3dfc).",
            })
        else:
            if fixups:
                raise ValueError(f"Unexpected LE:1 fixup inside unreferenced gap 0x{a:04X}..0x{b:04X}: {fixups}")
            note = {
                (0x0000, 0x0004): "Watcom null/header guard before printf formats (0x0004); 0 LE:1 fixups.",
                (0x00F6, 0x00F8): "2 zero alignment bytes between error strings (0x00F6) and Watcom errors (0x00F8); 0 LE:1 fixups.",
                (0x0317, 0x0318): "1 zero padding byte between asset filenames (0x0317) and error pointer table (0x0318); 0 LE:1 fixups.",
                (0x1973, 0x1974): "1 byte (0x01) between local player slot (0x1972) and leader pointer (0x1974); 0 LE:1 fixups.",
                (0x1C8A, 0x1C8E): "4 zero bytes between selection group (0x1C89) and wind state (0x1C8E); 0 LE:1 fixups.",
            }.get((a, b), "Unreferenced gap with 0 LE:1 fixups.")
            classified.append({
                "range": f"0x{a:04X}..0x{b:04X}",
                "bytes": b - a,
                "class": "unreferenced_padding_or_header",
                "all_zero": not any(chunk),
                "fixups": [],
                "can_annotate_static": False,
                "sha256": hashlib.sha256(chunk).hexdigest(),
                "reason": note,
            })

    totals: dict[str, int] = {}
    for row in classified:
        totals[row["class"]] = totals.get(row["class"], 0) + row["bytes"]

    return {
        "format_version": 1,
        "exe_sha256": hashlib.sha256(raw).hexdigest(),
        "le2_size": len(le2),
        "le2_file_backed_bytes": file_backed_end,
        "g56_newly_proven_bytes": 2,
        "g56_newly_proven_id": "gm-le2-2ac0-crt-stack-seg",
        "covered_bytes": covered_bytes,
        "coverage_percent": round(covered_bytes * 100.0 / len(le2), 2),
        "unreviewed_bytes": unreviewed_bytes,
        "class_totals": totals,
        "all_fixup_targets_covered_below_2e00": all(
            any(r["start"] <= t < r["end"] for r in le2_ann) for t in refs if t < 0x2E00
        ),
        "remaining_rows": classified,
    }


def render_markdown(report: dict) -> str:
    lines = [
        "# G56. `LE:2`: разбор остатка вне 74,1 %",
        "",
        "Генератор: [le2_remaining_audit.py](../tools/le2_remaining_audit.py), "
        "фикстура: [le2-remaining.json](../tests/fixtures/le2-remaining.json), "
        "тест: [test_le2_remaining.py](../tests/test_le2_remaining.py).",
        "",
        "## Итог",
        "",
        f"- Размер `LE:2`: **{report['le2_size']} Б** (из них из файла EXE: **{report['le2_file_backed_bytes']} Б**, "
        f"виртуальный нулевой хвост: **{report['le2_size'] - report['le2_file_backed_bytes']} Б**).",
        f"- Найдена и добавлена последняя адресуемая поправкой `LE:1` ячейка ниже `0x2E00`: "
        f"**`{report['g56_newly_proven_id']}`** (`0x2AC0..0x2AC2`, **+2 Б**, `mov [2AC0], ss` в `LE:1 0144`, `cmp ax, [2AC0]` в `0173`).",
        f"- Покрытие `LE:2` теперь: **{report['covered_bytes']} / {report['le2_size']} Б ({report['coverage_percent']:.2f} %)**; "
        f"все адреса с поправками `LE:1` ниже `0x2E00` покрыты: **{'да' if report['all_fixup_targets_covered_below_2e00'] else 'нет'}**.",
        f"- Оставшиеся **{report['unreviewed_bytes']} Б** разметить статическими `verified`-данными **нельзя**:",
        f"  - `dynamic_argv_stack_file_backed`: **{report['class_totals'].get('dynamic_argv_stack_file_backed', 0)} Б** (`0x2E00..0x3000`).",
        f"  - `dynamic_stack_zero_tail`: **{report['class_totals'].get('dynamic_stack_zero_tail', 0)} Б** (`0x3000..0x3DFC`).",
        f"  - `unreferenced_padding_or_header`: **{report['class_totals'].get('unreferenced_padding_or_header', 0)} Б** (5 мелких промежутков с 0 поправок `LE:1`).",
        "",
        "## Разбивка остатка (`4 104 Б`)",
        "",
        "| Диапазон | Б | Класс | Все нули | Можно разметить? | Причина |",
        "|---|---:|---|---|---|---|",
    ]
    for row in report["remaining_rows"]:
        lines.append(
            f"| `{row['range']}` | {row['bytes']} | `{row['class']}` | {'да' if row['all_zero'] else 'нет'} | "
            f"{'да' if row['can_annotate_static'] else 'нет'} | {row['reason']} |"
        )
    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "- **Файл:** `docs/assembly-coverage.json` / `docs/annotation-audit.md`.",
        "- **Точное изменение:** ничего дополнительного делать не требуется — `assembly_database.py sync && report` и `audit_annotations.py --write` выполнены в G56 (`LE:2`: **`11 768 / 15 872 Б` = 74,14 %**, 100 % адресуемых поправками байт ниже `0x2E00`). Дальнейший рост покрытия `LE:2` невозможен без выдумывания границ стека/командной строки или неадресуемого выравнивания.",
        "- **Чем проверить:** `NORTHWIND_GAME=\"$GAME\" python3 tools/le2_remaining_audit.py --game \"$GAME\" --check` и `NORTHWIND_GAME=\"$GAME\" python3 -m unittest tests/test_le2_remaining.py tests/test_le2_references.py`.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit remaining LE:2 bytes outside 74.1% (G56).")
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
        print(f"Wrote {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} (covered {report['covered_bytes']}/{report['le2_size']} B, unreviewed {report['unreviewed_bytes']} B)")
        return 0
    if args.check:
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != ftext:
            raise SystemExit(f"Fixture out of date: {args.fixture}")
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != dtext:
            raise SystemExit(f"Document out of date: {args.doc}")
        print(f"OK: G56 verified ({report['covered_bytes']}/{report['le2_size']} B, {report['unreviewed_bytes']} B unannotatable)")
        return 0
    print(ftext, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
