#!/usr/bin/env python3
"""G114: Detect unwritten effect slot bytes read before write across ARMY__00..05.WRK (00/FF/random fills)."""

from __future__ import annotations

import os
import argparse
import json
import struct
import sys
from pathlib import Path

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MODE_32, Uc, UcError
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBP,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDI,
    UC_X86_REG_EDX,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
    UC_X86_REG_GDTR,
)

ROOT = Path(__file__).resolve().parents[1]
EFF_JSON = ROOT / "data" / "original_effect_types.json"
GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/opt/game/install/Program_Executable_Files"))
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "effect-stale-bytes.json"
DOC_PATH = ROOT / "docs" / "effect-stale-bytes.md"

WRITTEN_BY_9727 = {0x00, 0x01, 0x05, 0x07, 0x08, 0x09, 0x0A, 0x0C, 0x0D, 0x0E, 0x0F, 0x11}
STALE_CANDIDATES = sorted(set(range(0x22)) - WRITTEN_BY_9727)

CODE = 0x100000
FS_BASE = 0x180000
STUB_BASE = 0x190000
SLOT = 0x200000
GDT = 0x3E0000
STOP = 0x3FF000


def run_effect_probe(wrk: bytes, wrk_off: int, ah: int, fill_mode: str) -> dict:
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(0x000000, 0x10000)
    uc.mem_map(CODE, 0x10000)
    uc.mem_map(FS_BASE, 0x1000)
    uc.mem_map(STUB_BASE, 0x10000)
    uc.mem_map(SLOT, 0x1000)
    uc.mem_map(GDT, 0x1000)
    uc.mem_map(0x3F0000, 0x10000)

    desc_fs = struct.pack("<HHBBBB", 0xFFFF, FS_BASE & 0xFFFF, (FS_BASE >> 16) & 0xFF, 0x93, 0x40, (FS_BASE >> 24) & 0xFF)
    uc.mem_write(GDT + 8, desc_fs)
    uc.reg_write(UC_X86_REG_GDTR, (0, GDT, 0xFF, 0))
    fs_tbl = bytearray(0x200)
    for off in range(1, 0x1FC, 4):
        uc.mem_write(STUB_BASE + off * 4, b"\xC3")
        struct.pack_into("<I", fs_tbl, off, STUB_BASE + off * 4)
    uc.mem_write(FS_BASE, bytes(fs_tbl))
    uc.mem_write(GDT + 0x800, b"\x8E\xE0\x90")
    uc.reg_write(UC_X86_REG_EAX, 0x08)
    uc.emu_start(GDT + 0x800, GDT + 0x802, count=2)

    uc.mem_write(CODE, wrk[:0x10000])

    # Build initial 0x22-byte slot
    if fill_mode == "00":
        slot = bytearray(0x22)
    elif fill_mode == "ff":
        slot = bytearray([0xFF] * 0x22)
    else:
        slot = bytearray(((i * 73 + 0x35) & 0xFF) for i in range(0x22))
    # Always write fields owned by 9727 cleanly
    slot[0x00] = 1
    slot[0x01] = 0
    slot[0x05] = 0
    struct.pack_into("<I", slot, 0x07, 320)
    struct.pack_into("<I", slot, 0x0C, 320)
    slot[0x11] = 0
    uc.mem_write(SLOT, bytes(slot))

    written_bytes: set[int] = set()
    stale_reads: list[tuple[int, str]] = []
    fs_calls: list[str] = []

    def on_read(_uc, _acc, addr, size, _val, _):
        base = addr - SLOT
        if 0 <= base < 0x22:
            eip = _uc.reg_read(UC_X86_REG_EIP) - CODE
            for k in range(size):
                off = base + k
                if off < 0x22 and off in STALE_CANDIDATES and off not in written_bytes:
                    stale_reads.append((off, f"{eip:X}"))

    def on_write(_uc, _acc, addr, size, _val, _):
        base = addr - SLOT
        if 0 <= base < 0x22:
            for k in range(size):
                off = base + k
                if off < 0x22:
                    written_bytes.add(off)

    def on_stub(_uc, addr, _size, _):
        fs_calls.append(f"FS:{(addr - STUB_BASE) // 4:02X}")

    hr = uc.hook_add(UC_HOOK_MEM_READ, on_read, begin=SLOT, end=SLOT + 0x22)
    hw = uc.hook_add(UC_HOOK_MEM_WRITE, on_write, begin=SLOT, end=SLOT + 0x22)
    hc = uc.hook_add(UC_HOOK_CODE, on_stub, begin=STUB_BASE, end=STUB_BASE + 0x1000)

    uc.mem_write(0x8000, struct.pack("<I", STOP))
    uc.reg_write(UC_X86_REG_ESP, 0x8000)
    uc.reg_write(UC_X86_REG_ESI, SLOT)
    uc.reg_write(UC_X86_REG_EDI, SLOT)
    uc.reg_write(UC_X86_REG_EBP, SLOT)
    uc.reg_write(UC_X86_REG_EAX, ah << 8)
    uc.reg_write(UC_X86_REG_EBX, 0)
    uc.reg_write(UC_X86_REG_ECX, 0)
    uc.reg_write(UC_X86_REG_EDX, 0)

    err = None
    try:
        uc.emu_start(CODE + wrk_off, STOP, count=1000)
    except UcError as exc:
        err = f"{type(exc).__name__}:{exc}"
    finally:
        uc.hook_del(hr)
        uc.hook_del(hw)
        uc.hook_del(hc)

    out = bytes(uc.mem_read(SLOT, 0x22))
    out_written = {f"+{i:02X}": f"{out[i]:02x}" for i in range(0x22) if out[i] != slot[i]}
    return {
        "stale_reads": sorted(set((f"+{o:02X}", e) for o, e in stale_reads)),
        "fs_calls": sorted(set(fs_calls)),
        "out_diff": out_written,
        "error": err,
    }


