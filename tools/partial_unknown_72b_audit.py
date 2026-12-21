#!/usr/bin/env python3
"""Audit the 72 B 'unknown' partial regions from docs/partial-after21.md (G51).

Proves from NORWIND.EXE (LE:1), ARMY__01/02.WRK, annotations.json, and
docs/assembly-coverage.json that both regions (ARMY__02.WRK 0221..0251 = 48 B
and 0336..034E = 24 B) are pure embedded AH=6 / FS:49 data tables classified as
'unknown' solely because overlapping code annotations span across them.

Also proves the meaning of header byte +6 (0x80) via LE:1 58DB -> A5F4 -> A640.
Does not commit raw EXE/WRK bytes or disassembly listings.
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

DEFAULT_GAME = os.environ.get("NORTHWIND_GAME", "")
DEFAULT_FIXTURE = ROOT / "tests/fixtures/partial-unknown-72b.json"
DEFAULT_DOC = ROOT / "docs/partial-unknown-72b.md"
ANNOTATIONS_PATH = ROOT / "data/reverse_engineering/annotations.json"
COVERAGE_PATH = ROOT / "docs/assembly-coverage.json"
PARTIAL_DOC_PATH = ROOT / "docs/partial-after21.md"

HEADER_SIG = bytes.fromhex("00000000000080")
TARGET_IDS = ("castle-production-table", "barracks-production-table")

# All WRK call sites verified against disasm: (module, ah6_call_plus5, ah6_disp,
# fs49_ret_addr_or_None, fs49_disp_or_None, role).
KNOWN_TABLES = [
    ("ARMY__01.WRK", 0x0134, 0x00E7, 0x0246, -0x2B, "castle/main producer"),
    ("ARMY__01.WRK", 0x0294, 0x00A2, 0x0335, +1, "producer (barracks equiv)"),
    ("ARMY__01.WRK", 0x0407, 0x00BF, 0x04E9, -0x23, "producer"),
    ("ARMY__01.WRK", 0x09C7, 0x009E, 0x0A64, +1, "producer"),
    ("ARMY__01.WRK", 0x0D2E, 0x009F, 0x0DCC, +1, "producer"),
    ("ARMY__02.WRK", 0x0137, 0x00EA, 0x025C, -0x3B, "castle (castle-production-table)"),
    ("ARMY__02.WRK", 0x0297, 0x009F, 0x0335, +1, "barracks (barracks-production-table)"),
    ("ARMY__02.WRK", 0x083D, 0x0004, None, None, "worker (AH=6 only, no FS:49)"),
    ("ARMY__02.WRK", 0x0EBC, 0x0098, 0x0F7F, -0x2B, "factory"),
    ("ARMY__02.WRK", 0x1116, 0x0092, None, None, "leader (AH=6 only, no FS:49)"),
    ("ARMY__02.WRK", 0x1271, 0x009B, 0x130B, +1, "stable"),
]


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_le1_instruction(le1: bytes, addr: int, expected_hex: str, label: str) -> dict:
    expected = bytes.fromhex(expected_hex)
    actual = le1[addr : addr + len(expected)]
    if actual != expected:
        raise ValueError(
            f"LE:1 0x{addr:X} ({label}) mismatch: expected {expected_hex}, got {actual.hex()}"
        )
    return {"address": f"0x{addr:X}", "length": len(expected), "sha256": sha256_hex(actual), "label": label}


def scan_header_tables(wrk_bytes: bytes, module: str) -> list[dict]:
    found = []
    pos = 0
    while True:
        idx = wrk_bytes.find(HEADER_SIG, pos)
        if idx < 0:
            break
        q = idx + 7
        rows = 0
        while q < len(wrk_bytes) and wrk_bytes[q] != 0xFF and rows < 32:
            rows += 1
            q += 4
        if q >= len(wrk_bytes) or wrk_bytes[q] != 0xFF:
            raise ValueError(f"{module} @ 0x{idx:X}: missing 0xFF sentinel within 32 rows")
        end = q + 1
        found.append(
            {
                "module": module,
                "start": idx,
                "end": end,
                "size": end - idx,
                "header_sha256": sha256_hex(wrk_bytes[idx : idx + 7]),
                "header_byte6": wrk_bytes[idx + 6],
                "row_count": rows,
                "table_sha256": sha256_hex(wrk_bytes[idx:end]),
                "sentinel": "0xFF",
            }
        )
        pos = idx + 1
    return found


def find_pic_ah6_table_ptrs(wrk_bytes: bytes, module: str) -> dict[int, tuple[int, int]]:
    """Find `mov edx, imm32; call $+5; pop eax; add edx, eax; ret` returning table start."""
    pattern = b"\xe8\x00\x00\x00\x00\x58\x03\xd0\xc3"
    out: dict[int, tuple[int, int]] = {}
    pos = 0
    while True:
        i = wrk_bytes.find(pattern, pos)
        if i < 0:
            break
        if i >= 5 and wrk_bytes[i - 5] == 0xBA:
            disp = struct.unpack_from("<i", wrk_bytes, i - 4)[0]
            call_plus5 = i + 5
            target = call_plus5 + disp
            out[target] = (call_plus5, disp)
        pos = i + 1
    return out


def find_fs49_table_ptrs(wrk_bytes: bytes) -> dict[int, tuple[int, int]]:
    """Find `mov edx, imm32; call dword ptr fs:[0x49]; ret` returning table start."""
    pattern = b"\x64\x67\xff\x16\x49\x00\xc3"
    out: dict[int, tuple[int, int]] = {}
    pos = 0
    while True:
        i = wrk_bytes.find(pattern, pos)
        if i < 0:
            break
        if i >= 5 and wrk_bytes[i - 5] == 0xBA:
            disp = struct.unpack_from("<i", wrk_bytes, i - 4)[0]
            ret_addr = i + 6
            out[ret_addr + disp] = (ret_addr, disp)
        pos = i + 1
    return out


def build_report(game_dir: Path, annotations_path: Path = ANNOTATIONS_PATH, coverage_path: Path = COVERAGE_PATH, partial_doc_path: Path = PARTIAL_DOC_PATH) -> dict:
    exe_bytes = (game_dir / "NORWIND.EXE").read_bytes()
    _, objects = read_le_objects(exe_bytes, INNER_MZ)
    le1 = next(o["payload"] for o in objects if o["index"] == 1)

    a1_bytes = (game_dir / "ARMY__01.WRK").read_bytes()
    a2_bytes = (game_dir / "ARMY__02.WRK").read_bytes()
    wrk_map = {"ARMY__01.WRK": a1_bytes, "ARMY__02.WRK": a2_bytes}

    # Verify the exact LE:1 instruction proofs without dumping disassembly text.
    le1_checks = [
        verify_le1_instruction(le1, 0x2935, "6467c706490079a80000", "FS:49 vector = 0xA879"),
        verify_le1_instruction(le1, 0xA879, "031424", "FS:49: edx += [esp] (caller ret addr)"),
        verify_le1_instruction(le1, 0xA87F, "83eafd", "FS:49: edx += 3"),
        verify_le1_instruction(le1, 0xA882, "83c204", "FS:49: edx += 4 (first row at +7)"),
        verify_le1_instruction(le1, 0xA885, "3a02", "FS:49: cmp al, [edx]"),
        verify_le1_instruction(le1, 0x58DB, "8a6206", "UI command panel: ah = [edx+6] (0x80)"),
        verify_le1_instruction(le1, 0x58DE, "83c207", "UI command panel: edx += 7"),
        verify_le1_instruction(le1, 0x58E1, "e80e4d0000", "UI command panel: call 0xA5F4"),
        verify_le1_instruction(le1, 0xA5FB, "88250a1f0000", "A5F4: [0x1F0A] = ah"),
        verify_le1_instruction(le1, 0xA63A, "8a0d0a1f0000", "A5F4: cl = [0x1F0A]"),
        verify_le1_instruction(le1, 0xA640, "3a0b751a", "A5F4: cmp cl, [ebx]; jne 0xA65E"),
        verify_le1_instruction(le1, 0xA654, "b904000000f3a4", "A5F4: copy 4-byte row"),
        verify_le1_instruction(le1, 0x51CF, "8d540207", "Cursor 51AC: lea edx, [edx+eax+7]"),
        verify_le1_instruction(le1, 0x22EB2, "83c207", "AI 22EA0: add edx, 7"),
    ]

    # Verify WRK boundaries around the two target regions (code jumps/returns before, resumes after).
    boundary_checks = {
        "castle": {
            "before_addr": "0x021F",
            "before_hex_sha256": sha256_hex(a2_bytes[0x021F:0x0221]),
            "before_is_jmp_1b8": a2_bytes[0x021F:0x0221] == b"\xeb\x97",
            "after_addr": "0x0251",
            "after_is_mov_edx_m3b_call_fs49": a2_bytes[0x0251:0x025D] == bytes.fromhex("bac5ffffff6467ff164900c3"),
        },
        "barracks": {
            "before_addr": "0x0335",
            "before_hex_sha256": sha256_hex(a2_bytes[0x0335:0x0336]),
            "before_is_ret": a2_bytes[0x0335:0x0336] == b"\xc3",
            "after_addr": "0x034E",
            "after_is_jmp_fs12d": a2_bytes[0x034E:0x0354] == bytes.fromhex("6467ff262d01"),
        },
    }
    for key, chk in boundary_checks.items():
        if not all(v for k, v in chk.items() if k.startswith(("before_is_", "after_is_"))):
            raise ValueError(f"WRK boundary check failed for {key}: {chk}")

    # Collect all 11 AH=6 tables sharing the 00000000000080 header across ARMY__01/02.WRK.
    all_tables = []
    for mod in ("ARMY__01.WRK", "ARMY__02.WRK"):
        w = wrk_map[mod]
        pic_ptrs = find_pic_ah6_table_ptrs(w, mod)
        fs49_ptrs = find_fs49_table_ptrs(w)
        for tbl in scan_header_tables(w, mod):
            start = tbl["start"]
            ah6 = pic_ptrs.get(start)
            fs49 = fs49_ptrs.get(start)
            tbl["ah6_call_plus5"] = f"0x{ah6[0]:04X}" if ah6 else None
            tbl["ah6_disp"] = ah6[1] if ah6 else None
            tbl["fs49_ret"] = f"0x{fs49[0]:04X}" if fs49 else None
            tbl["fs49_disp"] = fs49[1] if fs49 else None
            all_tables.append(tbl)

    # Confirm coverage.json and annotations.json match the exact 72 B unknown set.
    annotations = json.loads(annotations_path.read_text(encoding="utf-8"))
    ann_by_id = {r["id"]: r for r in annotations["regions"]}
    coverage = json.loads(coverage_path.read_text(encoding="utf-8"))

    unknown_regions = []
    for m in coverage["modules"]:
        for r in m.get("regions", []):
            if r["status"] == "partial" and r["classification"] == "unknown":
                claim_details = [
                    {
                        "id": cid,
                        "classification": ann_by_id[cid]["classification"],
                        "status": ann_by_id[cid]["status"],
                        "start": ann_by_id[cid]["start"],
                        "end": ann_by_id[cid]["end"],
                    }
                    for cid in r["claims"]
                ]
                unknown_regions.append(
                    {
                        "module": m["module"],
                        "start": r["start"],
                        "end": r["end"],
                        "size": r["end"] - r["start"],
                        "start_hex": f"0x{r['start']:04X}",
                        "end_hex": f"0x{r['end']:04X}",
                        "claims": claim_details,
                        "root_cause": "mixed_code_and_data_claims"
                        if {c["classification"] for c in claim_details} == {"code", "data"}
                        else "other",
                    }
                )

    total_unknown_bytes = sum(r["size"] for r in unknown_regions)
    # Cross-check docs/partial-after21.md table rows labeled 'unknown'.
    partial_doc_unknown_bytes = 0
    partial_doc_rows = []
    for line in partial_doc_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("| ") and "| unknown |" in line:
            parts = [p.strip() for p in line.strip("|").split("|")]
            partial_doc_rows.append({"module": parts[0], "range": parts[1], "bytes": int(parts[2]), "claims": parts[5]})
            partial_doc_unknown_bytes += int(parts[2])

    return {
        "format_version": 1,
        "source_sha256": {
            "NORWIND.EXE": sha256_hex(exe_bytes),
            "ARMY__01.WRK": sha256_hex(a1_bytes),
            "ARMY__02.WRK": sha256_hex(a2_bytes),
        },
        "total_unknown_partial_bytes": total_unknown_bytes,
        "partial_doc_unknown_bytes": partial_doc_unknown_bytes,
        "partial_doc_rows": partial_doc_rows,
        "unknown_regions": unknown_regions,
        "boundary_checks": boundary_checks,
        "le1_checks": le1_checks,
        "header_tables_count": len(all_tables),
        "header_tables_fs49_count": sum(1 for t in all_tables if t["fs49_ret"] is not None),
        "header_tables": all_tables,
        "header_byte6_meaning": "Exact-match filter byte passed in AH by LE:1 58DB to A5F4 ([0x1F0A]) and compared against owner tree node byte [ebx] at A640.",
        "proposed_splits": [
            {
                "code_annotation": "army__02-building-fe",
                "original_range": "0x00FE..0x0263",
                "replace_with": ["0x00FE..0x0221 (code, ported)", "0x0251..0x0263 (code, ported)"],
                "data_annotation_kept": "castle-production-table (0x0221..0x0251, data, partial)",
                "frees_unknown_bytes": 48,
            },
            {
                "code_annotation": "army__02-building-263",
                "original_range": "0x0263..0x0354",
                "replace_with": ["0x0263..0x0336 (code, ported)", "0x034E..0x0354 (code, ported)"],
                "data_annotation_kept": "barracks-production-table (0x0336..0x034E, data, partial)",
                "frees_unknown_bytes": 24,
            },
        ],
    }


def render_markdown(report: dict) -> str:
    lines = [
        "# G51. Разбор 72 Б класса `unknown` из `docs/partial-after21.md`",
        "",
        "Генератор: [partial_unknown_72b_audit.py](../tools/partial_unknown_72b_audit.py), "
        "фикстура: [partial-unknown-72b.json](../tests/fixtures/partial-unknown-72b.json), "
        "тест: [test_partial_unknown_72b.py](../tests/test_partial_unknown_72b.py). "
        "Исходные пометки Codex и существующие записи `annotations.json` **не изменены**.",
        "",
        "## Итог",
        "",
        f"- Всего `partial`-диапазонов класса `unknown` в актуальном [assembly-coverage.json](assembly-coverage.json): "
        f"**{len(report['unknown_regions'])}**, сумма: **{report['total_unknown_partial_bytes']} Б** "
        f"(в историческом снимке C109 [partial-after21.md](partial-after21.md) до G54: **{report['partial_doc_unknown_bytes']} Б**).",
        "- **Статус после G54:** пометки `army__02-building-fe` и `army__02-building-263` разбиты вокруг обеих таблиц (`army__02-building-fe-tail`, `army__02-building-263-tail`), "
        "поэтому `ARMY__02.WRK` теперь содержит **0 Б `unknown`** (обе таблицы чисто имеют класс `data`).",
        "- **Оба участка — 100 % чистые данные** (встроенные таблицы `AH=6` / `FS:49`), а **не** исполняемый код.",
        "- Причина класса `unknown`: в [assembly_database.py](../tools/assembly_database.py) (`partition()`) "
        "если на одни байты накладываются пометки с разными классами (`code` и `data`), объединение ставит "
        "`classification = \"unknown\"` и `status = min(ported, partial) = \"partial\"`.",
        "- Дополнительно установлен смысл байта `+6` заголовка (`0x80`): в `LE:1 58DB` он передаётся в `AH` "
        "вызову `LE:1 A5F4`, сохраняется в `[0x1F0A]` и на `A640` сравнивается на точное равенство с байтом "
        "узла дерева владельца (`cmp cl, byte ptr [ebx]; jne 0xA65E`). Это **тег фильтрации `0x80`**, а не мусор и не запись юнита.",
        "",
        "## Точные участки (72 Б)",
        "",
        "| Модуль | Диапазон | Б | `data`-пометка | Перекрывающая `code`-пометка | Причина `unknown` |",
        "|---|---|---:|---|---|---|",
    ]
    for r in report["unknown_regions"]:
        data_c = next(c for c in r["claims"] if c["classification"] == "data")
        code_c = next(c for c in r["claims"] if c["classification"] == "code")
        lines.append(
            f"| `{r['module']}` | `{r['start_hex']}..{r['end_hex']}` | {r['size']} | "
            f"`{data_c['id']}` (`{data_c['status']}`, `0x{data_c['start']:04X}..0x{data_c['end']:04X}`) | "
            f"`{code_c['id']}` (`{code_c['status']}`, `0x{code_c['start']:04X}..0x{code_c['end']:04X}`) | "
            "пересечение `code` + `data` |"
        )

    lines.extend(
        [
            "",
            "## Доказательства: код обходит таблицы, данные читаются как `AH=6` и `FS:49`",
            "",
            "### Границы инструкций `ARMY__02.WRK`",
            "",
            "- **Замок (`0x0221..0x0251`, 48 Б):** непосредственно перед таблицей на `0x021F` стоит `jmp 0x01B8` "
            "(безусловный переход, вход в `0x0221` как в код отсутствует). После терминатора `0xFF` на `0x0250` "
            "код возобновляется ровно с `0x0251`: `mov edx, -0x3B; call dword ptr fs:[0x49]; ret` (`0x025C - 0x3B = 0x0221`).",
            "- **Казарма (`0x0336..0x034E`, 24 Б):** непосредственно перед таблицей на `0x0335` стоит `ret`. "
            "После терминатора `0xFF` на `0x034D` код возобновляется ровно с `0x034E`: `jmp dword ptr fs:[0x12D]` "
            "(`0x0335 + 1 = 0x0336`).",
            "",
            "### Проверенные инструкции `LE:1`",
            "",
            "| Адрес | Длина | SHA-256 байт | Роль |",
            "|---|---:|---|---|",
        ]
    )
    for chk in report["le1_checks"]:
        lines.append(f"| `{chk['address']}` | {chk['length']} | `{chk['sha256'][:16]}…` | {chk['label']} |")

    lines.extend(
        [
            "",
            "Итог по заголовку `00 00 00 00 00 00 80` (7 Б):",
            "",
            "- `+0..+5` = `00 00 00 00 00 00` — в таблицах `FS:49` не читаются (`FS:49` делает `edx += 3`, затем в цикле `edx += 4`, первое чтение — `[+7]`; "
            "в отличие от таблицы лаборатории `B51`, где `+0..+1` — кадр `54D8`, `+2..+5` — смещение блока виджетов `5501`).",
            "- `+6` = `0x80` — тег/флаг точного совпадения для `LE:1 58DB → A5F4 → A640` (`cmp cl, byte ptr [ebx]; jne 0xA65E`).",
            "- `+7..end-1` — строки по 4 байта `(u8 template, u16 icon_frame_le, u8 interval)`, завершающиеся байтом `0xFF`.",
            "",
            f"## Все {report['header_tables_count']} таблиц `AH=6` с заголовком `00 00 00 00 00 00 80` в `ARMY__01/02.WRK`",
            "",
            f"Из них **{report['header_tables_fs49_count']}** вызываются через `FS:49` (`LE:1 A879`) и ещё **2** (`ARMY__02.WRK 0x0841`, `0x11A8`) — "
            "только через `AH=6`. Остальные 9 таблиц не имеют `unknown`, потому что их не перекрывает отдельная `data`-пометка.",
            "",
            "| Модуль | Диапазон | Б | Строк | `AH=6` (`call+5`, `disp`) | `FS:49` (`ret`, `disp`) | SHA-256 |",
            "|---|---|---:|---:|---|---|---|",
        ]
    )
    for t in report["header_tables"]:
        ah6 = f"`{t['ah6_call_plus5']}`, `{t['ah6_disp']:+d}`" if t["ah6_call_plus5"] else "—"
        fs49 = f"`{t['fs49_ret']}`, `{t['fs49_disp']:+d}`" if t["fs49_ret"] else "—"
        lines.append(
            f"| `{t['module']}` | `0x{t['start']:04X}..0x{t['end']:04X}` | {t['size']} | {t['row_count']} | "
            f"{ah6} | {fs49} | `{t['table_sha256'][:12]}…` |"
        )

    lines.extend(
        [
            "",
            "## Предлагаемая правка `annotations.json` (без автоматического изменения)",
            "",
            "| Текущая `code`-пометка | Текущий диапазон | Разбить на | Оставить `data`-пометку | Снимет `unknown` |",
            "|---|---|---|---|---:|",
        ]
    )
    for s in report["proposed_splits"]:
        lines.append(
            f"| `{s['code_annotation']}` | `{s['original_range']}` | "
            f"`{s['replace_with'][0]}`, `{s['replace_with'][1]}` | `{s['data_annotation_kept']}` | {s['frees_unknown_bytes']} Б |"
        )

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "- **Файл:** `data/reverse_engineering/annotations.json`",
            "  - **Метод / запись:** `army__02-building-fe`, `army__02-building-263`, `castle-production-table`, `barracks-production-table`.",
            "  - **Точное изменение:** (1) Разбить `army__02-building-fe` (`254..611`) на два `code`-участка `254..545` (`0x00FE..0x0221`) и `593..611` (`0x0251..0x0263`), "
            "исключив таблицу `545..593`. (2) Разбить `army__02-building-263` (`611..852`) на два `code`-участка `611..822` (`0x0263..0x0336`) и `846..852` (`0x034E..0x0354`), "
            "исключив таблицу `822..846`. (3) В `limitations` обоих `*-production-table` можно уточнить, что байт `+6 = 0x80` — тег точного совпадения для `LE:1 58DB → A5F4 → A640` "
            "(а `+0..+5` в таблицах `FS:49` не читаются).",
            "  - **Чем проверить:** пересобрать `docs/assembly-coverage.json` (`tools/assembly_database.py`), затем `python3 tools/partial_after21_audit.py --check` "
            "(число `unknown`-байт станет **0** вместо 72) и `python3 -m unittest tests/test_audit_annotations.py tests/test_partial_after21_audit.py`.",
            "- **Необязательно (чистота базы):** по той же схеме можно вынести в `data`-пометки оставшиеся 9 таблиц `00 00 00 00 00 00 80` из таблицы выше "
            "(`ARMY__01.WRK`: `21B`, `336`, `4C6`, `A65`, `DCD`; `ARMY__02.WRK`: `841`, `F54`, `11A8`, `130C`).",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit the 72 B unknown partial regions (G51).")
    parser.add_argument("--game", default=DEFAULT_GAME, help="Directory with NORWIND.EXE and ARMY__01/02.WRK")
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    if not args.game:
        raise SystemExit("Pass --game <dir> or set NORTHWIND_GAME")

    report = build_report(Path(args.game))
    fixture_text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    doc_text = render_markdown(report)

    if args.write:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(fixture_text, encoding="utf-8")
        args.doc.write_text(doc_text, encoding="utf-8")
        print(
            f"Wrote {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} "
            f"({report['total_unknown_partial_bytes']} B unknown, {report['header_tables_count']} tables)"
        )
        return 0

    if args.check:
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != fixture_text:
            raise SystemExit(f"Fixture out of date: {args.fixture}")
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != doc_text:
            raise SystemExit(f"Document out of date: {args.doc}")
        print(
            f"OK: {report['total_unknown_partial_bytes']} B unknown verified as pure data "
            f"({report['header_tables_count']} AH=6 tables, {report['header_tables_fs49_count']} FS:49)"
        )
        return 0

    print(fixture_text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
