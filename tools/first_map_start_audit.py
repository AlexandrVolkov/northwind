"""G133: First divergences on map 1 start — Unicorn oracle, RNG trace (u=1..60) and report.

Executes real x86 code via Unicorn against two sources:
  1. Port dump v17/map1-1.json (compare_soak_with_original without vs with --ai, plus direct
     Unicorn hooks on LE:1 DA7F / 82C3 -> 830A vs 8311 for units 0x7F and 0x601AC).
  2. Full native 319F..3221 boot of map 1 (verify_campaign_revisit / verify_start_phantom),
     tracing every 9E41 and 9E55 call across updates 1..60, measuring native A444 DPMI
     VoicePhase offsets, and proving the u=31 permanent RNG split across seeds 0, 1, 255.

Paths are resolved exclusively from environment variables:
  NORTHWIND_GAME  — directory containing Program_Executable_Files (NORWIND.EXE, *.DAT/WRK/SCN)
  NORTHWIND_DUMPS — directory containing v17/map1-1.json
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "first-map-start.json"
DOC_PATH = ROOT / "docs" / "first-map-start.md"
START_PHANTOM_ORIG = ROOT / "tests" / "fixtures" / "start-phantom.json"
START_PHANTOM_PORT = ROOT / "tests" / "fixtures" / "start-phantom-scene.json"

DUMP_REL = "v17/map1-1.json"
SOURCE_FILES = [
    "NORWIND.EXE",
    "SCENA_01.SCN",
    "MAP_1_01.OBE",
    "ARMY__02.DAT",
    "ARMY__03.WRK",
    "ARMY__05.DAT",
]


def resolve_game_dir(arg: str | None = None) -> Path:
    val = arg or os.environ.get("NORTHWIND_GAME")
    if not val:
        raise RuntimeError("NORTHWIND_GAME is not set and --game was not provided")
    p = Path(val)
    if not (p / "NORWIND.EXE").is_file():
        raise FileNotFoundError(f"NORWIND.EXE not found under {p}")
    return p


def resolve_dump_path(arg: str | None = None) -> Path:
    if arg:
        p = Path(arg)
    else:
        base = os.environ.get("NORTHWIND_DUMPS")
        if not base:
            raise RuntimeError("NORTHWIND_DUMPS is not set and --dump was not provided")
        p = Path(base) / DUMP_REL
    if not p.is_file():
        raise FileNotFoundError(f"Dump not found: {p}")
    return p


def sha1_file(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_soak_mode(
    game: Path,
    dump_path: Path,
    run_ai: bool,
    da7f_threshold_patch: int | None = None,
) -> dict:
    """Execute compare_soak_with_original.World on v17/map1-1.json and capture divergences + DA7F branches."""
    import compare_soak_with_original as csw
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_EDI, UC_X86_REG_ESI

    dump = json.loads(dump_path.read_text())
    world = csw.World(game, dump)
    if da7f_threshold_patch is not None:
        # Patch immediate 0x7CF in LE:1 DA92 (81 BA F1 19 00 00 CF 07 00 00)
        patch_addr = csw.CODE + 0xDA92 + 6
        orig_imm = struct.unpack("<I", bytes(world.cpu.mem_read(patch_addr, 4)))[0]
        if orig_imm != 0x7CF:
            raise RuntimeError(f"Expected 0x7CF at DA92+6, got 0x{orig_imm:X}")
        world.cpu.mem_write(patch_addr, struct.pack("<I", da7f_threshold_patch))
        world.cpu.ctl_remove_cache(csw.CODE + 0xDA90, csw.CODE + 0xDAB0)

    # Track 830A (call 902F) vs 8311 (call 8B4C) for 0x127 (295) and 0x601AC
    cur_t = [-1]
    branch_log: dict[str, list[dict]] = {"127": [], "601ac": []}
    ref_by_rel = {rel: uid for uid, rel in world.at.items()}

    def on_branch(uc, address, size, user_data):
        rel = uc.reg_read(UC_X86_REG_ESI) - csw.POOL
        uid = ref_by_rel.get(rel)
        if uid not in (0x127, 0x601AC) or cur_t[0] not in (17, 24, 152):
            return
        off = address - csw.CODE
        edi = uc.reg_read(UC_X86_REG_EDI)
        tgt_rel = edi - csw.POOL if edi >= csw.POOL else 0
        tgt_uid = ref_by_rel.get(tgt_rel, 0) if tgt_rel else 0
        ai_base = struct.unpack("<I", bytes(uc.mem_read(0x6BA, 4)))[0]
        owner = uc.mem_read(csw.POOL + rel + 3, 1)[0]
        strength = struct.unpack("<I", bytes(uc.mem_read(ai_base + owner * 0x1A35 + 0x19F1, 4)))[0]
        branch_log[f"{uid:x}"].append(
            {
                "update": cur_t[0],
                "pc": f"LE1:{off:X}",
                "branch": "902F (target acquired)" if off == 0x830A else "8B4C (idle -> B5AB)",
                "target_51e_uid": f"{tgt_uid:X}" if tgt_uid else "0",
                "ai_19f1": strength,
            }
        )

    h1 = world.cpu.hook_add(UC_HOOK_CODE, on_branch, begin=csw.CODE + 0x830A, end=csw.CODE + 0x830A)
    h2 = world.cpu.hook_add(UC_HOOK_CODE, on_branch, begin=csw.CODE + 0x8311, end=csw.CODE + 0x8311)

    orig_step = world.step

    def wrapped_step(*args, **kwargs):
        cur_t[0] += 1
        return orig_step(*args, **kwargs)

    world.step = wrapped_step

    first, done, units, taken, _orders = csw.compare(world, more=True, run_ai=run_ai)
    world.cpu.hook_del(h1)
    world.cpu.hook_del(h2)
    if done != len(dump["frames"]):
        raise RuntimeError(f"compare_soak stopped early at {done}/{len(dump['frames'])}")

    by_id = {u["id"]: u for u in units}
    unit_diffs = []
    for uid, (upd, field, orig_v, port_v) in sorted(first.items(), key=lambda p: (p[1][0], p[0])):
        r = by_id[uid]["record"]
        unit_diffs.append(
            {
                "id": f"{uid:X}",
                "army": dump["armies"][r[0]][:8],
                "template": r[0x0E],
                "owner": r[3],
                "update": upd,
                "field": field,
                "original": orig_v,
                "port": port_v,
            }
        )

    parted = [
        {
            "update": n,
            "id": f"{uid:X}",
            "army": dump["armies"][by_id[uid]["record"][0]][:8],
            "template": by_id[uid]["record"][0x0E],
            "original_rng": list(orig_d),
            "port_rng": list(port_d),
        }
        for n, uid, orig_d, port_d in world.parted
    ]

    pool_diff = None
    if world.pool is not None:
        pool_diff = {
            "update": world.pool[0],
            "slot": world.pool[1],
            "original": world.pool[2],
            "port": world.pool[3],
        }

    return {
        "ai": run_ai,
        "da7f_threshold_patch": da7f_threshold_patch,
        "updates": done,
        "units_total": len(units),
        "units_matched": len(units) - len(first),
        "unit_diffs": unit_diffs,
        "first_effect_diff": pool_diff,
        "rng_parted": parted,
        "branch_log": branch_log,
    }


def trace_native_start_phantom(game: Path, updates: int = 60, seed: int = 0, shift_u31: int = 0, zero_phase: bool = False) -> dict:
    """Run native 319F..3221 on map 1 (verify_start_phantom setup) and trace every 9E41/9E55 call."""
    import verify_campaign_revisit as core
    from campaign_runtime import initializer, run
    from verify_campaign_marks import BASE
    import verify_start_phantom as vsp
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EBX,
        UC_X86_REG_ESI,
        UC_X86_REG_ESP,
    )

    out: dict = {"walk_frames": []}

    def observe(cpu, state, case, player, place):
        run(cpu, 0x1E6C2)
        cpu.mem_write(0x19EB, bytes([seed & 0xFF, seed & 0xFF]))
        cpu.mem_write(0x1C4F, bytes([1]))
        for at in vsp.BOUNDARIES:
            cpu.mem_write(BASE + at, b"\xc3")

        pool = struct.unpack("<I", bytes(cpu.mem_read(0x6AA, 4)))[0]
        wrk_bases: dict[int, int] = {}
        voice_phases: dict[str, str] = {}
        dat_bases: dict[int, int] = {}
        for army in range(6):
            dat = struct.unpack("<I", bytes(cpu.mem_read(0x6CE + army * 86, 4)))[0]
            wrk = struct.unpack("<I", bytes(cpu.mem_read(0x6CA + army * 86 + 9, 4)))[0]
            if dat:
                dat_bases[army] = dat
                voice_phases[str(army)] = f"0x{(pool - dat) & 0xFF:02X}"
            if wrk:
                wrk_bases[army] = wrk

        cur_frame = [0]
        per_u_callers: dict[int, collections.Counter] = collections.defaultdict(collections.Counter)
        u31_ai_events: list[dict] = []
        a46d_events: list[dict] = []

        def on_hook(uc, address, size, user_data):
            off = address - BASE
            frame = cur_frame[0]
            u = frame // 2 + 1
            if off == 0x42DB:   # 42BB walks the objects in this frame ([1C4F] ran out)
                out["walk_frames"].append(frame)
                return
            if off == 0xA463:   # EAX = ESI - [1C49]: take the distance of the two memory blocks of this harness out, as the port does (VoicePhase = 0)
                if zero_phase:
                    army = uc.mem_read(uc.reg_read(UC_X86_REG_ESI), 1)[0]
                    distance = (pool - dat_bases[army]) & 0xFF
                    uc.reg_write(UC_X86_REG_EAX, (uc.reg_read(UC_X86_REG_EAX) - distance) & 0xFFFFFFFF)
                return
            if off == 0x1E7EA:
                if shift_u31 and frame == 60:
                    idx = uc.mem_read(0x19EB, 1)[0]
                    uc.mem_write(0x19EB, bytes([(idx + shift_u31) & 0xFF]))
                return
            if off in (0x9E41, 0x9E55):
                esp = uc.reg_read(UC_X86_REG_ESP)
                ret = struct.unpack("<I", bytes(uc.mem_read(esp, 4)))[0]
                kind = "9E41" if off == 0x9E41 else "9E55"
                if BASE <= ret < BASE + 0x40000:
                    caller = f"LE1:{ret - BASE:X}"
                else:
                    caller = f"ABS:{ret:X}"
                    for a, wb in wrk_bases.items():
                        if wb <= ret < wb + 0x20000:
                            caller = f"WRK{a}:{ret - wb:X}"
                            break
                per_u_callers[u][f"{kind}@{caller}"] += 1
                if caller == "LE1:A472":
                    esi = uc.reg_read(UC_X86_REG_ESI)
                    r = bytes(uc.mem_read(esi, 16))
                    a46d_events.append(
                        {
                            "u": u,
                            "frame": frame,
                            "rel": f"{esi - pool:X}",
                            "owner": r[3],
                            "army": r[0],
                            "template": r[14],
                            "tick_19ea": uc.mem_read(0x19EA, 1)[0],
                        }
                    )
                if frame == 60 and caller not in ("LE1:11B66", "LE1:11B73", "LE1:9124", "LE1:BE7A"):
                    idx = uc.mem_read(0x19EB if off == 0x9E41 else 0x19EC, 1)[0]
                    u31_ai_events.append({"kind": kind, "caller": caller, "idx": idx})
                return
            if frame == 60 and off in (0x2284C, 0x22864, 0x2287B):
                u31_ai_events.append(
                    {
                        "kind": "branch",
                        "pc": f"LE1:{off:X}",
                        "eax": f"0x{uc.reg_read(UC_X86_REG_EAX):X}",
                        "ebx": f"0x{uc.reg_read(UC_X86_REG_EBX):X}",
                    }
                )

        hooks = []
        for off in (0x42DB, 0xA463, 0x9E41, 0x9E55, 0x1E7EA, 0x2284C, 0x22864, 0x2287B):
            hooks.append(cpu.hook_add(UC_HOOK_CODE, on_hook, begin=BASE + off, end=BASE + off))
        cpu.ctl_remove_cache(BASE, BASE + 0x40000)

        by_update = []
        for frame in range(updates * 2):
            cur_frame[0] = frame
            cpu.mem_write(0x19E4, bytes([((frame + 1) * 2) & 0xFF]))
            cpu.mem_write(0x1C35, bytes(4))
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.emu_start(BASE + 0x319F, BASE + 0x3221, count=5_000_000)
            if frame % 2 == 1:
                u = frame // 2 + 1
                r0, r1 = bytes(cpu.mem_read(0x19EB, 2))
                c = per_u_callers[u]
                by_update.append(
                    {
                        "u": u,
                        "orig_rng": [r0, r1],
                        "orig_9e41_count": sum(v for k, v in c.items() if k.startswith("9E41@")),
                        "orig_9e55_count": sum(v for k, v in c.items() if k.startswith("9E55@")),
                        "callers": {k: c[k] for k in sorted(c)},
                    }
                )

        for h in hooks:
            cpu.hook_del(h)

        out["voice_phases"] = voice_phases
        out["by_update"] = by_update
        out["u31_ai_events"] = u31_ai_events
        out["a46d_events"] = a46d_events
        return False

    core.generate(game, players=(0,), route=(1,), initialize=initializer(game), observe=observe)
    return out


def build_fixture(game: Path, dump_path: Path) -> dict:
    soak_no_ai = run_soak_mode(game, dump_path, run_ai=False)
    soak_ai = run_soak_mode(game, dump_path, run_ai=True)

    # Full 60-update native trace for seed 0
    native_60 = trace_native_start_phantom(game, updates=60, seed=0, shift_u31=0)

    # Compare against start-phantom-scene.json for seed 0, 1, 255 (moving=False)
    sp_port = json.loads(START_PHANTOM_PORT.read_text())
    sp_port_by_seed = {r["seed"]: r["frames"] for r in sp_port["rows"] if not r["moving"]}
    sp_orig = json.loads(START_PHANTOM_ORIG.read_text())
    sp_orig_by_seed = {r["seed"]: r["frames"] for r in sp_orig["rows"] if not r["moving"]}

    port_seed0 = sp_port_by_seed[0]
    rng_by_update = []
    for row in native_60["by_update"]:
        u = row["u"]
        pr0, pr1 = port_seed0[u - 1]["rng"][:2]
        or0, or1 = row["orig_rng"]
        prev_pr0, prev_pr1 = (0, 0) if u == 1 else port_seed0[u - 2]["rng"][:2]
        d0 = ((pr0 - or0 + 128) % 256) - 128
        d1 = ((pr1 - or1 + 128) % 256) - 128
        rng_by_update.append(
            {
                "u": u,
                "orig_rng": [or0, or1],
                "port_rng": [pr0, pr1],
                "delta": [d0, d1],
                "orig_9e41": row["orig_9e41_count"],
                "orig_9e55": row["orig_9e55_count"],
                "port_9e41": (pr0 - prev_pr0) & 0xFF,
                "port_9e55": (pr1 - prev_pr1) & 0xFF,
                "callers": row["callers"],
            }
        )

    # Prove u=31 across all three seeds (0, 1, 255) with shift=0 vs shift=+1
    u31_seeds = []
    for seed in (0, 1, 255):
        t0 = trace_native_start_phantom(game, updates=31, seed=seed, shift_u31=0)
        t1 = trace_native_start_phantom(game, updates=31, seed=seed, shift_u31=1)
        orig_u31 = t0["by_update"][-1]["orig_rng"]
        shifted_u31 = t1["by_update"][-1]["orig_rng"]
        port_u31 = sp_port_by_seed[seed][30]["rng"][:2]
        fixture_orig_u31 = sp_orig_by_seed[seed][30]["rng"][:2]
        if orig_u31 != fixture_orig_u31:
            raise RuntimeError(f"Seed {seed} u=31 native mismatch: {orig_u31} != {fixture_orig_u31}")
        u31_seeds.append(
            {
                "seed": seed,
                "orig_u31_rng": orig_u31,
                "shifted_u31_rng": shifted_u31,
                "port_u31_rng": port_u31,
                "matches_port_exact": shifted_u31 == port_u31,
                "orig_u31_events": t0["u31_ai_events"],
                "shifted_u31_events": t1["u31_ai_events"],
            }
        )

    # The same run without the distance of the memory blocks (the port's VoicePhase = 0): how long do the streams stay equal?
    zero_rows = []
    for seed in (0, 1, 255):
        t = trace_native_start_phantom(game, updates=60, seed=seed, zero_phase=True)
        walks = t["walk_frames"]
        if walks != list(range(0, 120, 2)):
            raise RuntimeError(f"Seed {seed}: the walks of 42BB are not in the even frames: {walks[:8]}")
        first = next((row for row in t["by_update"] if row["orig_rng"] != sp_port_by_seed[seed][row["u"] - 1]["rng"][:2]), None)
        zero_rows.append(
            {
                "seed": seed,
                "same_updates": 60 if first is None else first["u"] - 1,
                "first_update": None if first is None else first["u"],
                "orig_rng": None if first is None else first["orig_rng"],
                "port_rng": None if first is None else sp_port_by_seed[seed][first["u"] - 1]["rng"][:2],
                "callers": {} if first is None else first["callers"],
            }
        )

    # Aggregate caller totals across u=1..60
    caller_totals: dict[str, int] = collections.Counter()
    for row in rng_by_update:
        for k, v in row["callers"].items():
            caller_totals[k] += v

    # Build divergences table programmatically from measured results
    divergences = []
    # 1. All v17/map1-1 without --ai divergences resolved by --ai
    ai_diff_ids = {d["id"] for d in soak_ai["unit_diffs"]}
    for d in soak_no_ai["unit_diffs"]:
        resolved_by_ai = d["id"] not in ai_diff_ids or (
            next(x["update"] for x in soak_ai["unit_diffs"] if x["id"] == d["id"]) > d["update"]
        )
        if d["id"] == "127":
            instr = "LE1:DA92 (cmp [edx+19F1], 7CFh) -> LE1:830A (call 902F)"
            port_sym = "OriginalAiRules.Census / SkirmishAi.TickAi"
            cause = "Ограничение сверки без --ai: AI[0]+19F1=0 в дампе, без 1E87A цель 6038A не берётся (с --ai совпало)."
        elif d["id"] == "6038A":
            instr = "LE1:830A (call 902F) -> удар 127 по 6038A (ARMY__03:33)"
            port_sym = "OriginalAiRules.Census / Skirmish.UpdateObject"
            cause = "Следствие 127 на обн. 17: без --ai 127 не бьёт кувшин 6038A (с --ai совпало)."
        else:
            instr = "ARMY__03.WRK (рождение фантома 100000 после 6038A) -> LE1:830A"
            port_sym = "OriginalAiRules.Census / Skirmish.OriginalBrainUpdate"
            cause = "Следствие 6038A: без --ai фантом 100000 не родился, цель +1C не взята (с --ai до обн. 143 совпало)."
        divergences.append(
            {
                "source": "v17/map1-1 (без --ai)",
                "update": d["update"],
                "record": f"{d['id']} ({d['army']}:{d['template']}, уч. {d['owner']})",
                "field": f"{d['field']}: orig {d['original']} vs port {d['port']}",
                "instruction": instr,
                "port_symbol": port_sym,
                "category": "ограничение сверки",
                "resolved_by_ai": resolved_by_ai,
                "cause": cause,
            }
        )

    if soak_no_ai["first_effect_diff"]:
        ed = soak_no_ai["first_effect_diff"]
        divergences.append(
            {
                "source": "v17/map1-1 (без --ai)",
                "update": ed["update"],
                "record": f"пул эффектов, слот {ed['slot']}",
                "field": f"orig {ed['original'][:8]} vs port {ed['port'][:8]}",
                "instruction": "LE1:9727 (вспышка удара 127 по 6038A)",
                "port_symbol": "Skirmish.Fx / OriginalAiRules.Census",
                "category": "ограничение сверки",
                "resolved_by_ai": soak_ai["first_effect_diff"] is None or soak_ai["first_effect_diff"]["update"] > ed["update"],
                "cause": "Ограничение сверки без --ai: без удара 127 по 6038A эффект слота 2 не создаётся (с --ai совпало).",
            }
        )

    for p in soak_no_ai["rng_parted"]:
        divergences.append(
            {
                "source": "v17/map1-1 (без --ai)",
                "update": p["update"],
                "record": f"{p['id']} ({p['army']}:{p['template']})",
                "field": f"RNG: orig {tuple(p['original_rng'])} vs port {tuple(p['port_rng'])}",
                "instruction": "LE1:DA92 -> LE1:830A (пропуск 8311 -> 8B4C -> B5AB -> 9E41)",
                "port_symbol": "OriginalAiRules.Census / SkirmishAi.TickAi",
                "category": "ограничение сверки",
                "resolved_by_ai": len(soak_ai["rng_parted"]) == 0,
                "cause": "Ограничение сверки без --ai: AI[6]+19F1=0, DA7F не видит 60358, 82C3 проваливается в 8B4C->B5AB (+1 байт 9E41; с --ai совпало).",
            }
        )

    # First --ai divergence in v17/map1-1 (after G134, u=0..143 have 0 diffs; first is unit 32 at u=144)
    for d in soak_ai["unit_diffs"][:1]:
        if d["id"] == "30001":
            instr = "LE1:22F82 (+14 |= 58h, приказ стройки замку)"
            port_sym = "OriginalAiOrders.Build / SkirmishAi.TurnOf"
            cat = "ограничение --ai (G134)"
            cause = "Ограничение стенда --ai (G134): перед 1E7EA не синхронизированы [19EB]/[19EC] и ссылки блока ИИ."
        else:
            instr = "LE1:70B0 / LE1:73F5 (выбор направления пути)"
            port_sym = "Skirmish.SearchPath / Skirmish.StandingGrid"
            cat = "помощь игроку"
            cause = "Помощь пути юниту игрока (уч. 0, не требует правки по условию пользователя; проявляется только на обн. 144)."
        divergences.append(
            {
                "source": "v17/map1-1 (с --ai)",
                "update": d["update"],
                "record": f"{d['id']} ({d['army']}:{d['template']}, уч. {d['owner']})",
                "field": f"{d['field']}: orig {d['original']} vs port {d['port']}",
                "instruction": instr,
                "port_symbol": port_sym,
                "category": cat,
                "resolved_by_ai": False,
                "cause": cause,
            }
        )

    # start-phantom divergences (oscillating A444 and permanent u=31)
    first_osc = next(r for r in rng_by_update if r["delta"] != [0, 0])
    u31_row = rng_by_update[30]
    divergences.append(
        {
            "source": "start-phantom (319F)",
            "update": first_osc["u"],
            "record": "животные/объекты (A444)",
            "field": f"[19EB]: orig {first_osc['orig_rng'][0]} vs port {first_osc['port_rng'][0]} (колебание ±1 на u=2..30)",
            "instruction": "LE1:A45B..A46D (ESI - [1C49] + [19EA] == 0 -> call 9E41)",
            "port_symbol": "Skirmish.ObjectVoice (VoicePhase[0..7] == 0)",
            "category": "расстояние блоков памяти",
            "resolved_by_ai": False,
            "cause": "Расстояние (pool - dat) & 0xFF между пулом и таблицей армии. Его задают размеры файлов армий; в порте до версии сохранений 19 стоял 0. Голоса A46D сдвигаются по обновлениям.",
        }
    )
    divergences.append(
        {
            "source": "start-phantom (319F)",
            "update": u31_row["u"],
            "record": "уч. 3 ИИ (+34F, 22806) и голос 460051",
            "field": f"RNG: orig {tuple(u31_row['orig_rng'])} vs port {tuple(u31_row['port_rng'])} (delta {tuple(u31_row['delta'])})",
            "instruction": "LE1:A46D -> LE1:22847 (22E66) -> LE1:2285F (22F4D) -> LE1:2287B -> Mode 5 (22A6D/22A7E/22ACD)",
            "port_symbol": "Skirmish.ObjectVoice (VoicePhase)",
            "category": "расстояние блоков памяти",
            "resolved_by_ai": False,
            "cause": "Следствие того же расстояния: голос A46D у порта на u=31, у стенда на u=34, поэтому перед 1E7EA взят +1 байт 9E41; 22E46 выбирает шаблон 201h вместо 215h, 22E85 даёт BL=0 вместо BL=2, и в том же проходе исполняется Mode 5 (+2 9E41, +1 9E55).",
        }
    )

    if not divergences or not rng_by_update or not u31_seeds:
        raise RuntimeError("Audit produced empty tables")

    return {
        "format_version": 1,
        "dump": {
            "name": DUMP_REL,
            "sha1": sha1_file(dump_path),
        },
        "sources": {name: sha256_file(game / name) for name in SOURCE_FILES},
        "soak_without_ai": soak_no_ai,
        "soak_with_ai": soak_ai,
        "voice_phases_native": native_60["voice_phases"],
        "a46d_native_u1_60": native_60["a46d_events"],
        "u31_shift_proof": u31_seeds,
        "zero_phase_proof": zero_rows,
        "caller_totals_u1_60": {k: caller_totals[k] for k in sorted(caller_totals)},
        "rng_by_update_u1_60": rng_by_update,
        "divergences": divergences,
    }


def _summarize_u31_branch(events: list[dict]) -> str:
    b2284c = next((e["eax"] for e in events if e.get("pc") == "LE1:2284C"), "?")
    b22864 = next((f"{e['eax']}/BL={e['ebx']}" for e in events if e.get("pc") == "LE1:22864"), "?")
    mode5 = any(e.get("pc") == "LE1:2287B" for e in events)
    return f"{b2284c} -> {b22864}" + (" + Mode5" if mode5 else "")


def render_doc(fx: dict) -> str:
    no_ai = fx["soak_without_ai"]
    with_ai = fx["soak_with_ai"]
    lines = [
        "# G133. Старт карты 1: откуда первые расхождения",
        "",
        f"Снимок порта: `{fx['dump']['name']}` (`sha1`: `{fx['dump']['sha1']}`). "
        f"Фикстура: [first-map-start.json](../tests/fixtures/first-map-start.json). "
        f"Инструмент: [first_map_start_audit.py](../tools/first_map_start_audit.py).",
        "",
        "## Главный вывод",
        "",
        f"1. **Сверка `v17/map1-1.json` без `--ai` ({no_ai['units_matched']}/{no_ai['units_total']} юнитов):** "
        "все 6 расхождений юнитов (`127`, `6038A`, `99`, `32`, `158`, `63`), пустой слот 2 пула эффектов на обновлении 24 "
        "и лишние случайные байты волка `601AC` (`ARMY__05:4`) на обновлениях 24 и 152 вызваны **одной причиной — ограничением сверки без `--ai`**, "
        "а не ошибкой порта. В дампе на старте `AI[owner]+19F1 == 0`; без `1E7EA`/`1E87A` проверка `LE:1 DA92` (`cmp dword ptr [edx + 0x19f1], 0x7cf; jbe DB44`) "
        "не даёт `DA7F` выбирать кувшины (`DAT[40] & 20020h == 20020h`). В результате:",
        "   - боец `127` (уч. 0, `ARMY__02:0`) на обн. 17 не получает цель `6038A` (`ARMY__03:33`), кувшин не бьётся на обн. 24 (нет эффекта слота 2), "
        "и не рождается вражеский фантом `100000` (отсюда расхождения `99`, `32`, `158`, `63`);",
        "   - волк `601AC` (уч. 6) на обн. 24 и 152 не видит кувшин `60358` (`ARMY__00:29`), поэтому `LE:1 82C3` вместо `830A call 902F; jmp 8335` "
        "проваливается в `8311 call 8B4C -> B5AB -> call 9E41` и тратит 2 байта `[19EB]` вместо 1.",
        f"   При запуске с `--ai` все эти расхождения и расхождения RNG `601AC` исчезают полностью "
        f"(до обн. 143 все {with_ai['units_total']} юнитов и пул эффектов совпадают без единого расхождения).",
        "",
        "2. **Полный кадр `start-phantom.md` (`LE:1 319F..3221`, C124): все различия до обновления 58 давало одно число — `Skirmish.VoicePhase` (исправлено 26.12, [voice-phase.md](voice-phase.md)).** "
        "`A45B..A46D` решает, взять ли байт на голос, по младшему байту `ESI - [1C49] + [19EA]`, то есть по расстоянию между пулом `[6AA]` и таблицей армии. "
        f"На стенде, где звук не загружен, оно равно {', '.join(f'{k}: {v}' for k, v in sorted(fx['voice_phases_native'].items()))}; в порте до версии сохранений 19 стоял 0.",
        "   - Оба блока памяти начинаются на границе страницы, поэтому младший байт зависит только от размеров файлов. Со звуком между таблицами армий лежат файлы `ARMY__0N.FX`, "
        "и значения другие: `F2 4A 7F 0D 39`. Оба набора прочитаны в памяти живой игры (DOSBox-X, другой поток проекта); разница между ними отдельно сверена с размерами `ARMY__00..03.FX` и совпала. "
        "Порт берёт набор со звуком; числа стенда годятся только для игры без звука.",
        "   - Если на стенде вычесть это расстояние, ряды `[19EB]`/`[19EC]` оригинала и порта совпадают на обновлениях "
        f"1–{min(z['same_updates'] for z in fx['zero_phase_proof'])} при всех трёх сидах (таблица ниже): исчезают и колебания ±1, и разрыв на обновлении 31.",
        "   - Порядок шагов порта верен: `2577` ставит `[1C4F] = 1`, `42C8` уменьшает его до 0, и `42BB` обходит объекты в чётных кадрах (0, 2, …, 60), до `1E7EA`. "
        "Первая редакция отчёта утверждала обратное и советовала менять `Skirmish.SingleStep` — **менять его не нужно**.",
        "   - Сдвиг `[19EB]` на +1 перед `1E7EA` в кадре 60 воспроизводит числа порта (таблица по трём сидам ниже): так один байт голоса меняет заказ ИИ участника 3.",
        "",
        "3. **Помощь порта юнитам игрока (`Skirmish.ClearExit`, `Skirmish.SearchPath`, `Skirmish.StandingGrid`):** "
        "в первых 60 обновлениях старта карты 1 она не вмешивается. Первое её проявление в `v17/map1-1.json` (с `--ai`) — обновление **144** у бойца `32` "
        "(`ARMY__02:1`, уч. 0): смена направления `+25` (`1B` в оригинале против `0B` в порте при обходе к фантому `100000` через `Skirmish.SearchPath` / `Skirmish.StandingGrid`). "
        "Эту помощь просил пользователь, менять её не нужно.",
        "",
        "## Таблица расхождений (x86: исполнено в Unicorn; символы порта: по коду `main`)",
        "",
        "| Источник | Обн. | Запись | Поле | Инструкция x86 (исполнено) | Символ порта (по коду) | Категория | Причина |",
        "|---|---:|---|---|---|---|---|---|",
    ]
    for row in fx["divergences"]:
        lines.append(
            f"| {row['source']} | {row['update']} | `{row['record']}` | `{row['field']}` | "
            f"`{row['instruction']}` | `{row['port_symbol']}` | {row['category']} | {row['cause']} |"
        )

    lines += [
        "",
        "## Доказательство ветвления `DA7F -> 82C3` на `v17/map1-1.json` (исполнено в Unicorn)",
        "",
        "| Режим | Запись | Обн. | Инструкция | Ветвь | `[51E]` цель | `AI[owner]+19F1` |",
        "|---|---|---:|---|---|---|---:|",
    ]
    for mode_label, block in [("без `--ai`", no_ai), ("с `--ai`", with_ai)]:
        for uid_key in ("127", "601ac"):
            for ev in block["branch_log"][uid_key]:
                lines.append(
                    f"| {mode_label} | `{uid_key.upper()}` | {ev['update']} | `{ev['pc']}` | "
                    f"{ev['branch']} | `{ev['target_51e_uid']}` | {ev['ai_19f1']} |"
                )

    lines += [
        "",
        "## Доказательство разрыва на обновлении 31 по трём сидам (исполнено в Unicorn)",
        "",
        "| Seed | Оригинал `u=31` (`shift=0`) | Оригинал `u=31` (`+1` до `1E7EA`) | Порт `u=31` (`start-phantom-scene`) | Ветвь `2284C -> 22864` (`shift=0` / `+1`) |",
        "|---:|---|---|---|---|",
    ]
    for s in fx["u31_shift_proof"]:
        b0 = _summarize_u31_branch(s["orig_u31_events"])
        b1 = _summarize_u31_branch(s["shifted_u31_events"])
        lines.append(
            f"| {s['seed']} | `{tuple(s['orig_u31_rng'])}` | `{tuple(s['shifted_u31_rng'])}` | "
            f"`{tuple(s['port_u31_rng'])}` | `{b0}` / `{b1}` |"
        )

    lines += [
        "",
        "## Потребление случайных байт `9E41` / `9E55` по вызывающим (обновления 1–60, seed 0, оригинал)",
        "",
        "| Вызывающий | Число вызовов (u=1..60) |",
        "|---|---:|",
    ]
    for caller, count in sorted(fx["caller_totals_u1_60"].items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| `{caller}` | {count} |")

    lines += [
        "",
        "## Сводка по обновлениям 1–60 (seed 0: оригинал против `start-phantom-scene.json`)",
        "",
        "| Обн. | Оригинал `[19EB,19EC]` | Порт `[19EB,19EC]` | Дельта | Оригинал `(9E41,9E55)` | Порт `(9E41,9E55)` | Необычные вызывающие оригинала |",
        "|---:|---|---|---|---|---|---|",
    ]
    common = {"9E41@LE1:9124", "9E41@LE1:BE7A", "9E41@LE1:11B66", "9E55@LE1:11B73", "9E55@WRK3:1A1"}
    for row in fx["rng_by_update_u1_60"]:
        extra = [f"`{k}`×{v}" for k, v in sorted(row["callers"].items()) if k not in common]
        extra_s = ", ".join(extra) if extra else "—"
        lines.append(
            f"| {row['u']} | `{tuple(row['orig_rng'])}` | `{tuple(row['port_rng'])}` | "
            f"`({row['delta'][0]:+d}, {row['delta'][1]:+d})` | `({row['orig_9e41']}, {row['orig_9e55']})` | "
            f"`({row['port_9e41']}, {row['port_9e55']})` | {extra_s} |"
        )

    lines += [
        "",
        "## Тот же прогон без расстояния между блоками памяти (исполнено в Unicorn)",
        "",
        "| Seed | Совпало обновлений | Первое расхождение | Оригинал | Порт | Кто берёт байты в этом обновлении |",
        "|---:|---:|---:|---|---|---|",
    ]
    for z in fx["zero_phase_proof"]:
        calls = ", ".join(f"`{k}`×{v}" for k, v in z["callers"].items())
        lines.append(f"| {z['seed']} | {z['same_updates']} | {z['first_update']} | `{z['orig_rng']}` | `{z['port_rng']}` | {calls} |")
    lines += [
        "",
        "## Что сделать Claude",
        "",
        "1. Сделано 26.12: `Skirmish.VoicePhase` равен `F2 4A 7F 0D 39`, для старых сохранений — `OldVoice` (версия 19). `Skirmish.SingleStep` не менялся.",
        "2. Сделано 26.12: сверка старта ставит порту расстояния стенда, `start-phantom.json` пересобирать не нужно. Следующее расхождение, на обновлении 59, — в таблице выше (G151).",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="G133: map 1 start divergence audit")
    ap.add_argument("--write", action="store_true", help="Run Unicorn oracle and write fixture + report")
    ap.add_argument("--check", action="store_true", help="Re-run oracle (when NORTHWIND_GAME+NORTHWIND_DUMPS exist) and verify fixture + report")
    ap.add_argument("--game", default=None, help="Override NORTHWIND_GAME")
    ap.add_argument("--dump", default=None, help="Override NORTHWIND_DUMPS/v17/map1-1.json")
    args = ap.parse_args()

    if not args.write and not args.check:
        ap.error("Specify --write or --check")

    if args.write:
        game = resolve_game_dir(args.game)
        dump_path = resolve_dump_path(args.dump)
        fx = build_fixture(game, dump_path)
        FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE_PATH.write_text(json.dumps(fx, indent=2, ensure_ascii=False) + "\n")
        DOC_PATH.write_text(render_doc(fx))
        print(
            f"Wrote {FIXTURE_PATH.relative_to(ROOT)} and {DOC_PATH.relative_to(ROOT)} "
            f"(no_ai={fx['soak_without_ai']['units_matched']}/{fx['soak_without_ai']['units_total']}, "
            f"ai={fx['soak_with_ai']['units_matched']}/{fx['soak_with_ai']['units_total']}, "
            f"u31_exact={all(s['matches_port_exact'] for s in fx['u31_shift_proof'])})"
        )
        return 0

    # --check: re-execute Unicorn when game + dumps are available (Rule 1!)
    stored = json.loads(FIXTURE_PATH.read_text())
    has_game = bool(args.game or os.environ.get("NORTHWIND_GAME"))
    has_dump = bool(args.dump or os.environ.get("NORTHWIND_DUMPS"))
    if has_game and has_dump:
        game = resolve_game_dir(args.game)
        dump_path = resolve_dump_path(args.dump)
        fresh = build_fixture(game, dump_path)
        if fresh != stored:
            print("MISMATCH: freshly executed Unicorn fixture differs from stored fixture!", file=sys.stderr)
            return 1
        print("Unicorn oracle re-execution matched stored fixture byte-for-byte.")
    else:
        print("NORTHWIND_GAME/NORTHWIND_DUMPS not set: skipping live Unicorn re-execution, checking rendered doc.")

    expected_doc = render_doc(stored)
    actual_doc = DOC_PATH.read_text()
    if actual_doc != expected_doc:
        print(f"MISMATCH: {DOC_PATH.relative_to(ROOT)} is out of date with fixture.", file=sys.stderr)
        return 1
    print(f"OK: {DOC_PATH.relative_to(ROOT)} matches {FIXTURE_PATH.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
