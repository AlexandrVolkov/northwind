"""The participants of the AI on the maps 1 to 10 (docs/ai-maps.md): 15000 whole updates of the original (14 minutes of the game).

Real 319F frames of the stand of verify_start_phantom (no sound: 1416B leaves the third random stream alone), nobody of the player on
the map and no orders. Recorded: the three random indices of every update, every 60 updates a digest of all the records of the pool and of the fog,
and the buildings laid by the AI.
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
from verify_build_events import masked
from verify_campaign_marks import BASE
from verify_start_phantom import BOUNDARIES

UPDATES = 15000
DIGEST_EVERY = 60
OWNERS = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 1, 8: 0, 9: 2, 10: 0}
SCREEN = 0x5000000
# The fog is not opened at the end of a step (72B3); it is not opened on the first turn of an object (81D9).
MUTATIONS = [(0x72B3, bytes.fromhex("e8860e0000"), b"\x90" * 5), (0x81D9, bytes.fromhex("e860ffffff"), b"\x90" * 5)]


def trace(game, mission, updates=UPDATES, mutation=None, look=None, sound=None):
    owner = OWNERS[mission]
    out = dict(map=mission, owner=owner)
    load = initializer(game)

    def initialize(cpu, *a, **k):
        done = load(cpu, *a, **k)
        cpu.mem_write(L3 + 0x9090, bytes([sound is not None]))  # 3396 loads ARMY__xx.FX between the armies
        cpu.mem_write(0x30000, bytes(4096))  # the ninth participant of map 5 lies partly beyond the 1024 bytes the loader reads
        return done

    def observe(cpu, state, case, player, place):
        cpu.mem_write(L3 + 0x9090, b"\0")  # the driver is not run
        run(cpu, 0x1E6C2)
        read = lambda a, n: bytes(cpu.mem_read(a, n))
        u = lambda a: struct.unpack("<I", read(a, 4))[0]
        pool, sizes = u(0x6AA), {}
        cpu.mem_map(SCREEN, 0x200000)
        cpu.mem_write(0x68E, struct.pack("<I", SCREEN))  # 6BC1 writes the text of the autosave there

        def objects():
            for o in range(read(0x6C6, 1)[0]):
                at, end = u(0x988 + o * 245), u(0x983 + o * 245)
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
            h.update(read(u(0x18DA), u(0x18DE) * u(0x18E2)))  # the fog: 1EBEF looks for places nobody has seen
            return h.hexdigest()[:16]

        if mutation:
            at, old, new = mutation
            if read(BASE + at, len(old)) != old:
                raise ValueError("Mutation guard")
            cpu.mem_write(BASE + at, new)
        cpu.mem_write(0x19EB, bytes(3))
        for o in range(read(0x6C6, 1)[0]):  # nothing behind the last object of a chain: CD64 reads there
            end = u(0x983 + o * 245)
            cpu.mem_write(pool + end, bytes((end | 0xFFFF) + 1 - end))
        for at in list(BOUNDARIES) + [0xC06E, 0xC0A4]:
            cpu.mem_write(BASE + at, b"\xc3")
        cpu.mem_write(0x1C89, b"\0")
        cpu.mem_write(L3 + 4, b"\0")
        rng, digests, laid, now = [], [], [], [0]
        digest()

        def lay(uc, *_):  # B168: A758 of the builder has made the building (ZF)
            if uc.reg_read(UC_X86_REG_EFLAGS) & 0x40:
                r = read(uc.reg_read(UC_X86_REG_EDI), 15)
                laid.append([now[0], r[3], r[0], r[14], struct.unpack_from("<I", r, 4)[0] >> 5, struct.unpack_from("<I", r, 8)[0] >> 5])

        banks = {u(0x6DB + k * 86): k for k in range(8)}
        banks[u(0x191E)] = 255  # WORK.FX

        def play(uc, *_):  # 1416B: the bank ESI, the number AX, the cell ECX, EDX
            r = [uc.reg_read(x) for x in (UC_X86_REG_ESI, UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX)]
            sound(now[0], banks[r[0]], r[1] & 0xFFFF, r[2], r[3])

        hook = cpu.hook_add(UC_HOOK_CODE, lay, begin=BASE + 0xB168, end=BASE + 0xB168)
        if sound:
            cpu.hook_add(UC_HOOK_CODE, play, begin=BASE + 0x1416B, end=BASE + 0x1416B)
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
                if look:
                    look(now[0], {at: read(pool + at, sizes.get((r[0], r[14]), 50)) for at, r in objects()}, [read(u(0x6BA) + o * 0x1A35, 0x1A35) for o in range(read(0x6C6, 1)[0])])
        cpu.hook_del(hook)
        out.update(rng="".join(rng), digests=digests, laid=laid)
        return False

    core.generate(game, players=(owner,), route=(mission,), initialize=initialize, observe=observe)
    return out


def generate(game):
    return dict(
        format_version=1,
        updates=UPDATES,
        digest_every=DIGEST_EVERY,
        sources={n: hashlib.sha256((game / n).read_bytes()).hexdigest() for n in ["NORWIND.EXE", "ARMY__01.WRK", "ARMY__02.WRK", "ARMY__03.WRK"]},
        rows=[trace(game, m) for m in OWNERS],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
