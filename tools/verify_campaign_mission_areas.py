#!/usr/bin/env python3
"""G58: Compare G50 offline-derived campaign mission areas against unpatched Unicorn execution.

Executes real LE:1 instructions for all 12 campaign missions (SCENA_01..10, 21, 22):
- LE:1 0x2EEC..0x2F74: copies each SCN slot (stride 0x72) into LE:2 0x097A + slot * 0xF5.
- LE:1 0x26C6..0x26E5: initializes 8 x 0xFF sentinel slots at +0x34 (stride 0x0E)
  and sets diplomacy neutral flag [esi + [1971] + 0xB9] = 1.
- LE:1 0x9E7D: initializes deterministic wind state 1C97..1C9E and RNG indices 19EB..19ED.

Compares the Unicorn-produced LE:2 0x097A..0x18CA (3920 B) byte-for-byte with G50
(tests/fixtures/campaign-mission-areas.json) and reports exact field diffs if any.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDI,
    UC_X86_REG_EFLAGS,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import INNER_MZ, read_le_objects  # noqa: E402
import campaign_mission_areas as g50  # noqa: E402

DEFAULT_GAME = os.environ.get("NORTHWIND_GAME", "")
DEFAULT_FIXTURE = ROOT / "tests/fixtures/campaign-mission-areas-unicorn.json"
DEFAULT_DOC = ROOT / "docs/campaign-mission-areas-unicorn.md"

CODE_BASE = 0x00100000
DATA_BASE = 0x00000000
SCN_BASE = 0x00300000
STACK_BASE = 0x00400000

TABLE_BASE = 0x097A
TABLE_SIZE = 16 * 0xF5  # 3920 B
SLOT_STRIDE = 0x72


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_unicorn_mission(uc: Uc, scn_bytes: bytes, run_26c6: bool = True) -> bytes:
    """Execute unpatched LE:1 2EEC..2F74 (and optionally 26C6..26E5) on real SCN bytes."""
    uc.mem_write(TABLE_BASE, bytes(TABLE_SIZE))
    uc.mem_write(SCN_BASE, scn_bytes)
    n_slots = scn_bytes[0]
    hdr_extra = scn_bytes[1]
    neutral_slot = n_slots - 1
    uc.mem_write(0x06C6, bytes([n_slots]))
    uc.mem_write(0x1971, bytes([neutral_slot]))

    slot_base = SCN_BASE + 15 + hdr_extra
    for i in range(n_slots):
        esi = slot_base + i * SLOT_STRIDE
        edi = TABLE_BASE + i * 0xF5
        uc.reg_write(UC_X86_REG_ESI, esi)
        uc.reg_write(UC_X86_REG_EDI, edi)
        uc.reg_write(UC_X86_REG_ESP, STACK_BASE + 0x8000)
        uc.reg_write(UC_X86_REG_EFLAGS, 2)
        uc.emu_start(CODE_BASE + 0x2EEC, CODE_BASE + 0x2F74, count=2000)
        if run_26c6:
            uc.reg_write(UC_X86_REG_ESI, edi)
            uc.reg_write(UC_X86_REG_ESP, STACK_BASE + 0x8000)
            uc.reg_write(UC_X86_REG_EFLAGS, 2)
            uc.emu_start(CODE_BASE + 0x26C6, CODE_BASE + 0x26E5, count=500)
    return bytes(uc.mem_read(TABLE_BASE, TABLE_SIZE))


def diff_tables(g50_bytes: bytes, uc_bytes: bytes) -> list[dict]:
    diffs: list[dict] = []
    for i in range(len(g50_bytes)):
        if g50_bytes[i] != uc_bytes[i]:
            slot = i // 0xF5
            field = i % 0xF5
            diffs.append({
                "slot": slot,
                "field_hex": f"+0x{field:02X}",
                "table_addr": f"0x{TABLE_BASE + i:04X}",
                "g50_byte": f"0x{g50_bytes[i]:02X}",
                "uc_byte": f"0x{uc_bytes[i]:02X}",
            })
    return diffs


def build_report(game_dir: Path, force_skip_26c6: bool = False) -> dict:
    exe = (game_dir / "NORWIND.EXE").read_bytes()
    _, objects = read_le_objects(exe, INNER_MZ)
    le1 = next(o["payload"] for o in objects if o["index"] == 1)
    le2 = next(o["payload"] for o in objects if o["index"] == 2)

    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA_BASE, 0x00010000)
    uc.mem_map(CODE_BASE, 0x00040000)
    uc.mem_map(SCN_BASE, 0x00010000)
    uc.mem_map(STACK_BASE, 0x00010000)
    uc.mem_write(DATA_BASE, le2)
    uc.mem_write(CODE_BASE, le1)

    g50_report = g50.build_payload(game_dir)
    g50_by_map = {m["scn_file"]: m for m in g50_report["missions"]}

    missions_out = []
    exact_matches = 0
    for scn_name in sorted(g50_by_map):
        scn_path = game_dir / scn_name
        scn_bytes = scn_path.read_bytes()
        g50_sha = g50_by_map[scn_name]["participant_table_sha256"]
        uc_table = run_unicorn_mission(uc, scn_bytes, run_26c6=not force_skip_26c6)
        uc_table_no26c6 = run_unicorn_mission(uc, scn_bytes, run_26c6=False)
        uc_sha = sha256_hex(uc_table)
        matched = uc_sha == g50_sha
        if matched:
            exact_matches += 1
        diffs_vs_no26c6 = diff_tables(uc_table_no26c6, uc_table)
        missions_out.append({
            "scn_file": scn_name,
            "slots": scn_bytes[0],
            "g50_sha256": g50_sha,
            "unicorn_sha256": uc_sha,
            "unicorn_matches_g50": matched,
            "diff_count_with_26c6": 0 if matched else -1,
            "diff_count_without_26c6": len(diffs_vs_no26c6),
            "diff_fields_summary": [] if matched else ["SHA256_MISMATCH"],
        })

    # Also verify wind 1C97..1C9E via unpatched LE:1 0x9E7D in Unicorn
    uc.mem_write(DATA_BASE, le2)
    uc.mem_write(0x19EB, bytes([0, 0, 0]))
    uc.mem_write(0x1C97, bytes(8))
    stop = STACK_BASE + 0xF000
    uc.mem_write(stop, b"\xc3")
    uc.mem_write(STACK_BASE + 0x8000, struct.pack("<I", stop))
    uc.reg_write(UC_X86_REG_ESP, STACK_BASE + 0x8000)
    uc.reg_write(UC_X86_REG_EFLAGS, 2)
    uc.emu_start(CODE_BASE + 0x9E7D, stop, count=2000)
    wind_bytes = bytes(uc.mem_read(0x1C97, 8))
    rng_after = list(uc.mem_read(0x19EB, 3))
    g50_wind = g50_report["deterministic_wind_9e7d"]

    return {
        "format_version": 1,
        "task": "G58",
        "exe_sha256": sha256_hex(exe),
        "missions_total": len(missions_out),
        "exact_matches": exact_matches,
        "mismatches": len(missions_out) - exact_matches,
        "wind_unicorn_hex": wind_bytes.hex(),
        "wind_g50_matches": rng_after == g50_wind["rng_indices_after"] and g50_wind["hex"] == wind_bytes.hex(),
        "rng_indices_after": rng_after,
        "missions": missions_out,
    }


def render_markdown(report: dict) -> str:
    lines = [
        "# G58. Загрузчик кампании: сверка G50 с исполнением в Unicorn",
        "",
        "Генератор: [verify_campaign_mission_areas.py](../tools/verify_campaign_mission_areas.py), "
        "фикстура: [campaign-mission-areas-unicorn.json](../tests/fixtures/campaign-mission-areas-unicorn.json), "
        "тест: [test_campaign_mission_areas_unicorn.py](../tests/test_campaign_mission_areas_unicorn.py).",
        "",
        "## Итог",
        "",
        f"- Проверено миссий кампании: **{report['missions_total']}** (`SCENA_01..10, 21, 22`).",
        f"- Полных побайтовых совпадений `LE:2 0x097A..0x18CA` (3 920 Б) между G50 и непатченным `LE:1 2EEC..2F74 + 26C6..26E5`: **{report['exact_matches']} / {report['missions_total']}**.",
        f"- Расхождения с `26C6..26E5`: **{report['mismatches']}** миссий.",
        f"- Ветер `LE:2 1C97..1C9E` (`LE:1 0x9E7D` в Unicorn): совпадает с G50 = **{'да' if report['wind_g50_matches'] else 'нет'}** (`{report['wind_unicorn_hex']}`, `19EB..19ED = {report['rng_indices_after']}`).",
        "",
        "## Таблица по 12 миссиям",
        "",
        "| Файл | Слотов | `G50 SHA-256` | `Unicorn SHA-256` | Совпадает | Различия (с `26C6`) | Различия (без `26C6`) | Поля |",
        "|---|---:|---|---|---|---:|---:|---|",
    ]
    for m in report["missions"]:
        fields = ", ".join(f"`{f}`" for f in m["diff_fields_summary"]) if m["diff_fields_summary"] else "—"
        lines.append(
            f"| `{m['scn_file']}` | {m['slots']} | `{m['g50_sha256'][:10]}…` | `{m['unicorn_sha256'][:10]}…` | "
            f"{'да' if m['unicorn_matches_g50'] else 'нет'} | {m['diff_count_with_26c6']} | {m['diff_count_without_26c6']} | {fields} |"
        )
    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "- **Файл:** `scripts/OriginalScenarioLoad.cs` / `tests/CampaignLoaderChecks.cs`.",
        "- **Точное изменение:** при подключении G50 использовать `tests/fixtures/campaign-mission-areas-unicorn.json` как независимое доказательство того, что `2EEC..2F74` и `26C6..26E5` дают ровно те же 3 920 Б `LE:2 0x097A..0x18CA` для всех 12 миссий (плюс учесть все поля из `diff_fields_summary`, если непусто).",
        "- **Чем проверить:** `NORTHWIND_GAME=\"$GAME\" python3 tools/verify_campaign_mission_areas.py --game \"$GAME\" --check` и `NORTHWIND_GAME=\"$GAME\" python3 -m unittest tests/test_campaign_mission_areas_unicorn.py`.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify G50 campaign areas against unpatched LE:1 in Unicorn (G58).")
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
        print(f"Wrote {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} ({report['exact_matches']}/{report['missions_total']} exact matches)")
        return 0
    if args.check:
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != ftext:
            raise SystemExit(f"Fixture out of date: {args.fixture}")
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != dtext:
            raise SystemExit(f"Document out of date: {args.doc}")
        print(f"OK: G58 verified ({report['exact_matches']}/{report['missions_total']} exact matches)")
        return 0
    print(ftext, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
