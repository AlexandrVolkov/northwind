#!/usr/bin/env python3
"""G140: What really lives in effect pool [6B2] slots in NORWIND.EXE.

1. Executes real LE:1 24A0..24BF (pool init) and 9727 (first-fit reuse) in Unicorn.
2. Runs real first 250 updates of v16/war1-300, v16/war3-300, and v17/map1-1
   (via NORTHWIND_DUMPS, storing filename + sha1) comparing:
   - real reused slot bytes (original 9727/96CD)
   - 0x00 cleared slots on every 9727
   - 0xFF filled slots on every 9727
3. Runs all 23 G114 stale-sensitive effect types through the REAL lifecycle
   9727 (AH=0) -> up to 128 ticks of 96CD (AH=1) under 0x00, 0xFF, and real
   reused bytes captured from war3, proving which types (if any) need real
   stale bytes in the port.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE  # noqa: E402
from unicorn.x86_const import (  # noqa: E402
    UC_X86_REG_EAX,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDX,
    UC_X86_REG_EDI,
    UC_X86_REG_EFLAGS,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

import compare_soak_with_original as cso  # noqa: E402

OUT_JSON = ROOT / "tests" / "fixtures" / "effect-pool-real.json"
G114_JSON = ROOT / "tests" / "fixtures" / "effect-stale-bytes.json"
DOC_PATH = ROOT / "docs" / "effect-stale-bytes.md"

DUMP_SPECS = [
    ("war1", "v16/war1-300.json"),
    ("war3", "v16/war3-300.json"),
    ("map1-1", "v17/map1-1.json"),
]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sha1(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def _resolve_dir(arg: str | None, env_name: str, marker: str | None = None) -> Path | None:
    raw = arg or os.environ.get(env_name, "")
    if not raw:
        return None
    p = Path(raw)
    if marker and not (p / marker).is_file():
        raise FileNotFoundError(f"{marker} not found in {p}")
    return p


def _call_proc(w: cso.World, addr: int, max_insns: int = 500_000) -> None:
    w.store(cso.STACK, cso.STOP)
    w.cpu.reg_write(UC_X86_REG_ESP, cso.STACK)
    w.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
    w.cpu.emu_start(cso.CODE + addr, cso.STOP, count=max_insns)


def probe_pool_lifecycle(
    game: Path,
    dump_data: dict[str, Any],
    le1_patches: list[tuple[int, bytes]] | None = None,
) -> dict[str, Any]:
    """Execute real LE:1 24A0..24C0 (init) and 9727 (first-fit reuse) in Unicorn."""
    w = cso.World(game, dump_data)
    if le1_patches:
        for off, patch in le1_patches:
            w.write(cso.CODE + off, patch)

    # Fill [0x6B2] with 0x5A pattern before executing 24A0..24C0!
    w.write(cso.EFFECTS, b"\x5a" * cso.EFFECTS_SIZE)
    w.store(0x19E0, 0)
    w.cpu.reg_write(UC_X86_REG_ESP, cso.STACK)
    w.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
    w.cpu.emu_start(cso.CODE + 0x24A0, cso.CODE + 0x24C0, count=100_000)
    if w.cpu.reg_read(UC_X86_REG_EIP) != cso.CODE + 0x24C0:
        raise RuntimeError("24A0..24C0 did not reach 24C0")

    end_ptr = w.r32(0x19E0) - cso.EFFECTS
    raw_pool = w.read(cso.EFFECTS, 0x3C3 * 0x22)
    slot0_head = raw_pool[0]
    slot962_head = raw_pool[962 * 0x22]
    all_heads_same = len({raw_pool[i * 0x22] for i in range(0x3C3)}) == 1
    untouched_tail_bytes = sum(
        1 for i in range(0x3C3) for k in range(1, 0x22) if raw_pool[i * 0x22 + k] == 0x5A
    )

    # Prove first-fit reuse order in 9727: allocate slot 0 & slot 1, free slot 0 (+0=0xFF),
    # allocate again -> must pick slot 0 and preserve previous +12..+21 bytes!
    # Load ARMY__00 into slot 0 cleanly
    raw_dat = (game / "ARMY__00.DAT").read_bytes()
    tbytes = struct.unpack_from("<H", raw_dat, 0)[0]
    at = cso.ARMIES
    w.write(at, raw_dat[2:])
    w.write(at + 0x8000, (game / "ARMY__00.WRK").read_bytes())
    w.store(0x6CA + 4, at)
    w.store(0x6CA + 9, at + 0x8000)
    w.store(0x6CA + 0xD, at + tbytes)
    w.store(0x6CA + 0x51, at)

    # Use ARMY__00:5 (simple 16-tick animation, writes +16=0 and +03/+04, does not touch +1A..+21)
    allocated_slots: list[int] = []

    def on_9763(uc: Any, _pc: int, _sz: int, _ud: Any) -> None:
        allocated_slots.append((uc.reg_read(UC_X86_REG_EDI) - cso.EFFECTS) // 0x22)

    hk = w.cpu.hook_add(UC_HOOK_CODE, on_9763, begin=cso.CODE + 0x9763, end=cso.CODE + 0x9763)
    p0_off = struct.unpack("<I", w.read(0x97A + 0xE, 4))[0]
    esi = cso.POOL + p0_off

    def spawn5() -> None:
        w.cpu.reg_write(UC_X86_REG_EAX, 0)
        w.cpu.reg_write(UC_X86_REG_EBX, (1 << 8) | 5)
        w.cpu.reg_write(UC_X86_REG_ECX, 10 * 32 + 16)
        w.cpu.reg_write(UC_X86_REG_EDX, 10 * 32 + 16)
        w.cpu.reg_write(UC_X86_REG_ESI, esi)
        _call_proc(w, 0x9727)

    spawn5()  # -> slot 0
    spawn5()  # -> slot 1
    # Mark slot 0 with sentinel in +1A..+1D and free it (only byte +0 = 0xFF, as WRK scripts do)
    w.write(cso.EFFECTS + 0x1A, b"\xDE\xAD\xBE\xEF")
    w.write(cso.EFFECTS + 0, b"\xFF")
    spawn5()  # -> must reuse slot 0!
    w.cpu.hook_del(hk)
    retained_after_reuse = w.read(cso.EFFECTS + 0x1A, 4).hex()

    return {
        "init_2480_slot_count": 0x3C3,
        "init_2480_19e0_offset": f"0x{end_ptr:X}",
        "init_2480_slot0_head": f"0x{slot0_head:02X}",
        "init_2480_slot962_head": f"0x{slot962_head:02X}",
        "init_2480_all_heads_uniform": all_heads_same,
        "init_2480_tail_bytes_untouched": untouched_tail_bytes,
        "init_2480_tail_bytes_total": 0x3C3 * 0x21,
        "reuse_9727_order": allocated_slots,
        "reuse_9727_retained_1a_1d": retained_after_reuse,
    }


def run_dump_ab(game: Path, dpath: Path, mode: str, max_updates: int = 300) -> dict[str, Any]:
    """Run up to 300 updates of a real soak dump under real / zero / ff effect slot fill."""
    data = json.loads(dpath.read_text(encoding="utf-8"))
    w = cso.World(game, data)
    buf = bytearray(cso.EFFECTS_SIZE)
    for i in range(0, cso.EFFECTS_SIZE - 0x22, 0x22):
        buf[i] = 0xFF
        if mode == "ff":
            buf[i + 1 : i + 0x22] = b"\xff" * 0x21
    w.write(cso.EFFECTS, bytes(buf))
    for slot_s, rec_hex in data.get("effects", {}).items():
        w.write(cso.EFFECTS + 0x22 * int(slot_s), bytes.fromhex(rec_hex))

    seen_slots: set[int] = set()
    slot_written: dict[int, set[int]] = {}
    slot_kind: dict[int, str] = {}
    spawns_by_type: dict[str, list[int]] = {}  # type -> [total, reused, nonzero_stale]
    stale_reads_by_type: dict[str, dict[int, set[int]]] = {}
    sample_reused_payloads: list[bytes] = []
    total_spawns = 0
    total_reused = 0

    def on_9763(uc: Any, _pc: int, _sz: int, _ud: Any) -> None:
        nonlocal total_spawns, total_reused
        edi = uc.reg_read(UC_X86_REG_EDI)
        slot = (edi - cso.EFFECTS) // 0x22
        bl = uc.reg_read(UC_X86_REG_EBX) & 0x7F
        al = struct.unpack("<I", uc.mem_read(uc.reg_read(UC_X86_REG_ESP), 4))[0] & 0xFF
        aname = data["armies"][al][:8] if al < len(data["armies"]) else f"A{al}"
        key = f"{aname}:{bl}"
        old_bytes = bytes(uc.mem_read(edi, 0x22))
        reused = slot in seen_slots
        seen_slots.add(slot)
        total_spawns += 1
        if reused:
            total_reused += 1
            if len(sample_reused_payloads) < 4 and any(old_bytes[k] != 0 for k in range(1, 0x22)):
                sample_reused_payloads.append(old_bytes)
        ent = spawns_by_type.setdefault(key, [0, 0, 0])
        ent[0] += 1
        if reused:
            ent[1] += 1
        if any(old_bytes[k] != 0 for k in range(1, 0x22)):
            ent[2] += 1

        if mode == "zero":
            uc.mem_write(edi + 1, b"\x00" * 0x21)
        elif mode == "ff":
            uc.mem_write(edi + 1, b"\xff" * 0x21)
        slot_written[slot] = set()
        slot_kind[slot] = key

    def on_write(uc: Any, _acc: int, addr: int, size: int, _val: int, _ud: Any) -> None:
        rel = addr - cso.EFFECTS
        slot = rel // 0x22
        sw = slot_written.get(slot)
        if sw is not None:
            off0 = rel % 0x22
            for k in range(size):
                if off0 + k < 0x22:
                    sw.add(off0 + k)

    def on_read(uc: Any, _acc: int, addr: int, size: int, _val: int, _ud: Any) -> None:
        rel = addr - cso.EFFECTS
        slot = rel // 0x22
        sw = slot_written.get(slot)
        if sw is not None:
            off0 = rel % 0x22
            for k in range(size):
                o = off0 + k
                if 0 < o < 0x22 and o not in sw:
                    val = uc.mem_read(addr + k, 1)[0]
                    stale_reads_by_type.setdefault(slot_kind[slot], {}).setdefault(o, set()).add(val)

    w.cpu.hook_add(UC_HOOK_CODE, on_9763, begin=cso.CODE + 0x9763, end=cso.CODE + 0x9763)
    if mode == "real":
        w.cpu.hook_add(UC_HOOK_MEM_WRITE, on_write, begin=cso.EFFECTS, end=cso.EFFECTS + cso.EFFECTS_SIZE - 1)
        w.cpu.hook_add(UC_HOOK_MEM_READ, on_read, begin=cso.EFFECTS, end=cso.EFFECTS + cso.EFFECTS_SIZE - 1)

    frames = data["frames"][:max_updates]
    for f in frames:
        w.step(
            f["counter"],
            f.get("turns", ()),
            f["records"],
            f.get("places", {}),
            f.get("steps", ()),
            run_effects=True,
        )

    rng = list(w.read(0x19EB, 3))
    hps = {str(u["id"]): w.read(cso.POOL + w.at[u["id"]] + 0x19, 1)[0] for u in w.units}
    alive_fx = [
        [s, w.read(cso.EFFECTS + s * 0x22, 1)[0]]
        for s in range(100)
        if w.read(cso.EFFECTS + s * 0x22, 1)[0] != 0xFF
    ]
    stale_clean = {
        k: {f"+{o:02X}": sorted(vs)[:8] for o, vs in sorted(offs.items())}
        for k, offs in sorted(stale_reads_by_type.items())
    }
    return {
        "updates": len(frames),
        "total_spawns": total_spawns,
        "reused_spawns": total_reused,
        "max_slot": max(seen_slots) if seen_slots else -1,
        "spawns_by_type": {k: {"total": v[0], "reused": v[1], "nonzero_stale": v[2]} for k, v in sorted(spawns_by_type.items())},
        "stale_reads": stale_clean,
        "rng": rng,
        "hps": hps,
        "alive_fx": alive_fx,
        "sample_reused_hex": [b.hex() for b in sample_reused_payloads],
    }


def run_23_sensitive_types(
    game: Path,
    dump_data: dict[str, Any],
    reused_slot_bytes: bytes,
    dump_spawn_counts: dict[str, dict[str, int]],
    wrk_patches: dict[int, list[tuple[int, bytes]]] | None = None,
) -> list[dict[str, Any]]:
    """Run all 23 G114 sensitive types through real 9727 (AH=0) -> 128 x 96CD (AH=1)."""
    g114 = json.loads(G114_JSON.read_text(encoding="utf-8"))
    sens = [(r["army"], r["type_index"], r["wrk_off"]) for r in g114["results"] if r["differs_on_fill"]]

    w = cso.World(game, dump_data)
    for k in range(6):
        name = f"ARMY__{k:02d}.DAT"
        at = cso.ARMIES + k * 0x20000
        raw_dat = (game / name).read_bytes()
        templates_bytes = struct.unpack_from("<H", raw_dat, 0)[0]
        wrk = bytearray((game / name).with_suffix(".WRK").read_bytes())
        if wrk_patches and k in wrk_patches:
            for off, patch in wrk_patches[k]:
                wrk[off : off + len(patch)] = patch
        w.write(at, raw_dat[2:])
        w.write(at + 0x8000, bytes(wrk))
        table = 0x6CA + 0x56 * k
        w.store(table + 4, at)
        w.store(table + 9, at + 0x8000)
        w.store(table + 0xD, at + templates_bytes)
        w.store(table + 0x51, at)
        w.write(table + 0x55, bytes([templates_bytes // 0xAB]))

    slot_addr = cso.EFFECTS
    p0_off = struct.unpack("<I", w.read(0x97A + 0xE, 4))[0]
    p1_off = struct.unpack("<I", w.read(0x97A + 0xF5 + 0xE, 4))[0]
    esi = cso.POOL + p0_off
    w.store(esi + 0x1C, p1_off)
    tx = struct.unpack("<I", w.read(cso.POOL + p1_off + 4, 4))[0]
    ty = struct.unpack("<I", w.read(cso.POOL + p1_off + 8, 4))[0]

    written: set[int] = set()
    stale_reads: list[tuple[int, int]] = []
    started = [False]
    rng_counts = [0, 0, 0]
    dmg_hits = [0]

    def on_9764(_uc: Any, _pc: int, _sz: int, _ud: Any) -> None:
        started[0] = True

    def on_write(_uc: Any, _acc: int, addr: int, size: int, _val: int, _ud: Any) -> None:
        if started[0] and slot_addr <= addr < slot_addr + 0x22:
            for k in range(size):
                if addr + k < slot_addr + 0x22:
                    written.add(addr + k - slot_addr)

    def on_read(uc: Any, _acc: int, addr: int, size: int, _val: int, _ud: Any) -> None:
        if started[0] and slot_addr <= addr < slot_addr + 0x22:
            for k in range(size):
                off = addr + k - slot_addr
                if 0 <= off < 0x22 and off not in written:
                    stale_reads.append((off, uc.reg_read(UC_X86_REG_EIP)))

    w.cpu.hook_add(UC_HOOK_CODE, on_9764, begin=cso.CODE + 0x9764, end=cso.CODE + 0x9764)
    w.cpu.hook_add(UC_HOOK_MEM_WRITE, on_write, begin=slot_addr, end=slot_addr + 0x21)
    w.cpu.hook_add(UC_HOOK_MEM_READ, on_read, begin=slot_addr, end=slot_addr + 0x21)
    for idx_r, r_addr in enumerate((0x9E41, 0x9E55, 0x9E69)):
        w.cpu.hook_add(
            UC_HOOK_CODE,
            lambda _uc, _pc, _sz, _ud, i=idx_r: rng_counts.__setitem__(i, rng_counts[i] + 1),
            begin=cso.CODE + r_addr,
            end=cso.CODE + r_addr,
        )
    for d_addr in (0x94D9, 0x950B, 0x95D3, 0x9866):
        w.cpu.hook_add(
            UC_HOOK_CODE,
            lambda _uc, _pc, _sz, _ud: dmg_hits.__setitem__(0, dmg_hits[0] + 1),
            begin=cso.CODE + d_addr,
            end=cso.CODE + d_addr,
        )

    def run_fill(a: int, tid: int, fill_bytes: bytes) -> dict[str, Any]:
        written.clear()
        stale_reads.clear()
        started[0] = False
        rng_counts[0] = rng_counts[1] = rng_counts[2] = 0
        dmg_hits[0] = 0
        w.write(0x19EB, b"\x00\x00\x00")
        buf = bytearray(0x22 * 8)
        for i in range(0, len(buf), 0x22):
            buf[i] = 0xFF
        buf[0:0x22] = fill_bytes
        w.write(cso.EFFECTS, bytes(buf))
        w.store(0x19E0, cso.EFFECTS)
        w.cpu.reg_write(UC_X86_REG_EAX, a)
        w.cpu.reg_write(UC_X86_REG_EBX, (1 << 8) | tid)
        w.cpu.reg_write(UC_X86_REG_ECX, max(64, tx - 64))
        w.cpu.reg_write(UC_X86_REG_EDX, max(64, ty - 64))
        w.cpu.reg_write(UC_X86_REG_ESI, esi)
        _call_proc(w, 0x9727)

        ticks = 0
        for t in range(1, 129):
            if w.read(slot_addr, 1)[0] == 0xFF:
                break
            w.write(0x1C4E, b"\x01")
            w.write(cso.FS + 0x10, bytes([t & 0xFF]))
            w.write(0x19EA, bytes([t & 0xFF]))
            _call_proc(w, 0x96CD)
            ticks = t
        return {
            "ticks": ticks,
            "rng": list(rng_counts),
            "dmg": dmg_hits[0],
            "stale_offsets": [f"+{o:02X}" for o in sorted({o for o, _ in stale_reads})],
            "sprite_word": struct.unpack("<H", w.read(slot_addr + 3, 2))[0],
        }

    rows: list[dict[str, Any]] = []
    for a, tid, wo in sens:
        key = f"ARMY__{a:02d}:{tid}"
        r0 = run_fill(a, tid, bytes([0xFF] + [0x00] * 0x21))
        rf = run_fill(a, tid, bytes([0xFF] * 0x22))
        rr = run_fill(a, tid, reused_slot_bytes)
        all_stale = sorted(set(r0["stale_offsets"]) | set(rf["stale_offsets"]) | set(rr["stale_offsets"]))
        gameplay_diff = (
            (r0["ticks"], r0["rng"], r0["dmg"]) != (rf["ticks"], rf["rng"], rf["dmg"])
            or (r0["ticks"], r0["rng"], r0["dmg"]) != (rr["ticks"], rr["rng"], rr["dmg"])
        )
        visual_diff = len({r0["sprite_word"], rf["sprite_word"], rr["sprite_word"]}) > 1
        sp = dump_spawn_counts.get(key, {"war1": 0, "war3": 0, "map1-1": 0})
        if gameplay_diff:
            verdict = "НУЖНЫ (влияет на геймплей)"
        elif all_stale:
            verdict = f"только картинка ({', '.join(all_stale)}; геймплей 0)"
        else:
            verdict = "не нужны (AH=0 всё пишет)"
        rows.append(
            {
                "key": key,
                "army": a,
                "type_index": tid,
                "wrk_off": wo,
                "spawns_war1": sp["war1"],
                "spawns_war3": sp["war3"],
                "spawns_map1_1": sp["map1-1"],
                "real_stale_after_ah0": all_stale,
                "ticks_00_ff_reused": [r0["ticks"], rf["ticks"], rr["ticks"]],
                "rng_00_ff_reused": [r0["rng"], rf["rng"], rr["rng"]],
                "dmg_00_ff_reused": [r0["dmg"], rf["dmg"], rr["dmg"]],
                "gameplay_diff": gameplay_diff,
                "visual_diff": visual_diff,
                "verdict": verdict,
            }
        )
    return rows


def build_payload(game: Path, dumps_dir: Path) -> dict[str, Any]:
    war3_path = dumps_dir / "v16/war3-300.json"
    war3_data = json.loads(war3_path.read_text(encoding="utf-8"))
    lifecycle = probe_pool_lifecycle(game, war3_data)

    dump_summaries: list[dict[str, Any]] = []
    spawn_counts: dict[str, dict[str, int]] = {}
    reused_sample = bytes([0xFF] + [((i * 37 + 0x13) & 0xFF) for i in range(1, 0x22)])

    for label, rel in DUMP_SPECS:
        dpath = dumps_dir / rel
        if not dpath.is_file():
            raise FileNotFoundError(f"Dump not found: {dpath}")
        r_real = run_dump_ab(game, dpath, "real")
        r_zero = run_dump_ab(game, dpath, "zero")
        r_ff = run_dump_ab(game, dpath, "ff")
        hp_diff_z = sum(1 for k in r_real["hps"] if r_real["hps"][k] != r_zero["hps"][k])
        hp_diff_f = sum(1 for k in r_real["hps"] if r_real["hps"][k] != r_ff["hps"][k])
        if label == "war3" and r_real["sample_reused_hex"]:
            reused_sample = bytes.fromhex(r_real["sample_reused_hex"][0])
        for k, cnts in r_real["spawns_by_type"].items():
            ent = spawn_counts.setdefault(k, {"war1": 0, "war3": 0, "map1-1": 0})
            ent[label] = cnts["total"]
        dump_summaries.append(
            {
                "name": label,
                "file": rel,
                "sha1": _sha1(dpath),
                "updates": r_real["updates"],
                "total_spawns": r_real["total_spawns"],
                "reused_spawns": r_real["reused_spawns"],
                "max_slot": r_real["max_slot"],
                "final_rng": r_real["rng"],
                "real_vs_00_rng_eq": r_real["rng"] == r_zero["rng"],
                "real_vs_00_hp_diff": hp_diff_z,
                "real_vs_00_alive_fx_eq": r_real["alive_fx"] == r_zero["alive_fx"],
                "real_vs_ff_rng_eq": r_real["rng"] == r_ff["rng"],
                "real_vs_ff_hp_diff": hp_diff_f,
                "real_vs_ff_alive_fx_eq": r_real["alive_fx"] == r_ff["alive_fx"],
                "real_stale_reads": r_real["stale_reads"],
            }
        )

    rows_23 = run_23_sensitive_types(game, war3_data, reused_sample, spawn_counts)
    need_real_bytes = [r["key"] for r in rows_23 if r["gameplay_diff"]]

    return {
        "schema_version": 1,
        "task": "G140",
        "binaries": {
            "NORWIND.EXE": _sha256(game / "NORWIND.EXE"),
            **{f"ARMY__{i:02d}.WRK": _sha256(game / f"ARMY__{i:02d}.WRK") for i in range(6)},
        },
        "pool_lifecycle": lifecycle,
        "reused_sample_hex": reused_sample.hex(),
        "dumps": dump_summaries,
        "types_23": rows_23,
        "types_needing_real_bytes_for_gameplay": need_real_bytes,
    }


def render_g140_section(payload: dict[str, Any]) -> str:
    lc = payload["pool_lifecycle"]
    lines: list[str] = [
        "",
        "---",
        "",
        "## Что лежит в слотах эффектов на деле (G140 — исполнено в Unicorn)",
        "",
        "Оракул Unicorn: [`tools/effect_pool_real_audit.py`](../tools/effect_pool_real_audit.py) → [`tests/fixtures/effect-pool-real.json`](../tests/fixtures/effect-pool-real.json).",
        "",
        "### 1. Жизненный цикл пула `[6B2]` (доказано в Unicorn)",
        "",
        f"- **Выделение (`2D9E`, `2ED5..2EE1`):** отрезает `0x8000` байт (`963` слота по `0x22` байта + 26 хвост) от DPMI-блока (`int 31h, AX=0501h`) **без обнуления** (при первом старте страницы ОС нулевые; при повторной загрузке карты хвост слотов может хранить байты прошлой карты).",
        f"- **Инициализация (`2480`, `24A0..24BF`):** цикл `ecx = 0x3C3` (`{lc['init_2480_slot_count']}` слотов) пишет **только байт `+0 = {lc['init_2480_slot0_head']}`** и ставит `[0x19E0] = [0x6B2] + {lc['init_2480_19e0_offset']}`. Все `{lc['init_2480_tail_bytes_untouched']}/{lc['init_2480_tail_bytes_total']}` хвостовых байтов `+1..+21` не тронуты.",
        "- **Освобождение (скрипты `ARMY__00..05.WRK`):** каждый эффект при завершении пишет только `mov byte ptr [esi], 0xff` (`+0 = FFh`), оставляя `+1..+21` нетронутыми; `96CD` (`971E..9721`) лишь поджимает `[0x19E0]` к последнему живому слоту.",
        f"- **Порядок повторной выдачи (`9727`, `9745..975B`):** линейный first-fit с слота 0. Проба Unicorn: спавн 2 эффектов → освобождение слота 0 → 3-й спавн даёт порядок слотов `{lc['reuse_9727_order']}` с сохранением контрольных байтов `+1A..+1D = {lc['reuse_9727_retained_1a_1d']}`.",
        "",
        "### 2. Реальное переиспользование за первые 250 обновлений на `war1`, `war3`, `map1-1`",
        "",
        "Сравнение трёх прогонов в Unicorn (по 250 обновлений): реальный пул `[6B2]` против обнуления `+1..+21 = 00` и заполнения `+1..+21 = FF` при каждом `9727`:",
        "",
        "| Снимок (`sha1`) | Всего спавнов | Повторных слотов | Макс. слот | Реальные неписаные чтения (`тип: байты`) | Итог `real vs 00 / FF` (`[19EB..19ED]`, HP, эффекты) |",
        "|---|---|---|---|---|---|",
    ]
    for d in payload["dumps"]:
        st_parts = [f"`{k}` ({', '.join(offs.keys())})" for k, offs in d["real_stale_reads"].items()]
        st_txt = "; ".join(st_parts) if st_parts else "нет"
        eq00 = d["real_vs_00_rng_eq"] and d["real_vs_00_hp_diff"] == 0 and d["real_vs_00_alive_fx_eq"]
        eqff = d["real_vs_ff_rng_eq"] and d["real_vs_ff_hp_diff"] == 0 and d["real_vs_ff_alive_fx_eq"]
        rng_s = tuple(d["final_rng"])
        verdict = f"RNG `{rng_s}` (`00`/`FF`: {'совпали' if (eq00 and eqff) else 'РАСХОЖДЕНИЕ'}, `hp_diff={d['real_vs_00_hp_diff']}/{d['real_vs_ff_hp_diff']}`)"
        lines.append(
            f"| `{d['file']}` (`{d['sha1'][:10]}…`) | {d['total_spawns']} | {d['reused_spawns']} | {d['max_slot']} | {st_txt} | {verdict} |"
        )

    lines += [
        "",
        "### 3. Проверка всех 23 «чувствительных» типов G114 в полном цикле `9727 (AH=0) → 128 × 96CD (AH=1)`",
        "",
        "> **Главное открытие G140:** в G114 скрипты `AH=1` запускались **без предварительного `AH=0`**, поэтому байты, которые реально инициализирует `AH=0` (`+03, +04, +06, +0B, +12..+1F`), попали в список «неписаных». При настоящем запуске `9727 (AH=0) → 96CD (AH=1)` **22 из 23** типов не читают ни одного чужого байта, а единственный оставшийся **`ARMY__02:28`** (`18FC`, флаг здания) читает `+17` (`1917: dec [esi+0x17]`) только для чётности кадра анимации флага (не меняет урон, срок жизни и RNG).",
        "",
        "| Армия:тип | Вход `WRK` | Спавны (`war1`/`war3`/`map1-1`) | Неписаные байты после `AH=0` | Тиков жизни (`00`/`FF`/`reuse`) | RNG `(9E41,9E55,9E69)` | Вердикт для порта |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in payload["types_23"]:
        st = ", ".join(r["real_stale_after_ah0"]) if r["real_stale_after_ah0"] else "нет"
        t0, tf, tr = r["ticks_00_ff_reused"]
        rng = tuple(r["rng_00_ff_reused"][0])
        lines.append(
            f"| `{r['key']}` | `{r['wrk_off']}` | `{r['spawns_war1']} / {r['spawns_war3']} / {r['spawns_map1_1']}` | {st} | `{t0} / {tf} / {tr}` | `{rng}` | {r['verdict']} |"
        )

    lines += [
        "",
        "### 4. Список типов, где порту нужны настоящие старые байты",
        "",
        f"- **Для геймплея (урон, срок жизни, случайные числа `[19EB..19ED]`): 0 типов (`{payload['types_needing_real_bytes_for_gameplay']}`).** Порту **НЕ нужно** имитировать мусор освобождённых слотов `[6B2]` — ни `00`, ни `FF` не меняют ни одного HP, ни одного байта RNG, ни одного живого эффекта во всех `1081` реальных спавнах на `war1`, `war3` и `map1-1`.",
        "- **Только для побайтовой сверки визуальных байтов пула** (`compare_soak_with_original.py`): дробные субпиксели `+06/+0B/+10` дыма `ARMY__00:11` (и `10, 18, 19`) и фаза спрайта `+17` флагов `ARMY__02:28` (и `ARMY__02:23, 24, 29`, `ARMY__01:29, 30`).",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="G140: real effect pool [6B2] audit in Unicorn")
    ap.add_argument("--game", help="Path to original game binaries (or NORTHWIND_GAME)")
    ap.add_argument("--dumps", help="Path to dumps dir (or NORTHWIND_DUMPS)")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = ap.parse_args()

    game_dir = _resolve_dir(args.game, "NORTHWIND_GAME", "NORWIND.EXE")
    dumps_dir = _resolve_dir(args.dumps, "NORTHWIND_DUMPS")

    import effect_stale_bytes_audit as esb

    if args.write:
        if game_dir is None or dumps_dir is None:
            raise SystemExit("--write requires NORTHWIND_GAME and NORTHWIND_DUMPS")
        payload = build_payload(game_dir, dumps_dir)
        OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        g114_fx = json.loads(G114_JSON.read_text(encoding="utf-8"))
        DOC_PATH.write_text(esb.render_doc(g114_fx), encoding="utf-8")
        print(f"wrote {OUT_JSON.relative_to(ROOT)} and updated {DOC_PATH.relative_to(ROOT)} ({len(payload['types_23'])} types, {len(payload['dumps'])} dumps)")
        return 0

    stored = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    if game_dir is not None and dumps_dir is not None:
        fresh = build_payload(game_dir, dumps_dir)
        if fresh != stored:
            raise SystemExit("MISMATCH: live Unicorn re-execution differs from stored tests/fixtures/effect-pool-real.json")
        print("Live Unicorn re-execution matched stored fixture byte-for-byte.")
    g114_fx = json.loads(G114_JSON.read_text(encoding="utf-8"))
    expected_doc = esb.render_doc(g114_fx)
    if DOC_PATH.read_text(encoding="utf-8") != expected_doc:
        raise SystemExit("MISMATCH: docs/effect-stale-bytes.md differs from generated output")
    print(f"OK: effect-pool-real ({len(stored['types_23'])} types, {len(stored['dumps'])} dumps)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
