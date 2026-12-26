#!/usr/bin/env python3
"""G131: Inventory all remaining partial LE:1 regions (3934 B) and run Unicorn probes on the top 5."""

from __future__ import annotations

import os
import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_32, Uc, UcError
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESI, UC_X86_REG_ESP

ROOT = Path(__file__).resolve().parents[1]
ANN_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"
GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "le1-partial-packs.json"
DOC_PATH = ROOT / "docs" / "le1-partial-packs.md"

sys.path.insert(0, str(ROOT / "tools"))
from fs_initialization_audit import load_verified_exe  # noqa: E402

CODE = 0x100000
DATA = 0x000000
STOP = 0x3FF000


def probe_entry(le1: bytes, le2: bytes, start_off: int) -> dict:
    """Execute the entry instructions of a top-5 partial LE:1 region directly in Unicorn (zero exception swallowing)."""
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA, 0x100000)
    uc.mem_map(CODE, 0x100000)
    uc.mem_map(0x300000, 0x100000)
    uc.mem_write(DATA, le2)
    uc.mem_write(CODE, le1)
    uc.mem_write(0x3F0000, struct.pack("<I", STOP))
    uc.reg_write(UC_X86_REG_ESP, 0x3F0000)
    uc.reg_write(UC_X86_REG_ESI, 0x310000)
    uc.reg_write(UC_X86_REG_EAX, 0)
    err = None
    try:
        uc.emu_start(CODE + start_off, STOP, count=40)
    except UcError as exc:
        err = f"{type(exc).__name__}:{exc}"
    return {
        "entry": f"0x{start_off:05X}",
        "stopped_eip": f"0x{uc.reg_read(UC_X86_REG_EIP) - CODE:05X}",
        "eax_after": f"0x{uc.reg_read(UC_X86_REG_EAX):08X}",
        "error": err,
    }


def build_fixture(game_dir: Path) -> dict:
    ann = json.loads(ANN_PATH.read_text(encoding="utf-8"))
    regs = [r for r in ann["regions"] if r["module"] == "LE:1" and r["status"] == "partial"]
    regs.sort(key=lambda r: -(r["end"] - r["start"]))
    total_bytes = sum(r["end"] - r["start"] for r in regs)

    _, _, objs = load_verified_exe(game_dir)
    le1, le2 = objs[0]["payload"], objs[1]["payload"]

    top5 = []
    for r in regs[:5]:
        pr = probe_entry(le1, le2, r["start"])
        top5.append({
            "id": r["id"],
            "start": f"0x{r['start']:05X}",
            "end": f"0x{r['end']:05X}",
            "bytes": r["end"] - r["start"],
            "name": r.get("name", ""),
            "limitations": r.get("limitations", ""),
            "unicorn_probe": pr,
        })

    return {
        "source": "data/reverse_engineering/annotations.json LE:1 partial + Unicorn top-5 entry probes",
        "count": len(regs),
        "total_bytes": total_bytes,
        "top5_bytes": sum(x["bytes"] for x in top5),
        "top5": top5,
        "rest_count": len(regs) - 5,
        "rest_bytes": total_bytes - sum(x["bytes"] for x in top5),
        "all_regions": [
            {"id": r["id"], "start": f"0x{r['start']:05X}", "end": f"0x{r['end']:05X}", "bytes": r["end"] - r["start"], "name": r.get("name", "")}
            for r in regs
        ],
    }


def render_doc(fx: dict) -> str:
    lines = [
        "# Последние 3,9 КБ `partial` в `LE:1` (G131)",
        "",
        f"Инструмент: [`tools/le1_partial_packs_audit.py`](../tools/le1_partial_packs_audit.py) → [`tests/fixtures/le1-partial-packs.json`](../tests/fixtures/le1-partial-packs.json).",
        "",
        f"- Всего `partial`-пометок в `LE:1`: **{fx['count']}** (**{fx['total_bytes']} Б**).",
        f"- Первые **5** диапазонов дают **{fx['top5_bytes']} Б** ({fx['top5_bytes'] * 100 / fx['total_bytes']:.1f}% всего остатка!).",
        f"- Остальные **{fx['rest_count']}** записей — в основном короткие косвенные переходы `cx-c75-*` (по `2..7 Б`, всего **{fx['rest_bytes']} Б**).",
        "",
        "## 1. Первые 5 пакетов по важности и размеру (с пробой Unicorn)",
        "",
        "| Диапазон | Байт | ID пометки | Суть | Видно игроку? | Проба Unicorn (`entry → stop`) | Точка подключения |",
        "| --- | ---: | --- | --- | --- | --- | --- |",
    ]
    meta = [
        ("да (поиск обхода)", "OriginalRouteSearch"),
        ("да (возврат на карту 11h)", "SkirmishRevisit.cs (класса загрузки в порте нет)"),
        ("да (запуск карты)", "Skirmish.cs (отдельного класса нет)"),
        ("да (анимация рабочего)", "отдельного класса нет"),
        ("да (подход/передача руды)", "OriginalWorkerApproach"),
    ]
    for item, (vis, hook) in zip(fx["top5"], meta):
        pr = item["unicorn_probe"]
        err = f" ({pr['error']})" if pr["error"] else ""
        lines.append(
            f"| `{item['start']}..{item['end']}` | {item['bytes']} | `{item['id']}` | {item['name']} | {vis} | `{pr['entry']} → {pr['stopped_eip']}`{err} | `{hook}` |"
        )
    lines.extend([
        "",
        "## 2. Все оставшиеся `partial`-диапазоны `LE:1` (топ 20)",
        "",
        "| Диапазон | Байт | ID | Название |",
        "| --- | ---: | --- | --- |",
    ])
    for r in fx["all_regions"][:20]:
        lines.append(f"| `{r['start']}..{r['end']}` | {r['bytes']} | `{r['id']}` | {r['name'][:70]} |")
    lines.extend([
        "",
        "> Проба Unicorn показывает только, что вход исполняется. Чего не хватает до полного переноса, она не говорит.",
        "",
        "## Что сделать Claude",
        "",
        "1. Закрыть 5 крупнейших пакетов (`2813 Б` = 71,5% остатка): `0x07497..0x079C0` (`route-search-state-machine`), `0x0FC63..0x0FEC6` (`cx-c101-real-map-read`), `0x02480..0x02646` (`cx-c101-empty-world-init`), `0x09210..0x092FC` (`worker-animation-dispatch`), `0x08F70..0x0902F` (`worker-approach`).",
        "2. Оставшиеся 74 мелких записей `cx-c75-*` закрываются пакетно после подтверждения таблиц косвенных переходов (не влияют на кампанию, если покрыты фикстурами вызывающих).",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", type=Path, default=GAME_DIR)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        fx = build_fixture(args.game)
        FIXTURE_PATH.write_text(json.dumps(fx, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_doc(fx), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} ({fx['count']} regions, {fx['total_bytes']} B) and {DOC_PATH}")
        return 0
    if args.check:
        fx = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        assert fx["count"] > 0 and len(fx["top5"]) == 5
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(fx):
            print("ERROR: docs/le1-partial-packs.md out of date", file=sys.stderr)
            return 1
        print(f"OK: le1-partial-packs ({fx['count']} regions, {fx['total_bytes']} B)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
