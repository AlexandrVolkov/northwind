#!/usr/bin/env python3
"""G113: Find all LE:1 pool-chain walks (+0x10) and run Unicorn checks for walks without +0x19 guard."""

from __future__ import annotations

import os
import argparse
import json
import re
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_ESI, UC_X86_REG_ESP

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from fs_initialization_audit import load_verified_exe  # noqa: E402

DISASM_LE1 = Path(os.environ.get("NORTHWIND_DISASM", "/tmp/disasm")) / "NORWIND.LE1.asm"
DOC_PATH = ROOT / "docs" / "dead-record-walks.md"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "dead-record-walks.json"

CODE = 0x100000
DATA = 0x000000
POOL = 0x300000
STACK = 0x3F0000
STOP = 0x3FF000


def scan_walks(asm_path: Path) -> list[dict]:
    lines = asm_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    walks = []
    walk_re = re.compile(r"^\s*([0-9A-Fa-f]+)\s+[0-9a-f]+\s+(add\s+e[a-z]{2},\s+dword ptr \[e[a-z]{2} \+ 0x10\])")
    for i, l in enumerate(lines):
        m = walk_re.match(l)
        if not m:
            continue
        addr = m.group(1).upper()
        ctx = "\n".join(lines[max(0, i - 40):min(len(lines), i + 5)])
        hdr = next((lines[j] for j in range(i, max(0, i - 60), -1) if "; ====" in lines[j]), "")
        hdr = hdr.replace("; ==== ", "").strip()
        has_19 = "0x19]" in ctx
        has_46 = "0x46]" in ctx
        if has_19:
            if has_46:
                guard = "`+19` и `DAT[46]`"
            elif re.search(r"0x19\], 0[\s\S]{0,120}\b(jle|jg)\b", ctx):
                guard = "`+19 <= 0`"
            elif re.search(r"0x19\], 0[\s\S]{0,120}\b(je|jne)\b", ctx):
                guard = "`+19 == 0`"
            else:
                guard = "`+19`"
        else:
            guard = "**нет**"
        walks.append({
            "addr": addr,
            "insn": m.group(2).strip(),
            "guard": guard,
            "has_19": has_19,
            "func": hdr[:80],
        })
    return walks


def run_unicorn_pair(game_dir: Path, func_off: int, with_dead: bool, squad_bl: int = 1) -> int:
    _, _, objs = load_verified_exe(game_dir)
    le1, le2 = objs[0]["payload"], objs[1]["payload"]
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(DATA, 0x100000)
    uc.mem_map(CODE, 0x100000)
    uc.mem_map(0x300000, 0x100000)
    uc.mem_write(DATA, le2)
    uc.mem_write(CODE, le1)
    uc.mem_write(DATA + 0x06AA, struct.pack("<I", POOL))

    recs = []
    if with_dead:
        r0 = bytearray(0x40)
        r0[0] = 2; r0[3] = 0; r0[0x0E] = 0; r0[0x19] = 0x00  # dead stale record left by D1BA
        struct.pack_into("<I", r0, 0x10, 0x40)
        r0[0x14] = 0x00; r0[0x1B] = 1
        recs.append(r0)
    r1 = bytearray(0x40)
    r1[0] = 2; r1[3] = 0; r1[0x0E] = 0; r1[0x19] = 0x0A  # live record
    struct.pack_into("<I", r1, 0x10, 0x40)
    r1[0x14] = 0x00; r1[0x1B] = 2
    recs.append(r1)

    off = 0x100
    for r in recs:
        uc.mem_write(POOL + off, bytes(r))
        off += 0x40

    # Participant 0 table: +0x988 = chain start offset, +0x983 = chain end offset
    uc.mem_write(DATA + 0x0988, struct.pack("<I", 0x100))
    uc.mem_write(DATA + 0x0983, struct.pack("<I", off))
    uc.mem_write(STACK, struct.pack("<I", STOP))
    uc.reg_write(UC_X86_REG_ESP, STACK)
    uc.reg_write(UC_X86_REG_EAX, 0)          # participant 0
    uc.reg_write(UC_X86_REG_EBX, squad_bl)   # BL = squad id +1B
    uc.reg_write(UC_X86_REG_ECX, 0)
    uc.emu_start(CODE + func_off, STOP, count=50000)
    return uc.reg_read(UC_X86_REG_EAX)