def build_fixture(game_dir: Path) -> dict:
    eff = json.loads(EFF_JSON.read_text(encoding="utf-8"))
    wrk_cache = {str(i): (game_dir / f"ARMY__0{i}.WRK").read_bytes() for i in range(6)}

    # Pick >= 24 real non-zero effect types across all 6 armies
    picked = []
    for a in ("0", "1", "2", "3", "4", "5"):
        cnt = 0
        for idx, entry in enumerate(eff["armies"][a]):
            wrk_off = entry[2]
            if wrk_off == 0 or wrk_off >= len(wrk_cache[a]):
                continue
            picked.append((a, idx, wrk_off))
            cnt += 1
            if (a in ("0", "1", "2") and cnt >= 8) or (a == "3" and cnt >= 6):
                break

    results = []
    for a, idx, off in picked:
        runs = {}
        for ah in (0, 1):
            for mode in ("00", "ff", "rand"):
                runs[f"ah{ah}_{mode}"] = run_effect_probe(wrk_cache[a], off, ah, mode)
        stale_all = sorted({
            (b, e)
            for r in runs.values()
            for b, e in r["stale_reads"]
        })
        differs_on_fill = (
            runs["ah0_00"]["fs_calls"] != runs["ah0_ff"]["fs_calls"]
            or runs["ah0_00"]["fs_calls"] != runs["ah0_rand"]["fs_calls"]
            or runs["ah1_00"]["fs_calls"] != runs["ah1_ff"]["fs_calls"]
            or runs["ah1_00"]["fs_calls"] != runs["ah1_rand"]["fs_calls"]
            or len(runs["ah0_00"]["out_diff"]) != len(runs["ah0_ff"]["out_diff"])
            or len(runs["ah1_00"]["out_diff"]) != len(runs["ah1_ff"]["out_diff"])
        )
        results.append({
            "army": int(a),
            "type_index": idx,
            "wrk_off": f"{off:04X}",
            "stale_bytes_read": [{"byte": b, "eip": e} for b, e in stale_all],
            "differs_on_fill": differs_on_fill,
            "runs": runs,
        })
    return {
        "source": "data/original_effect_types.json + ARMY__00..05.WRK Unicorn read-before-write audit (00/FF/rand)",
        "checked_types": len(results),
        "types_reading_stale": sum(1 for r in results if r["stale_bytes_read"]),
        "types_behavior_differs": sum(1 for r in results if r["differs_on_fill"]),
        "results": results,
    }


