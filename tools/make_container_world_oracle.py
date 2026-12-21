"""C115: 300 genuine mission frames, a broken jug, real phantom creation and D895.

Based on G17's read-only host. Vitals, movement prefix and generic idle continuation execute without patches;
only visual redraw/effect/fog and the existing C93 service boundaries are recorded.
No attack/movement is claimed: after removal the other owner's chain is empty.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *
from analyze_executable import analyze
from fs_initialization_audit import load_verified_exe
from make_world_step_extended_oracle import _make_base_env
from verify_campaign_marks import BASE

MUTATIONS = [(0x2C9F, 0xFA, 0xFB), (0x2BC8, 4, 3), (0x2C20, 7, 15)]
FIELDS = [
    (0x10, 1),
    (0x13D, 1),
    (0x17F, 4),
    (0x19E4, 7),
    (0x1C4D, 3),
    (0x1CA9, 4),
    (0x1C61, 1),
    (0x908E, 1),
    (0x19E0, 4),
    (0x19EB, 2),
]


def generate(game, damage=7, seed=0, mutation=None):
    raw, _, objects = load_verified_exe(game)
    le2, le3 = objects[1]["payload"], objects[2]["payload"]
    report, _ = analyze(game)
    o, trace, mem = _make_base_env(game, le2, le3, report["fs_assignments"])
    cpu = o.cpu
    dat = (game / "ARMY__03.DAT").read_bytes()
    wrk = bytearray((game / "ARMY__03.WRK").read_bytes())
    d, w = 0x330000, 0x340000
    if mutation:
        at, old, new = mutation
        if wrk[at] != old:
            raise ValueError("Mutation guard")
        wrk[at] = new
    cpu.mem_write(d, dat)
    cpu.mem_write(w, bytes(wrk))
    o.put32(0x6CA + 3 * 86 + 4, d + 2)
    o.put32(0x6CA + 3 * 86 + 9, w)
    o.put32(0x6CA + 3 * 86 + 13, d + 2 + int.from_bytes(dat[:2], "little"))
    o.put32(0x6C6, 2)
    cpu.mem_write(0x6C7, b"\x04")
    o.put32(0x142, 2)
    o.put32(0x6C8, 0)
    cpu.mem_write(0x19EB, bytes([seed]))
    cpu.mem_write(0x19EC, bytes([seed ^ 90]))
    pool = 0x60000
    cpu.mem_write(pool, bytes(0x20000))
    size = dat[2 + 33 * 171]
    r = bytearray(size)
    r[0] = 3
    r[3] = 0
    r[13] = 1
    r[14] = 33
    r[25] = r[26] = 100
    r[20] = 0x80
    r[16:20] = struct.pack("<I", size)
    r[4:12] = struct.pack("<II", 240, 240)
    cpu.mem_write(pool + 64, bytes(r))
    cpu.mem_write(pool + 64 + size, b"\0" * 64)
    for owner, start, end in [(0, 64, 64 + size), (1, 0x10000, 0x10000)]:
        p = 0x97A + owner * 245
        cpu.mem_write(p, bytes(245))
        o.put32(p + 5, pool + start)
        o.put32(p + 9, end)
        o.put32(p + 14, start)
        o.put32(p + 36, 2, 3, 98, 40)
        cpu.mem_write(p + 0xB9, b"\x04\x04")
    o.put32(0x1974, 0)
    cpu.mem_write(0x1971, b"\x01")
    o.put32(0x6BA, 0x360000)
    cpu.mem_write(0x360000, bytes(2 * 0x1A35))
    o.put32(0x6B2, 0x350000)
    o.put32(0x19E0, 0x350000)
    cpu.mem_write(0x350000, b"\xff" * 34)
    # Explicit visual/service boundaries; the allocator, placement, occupancy,
    # removal, appearance, action dispatch and D895 remain original machine code.
    for target in [0x81D9, 0x9727, 0x9F38]:
        cpu.mem_write(BASE + target, b"\xc3")
        cpu.hook_add(
            UC_HOOK_CODE,
            lambda u, pc, sz, data: trace.append(pc - BASE),
            begin=BASE + target,
            end=BASE + target,
        )
    # Seed the footprint (1x1 jug) as the loaded map does.
    o.put32(mem["occ"] + mem["plane_sz"] + (7 * 32 + 7) * 4, 64)
    hits = {a: 0 for a in [0xA758, 0xD895, 0x98CC, 0x10AD2, 0x43E5]}
    for at in hits:
        cpu.hook_add(
            UC_HOOK_CODE,
            lambda u, pc, sz, data, at=at: (hits.__setitem__(at, hits[at] + 1), trace.append(at)),
            begin=BASE + at,
            end=BASE + at,
        )
    frames = []
    for frame in range(300):
        if frame == damage:
            cpu.mem_write(pool + 64 + 25, b"\0")
        trace.clear()
        cpu.mem_write(0x19E4, bytes([(frame * 2) & 255]))
        o.put32(0x1C35, 0)
        cpu.reg_write(UC_X86_REG_ESP, 0x88000)
        cpu.emu_start(BASE + 0x319F, BASE + 0x3221, count=4000000)
        if cpu.reg_read(UC_X86_REG_EIP) != BASE + 0x3221 or cpu.reg_read(UC_X86_REG_ESP) != 0x88000:
            raise ValueError(("Frame", frame))
        output = (
            bytes(cpu.mem_read(0x97A, 490))
            + bytes(cpu.mem_read(pool, 0x20000))
            + bytes(cpu.mem_read(mem["occ"], 3 * mem["plane_sz"]))
            + b"".join(bytes(cpu.mem_read(a, n)) for a, n in FIELDS)
        )
        frames.append(
            dict(
                sha256=hashlib.sha256(output).hexdigest(),
                pool_sha256=hashlib.sha256(bytes(cpu.mem_read(pool, 0x20000))).hexdigest(),
                participants_sha256=hashlib.sha256(bytes(cpu.mem_read(0x97A, 490))).hexdigest(),
                occupancy_sha256=hashlib.sha256(
                    bytes(cpu.mem_read(mem["occ"], 3 * mem["plane_sz"]))
                ).hexdigest(),
                counters="".join(bytes(cpu.mem_read(a, n)).hex() for a, n in FIELDS),
                jug=bytes(cpu.mem_read(pool + 64, size)).hex(),
                phantom=bytes(cpu.mem_read(pool + 0x10000, 51)).hex(),
                trace=list(trace),
                jug_hp=cpu.mem_read(pool + 64 + 25, 1)[0],
                end0=struct.unpack("<I", cpu.mem_read(0x983, 4))[0],
                end1=struct.unpack("<I", cpu.mem_read(0xA78, 4))[0],
            )
        )
    return dict(
        format_version=1,
        source_sha256={
            name: hashlib.sha256((game / name).read_bytes()).hexdigest()
            for name in ["NORWIND.EXE", "ARMY__03.DAT", "ARMY__03.WRK"]
        },
        damage=damage,
        seed=seed,
        fields=[list(t) for t in FIELDS],
        frames=frames,
        hits={f"{a:X}": n for a, n in hits.items()},
        jug_size=size,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    p.add_argument("--damage", type=int, default=7)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game, a.damage, a.seed), separators=(",", ":")) + "\n")
