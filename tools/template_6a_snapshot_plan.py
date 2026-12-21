#!/usr/bin/env python3
"""G41: Static + Unicorn analysis of LE:1 0x3396..0x36A1 (army DAT base [0x6CE + slot*0x56])
and exact `reference_run.py` snapshot / peek plan for 6Ah order bytes +6/+7.

Proves in unpatched Unicorn (LE:1 0x3396..0x36A1 with real GAME.EPI and ARMY__00..05 files):
  - All 5 army DAT linear bases [0x6CE + k*0x56] are loaded ONCE at campaign start into a SINGLE
    DPMI 0x0501 block whose linear base B is stored in DS:[0x6A2] (and DS:[0x3E87]).
  - Every army's offset relative to B is 100% deterministic from GAME.EPI + file sizes + 1-byte
    sound flag DS:[0x9090] (0 = no .FX loaded, 1 = .FX loaded).
  - Consequently, for 6Ah +6/+7 (DX = low16(DAT_base[army] + 0xAB * tmpl) from 22E46 -> 68A0),
    if B is 4 KiB page-aligned (standard DPMI 0x0501), +6 (DL) and low 4 bits of +7 (DH) are
    already known statically, and ONE short `reference_run.py peek` / `snapshot` after
    `reference_run.py mission` captures B, [0x9090], and all 5 [0x6CE + k*0x56] dwords at once.

Usage:
    python3 tools/template_6a_snapshot_plan.py --game "$NORTHWIND_GAME" --write
    python3 tools/template_6a_snapshot_plan.py --game "$NORTHWIND_GAME" --check
    python3 tools/template_6a_snapshot_plan.py --from-snapshot /tmp/mission1.snap
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path
from typing import Any

from unicorn import UC_HOOK_CODE, UC_HOOK_INTR
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDI,
    UC_X86_REG_EDX,
    UC_X86_REG_EFLAGS,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects  # noqa: E402
from verify_campaign_marks import BASE, STOP, machine  # noqa: E402

DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "template-6a-snapshot-plan.json"
DOC_PATH = ROOT / "docs" / "template-6a-snapshot-plan.md"

DS_LINEAR = 0x17F000  # tools/reference_run.py DS_LINEAR
STACK_TOP = 0x80000
DPMI_TEST_BASE_1 = 0x01000000
DPMI_TEST_BASE_2 = 0x02345000

CS_ANCHORS: list[tuple[str, str, str]] = [
    ("scripts/SkirmishAi.cs", "ResearchAddresses(0x70000000u + ...)", r"new ResearchAddresses\(0x70000000u"),
    ("scripts/OriginalAiRules.cs", "ResearchAddresses", r"record struct ResearchAddresses"),
    ("tools/reference_run.py", "DS_LINEAR = 0x17F000", r"DS_LINEAR\s*=\s*0x17F000"),
    ("tools/reference_run.py", "snapshot", r"'snapshot'"),
]


def _resolve_dos_file(game: Path, raw_name: str) -> Path:
    """Resolve DOS 8.3 filename with spaces (e.g. 'game    .epi', 'army__00.fx ') inside game dir."""
    parts = raw_name.split(".")
    if len(parts) == 2:
        norm = f"{parts[0].strip()}.{parts[1].strip()}"
    else:
        norm = raw_name.strip()
    target = norm.lower()
    for p in game.iterdir():
        if p.name.lower() == target:
            return p
    raise FileNotFoundError(f"DOS file {raw_name!r} (normalized {norm!r}) not found in {game}")


def run_loader_3396_unicorn(game: Path, *, sound_flag: int, dpmi_base: int) -> dict[str, Any]:
    """Execute unpatched LE:1 0x3396..0x36A1 in Unicorn with real GAME.EPI and ARMY__0x.* files."""
    exe_raw = (game / "NORWIND.EXE").read_bytes()
    _, objs = read_le_objects(exe_raw, INNER_MZ)
    le2 = objs[1]["payload"]

    cpu = machine(game)
    # Map DPMI heap region [dpmi_base .. dpmi_base + 16 MiB)
    heap_size = 0x01000000
    cpu.mem_map(dpmi_base, heap_size)

    # Seed filename templates from real LE:2 at DS:0x180..0x200
    cpu.mem_write(0x180, le2[0x180:0x200])
    cpu.mem_write(0x9090, bytes([sound_flag & 1]))

    open_handles: dict[int, tuple[bytes, int, str]] = {}
    next_handle = 10
    dpmi_allocs: list[dict[str, Any]] = []

    def set_cf(uc: Any, carry: bool) -> None:
        ef = uc.reg_read(UC_X86_REG_EFLAGS)
        uc.reg_write(UC_X86_REG_EFLAGS, (ef | 1) if carry else (ef & ~1))

    def on_intr(uc: Any, intno: int, _ud: Any) -> None:
        nonlocal next_handle
        eax = uc.reg_read(UC_X86_REG_EAX)
        ah = (eax >> 8) & 0xFF
        ax = eax & 0xFFFF

        if intno == 0x21:
            if ah == 0x3D:  # Open file (DS:EDX = ASCIZ)
                edx = uc.reg_read(UC_X86_REG_EDX)
                raw = bytes(uc.mem_read(edx, 32)).split(b"\x00")[0].decode("ascii")
                path = _resolve_dos_file(game, raw)
                data = path.read_bytes()
                h = next_handle
                next_handle += 1
                open_handles[h] = (data, 0, path.name)
                uc.reg_write(UC_X86_REG_EAX, h)
                set_cf(uc, False)
                return
            if ah == 0x3F:  # Read file (BX=handle, ECX=count, DS:EDX=buf)
                h = uc.reg_read(UC_X86_REG_EBX) & 0xFFFF
                cnt = uc.reg_read(UC_X86_REG_ECX)
                dst = uc.reg_read(UC_X86_REG_EDX)
                data, pos, name = open_handles[h]
                chunk = data[pos : pos + cnt]
                if chunk:
                    uc.mem_write(dst, chunk)
                open_handles[h] = (data, pos + len(chunk), name)
                uc.reg_write(UC_X86_REG_EAX, len(chunk))
                set_cf(uc, False)
                return
            if ah == 0x3E:  # Close file
                h = uc.reg_read(UC_X86_REG_EBX) & 0xFFFF
                open_handles.pop(h, None)
                set_cf(uc, False)
                return
            if ah == 0x42:  # Seek (AL=origin, BX=handle, CX:DX=offset)
                h = uc.reg_read(UC_X86_REG_EBX) & 0xFFFF
                al = eax & 0xFF
                off = ((uc.reg_read(UC_X86_REG_ECX) & 0xFFFF) << 16) | (uc.reg_read(UC_X86_REG_EDX) & 0xFFFF)
                data, pos, name = open_handles[h]
                if al == 0:
                    new_pos = off
                elif al == 1:
                    new_pos = pos + off
                elif al == 2:
                    new_pos = len(data) + off
                else:
                    raise ValueError(f"Unsupported seek origin {al}")
                open_handles[h] = (data, new_pos, name)
                uc.reg_write(UC_X86_REG_EDX, (new_pos >> 16) & 0xFFFF)
                uc.reg_write(UC_X86_REG_EAX, new_pos & 0xFFFF)
                set_cf(uc, False)
                return
            raise RuntimeError(f"Unexpected INT 21h AH=0x{ah:02X}")

        if intno == 0x31 and ax == 0x0501:
            req_size = ((uc.reg_read(UC_X86_REG_EBX) & 0xFFFF) << 16) | (uc.reg_read(UC_X86_REG_ECX) & 0xFFFF)
            if req_size > heap_size:
                raise RuntimeError(f"DPMI alloc 0x{req_size:X} exceeds mapped heap 0x{heap_size:X}")
            dpmi_allocs.append({"size": req_size, "base": dpmi_base})
            uc.reg_write(UC_X86_REG_EBX, (dpmi_base >> 16) & 0xFFFF)
            uc.reg_write(UC_X86_REG_ECX, dpmi_base & 0xFFFF)
            uc.reg_write(UC_X86_REG_ESI, 0x1111)
            uc.reg_write(UC_X86_REG_EDI, 0x2222)
            set_cf(uc, False)
            return

        raise RuntimeError(f"Unexpected INT 0x{intno:02X} AX=0x{ax:04X}")

    # Skip sound post-processor 0x14CD7 (only converts PCM samples in-place inside .FX buffer, does not alter pointers)
    def on_code(uc: Any, address: int, _size: int, _ud: Any) -> None:
        if address == BASE + 0x14CD7:
            esp = uc.reg_read(UC_X86_REG_ESP)
            ret = struct.unpack("<I", bytes(uc.mem_read(esp, 4)))[0]
            uc.reg_write(UC_X86_REG_ESP, esp + 4)
            uc.reg_write(UC_X86_REG_EIP, ret)

    cpu.hook_add(UC_HOOK_INTR, on_intr)
    cpu.hook_add(UC_HOOK_CODE, on_code)

    cpu.mem_write(STACK_TOP, struct.pack("<I", STOP))
    cpu.reg_write(UC_X86_REG_ESP, STACK_TOP)
    cpu.emu_start(BASE + 0x3396, STOP, count=2_000_000)
    if cpu.reg_read(UC_X86_REG_EIP) != STOP:
        raise RuntimeError(f"0x3396 did not return (stopped at 0x{cpu.reg_read(UC_X86_REG_EIP):X})")
    if cpu.reg_read(UC_X86_REG_EFLAGS) & 1:
        raise RuntimeError(f"0x3396 returned with CF=1, EAX=0x{cpu.reg_read(UC_X86_REG_EAX):X}")

    n_regions = bytes(cpu.mem_read(0x6C9, 1))[0]
    n_armies = bytes(cpu.mem_read(0x1CC9, 1))[0]
    stored_6a2 = struct.unpack("<I", bytes(cpu.mem_read(0x6A2, 4)))[0]
    stored_3e87 = struct.unpack("<I", bytes(cpu.mem_read(0x3E87, 4)))[0]
    assert stored_6a2 == dpmi_base and stored_3e87 == dpmi_base

    slots: list[dict[str, Any]] = []
    for k in range(n_armies):
        ent = bytes(cpu.mem_read(0x6CA + k * 0x56, 0x56))
        spr_ptr = struct.unpack_from("<I", ent, 0x00)[0]
        dat_ptr = struct.unpack_from("<I", ent, 0x04)[0]
        army_num = ent[0x08]
        wrk_ptr = struct.unpack_from("<I", ent, 0x09)[0]
        eff_ptr = struct.unpack_from("<I", ent, 0x0D)[0]
        fx_ptr = struct.unpack_from("<I", ent, 0x11)[0]
        tpl_cnt = ent[0x55]
        dat_rel = dat_ptr - dpmi_base
        slots.append({
            "slot": k,
            "army_num": army_num,
            "army_file": f"ARMY__{army_num:02d}.DAT",
            "ds_entry_offset": f"0x{0x6CA + k * 0x56:03X}",
            "ds_dat_ptr_offset": f"0x{0x6CE + k * 0x56:03X}",
            "snapshot_linear_dat_ptr": f"0x{DS_LINEAR + 0x6CE + k * 0x56:06X}",
            "template_count": tpl_cnt,
            "dat_rel_from_6a2": dat_rel,
            "dat_rel_hex": f"0x{dat_rel:07X}",
            "dat_low16_delta_hex": f"0x{dat_rel & 0xFFFF:04X}",
            "dat_low12_delta_hex": f"0x{dat_rel & 0x0FFF:03X}",
            "wrk_rel_from_6a2": wrk_ptr - dpmi_base,
            "eff_rel_from_6a2": eff_ptr - dpmi_base,
            "spr_rel_from_6a2": spr_ptr - dpmi_base,
            "fx_rel_from_6a2": (fx_ptr - dpmi_base) if sound_flag else None,
        })

    # Verify lab template ARMY__02:12 (0x818) DX = low16(dat_ptr + 12 * 0xAB)
    a2 = next(s for s in slots if s["army_num"] == 2)
    lab_rel = a2["dat_rel_from_6a2"] + 12 * 0xAB
    return {
        "sound_flag_9090": sound_flag,
        "dpmi_base_tested": f"0x{dpmi_base:08X}",
        "dpmi_alloc_count": len(dpmi_allocs),
        "dpmi_total_bytes": dpmi_allocs[0]["size"],
        "dpmi_total_hex": f"0x{dpmi_allocs[0]['size']:X}",
        "n_regions_6c9": n_regions,
        "region_save_prefix_bytes": n_regions * 0x841,
        "n_armies_1cc9": n_armies,
        "slots": slots,
        "army02_lab12_example": {
            "army": 2,
            "template_index": 12,
            "rel_from_6a2": lab_rel,
            "rel_hex": f"0x{lab_rel:07X}",
            "low16_if_4k_aligned_B_zero_nibble": f"0x{lab_rel & 0xFFFF:04X}",
            "byte_plus6_dl_if_4k_aligned": f"0x{lab_rel & 0xFF:02X}",
            "byte_plus7_dh_low4_if_4k_aligned": f"0x{(lab_rel >> 8) & 0x0F:X}",
        },
    }


def build_plan(game: Path, root: Path = ROOT) -> dict[str, Any]:
    exe_sha = hashlib.sha256((game / "NORWIND.EXE").read_bytes()).hexdigest()
    if exe_sha != EXE_SHA256:
        raise ValueError(f"Unexpected NORWIND.EXE sha256: {exe_sha}")
    epi_sha = hashlib.sha256((game / "GAME.EPI").read_bytes()).hexdigest()

    snd0_b1 = run_loader_3396_unicorn(game, sound_flag=0, dpmi_base=DPMI_TEST_BASE_1)
    snd0_b2 = run_loader_3396_unicorn(game, sound_flag=0, dpmi_base=DPMI_TEST_BASE_2)
    snd1_b1 = run_loader_3396_unicorn(game, sound_flag=1, dpmi_base=DPMI_TEST_BASE_1)
    snd1_b2 = run_loader_3396_unicorn(game, sound_flag=1, dpmi_base=DPMI_TEST_BASE_2)

    # Prove relative offsets from [0x6A2] are 100% invariant to DPMI base B!
    rel_inv_0 = [s["dat_rel_from_6a2"] for s in snd0_b1["slots"]] == [s["dat_rel_from_6a2"] for s in snd0_b2["slots"]]
    rel_inv_1 = [s["dat_rel_from_6a2"] for s in snd1_b1["slots"]] == [s["dat_rel_from_6a2"] for s in snd1_b2["slots"]]
    if not (rel_inv_0 and rel_inv_1):
        raise AssertionError("Relative DAT offsets depended on DPMI base B!")

    anchors = []
    for rel_file, sym, rx in CS_ANCHORS:
        txt = (root / rel_file).read_text(encoding="utf-8")
        anchors.append({"file": rel_file, "symbol": sym, "resolved": bool(re.search(rx, txt))})

    return {
        "format_version": 1,
        "task": "G41",
        "source_exe_sha256": exe_sha,
        "source_game_epi_sha256": epi_sha,
        "summary": {
            "loader_le1_range": "0x3396..0x36A1",
            "dpmi_alloc_le1_addr": "0x34D4",
            "dat_ptr_write_le1_addr": "0x3599",
            "template_lookup_le1_addr": "0x68A0",
            "order_6a_writer_le1_addr": "0x23C7B (22E46 -> 68A0 -> 1EB5C)",
            "dpmi_base_ds_offset": "0x6A2",
            "sound_flag_ds_offset": "0x9090",
            "army_table_ds_offset": "0x6CA",
            "ds_linear": f"0x{DS_LINEAR:06X}",
            "relative_offsets_invariant_to_dpmi_base": rel_inv_0 and rel_inv_1,
            "derivable_without_snapshot": False,
            "reason_snapshot_needed": "Абсолютный адрес B = DS:[0x6A2] выделяется один раз через DPMI INT 31h AX=0501h (0x34D4) из кучи DOS/4GW, а выбор раскладки sound=0/1 зависит от DS:[0x9090]. Относительные смещения всех 5 армий от B полностью выведены статически и доказаны в Unicorn; для точного (+6/+7) нужен один короткий peek/снимок B и [0x9090].",
            "all_anchors_resolved": all(a["resolved"] for a in anchors),
        },
        "anchors": anchors,
        "unicorn_sound0": snd0_b1,
        "unicorn_sound1": snd1_b1,
    }


def inspect_snapshot(snap_path: Path, plan: dict[str, Any]) -> dict[str, Any]:
    """Read DS:[0x9090], DS:[0x6A2], and all 5 DS:[0x6CE + k*0x56] from a reference_run.py snapshot."""
    with snap_path.open("rb") as f:
        def rd(linear: int, n: int) -> bytes:
            f.seek(linear)
            return f.read(n)

        snd = rd(DS_LINEAR + 0x9090, 1)[0]
        base_6a2 = struct.unpack("<I", rd(DS_LINEAR + 0x6A2, 4))[0]
        expected = plan["unicorn_sound1"] if snd else plan["unicorn_sound0"]
        results = []
        all_match = True
        for sl in expected["slots"]:
            off = int(sl["ds_dat_ptr_offset"], 16)
            actual_ptr = struct.unpack("<I", rd(DS_LINEAR + off, 4))[0]
            expected_ptr = base_6a2 + sl["dat_rel_from_6a2"]
            ok = actual_ptr == expected_ptr
            if not ok:
                all_match = False
            results.append({
                "slot": sl["slot"],
                "army": sl["army_num"],
                "actual_hex": f"0x{actual_ptr:08X}",
                "expected_hex": f"0x{expected_ptr:08X}",
                "matches_formula": ok,
            })
        return {
            "snapshot": str(snap_path),
            "sound_flag_9090": snd,
            "base_6a2_hex": f"0x{base_6a2:08X}",
            "base_is_4k_aligned": (base_6a2 & 0xFFF) == 0,
            "all_5_armies_match_formula": all_match,
            "armies": results,
        }


def render_markdown(plan: dict[str, Any]) -> str:
    s = plan["summary"]
    u0 = plan["unicorn_sound0"]
    u1 = plan["unicorn_sound1"]
    lines: list[str] = [
        "# G41. Адрес шаблона `6Ah` `+6/+7`: статический разбор `0x3396` и план снимка",
        "",
        "Инструмент: [`tools/template_6a_snapshot_plan.py`](../tools/template_6a_snapshot_plan.py), "
        "фикстура (непатченный Unicorn `LE:1 0x3396..0x36A1`): [`tests/fixtures/template-6a-snapshot-plan.json`](../tests/fixtures/template-6a-snapshot-plan.json), "
        "тест: [`tests/test_template_6a_snapshot_plan.py`](../tests/test_template_6a_snapshot_plan.py).",
        "",
        "## 1. Главный вывод",
        "",
        "- **Откуда берутся байты `+6/+7` приказа `6Ah` (G26 / G34):** в `LE:1 0x23C7B` процедура `22E46` выбирает открытый шаблон `(army, tmpl)` и вызывает **`68A0`** → `EDI = DS:[0x6CE + army*0x56] + 0xAB * tmpl`, переносит в `EDX` (`22E97`), а `1EB5C` записывает младшее слово **`DX`** в **`+6/+7`** записи `+34F` (`+6 = DL`, `+7 = DH`).",
        "- **Кто пишет `DS:[0x6CE + slot*0x56]` при загрузке:** процедура **`LE:1 0x3396..0x36A1`** (загрузчик эпизода `GAME.EPI`, вызывается **один раз** при старте кампании и остаётся неизменной для всех 12 миссий!).",
        f"- **Точная раскладка доказана в Unicorn (`relative_offsets_invariant_to_dpmi_base = {s['relative_offsets_invariant_to_dpmi_base']}`):**",
        f"  1. `0x3396` читает `GAME.EPI` (`w=4, h=3` → `12` регионов в `[0x6C9]`, `5` армий `[0, 1, 2, 3, 5]` в `[0x1CC9]` / `[0x1E2B + 12]`).",
        f"  2. `0x34D4` делает **один** вызов `INT 31h, AX = 0501h` (DPMI Allocate Memory Block) на весь блок армий (`{u0['dpmi_total_bytes']}` B = `{u0['dpmi_total_hex']}` при `[0x9090]=0`; `{u1['dpmi_total_bytes']}` B = `{u1['dpmi_total_hex']}` при `[0x9090]=1`) и сохраняет линейную базу **`B`** в **`DS:[0x6A2]`** (и `DS:[0x3E87]`).",
        "  3. В начале блока лежат `12 × 0x841 = 0x630C` байт буферов регионов (`0x3506`), затем последовательно для каждой армии `k = 0..4`: `ARMY__xx.DAT` (`[0x6CE + k*0x56] = cursor + 2`, пропуск 2-байтового заголовка!), `WRK`, `16 × TRE` (по копии дерева на каждый из 16 слотов), `SPR` и (только при `DS:[0x9090] != 0`) `FX`.",
        "- **Можно ли вывести абсолютное `+6/+7` полностью без снимка?** **Нет (наполовину да):** все относительные смещения `DAT_base[k] - B` выведены и доказаны в Unicorn, а при стандартном 4-КиБ выравнивании DPMI `0501h` (`B & 0x0FFF == 0`) младший байт **`+6` (`DL`)** и младшая тетрада **`+7` (`DH & 0x0F`)** уже известны! Но абсолютная база `B = DS:[0x6A2]` (её старшая тетрада `(B >> 12) & 0x0F` для `+7`) и флаг звука `DS:[0x9090]` определяются кучей DOS/4GW и настройкой Sound Blaster в DOSBox-X — поэтому нужен **один** короткий запуск `reference_run.py`.",
        "",
        "## 2. Таблица относительных смещений `DS:[0x6CE + slot*0x56]` от базы `B = DS:[0x6A2]` (Unicorn `0x3396`)",
        "",
        "### 2.1. Без звука (`DS:[0x9090] = 0`, блок `0xAEB0FE` B)",
        "",
        "| Слот `k` | Армия | `DS` смещение | Линейный адрес в снимке (`DS=0x17F000`) | Шаблонов | `DAT_base - B` | `low16` дельта | `low12` дельта |",
        "|---:|---|---|---|---:|---|---|---|",
    ]
    for sl in u0["slots"]:
        lines.append(
            f"| {sl['slot']} | `{sl['army_file']}` | `{sl['ds_dat_ptr_offset']}` | `{sl['snapshot_linear_dat_ptr']}` | "
            f"{sl['template_count']} | `+{sl['dat_rel_hex']}` | `{sl['dat_low16_delta_hex']}` | `{sl['dat_low12_delta_hex']}` |"
        )

    lines += [
        "",
        "### 2.2. Со звуком (`DS:[0x9090] = 1`, блок `0xE0A90C` B, загружены `ARMY__xx.FX`)",
        "",
        "| Слот `k` | Армия | `DS` смещение | Линейный адрес в снимке (`DS=0x17F000`) | Шаблонов | `DAT_base - B` | `low16` дельта | `low12` дельта |",
        "|---:|---|---|---|---:|---|---|---|",
    ]
    for sl in u1["slots"]:
        lines.append(
            f"| {sl['slot']} | `{sl['army_file']}` | `{sl['ds_dat_ptr_offset']}` | `{sl['snapshot_linear_dat_ptr']}` | "
            f"{sl['template_count']} | `+{sl['dat_rel_hex']}` | `{sl['dat_low16_delta_hex']}` | `{sl['dat_low12_delta_hex']}` |"
        )

    ex0, ex1 = u0["army02_lab12_example"], u1["army02_lab12_example"]
    lines += [
        "",
        "### 2.3. Пример для Лаборатории `ARMY__02:12` (`23C7B`, `DAT[+40] = 0x818`)",
        "",
        f"- Формула: `DX = (B + rel(ARMY__02) + 12 * 0xAB) & 0xFFFF` (`12 * 0xAB = 0x804`).",
        f"- При `[0x9090] = 0`: `rel = {ex0['rel_hex']}` → если `B & 0xFFF == 0`, то **`+6` (`DL`) = `{ex0['byte_plus6_dl_if_4k_aligned']}`**, младшая тетрада `+7` (`DH & 0xF`) = `{ex0['byte_plus7_dh_low4_if_4k_aligned']}` (`DX = ((B & 0xF000) + {ex0['low16_if_4k_aligned_B_zero_nibble']}) & 0xFFFF`).",
        f"- При `[0x9090] = 1`: `rel = {ex1['rel_hex']}` → если `B & 0xFFF == 0`, то **`+6` (`DL`) = `{ex1['byte_plus6_dl_if_4k_aligned']}`**, младшая тетрада `+7` (`DH & 0xF`) = `{ex1['byte_plus7_dh_low4_if_4k_aligned']}` (`DX = ((B & 0xF000) + {ex1['low16_if_4k_aligned_B_zero_nibble']}) & 0xFFFF`).",
        "",
        "## 3. Точный план одного короткого снимка `reference_run.py`",
        "",
        "**Момент снятия:** сразу после завершения `reference_run.py mission` (когда `DS:[0x6AA] != 0` — миссия 1 загружена, игра стоит на 0-м кадре). `0x3396` к этому моменту уже отработал, и адреса `DS:[0x6CE + k*0x56]` больше не меняются до конца кампании.",
        "",
        "```sh",
        "# 1. Запуск DOSBox-X и выход на миссию 1 (~2 мин, один раз):",
        "python3 tools/reference_run.py start --conf /opt/game/run1/dosbox.conf --display :77",
        "python3 tools/reference_run.py mission --display :77",
        "",
        "# 2a. Быстрое чтение нужных адресов напрямую из DS (без 72 МБ файла):",
        "python3 tools/reference_run.py peek 0x9090 1       # флаг звука (00 или 01)",
        "python3 tools/reference_run.py peek 0x6a2 4        # линейная база DPMI-блока B (u32 LE)",
        "python3 tools/reference_run.py peek 0x6ce 4        # ARMY__00.DAT + 2",
        "python3 tools/reference_run.py peek 0x724 4        # ARMY__01.DAT + 2 (орда)",
        "python3 tools/reference_run.py peek 0x77a 4        # ARMY__02.DAT + 2 (княжество — 23C7B Лаборатория)",
        "python3 tools/reference_run.py peek 0x7d0 4        # ARMY__03.DAT + 2",
        "python3 tools/reference_run.py peek 0x826 4        # ARMY__05.DAT + 2",
        "",
        "# 2b. Либо полный снимок 72 МБ и автоматическая сверка с формулой G41:",
        "python3 tools/reference_run.py snapshot --out /tmp/mission1.snap",
        "python3 tools/template_6a_snapshot_plan.py --from-snapshot /tmp/mission1.snap",
        "",
        "# 3. Остановка DOSBox-X:",
        "python3 tools/reference_run.py stop",
        "```",
        "",
        "### Какие адреса читать в файле `/tmp/mission1.snap` (`DS_LINEAR = 0x17F000`)",
        "",
        "| Поле | Смещение `DS` | Линейный адрес в снимке | Размер | Назначение |",
        "|---|---|---|---:|---|",
        "| Флаг звука | `0x9090` | `0x188090` | 1 B | `0` = без `.FX`, `1` = с `.FX` |",
        "| База блока армий `B` | `0x6A2` | `0x17F6A2` | 4 B | Линейный адрес из DPMI `0501h` (`0x34D4`) |",
        "| `ARMY__00.DAT + 2` | `0x6CE` | `0x17F6CE` | 4 B | `B + 0x630E` |",
        "| `ARMY__01.DAT + 2` | `0x724` | `0x17F724` | 4 B | `B + 0xA3A95` (`snd=0`) / `B + 0x127AB6` (`snd=1`) |",
        "| `ARMY__02.DAT + 2` | `0x77A` | `0x17F77A` | 4 B | `B + 0x3BD3DF` (`snd=0`) / `B + 0x50F081` (`snd=1`) |",
        "| `ARMY__03.DAT + 2` | `0x7D0` | `0x17F7D0` | 4 B | `B + 0x8B8211` (`snd=0`) / `B + 0xB0B5F3` (`snd=1`) |",
        "| `ARMY__05.DAT + 2` | `0x826` | `0x17F826` | 4 B | `B + 0xADC08D` (`snd=0`) / `B + 0xDD2EC7` (`snd=1`) |",
        "",
        "## Что сделать Claude",
        "",
        "1. **Снять разовый снимок / `peek` в DOSBox-X** командами из §3 (вызвать `reference_run.py start` → `mission` → `peek` / `snapshot --out /tmp/mission1.snap` → `template_6a_snapshot_plan.py --from-snapshot /tmp/mission1.snap` → `stop`) и сохранить полученные `B`, `[0x9090]` и 5 адресов `DS:[0x6CE..0x826]` в фикстуру `tests/fixtures/` (без байтов снимка в Git).",
        "2. **[`scripts/SkirmishAi.cs`](../scripts/SkirmishAi.cs), метод `TurnOf`:** заменить временный `new ResearchAddresses(0x70000000u + _aiArmy * 0x10000u, 0, 0)` на реальные линейные базы `DAT` из снимка (`ARMY__01`: `DS:[0x724]`, `ARMY__02`: `DS:[0x77A]`) — тогда `+6/+7` приказа `6Ah` (включая `ARMY__02:12` Лабораторию и все постройки из `23D03`) будут совпадать с оригиналом побайтно.",
        "3. **Чем проверить:**",
        "   - Python-проверка G41: `python3 tools/template_6a_snapshot_plan.py --check && python3 -m unittest tests/test_template_6a_snapshot_plan.py -v`.",
        "   - Сверка снимка с формулой Unicorn: `python3 tools/template_6a_snapshot_plan.py --from-snapshot /tmp/mission1.snap` (проверит `all_5_armies_match_formula == true`).",
        "   - C#-проверка ИИ после подстановки: `dotnet run --project tests/Northwind.Tests.csproj -- ai-scenario` и `dotnet run --project tests/Northwind.Tests.csproj -- simulation`.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH)
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    parser.add_argument("--from-snapshot", type=Path, default=None, help="Inspect a reference_run.py snapshot file.")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    plan = build_plan(args.game)
    if args.from_snapshot is not None:
        res = inspect_snapshot(args.from_snapshot, plan)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if res["all_5_armies_match_formula"] else 1

    rendered_json = json.dumps(plan, ensure_ascii=False, indent=2) + "\n"
    rendered_doc = render_markdown(plan)

    if args.write:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(rendered_json, encoding="utf-8")
        args.doc.parent.mkdir(parents=True, exist_ok=True)
        args.doc.write_text(rendered_doc, encoding="utf-8")
        print(f"Wrote {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)}")
        return 0

    if args.check:
        ok = True
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != rendered_json:
            print(f"OUT OF DATE: {args.fixture}", file=sys.stderr)
            ok = False
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != rendered_doc:
            print(f"OUT OF DATE: {args.doc}", file=sys.stderr)
            ok = False
        if ok:
            print("OK: template-6a-snapshot-plan fixture and report are up to date.")
        return 0 if ok else 1

    print(rendered_doc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