def render_doc(fx: dict) -> str:
    lines = [
        "# Байты эффекта, которых скрипт не пишет (G114)",
        "",
        "Оракул Unicorn (`UC_HOOK_MEM_READ` / `UC_HOOK_MEM_WRITE`): [`tools/effect_stale_bytes_audit.py`](../tools/effect_stale_bytes_audit.py) → [`tests/fixtures/effect-stale-bytes.json`](../tests/fixtures/effect-stale-bytes.json).",
        "",
        "- `LE:1 9727` (`12544..`) пишет только `+0, +1, +5, +7..+A, +C..+F, +11` (остальные байты `0x22`-байтового слота — `+2, +3, +4, +6, +B, +10, +12..+21` — наследуются от прежнего эффекта).",
        f"- Проверено типов эффектов (`ARMY__00..05.WRK`, `AH=0` и `AH=1` на слотах `00` / `FF` / `rand`): **{fx['checked_types']}**.",
        f"- Типов, читающих неписаные байты раньше записи: **{fx['types_reading_stale']}**.",
        f"- Типов, чьи вызовы `FS` / число изменённых байт меняются от старого содержимого: **{fx['types_behavior_differs']}**.",
        "",
        "| Армия:тип | Вход `WRK` | Неписаные байты (`байт@EIP`) | Меняется от `00/FF/rand`? | Ошибка (`ah0_00`) |",
        "| --- | --- | --- | --- | --- |",
    ]
    for r in fx["results"]:
        sb = ", ".join(f"`{x['byte']}@{x['eip']}`" for x in r["stale_bytes_read"][:8])
        if len(r["stale_bytes_read"]) > 8:
            sb += " …"
        if not sb:
            sb = "нет"
        err = r["runs"]["ah0_00"]["error"] or "нет"
        lines.append(f"| `ARMY__0{r['army']}:{r['type_index']}` | `{r['wrk_off']}` | {sb} | {'**да**' if r['differs_on_fill'] else 'нет'} | {err} |")
    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "1. Особое внимание типам со столбцом **«да»** и чтениям байтов `+02`, `+03`, `+04`, `+06`, `+12..+21` — там старые байты слота `0x22` влияют не только на кадр, но и на ветвление (`FS`-вызовы, длительность или завершение эффекта).",
        "2. Порт, заполняя свободный слот `FFh` или `00`, может расходиться с оригиналом на повторно используемых слотах (см. `G117` / `campaign-soak.md`).",
        "",
    ])
    g140_json = ROOT / "tests" / "fixtures" / "effect-pool-real.json"
    if g140_json.is_file():
        import effect_pool_real_audit as g140  # noqa: E402
        return "\n".join(lines) + g140.render_g140_section(json.loads(g140_json.read_text(encoding="utf-8")))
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
        print(f"Wrote {FIXTURE_PATH} ({fx['checked_types']} types, {fx['types_reading_stale']} reading stale, {fx['types_behavior_differs']} differing)")
        return 0
    if args.check:
        fx = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        assert fx["checked_types"] >= 20
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(fx):
            print("ERROR: docs/effect-stale-bytes.md out of date", file=sys.stderr)
            return 1
        print(f"OK: effect-stale-bytes ({fx['checked_types']} types)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
