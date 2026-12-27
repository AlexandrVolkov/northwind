"""What a laid building changes at once (docs/build-events.md): 1020 whole updates of map 1 in the original.

Real 319F frames of the stand of verify_start_phantom (no sound: 1416B leaves the third random stream alone). Recorded: the three
random indices of every update, the calls of A6AE and, every 60 updates, a digest of all the records of the pool and the state of the
development tree of the participant 3.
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
from verify_start_phantom import BOUNDARIES, GOAL, SEEDS

UPDATES = 1020
DIGEST_EVERY = 60
NOPS = b"\x90" * 5
# The call of A6AE (kind 1) at the end of the builder AFDB taken away; the kind changed to 2.
MUTATIONS = [(0xB1BD, bytes.fromhex("e8ecf4ffff"), NOPS), (0xB1BB, b"\xb4\x01", b"\xb4\x02")]


def masked(record):
    """Without the pool links +10..+13 and the references +1C..+1F, +28..+2B; the castle also without the second corner of the order
    of building +2D..+30, where 22F82 leaves what the registers held."""
    r = bytearray(record)
    for at in (0x10, 0x1C) if len(r) == 41 else (0x10, 0x1C, 0x28):  # 41 bytes: a producer, +28 counts his work
        r[at : at + 4] = bytes(len(r[at : at + 4]))
    if (r[0], r[14]) in ((1, 2), (2, 2)):
        r[0x2D:0x31] = bytes(4)
    if (r[0], r[14]) in ((1, 15), (1, 17), (2, 10), (2, 8)):  # the worker keeps the reference of +1C there
        r[0x32:0x36] = bytes(4)
    return bytes(r)


def trace(game, seed, updates=UPDATES, mutation=None):
    out = {}

    def observe(cpu, state, case, player, place):
        run(cpu, 0x1E6C2)
        read = lambda a, n: bytes(cpu.mem_read(a, n))
        u = lambda a: struct.unpack("<I", read(a, 4))[0]
        pool = u(0x6AA)
        sizes = {}

        def objects():
            for owner in range(read(0x6C6, 1)[0]):
                at, end = u(0x988 + owner * 245), u(0x983 + owner * 245)
                while at != end:
                    r = read(pool + at, 15)
                    yield at, r
                    at += u(pool + at + 16)

        def digest():
            h = hashlib.sha256()
            for at, r in sorted(objects()):
                kind = (r[0], r[14])
                if kind not in sizes:
                    sizes[kind] = read(u(0x6CE + r[0] * 86) + r[14] * 171, 1)[0]
                h.update(struct.pack("<I", at) + masked(read(pool + at, sizes[kind])))
            return h.hexdigest()[:16]

        def tree():
            # Entries of 16 bytes and +F pairs up to the FFh in +1: +0 the item, +1 its kind, +2 what it waits for.
            at, state = u(0x6DF + 2 * 86 + 3 * 4), b""
            while read(at + 1, 1) != b"\xff":
                state += read(at, 3)
                at += 16 + 2 * read(at + 15, 1)[0]
            return state.hex()

        hero = next(at for at, r in objects() if (r[0], r[3], r[14]) == (2, 0, 20))
        if mutation:
            at, old, new = mutation
            if read(BASE + at, len(old)) != old:
                raise ValueError("Mutation guard")
            cpu.mem_write(BASE + at, new)
        cpu.mem_write(0x19EB, bytes([seed] * 3))
        for at in BOUNDARIES:
            cpu.mem_write(BASE + at, b"\xc3")
        cpu.mem_write(0x1969, struct.pack("<I", pool + hero))
        cpu.mem_write(0x1C89, b"\0")
        cpu.mem_write(L3 + 4, b"\x09")
        cpu.mem_write(0x1955, struct.pack("<II", GOAL[0] * 32 + 16, GOAL[1] * 32 + 16))
        cpu.mem_write(0x19C0, b"\x48")
        run(cpu, 0x4D50)
        cpu.mem_write(L3 + 4, b"\0")
        rng, digests, trees, events, now = [], [], [], [], [0]

        def event(uc, *_):
            ax = uc.reg_read(UC_X86_REG_EAX)
            back = struct.unpack("<I", uc.mem_read(uc.reg_read(UC_X86_REG_ESP), 4))[0] - BASE
            owner = uc.mem_read(uc.reg_read(UC_X86_REG_ESI) + 3, 1)[0]
            events.append([now[0], owner, ax >> 8 & 255, ax & 255, f"{back:X}"])

        hook = cpu.hook_add(UC_HOOK_CODE, event, begin=BASE + 0xA6AE, end=BASE + 0xA6AE)
        cpu.ctl_remove_cache(BASE, BASE + 0x40000)
        for frame in range(updates * 2):
            now[0] = frame // 2 + 1
            cpu.mem_write(0x19E4, bytes([((frame + 1) * 2) & 255]))
            cpu.mem_write(0x1C35, bytes(4))
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.emu_start(BASE + 0x319F, BASE + 0x3221, count=5_000_000)
            if cpu.reg_read(UC_X86_REG_EIP) != BASE + 0x3221 or cpu.reg_read(UC_X86_REG_ESP) != 0x80000:
                raise ValueError(("Frame", frame))
            if frame % 2:
                rng.append(read(0x19EB, 3).hex())
                if now[0] % DIGEST_EVERY == 0:
                    digests.append(digest())
                    trees.append(tree())
        cpu.hook_del(hook)
        out.update(seed=seed, rng="".join(rng), digests=digests, trees=trees, events=events)
        return False

    core.generate(game, players=(0,), route=(1,), initialize=initializer(game), observe=observe)
    return out


def generate(game):
    return dict(
        format_version=1,
        updates=UPDATES,
        digest_every=DIGEST_EVERY,
        goal=GOAL,
        sources={
            n: hashlib.sha256((game / n).read_bytes()).hexdigest()
            for n in ["NORWIND.EXE", "ARMY__02.DAT", "ARMY__02.WRK", "SCENA_01.SCN", "MAP_1_01.OBE"]
        },
        rows=[trace(game, seed) for seed in SEEDS],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
