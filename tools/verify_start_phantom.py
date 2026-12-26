"""C124: the SCN phantom on map 1, real WRK/motion/paths in bounded 319F frames.

Only presentation, cursor and player-input dispatch are recorded boundaries.
FS:1D is NOT a drawing-only sink: 81D9 writes occupancy, so it executes for real.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *
import verify_campaign_revisit as core
from campaign_runtime import initializer, run
from scenario_full_load import L3
from verify_campaign_marks import BASE

SEEDS = [0, 1, 255]
GOAL = [13, 29]
CELLS = [(13, 29), (17, 31), (12, 29), (14, 29), (13, 28), (13, 30), (15, 29)]
BOUNDARIES = [
    0x114E8,
    0x3F79,
    0x390E,
    0x44C0,
    0xF5CE,
    0x1D616,
    0x1DDCD,
    0xA1D1,
    0x9F38,
    0x3FA1,
    0x1495C,
    0xE08B,
    0x3DB5,
    0x3D67,
    0x3DF2,
    0x3D40,
    0xA4A9,
]
MUTATIONS = [(0x24F, 0x74, 0x75), (0x296, 0x4E, 0x46), (0x292, 7, 15)]


def generate(game, updates=300, mutation=None, profiles=None):
    rows = []
    for seed, moving in profiles or [(s, m) for s in SEEDS for m in [False, True]]:

        def observe(cpu, state, case, player, place):
            # 338E: restore the player's character before ordinary play, as in the real path.
            run(cpu, 0x1E6C2)
            read = lambda a, n: bytes(cpu.mem_read(a, n))
            u = lambda a: struct.unpack("<I", read(a, 4))[0]
            pool = u(0x6AA)
            limit = read(0x6C6, 1)[0] * 65536

            def objects():
                for owner in range(read(0x6C6, 1)[0]):
                    at = u(0x988 + owner * 245)
                    end = u(0x983 + owner * 245)
                    for _ in range(4096):
                        if at == end:
                            break
                        yield at, read(pool + at, 15)
                        stride = u(pool + at + 16)
                        if not stride:
                            raise ValueError("Object chain")
                        at += stride
                    else:
                        raise ValueError("Object loop")

            phantom = next(at for at, r in objects() if (r[0], r[3], r[14]) == (3, 0, 3))
            hero = next(at for at, r in objects() if (r[0], r[3], r[14]) == (2, 0, 20))
            size = read(u(0x6CE + 3 * 86) + 3 * 171, 1)[0]
            wrk = u(0x6CA + 3 * 86 + 9)
            if mutation:
                at, old, new = mutation
                if read(wrk + at, 1)[0] != old:
                    raise ValueError("WRK mutation guard")
                cpu.mem_write(wrk + at, bytes([new]))

            def tag(ref):
                if ref == 0:
                    return ""
                if ref + 15 > limit:
                    return "invalid:" + str(ref)
                r = read(pool + ref, 15)
                return f"{r[3]}:{r[0]}:{r[14]}"

            def snapshot():
                r = read(pool + phantom, size)
                w = u(0x18DE)
                planes = u(0x18CE)
                plane = w * w * 4
                return dict(
                    raw=r.hex(),
                    hero=[u(pool + hero + 4), u(pool + hero + 8), read(pool + hero + 25, 1)[0]],
                    target=tag(struct.unpack_from("<I", r, 28)[0]),
                    active=any(at == phantom for at, _ in objects()),
                    occupancy=[
                        tag(u(planes + p * plane + (y * w + x) * 4)) for p in range(3) for x, y in CELLS
                    ],
                    occupancy_sha256=hashlib.sha256(read(planes, plane * 3)).hexdigest(),
                    rng=list(read(0x19EB, 2)),
                    time=u(0x1CA9),
                )

            cpu.mem_write(0x19EB, bytes([seed, seed]))
            loaded = snapshot()
            for at in BOUNDARIES:
                cpu.mem_write(BASE + at, b"\xc3")
            if moving:
                cpu.mem_write(0x1969, struct.pack("<I", pool + hero))
                cpu.mem_write(0x1C89, b"\0")
                cpu.mem_write(L3 + 4, b"\x09")
                cpu.mem_write(0x1955, struct.pack("<II", GOAL[0] * 32 + 16, GOAL[1] * 32 + 16))
                cpu.mem_write(0x19C0, b"\x48")
                run(cpu, 0x4D50)
                cpu.mem_write(L3 + 4, b"\0")
            stages = []
            current = {}
            hits = {a: 0 for a in [0xD895, 0x43E5, 0x98CC, 0x9E41, 0x9E55]}
            handles = []
            for offset, name in [
                (0x246, "before"),
                (0x255, "redraw"),
                (0x25B, "prefix"),
                (0x261, "vitals"),
                (0x27F, "unit"),
                (0x29A, "after"),
            ]:

                def stage(uc, pc, sz, data, name=name):
                    if uc.reg_read(UC_X86_REG_ESI) != pool + phantom:
                        return
                    if name == "before":
                        current.clear()
                    current[name] = read(pool + phantom, size).hex()
                    if name == "unit":
                        current["al_before"] = uc.reg_read(UC_X86_REG_EAX) & 255
                    if name == "after":
                        current["al_after"] = uc.reg_read(UC_X86_REG_EAX) & 255
                        stages.append(dict(current))
                        current.clear()

                handles.append(cpu.hook_add(UC_HOOK_CODE, stage, begin=wrk + offset, end=wrk + offset))
            for at in hits:
                handles.append(
                    cpu.hook_add(
                        UC_HOOK_CODE,
                        lambda uc, pc, sz, data, at=at: hits.__setitem__(at, hits[at] + 1),
                        begin=BASE + at,
                        end=BASE + at,
                    )
                )
            cpu.ctl_remove_cache(BASE, BASE + 0x40000)
            cpu.ctl_remove_cache(wrk, wrk + 0x4000)
            frames = []
            for frame in range(updates * 2):
                cpu.mem_write(0x19E4, bytes([((frame + 1) * 2) & 255]))
                cpu.mem_write(0x1C35, bytes(4))
                cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                cpu.emu_start(BASE + 0x319F, BASE + 0x3221, count=5_000_000)
                if cpu.reg_read(UC_X86_REG_EIP) != BASE + 0x3221 or cpu.reg_read(UC_X86_REG_ESP) != 0x80000:
                    raise ValueError(("Frame", frame))
                if frame % 2:
                    frames.append(snapshot())
            for h in handles:
                cpu.hook_del(h)
            rows.append(
                dict(
                    seed=seed,
                    moving=moving,
                    goal=GOAL,
                    cells=[list(c) for c in CELLS],
                    loaded=loaded,
                    frames=frames,
                    stages=stages,
                    hits={f"{a:X}": n for a, n in hits.items()},
                )
            )
            return False

        core.generate(game, players=(0,), route=(1,), initialize=initializer(game), observe=observe)
    return dict(
        format_version=1,
        sources={
            n: hashlib.sha256((game / n).read_bytes()).hexdigest()
            for n in ["NORWIND.EXE", "ARMY__03.DAT", "ARMY__03.WRK", "SCENA_01.SCN", "MAP_1_01.OBE"]
        },
        rows=rows,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    p.add_argument("--updates", type=int, default=300)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game, a.updates), separators=(",", ":")) + "\n")