def build_data(game_dir: Path) -> dict:
    walks = scan_walks(DISASM_LE1)
    probes = []
    for name, off, bl in [
        ("B9EB_count_chain", 0xB9EB, 1),
        ("BA2E_exists_chain", 0xBA2E, 1),
        ("B5D8_free_id_1b", 0xB5D8, 0),
        ("BA60_nearest_living_ctrl", 0xBA60, 1),
    ]:
        clean = run_unicorn_pair(game_dir, off, with_dead=False, squad_bl=bl)
        dead = run_unicorn_pair(game_dir, off, with_dead=True, squad_bl=bl)
        probes.append({"name": name, "addr": f"{off:X}", "without_dead_eax": clean, "with_dead_eax": dead, "differs": clean != dead})
    return {
        "source": "NORWIND.LE1.asm add reg, dword ptr [reg + 0x10] + Unicorn probes",
        "total_walks": len(walks),
        "without_hp_guard": sum(1 for w in walks if not w["has_19"]),
        "unicorn_probes": probes,
        "walks": walks,
    }


def render_doc(data: dict) -> str:
    lines = [
        "# Кто видит старую запись после `D1BA` (G113)",
        "",
        f"Инструмент: [`tools/dead_record_walks_audit.py`](../tools/dead_record_walks_audit.py) → [`tests/fixtures/dead-record-walks.json`](../tests/fixtures/dead-record-walks.json).",
        "",
        f"- Всего найдено обходов цепочки (`add r, [r + 0x10]`) в `NORWIND.LE1.asm`: **{data['total_walks']}**.",
        f"- Без проверки `+0x19` рядом со шагом цикла: **{data['without_hp_guard']}**.",
        "",
        "## 1. Контрольные пробы Unicorn (цепочка со старой записью `+19=0` vs без неё)",
        "",
        "| Функция | Адрес | Без мёртвой (`EAX`) | С мёртвой (`EAX`) | Различается? |",
        "| --- | --- | ---: | ---: | --- |",
    ]
    for p in data["unicorn_probes"]:
        lines.append(f"| `{p['name']}` | `{p['addr']}` | `{p['without_dead_eax']}` | `{p['with_dead_eax']}` | {'**да**' if p['differs'] else 'нет'} |")
    lines.extend([
        "",
        "## 2. Все обходы цепочки участника в `LE:1`",
        "",
        "| Адрес | Проверка `+19` | Инструкция | Функция / заголовок |",
        "| --- | --- | --- | --- |",
    ])
    for w in data["walks"]:
        lines.append(f"| `{w['addr']}` | {w['guard']} | `{w['insn']}` | {w['func']} |")
    lines.extend([
        "",
        "> Исполнением проверены четыре обхода из таблицы 1; остальные строки — чтение кода.",
        "",
        "## Что сделать Claude",
        "",
        "1. Основные переписи (`1E87A`, `D453`) проверяют `+19` и старую запись пропускают; особое внимание — обходам без проверки `+19` (`B5D8`, `B765`, `B942`, `B9EB`, `BA2E`, `202FB`, `2035A`, `206D5`, `20730`, `22435`): они считают и выбирают старую запись, пока она остаётся в цепочке (6 ходов после `D1BA`).",
        "2. В порте `SkirmishAi.AiChain` уже скрывает старую запись — при проверке точного совпадения `B5D8`/`B9EB`/`206D5` учитывать это отличие.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", type=Path, default=Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files")))
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        data = build_data(args.game)
        FIXTURE_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_doc(data), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} and {DOC_PATH} ({data['total_walks']} walks)")
        return 0
    if args.check:
        data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(data):
            print("ERROR: docs/dead-record-walks.md out of date", file=sys.stderr)
            return 1
        print(f"OK: dead-record-walks ({data['total_walks']} walks)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
