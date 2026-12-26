#!/usr/bin/env python3
"""G115: Audit every read/write of [19E8], [19E9], [19EA], [1CA9], fs:[10], fs:[17F] in LE:1 and ARMY__0N.WRK."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DISASM = Path("/tmp/disasm")
DOC_PATH = ROOT / "docs" / "counters.md"

COUNTERS = [
    ("0x19e8", "[19E8] (шаг мира, 9BF9)"),
    ("0x19e9", "[19E9] (шаг мира при [1C4E]!=0, 9C08)"),
    ("0x19ea", "[19EA] (обновление объектов, 42DB)"),
    ("0x1ca9", "[1CA9] (dword шагов мира, 9C0E)"),
    ("fs:[0x10]", "fs:[10h] (копия [19EA], 42E1)"),
    ("fs:[0x17f]", "fs:[17Fh] (копия [1CA9], 9C19)"),
]

# Known port mappings verified directly in scripts/Skirmish*.cs
PORT_MISMATCHES = [
    (
        "scripts/SkirmishRockfall.cs:171",
        "SkirmishRockfall.Tick",
        "fs:[0x10] ([19EA])",
        "battle.Tick19E9(Step) (когда Rock != null)",
        "**другой**",
        "Скрипты эффектов (камнепад/остатки) в WRK читают `fs:[0x10]` (`42E1`, растёт раз за обновление объектов), а порт отдаёт им `[19E9]` (растёт вдвое чаще — раз за шаг мира).",
    ),
    (
        "scripts/SkirmishDeathEffects.cs:59",
        "DeathEffectWorld.Tick",
        "fs:[0x10] ([19EA])",
        "battle.Tick19E9(battle._poolStep)",
        "**другой**",
        "Скрипты эффектов смерти в `ARMY__00/03.WRK` читают `fs:[0x10]` (`[19EA]`), а порт передаёт `[19E9]`.",
    ),
    (
        "scripts/SkirmishGroundItems.cs:105",
        "GroundItemWorld.Tick",
        "fs:[0x10] ([19EA])",
        "battle.Tick19E9(0)",
        "**другой**",
        "Скрипты предметов на земле (`ARMY__00.WRK`) читают `fs:[0x10]` (`[19EA]`), а порт передаёт `Tick19E9(0)`.",
    ),
    (
        "scripts/SkirmishPits.cs:34",
        "Skirmish.StepPit",
        "fs:[0x10] ([19EA])",
        "(byte)_globalTick",
        "тот же",
        "Ямы `ARMY__03:12,31` получают `_globalTick` (= `[19EA]`/`fs:[10]`).",
    ),
    (
        "scripts/SkirmishRufin.cs:269,286",
        "SkirmishRufinWorld.Time / Tick",
        "fs:[0x17F] / fs:[0x10]",
        "WorldTime / (byte)_globalTick",
        "тот же",
        "`Time` = `[1CA9]`/`fs:[17F]`, `Tick` = `[19EA]`/`fs:[10]`.",
    ),
    (
        "scripts/SkirmishMessages.cs:10,12,15,26,42",
        "WorldTime / UpdateCounter / StepCounter / ExpireMessages / CheckLeader",
        "[1CA9] / [19EA] / [19E9]",
        "WorldTime / _globalTick / Tick19E9",
        "тот же",
        "Все 5 счётчиков совпадают с частотой оригинала.",
    ),
    (
        "scripts/SkirmishPopulation.cs:42,44",
        "StepPopulation",
        "[19E9] / [1CA9]",
        "Tick19E9(_populationStep) / WorldTime",
        "тот же",
        "Пересчёт раз в 32 шага мира по `[19E9]` и рост по `[1CA9]`.",
    ),
    (
        "scripts/SkirmishEconomy.cs:311",
        "FrameTail",
        "[19EA]",
        "_globalTick",
        "тот же",
        "`OriginalBuildingFrames.Update` получает `_globalTick`.",
    ),
    (
        "scripts/SkirmishMining.cs:47,85",
        "MineExtract / CastleReceive",
        "[19EA]",
        "_globalTick",
        "тот же",
        "`OriginalOreRules.Extract` / `CastleReceive` получают `_globalTick`.",
    ),
    (
        "scripts/SkirmishContainers.cs:126",
        "Tick19E9 / Tick19EA",
        "[19E9] / [19EA]",
        "battle.Tick19E9 / battle._globalTick",
        "тот же",
        "Разделены явно и правильно.",
    ),
]


def scan_file(path: Path) -> list[dict]:
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = re.match(r"\s*([0-9A-Fa-f]+)\s+[0-9a-f]+\s+(.+)", line)
        if not m:
            continue
        addr, insn = m.group(1).upper(), m.group(2).strip()
        low = insn.lower()
        for tok, _ in COUNTERS:
            if tok in low:
                # Extract mask if test/and instruction
                mask_m = re.search(r",\s*(0x[0-9a-f]+|\d+)$", low)
                mask = mask_m.group(1) if mask_m and any(op in low for op in ("test ", "and ", "cmp ")) else "—"
                rows.append({"file": path.name, "addr": addr, "counter": tok, "mask": mask, "insn": insn})
    return rows


def collect() -> tuple[list[dict], dict[str, int]]:
    all_rows: list[dict] = []
    counts: dict[str, int] = {}
    names = ["NORWIND.LE1.asm"] + [f"ARMY__0{i}.WRK.asm" for i in range(6)]
    for name in names:
        r = scan_file(DISASM / name)
        counts[name] = len(r)
        all_rows.extend(r)
    return all_rows, counts


def render_doc(rows: list[dict], counts: dict[str, int]) -> str:
    total = len(rows)
    lines = [
        "# Аудит счётчиков времени и кадров (G115)",
        "",
        "Инструмент: [`tools/counter_audit.py`](../tools/counter_audit.py) (`--write` / `--check`).",
        "",
        "- `fs:[10h]` и `[19EA]` растут **раз за обновление объектов** (`LE:1 42DB`, `42E1`).",
        "- `[19E8]`, `[19E9]` и `[1CA9]` / `fs:[17Fh]` растут **раз за шаг мира** (`LE:1 9BF9`, `9C08`, `9C0E`, `9C19`) — вдвое чаще.",
        f"- Всего найдено обращений в `LE:1` и `ARMY__00..05.WRK`: **{total}**.",
        "",
        "## 1. Сводка по файлам",
        "",
        "| Файл | Обращений |",
        "| --- | ---: |",
    ]
    for fn, cnt in counts.items():
        lines.append(f"| `{fn}` | {cnt} |")
    lines.extend([
        "",
        "## 2. Сопоставление с портом (`тот же` / `другой`)",
        "",
        "| Место порта | Символ | Оригинал | Порт | Статус | Доказательство |",
        "| --- | --- | --- | --- | --- | --- |",
    ])
    for loc, sym, orig, port, status, note in PORT_MISMATCHES:
        lines.append(f"| `{loc}` | `{sym}` | `{orig}` | `{port}` | {status} | {note} |")
    lines.extend([
        "",
        "## 3. Все обращения в `NORWIND.LE1.asm` и `ARMY__00..05.WRK.asm`",
        "",
        "| Файл | Адрес | Счётчик | Маска | Инструкция |",
        "| --- | --- | --- | --- | --- |",
    ])
    for r in rows:
        lines.append(f"| `{r['file']}` | `{r['addr']}` | `{r['counter']}` | `{r['mask']}` | `{r['insn']}` |")
    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "1. Заменить `battle.Tick19E9(...)` на `battle._globalTick` (`fs:[0x10]` = `[19EA]`) в трёх местах порта:",
        "   - `scripts/SkirmishRockfall.cs:171` (эффекты с `Rock != null`);",
        "   - `scripts/SkirmishDeathEffects.cs:59` (`DeathEffectWorld.Tick`);",
        "   - `scripts/SkirmishGroundItems.cs:105` (`GroundItemWorld.Tick`).",
        "2. После правок обновить список `PORT_MISMATCHES` и перепроверить `python3 tools/counter_audit.py --check`.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows, counts = collect()
    if not rows:
        print("ERROR: /tmp/disasm not available", file=sys.stderr)
        return 1
    rendered = render_doc(rows, counts)
    if args.write:
        DOC_PATH.write_text(rendered, encoding="utf-8")
        print(f"Wrote {DOC_PATH} ({len(rows)} counter references)")
        return 0
    if args.check:
        if not DOC_PATH.exists() or DOC_PATH.read_text(encoding="utf-8") != rendered:
            print("ERROR: docs/counters.md is out of date", file=sys.stderr)
            return 1
        print(f"OK: docs/counters.md ({len(rows)} refs)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
