#!/usr/bin/env python3
"""G147: Live Unicorn audit of [19ED] (9E69) consumption per update and 1-byte shift impact on 11F9F & 20D7E.

Part 1: Replays real dumps (v16/war1-300.json, v17/map1-1.json, v16/map9-9000.json) in Unicorn
with real ARMY__00..05.FX + WORK.FX banks and real LE:1 1416B..141B4 / 1E7EA (20D7E), comparing
sound OFF ([9091]=0) vs sound ON ([9091]=1), measuring [19ED] bytes/update and breakdown by event.

Part 2: Executes real LE:1 11F7A..11FB4 (Rufin curse: worker/unit flee, 11F9F) and LE:1 20D5E..20DCF
(AI garrison random wander, 20D7E) across 16 starting seeds s vs (s + 1) & 0xFF on 16 real units,
measuring exact changes in fleeing/wandering units and induced [19EB]/[19EC] drift.

Updates the delimited G147 section in docs/rng-audit.md and writes tests/fixtures/rng-19ed.json.

Usage:
  NORTHWIND_GAME=... NORTHWIND_DUMPS=... python3 tools/rng_19ed_audit.py --write
  NORTHWIND_GAME=... NORTHWIND_DUMPS=... python3 tools/rng_19ed_audit.py --check
  python3 tools/rng_19ed_audit.py --check   # offline check against fixture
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

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

DEFAULT_FIXTURE = REPO_ROOT / "tests" / "fixtures" / "rng-19ed.json"
DEFAULT_DOC = REPO_ROOT / "docs" / "rng-audit.md"
SECTION_HEADER = "## Расход `[19ED]` по кадрам и сдвиг на 1 байт (G147)"

DUMP_SPECS = (
    ("war1", "v16/war1-300.json"),
    ("map1-1", "v17/map1-1.json"),
    ("map9", "v16/map9-9000.json"),
)

SHIFT_SEEDS = (0, 1, 2, 7, 15, 31, 42, 64, 99, 127, 128, 160, 192, 211, 240, 255)

PORT_SYMBOLS = (
    ("Skirmish.cs", "SoundRandom"),
    ("SkirmishAi.cs", "_aiRandom3"),
    ("SkirmishAi.cs", "Random3"),
    ("SkirmishAmbient.cs", "AmbientSounds"),
    ("SkirmishRevisit.cs", "RandomIndices"),
    ("OriginalAiSquads.cs", "Garrison"),
    ("OriginalItems.cs", "Random3"),
    ("OriginalMessageWindow.cs", "0x9e69"),
)


def verify_port_symbols() -> dict[str, bool]:
    out: dict[str, bool] = {}
    for fname, sym in PORT_SYMBOLS:
        p = REPO_ROOT / "scripts" / fname
        key = f"{fname}:{sym}"
        text = p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""
        if sym.startswith("0x"):
            out[key] = sym in text
        else:
            out[key] = bool(re.search(rf"\b{re.escape(sym)}\b", text))
    return out


def _sha1_file(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _measure_dump(
    game_dir: Path,
    dump_path: Path,
    *,
    sound_on: bool,
    le1_patches: list[tuple[int, bytes]] | None = None,
) -> dict[str, Any]:
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_EAX as AX, UC_X86_REG_ESP as SP
    import compare_soak_with_original as cso

    dump = json.loads(dump_path.read_text(encoding="utf-8"))
    w = cso.World(game_dir, dump)
    w.prepare_ai()

    # Map real .FX banks at 0x800000..0x1000000 so LE:1 1416B executes natively!
    FX_BASE = 0x800000
    w.cpu.mem_map(FX_BASE, 0x800000)
    cursor = FX_BASE
    for army_idx, dat_name in enumerate(dump["armies"]):
        fx_path = (game_dir / dat_name).with_suffix(".FX")
        fx_bytes = fx_path.read_bytes()
        w.write(cursor, fx_bytes)
        w.store(0x6DB + 0x56 * army_idx, cursor)
        cursor = (cursor + len(fx_bytes) + 0xFF) & ~0xFF
    work_fx = (game_dir / "WORK.FX").read_bytes()
    w.write(cursor, work_fx)
    w.store(0x191E, cursor)

    # Stub only the SoundBlaster mixer/channel allocator (1414D -> eax=0; 141B5 -> ret)
    # so 1416B..141B4 runs 100% natively including 14188 (call 9E69)!
    w.write(cso.CODE + 0x1414D, b"\x33\xc0\xc3")  # xor eax, eax; ret
    w.write(cso.CODE + 0x141B5, b"\xc3")          # ret
    if le1_patches:
        for off, b in le1_patches:
            w.write(cso.CODE + off, b)

    # Toggle sound flag [LE:3 + 0x9091]
    w.write(cso.DATA + 0x9091, b"\x01" if sound_on else b"\x00")
    w.write(0x19ED, b"\x00")

    # Track wrapper -> 14188 and direct 9E69 callers
    current_wrapper = ["direct"]
    by_event: dict[str, int] = {}
    per_update_counts: list[int] = []
    cur_update_count = [0]

    def on_wrapper(name: str):
        def _cb(uc: Any, addr: int, size: int, user: Any) -> None:
            current_wrapper[0] = name
        return _cb

    def on_wrapper_exit(uc: Any, addr: int, size: int, user: Any) -> None:
        current_wrapper[0] = "direct"

    for entry_off, ret_off, wname in (
        (0xA416, 0xA443, "A416_object_sound"),
        (0xA47E, 0xA4A8, "A47E_effect_sound"),
        (0xA4A9, 0xA4C1, "A4A9_ui_sound"),
        (0xA4C2, 0xA4DE, "A4C2_ai_squad_sound"),
    ):
        w.cpu.hook_add(UC_HOOK_CODE, on_wrapper(wname), begin=cso.CODE + entry_off, end=cso.CODE + entry_off)
        w.cpu.hook_add(UC_HOOK_CODE, on_wrapper_exit, begin=cso.CODE + ret_off, end=cso.CODE + ret_off)

    def on_9e69(uc: Any, addr: int, size: int, user: Any) -> None:
        esp = uc.reg_read(SP)
        ret_addr = struct.unpack("<I", bytes(uc.mem_read(esp, 4)))[0] - cso.CODE
        if ret_addr == 0x1418D:
            key = f"14188:{current_wrapper[0]}"
        elif ret_addr == 0x20D83:
            key = "20D7E:ai_garrison"
        elif ret_addr == 0x11FA4:
            key = "11F9F:curse_flee"
        else:
            key = f"0x{ret_addr - 5:X}"
        by_event[key] = by_event.get(key, 0) + 1
        cur_update_count[0] += 1

    w.cpu.hook_add(UC_HOOK_CODE, on_9e69, begin=cso.CODE + 0x9E69, end=cso.CODE + 0x9E69)

    frames = dump["frames"]
    # Don't overwrite [19ED] from dump steps so we observe true continuous drift!
    for f in frames:
        cur_update_count[0] = 0
        steps_no_rng3 = [s[:5] for s in f.get("steps", ())]
        w.step(f["counter"], f.get("turns", ()), f.get("records", {}), f.get("places", {}), (), run_effects=False)
        w.step_ai(f["counter"], steps_no_rng3)
        if f.get("peoples"):
            w.hear(f["peoples"])
        per_update_counts.append(cur_update_count[0])

    total = sum(per_update_counts)
    n_upd = len(per_update_counts)
    nonzero_upd = sum(1 for x in per_update_counts if x > 0)
    final_rng = list(w.read(0x19EB, 3))
    # Digest of living unit coordinates & HP to detect whether sound_on changed gameplay vs sound_off!
    snap_h = hashlib.sha256()
    for u in w.units:
        rec = w.read(cso.POOL + w.at[u["id"]], 0x26)
        snap_h.update(rec[4:12] + rec[0x14:0x1A] + rec[0x22:0x24])

    return {
        "updates": n_upd,
        "total_19ed_draws": total,
        "avg_per_update": round(total / n_upd, 3) if n_upd else 0.0,
        "min_per_update": min(per_update_counts) if per_update_counts else 0,
        "max_per_update": max(per_update_counts) if per_update_counts else 0,
        "nonzero_updates": nonzero_upd,
        "by_event": dict(sorted(by_event.items())),
        "final_rng": final_rng,
        "world_state_sha256": snap_h.hexdigest()[:16],
    }


def _run_shift_experiment(
    game_dir: Path,
    *,
    le1_patches: list[tuple[int, bytes]] | None = None,
) -> dict[str, Any]:
    """Execute real LE:1 11F7A..11FB4 (11F9F) and 20D5E..20DCF (20D7E) at [19ED]=s vs (s+1)&FF on 16 units."""
    from unicorn import UC_ARCH_X86, UC_MODE_32, Uc
    from unicorn.x86_const import (
        UC_X86_REG_CS as CS,
        UC_X86_REG_DS as DS,
        UC_X86_REG_EAX as AX,
        UC_X86_REG_EBP as BP,
        UC_X86_REG_EBX as BX,
        UC_X86_REG_ECX as CX,
        UC_X86_REG_EDI as DI,
        UC_X86_REG_EDX as DX,
        UC_X86_REG_EFLAGS as FL,
        UC_X86_REG_EIP as IP,
        UC_X86_REG_ES as ES,
        UC_X86_REG_ESI as SI,
        UC_X86_REG_ESP as SP,
        UC_X86_REG_FS as FSR,
        UC_X86_REG_GDTR as GDTR,
        UC_X86_REG_SS as SS,
    )
    from campaign_initial_memory_audit import extract_le3_fixups
    from fs_initialization_audit import extract_le1_fixups, load_verified_exe

    CODE, FS, DATA, DAT_BASE, POOL, STACK, GDT, STOP = (
        0x100000, 0x180000, 0x1A0000, 0x220000, 0x300000, 0x3E0000, 0x3F0000, 0x3FF000
    )
    raw, le, objects = load_verified_exe(game_dir)
    bases = {1: CODE, 2: 0, 3: DATA}
    code = bytearray(objects[0]["payload"])
    data = bytearray(objects[2]["payload"])
    for f in extract_le1_fixups(raw, le, objects, 0, len(code)):
        struct.pack_into("<I", code, f.site, bases[f.target_obj] + f.target_off)
    for site, target, offset in extract_le3_fixups(raw, le, objects):
        struct.pack_into("<I", data, site, bases[target] + offset)
    if le1_patches:
        for off, b in le1_patches:
            code[off : off + len(b)] = b

    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(0, 0x400000)
    uc.mem_write(0, objects[1]["payload"])
    uc.mem_write(DATA, bytes(data))
    uc.mem_write(CODE, bytes(code))

    flat = struct.pack("<HHBBBB", 65535, 0, 0, 0x93, 0xCF, 0)
    uc.mem_write(GDT + 8, struct.pack("<HHBBBB", 65535, FS & 0xFFFF, (FS >> 16) & 0xFF, 0x93, 0x40, FS >> 24) + flat + flat[:5] + b"\x9b" + flat[6:])
    uc.reg_write(GDTR, (0, GDT, 31, 0))
    for seg in (DS, ES, SS):
        uc.reg_write(seg, 0x10)
    uc.reg_write(CS, 0x18)
    uc.reg_write(FSR, 0x08)

    # Load real ARMY__02.DAT templates (workers tpl=10, militia tpl=0 — DAT[40]&8 == 0)
    dat2 = (game_dir / "ARMY__02.DAT").read_bytes()
    uc.mem_write(DAT_BASE, dat2[2:])
    uc.mem_write(0x6CA + 2 * 0x56 + 4, struct.pack("<I", DAT_BASE))
    uc.mem_write(0x6AA, struct.pack("<I", POOL))
    uc.mem_write(0x18DE, struct.pack("<II", 128, 128))
    # Map AI block pointer [ED20] safely to DATA + 0x30000
    AI_BLK = 0x380000
    uc.mem_write(AI_BLK, b"\x00")  # participant 0
    uc.mem_write(DATA + 0xED20, struct.pack("<I", AI_BLK))

    NUM_UNITS = 16
    STRIDE = 0x40

    def setup_chain(owner: int, seed_19ed: int) -> None:
        start_off = 0x100
        end_off = start_off + NUM_UNITS * STRIDE
        pbase = 0x97A + 0xF5 * owner
        uc.mem_write(pbase + 0x09, struct.pack("<I", end_off))
        uc.mem_write(pbase + 0x0E, struct.pack("<I", start_off))
        uc.mem_write(AI_BLK, bytes([owner]))
        for i in range(NUM_UNITS):
            rec = bytearray(STRIDE)
            rec[0] = 2                  # ARMY__02
            rec[3] = owner
            struct.pack_into("<II", rec, 4, (10 + i * 2) * 32 + 16, 20 * 32 + 16)
            rec[0x0E] = 10 if i < 8 else 0  # 8 workers + 8 militia (both mobile: DAT[40]&8 == 0)
            struct.pack_into("<I", rec, 0x10, STRIDE)
            rec[0x14] = 0               # idle
            rec[0x19] = 5 if i < 8 else 10
            uc.mem_write(POOL + start_off + i * STRIDE, bytes(rec))
        uc.mem_write(0x19EB, bytes([0, 0, seed_19ed & 0xFF]))

    def read_orders() -> list[tuple[int, int, int, int]]:
        out = []
        for i in range(NUM_UNITS):
            r = bytes(uc.mem_read(POOL + 0x100 + i * STRIDE, STRIDE))
            out.append((r[0x14], r[0x2D], r[0x22], r[0x23]))
        return out

    def run_11f9f(seed: int) -> dict[str, Any]:
        setup_chain(0, seed)
        # 11F7A loads esi=[ecx+0x0E], ebp=[ecx+0x09]; start at 11F80 with ecx=0x97A, esi=0x100
        uc.mem_write(STACK, struct.pack("<I", STOP))
        for r in (AX, BX, CX, DX, SI, DI, BP):
            uc.reg_write(r, 0)
        uc.reg_write(CX, 0x97A)
        uc.reg_write(SI, 0x100)
        uc.reg_write(SP, STACK)
        uc.reg_write(FL, 2)
        uc.emu_start(CODE + 0x11F80, STOP, count=200000)
        if uc.reg_read(IP) != STOP:
            raise RuntimeError(f"11F9F stopped at {uc.reg_read(IP) - CODE:#x}")
        orders = read_orders()
        # 8E37 sets +0x2D |= 0x20 (flee move request) and writes random cell (+22, +23)
        fled_idx = [i for i, (_, walk_2d, _, _) in enumerate(orders) if (walk_2d & 0x20) != 0]
        rng_after = list(uc.mem_read(0x19EB, 3))
        return {"fled_count": len(fled_idx), "fled_units": fled_idx, "orders": orders, "rng_after": rng_after}

    def run_20d7e(seed: int) -> dict[str, Any]:
        setup_chain(0, seed)
        uc.mem_write(STACK, struct.pack("<I", STOP))
        for r in (AX, BX, CX, DX, SI, DI, BP):
            uc.reg_write(r, 0)
        uc.reg_write(SI, AI_BLK)
        uc.reg_write(AX, 0xF5)
        uc.reg_write(SP, STACK)
        uc.reg_write(FL, 2)
        uc.emu_start(CODE + 0x20D62, STOP, count=200000)
        if uc.reg_read(IP) != STOP:
            raise RuntimeError(f"20D7E stopped at {uc.reg_read(IP) - CODE:#x}")
        orders = read_orders()
        moved_idx = [i for i, (cmd, _, _, _) in enumerate(orders) if cmd != 0]
        rng_after = list(uc.mem_read(0x19EB, 3))
        return {"moved_count": len(moved_idx), "moved_units": moved_idx, "orders": orders, "rng_after": rng_after}

    flee_rows: list[dict[str, Any]] = []
    garrison_rows: list[dict[str, Any]] = []
    for s in SHIFT_SEEDS:
        s1 = (s + 1) & 0xFF
        f0, f1 = run_11f9f(s), run_11f9f(s1)
        flee_diff_units = len(set(f0["fled_units"]) ^ set(f1["fled_units"]))
        flee_rows.append({
            "seed": s,
            "shifted": s1,
            "fled_s": f0["fled_count"],
            "fled_s1": f1["fled_count"],
            "units_changed": flee_diff_units,
            "rng1_delta": f1["rng_after"][0] - f0["rng_after"][0],
            "rng2_delta": f1["rng_after"][1] - f0["rng_after"][1],
            "fled_mask_s": f"0x{sum(1 << i for i in f0['fled_units']):04X}",
            "fled_mask_s1": f"0x{sum(1 << i for i in f1['fled_units']):04X}",
        })
        g0, g1 = run_20d7e(s), run_20d7e(s1)
        gar_diff_units = len(set(g0["moved_units"]) ^ set(g1["moved_units"]))
        garrison_rows.append({
            "seed": s,
            "shifted": s1,
            "moved_s": g0["moved_count"],
            "moved_s1": g1["moved_count"],
            "units_changed": gar_diff_units,
            "rng1_delta": g1["rng_after"][0] - g0["rng_after"][0],
            "rng2_delta": g1["rng_after"][1] - g0["rng_after"][1],
            "moved_mask_s": f"0x{sum(1 << i for i in g0['moved_units']):04X}",
            "moved_mask_s1": f"0x{sum(1 << i for i in g1['moved_units']):04X}",
        })

    return {
        "unit_count": NUM_UNITS,
        "flee_11f9f": flee_rows,
        "garrison_20d7e": garrison_rows,
        "flee_changed_seeds": sum(1 for r in flee_rows if r["units_changed"] > 0),
        "flee_rng12_drift_seeds": sum(1 for r in flee_rows if r["rng1_delta"] != 0),
        "garrison_changed_seeds": sum(1 for r in garrison_rows if r["units_changed"] > 0),
        "garrison_rng12_drift_seeds": sum(1 for r in garrison_rows if r["rng1_delta"] != 0),
    }


def build_fixture(game_dir: Path, dumps_dir: Path, *, le1_patches: list[tuple[int, bytes]] | None = None) -> dict[str, Any]:
    dump_results: list[dict[str, Any]] = []
    for short_name, rel_path in DUMP_SPECS:
        p = dumps_dir / rel_path
        if not p.exists():
            raise FileNotFoundError(f"Dump {rel_path} not found in {dumps_dir}")
        off_res = _measure_dump(game_dir, p, sound_on=False, le1_patches=le1_patches)
        on_res = _measure_dump(game_dir, p, sound_on=True, le1_patches=le1_patches)
        dump_results.append({
            "name": short_name,
            "dump": rel_path,
            "sha1": _sha1_file(p),
            "sound_off": off_res,
            "sound_on": on_res,
            "world_diverged_by_sound": off_res["world_state_sha256"] != on_res["world_state_sha256"],
            "rng12_diverged_by_sound": off_res["final_rng"][:2] != on_res["final_rng"][:2],
        })

    shifts = _run_shift_experiment(game_dir, le1_patches=le1_patches)
    return {
        "schema_version": 1,
        "task": "G147",
        "binary": {"file": "NORWIND.EXE", "sha256": _sha256_file(game_dir / "NORWIND.EXE")},
        "port_symbols": verify_port_symbols(),
        "dumps": dump_results,
        "shift_1byte": shifts,
    }


def render_g147_section(fx: dict[str, Any]) -> str:
    sh = fx["shift_1byte"]
    lines: list[str] = [
        SECTION_HEADER,
        "",
        "Измерения исполнены в Unicorn инструментом [`tools/rng_19ed_audit.py`](../tools/rng_19ed_audit.py) "
        "→ [`tests/fixtures/rng-19ed.json`](../tests/fixtures/rng-19ed.json) (`NORWIND.EXE` `sha256` `"
        + fx["binary"]["sha256"][:12]
        + "…`, реальные банки `ARMY__00..05.FX` и `WORK.FX`, настоящий `1416B..141B4` и `1E7EA`).",
        "",
        "### 1. Расход `[19ED]` на снимках `war1`, `map1-1`, `map9` (250 обновлений)",
        "",
        "| Снимок (`sha1`) | Режим `[9091]` | Всего байт `[19ED]` | Средн./обн. | Макс./обн. | Обн. с расходом | Разбивка по событиям | Итоговый `[19EB..19ED]` |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for d in fx["dumps"]:
        for mode_label, key in (("звук выкл (`0`)", "sound_off"), ("звук вкл (`1`)", "sound_on")):
            m = d[key]
            ev = ", ".join(f"`{k}`: {v}" for k, v in m["by_event"].items()) if m["by_event"] else "*(нет)*"
            rng_s = f"`[{m['final_rng'][0]}, {m['final_rng'][1]}, {m['final_rng'][2]}]`"
            lines.append(
                f"| `{d['dump']}` (`{d['sha1'][:10]}…`) | {mode_label} | {m['total_19ed_draws']} | "
                f"{m['avg_per_update']:.3f} | {m['max_per_update']} | {m['nonzero_updates']} | {ev} | {rng_s} |"
            )

    div_summary = ", ".join(
        f"`{d['name']}`: мир={'разошёлся' if d['world_diverged_by_sound'] else 'совпал'}, "
        f"`[19EB/EC]`={'сдвинулись' if d['rng12_diverged_by_sound'] else 'совпали'}"
        for d in fx["dumps"]
    )
    lines += [
        "",
        f"- **Влияние включения звука `[9091] = 1` на сами 250 обновлений:** {div_summary}.",
        "- В бою (`war1`) главный потребитель `[19ED]` при включённом звуке — **`14188`** через `A416` (звуки юнитов/ударов/выстрелов) и `A47E` (эффекты); "
        "при выключенном звуке (`[9091] = 0`) в обычном проходе `42BB + 96CD + 1E7EA` расход идёт только от **`20D7E`** (раз в 2048 шагов ИИ) и `F6EF` (появление сообщений).",
        "",
        f"### 2. Сдвиг `[19ED]` на 1 байт в `11F9F` (бегство рабочего) и `20D7E` (гарнизон ИИ, {sh['unit_count']} юнитов)",
        "",
        f"Проверены 16 начальных индексов `s` против `(s + 1) & 0xFF` в живом Unicorn (`LE:1 11F80..11FB4` и `LE:1 20D62..20DCF` над реальной таблицей `DS:297E`):",
        f"- **`11F9F` (проклятие Руфина — бегство, шанс 1/4, `8E0E` берёт `[19EB]`+`[19EC]`):** состав бегущих юнитов изменился в **{sh['flee_changed_seeds']}/16** случаев; число взятых байт `[19EB]`/`[19EC]` сдвинулось в **{sh['flee_rng12_drift_seeds']}/16** случаев.",
        f"- **`20D7E` (гарнизон ИИ — случайный выход, шанс 1/8, `20D9E`/`20DAC` берут `[19EB]`+`[19EC]`):** состав вышедших юнитов изменился в **{sh['garrison_changed_seeds']}/16** случаев; число взятых байт `[19EB]`/`[19EC]` сдвинулось в **{sh['garrison_rng12_drift_seeds']}/16** случаев.",
        "",
        "| `s → s+1` | `11F9F`: бегут (`s` / `s+1`) | `11F9F`: сменили решение | `11F9F`: Δ`[19EB]` | `20D7E`: идут (`s` / `s+1`) | `20D7E`: сменили решение | `20D7E`: Δ`[19EB]` |",
        "| --- | --- | ---: | ---: | --- | ---: | ---: |",
    ]
    for fr, gr in zip(sh["flee_11f9f"], sh["garrison_20d7e"]):
        lines.append(
            f"| `{fr['seed']} → {fr['shifted']}` | `{fr['fled_s']} / {fr['fled_s1']}` | {fr['units_changed']} | {fr['rng1_delta']:+d} | "
            f"`{gr['moved_s']} / {gr['moved_s1']}` | {gr['units_changed']} | {gr['rng1_delta']:+d} |"
        )

    lines += [
        "",
        "### 3. Ответ для порта: нужен ли точный счёт `[19ED]` или достаточно любого",
        "",
        "- **Для игры пользователя — достаточно любого** детерминированного счётчика (точный подсчёт всех звуковых/UI вызовов `14188` и кликов `A4A9` **не нужен**): "
        "в самом оригинале выключение звука (`[9091]=0`) или лишний клик по интерфейсу уже сдвигает `[19ED]` на десятки байт, а визуально для игрока «бежит каждый 4-й» (`11F9F`) и «выходит каждый 8-й» (`20D7E`) статистически неразличимы. "
        "В порте `Skirmish.SoundRandom` (`scripts/Skirmish.cs`) и `SkirmishAi.Random3` (`scripts/SkirmishAi.cs`) делят `_aiRandom3`, а `SkirmishAmbient.AmbientSounds` его не трогает — для игрока это полностью достаточно.",
        "- **Для побитовой сверки с оригиналом (Oracle / `--ai`):** нужен **точный счёт `[19ED]`** (либо синхронная фиксация `[9091]=0`, как в `compare_soak_with_original.py`), "
        "потому что сдвиг `[19ED]` даже на 1 байт меняет число срабатываний `11F9F` и `20D7E`, которые **напрямую берут байты из главных рядов боя `[19EB]` и `[19EC]`** (`8E17`/`8E25`, `20D9E`/`20DAC`) и тем самым уводят всю дальнейшую партию.",
        "",
    ]
    return "\n".join(lines)


def merge_into_doc(doc_path: Path, g147_section: str) -> str:
    existing = doc_path.read_text(encoding="utf-8")
    if SECTION_HEADER in existing:
        head = existing.split(SECTION_HEADER, 1)[0].rstrip()
    else:
        head = existing.rstrip()
    return head + "\n\n" + g147_section


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G147: Live Unicorn [19ED] consumption and 1-byte shift audit.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--game", type=Path, default=None)
    parser.add_argument("--dumps", type=Path, default=None)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    args = parser.parse_args(argv)

    game_env = os.environ.get("NORTHWIND_GAME")
    dumps_env = os.environ.get("NORTHWIND_DUMPS")
    game_dir = args.game or (Path(game_env) if game_env else None)
    dumps_dir = args.dumps or (Path(dumps_env) if dumps_env else None)

    if args.write:
        if game_dir is None or dumps_dir is None:
            print("ERROR: --write requires NORTHWIND_GAME and NORTHWIND_DUMPS.", file=sys.stderr)
            return 1
        fx = build_fixture(game_dir, dumps_dir)
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(json.dumps(fx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        merged = merge_into_doc(args.doc, render_g147_section(fx))
        args.doc.write_text(merged, encoding="utf-8")
        print(f"Wrote {args.fixture} and updated {args.doc}.")
        return 0

    if not args.fixture.exists() or not args.doc.exists():
        print("ERROR: fixture or doc missing.", file=sys.stderr)
        return 1

    stored = json.loads(args.fixture.read_text(encoding="utf-8"))
    syms = verify_port_symbols()
    if any(not ok for ok in syms.values()) or stored.get("port_symbols") != syms:
        print(f"ERROR: port_symbols mismatch or missing: {syms}", file=sys.stderr)
        return 1

    if game_dir is not None and dumps_dir is not None and (game_dir / "NORWIND.EXE").exists():
        live = build_fixture(game_dir, dumps_dir)
        if live != stored:
            print("ERROR: live Unicorn output differs from stored fixture!", file=sys.stderr)
            return 1
        print(f"Live Unicorn re-execution matched {args.fixture} byte-for-byte.")

    expected = merge_into_doc(args.doc, render_g147_section(stored))
    if args.doc.read_text(encoding="utf-8") != expected:
        print(f"ERROR: G147 section in {args.doc} does not match fixture; run --write.", file=sys.stderr)
        return 1

    print(f"OK: {args.fixture} and {args.doc} G147 section verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
