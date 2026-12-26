"""The things of the hermits (docs/hermit-things.md): whole world steps of the original on the maps where a hermit holds an item or a rockfall.

Real loading, then 11087. "death": the holder of the items loses his health and drops them (12588). "gift": he and the player
know each other, his own two things are with him and the staff of Kochet is with the player, so he opens the way (FS:14F finds the
rockfall and the manuscript). "mercy": war, and the player takes the offer 26h. Recorded: the random indices of every step, a digest of
all the records every 10 steps, the items of the participants and the masks of the rockfall and of the manuscript.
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
from verify_build_events import masked
from verify_campaign_marks import BASE, STOP

DIGEST_EVERY = 10
STEPS = 300
DEATH_AT = 40
PARTICIPANT = 245
HERMITS = range(13, 22)
# map: (player, participant of the hermit)
DEATHS = {1: (0, 6), 2: (0, 6), 4: (0, 6), 5: (0, 7), 6: (0, 6), 7: (1, 6), 8: (0, 6), 9: (2, 6)}
# map: the manuscript and the two things the hermit asks for before the staff 8
WAYS = {1: (24, [6, 7]), 7: (25, [0x0E, 0x0D]), 9: (26, [0x0C, 0x0D])}
CASES = [("death", m) for m in DEATHS] + [(s, m) for s in ("gift", "mercy") for m in WAYS]
# (scene, map, bytes): the loader copies one item instead of 20 (2F57); the walk 11BE0 is replaced by "not found" (ZF = 1).
MUTATIONS = [("death", 6, (0x2F57, bytes.fromhex("b914000000"), bytes.fromhex("b901000000"))), ("gift", 1, (0x11BE0, None, bytes.fromhex("31c0c3")))]


def trace(game, scene, mission, mutation=None, look=None):
    owner, slot = DEATHS[mission]
    out = dict(map=mission, owner=owner, slot=slot, scene=scene, steps=STEPS)
    load = initializer(game)

    def patch(cpu):
        at, old, new = mutation
        if old and bytes(cpu.mem_read(BASE + at, len(old))) != old:
            raise ValueError("Mutation guard")
        cpu.mem_write(BASE + at, new)
        cpu.ctl_remove_cache(BASE, BASE + 0x40000)

    def initialize(cpu, *a, **k):
        done = load(cpu, *a, **k)
        if mutation:
            patch(cpu)
        return done

    def observe(cpu, state, case, player, place):
        run(cpu, 0x1E6C2)
        read = lambda a, n: bytes(cpu.mem_read(a, n))
        u = lambda a: struct.unpack("<I", read(a, 4))[0]
        pool, count = u(0x6AA), read(0x6C6, 1)[0]
        part = lambda o: 0x97A + PARTICIPANT * o

        def chain(o):
            at, end = u(part(o) + 14), u(part(o) + 9)
            while at != end:
                r = read(pool + at, 15)
                yield at, r
                at += u(pool + at + 16)

        def send(kind, other, receiver):
            cpu.mem_write(0x50000, bytes([kind]) + bytes(8) + bytes([other]) + bytes(22))
            for name in ("EAX", "ECX", "EDX", "ESI", "EBP"):
                cpu.reg_write(globals()["UC_X86_REG_" + name], 0)
            cpu.reg_write(UC_X86_REG_EBX, receiver)
            cpu.reg_write(UC_X86_REG_EDI, 0x50000)
            cpu.mem_write(0x80000, struct.pack("<I", STOP))
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.reg_write(UC_X86_REG_EFLAGS, 2)
            cpu.emu_start(BASE + 0xF000, STOP, count=10_000_000)

        # The loader reads 1024 bytes of the SCN; of the ninth participant (map 5) the last two items lie beyond, in what the memory held before (the fill A5h of the stand).
        if count > 8 and read(part(8) + 0xDF, 2) == b"\xa5\xa5":
            cpu.mem_write(part(8) + 0xDF, bytes(2))
        items = lambda: [read(part(o) + 0xCD, 20).hex() for o in range(count)]
        hermit = next(at for at, r in chain(slot) if r[0] == 3 and r[14] in HERMITS)
        out["hermit"], out["loaded"] = hermit, items()
        marks = None
        if scene != "death":
            scroll, own = WAYS[mission]
            trap = next(at for at, r in chain(slot) if (r[0], r[14]) == (3, 2))
            page = next(at for at, r in chain(slot) if (r[0], r[14]) == (3, scroll))
            marks = lambda: read(pool + trap + 0x22, 4).hex() + read(pool + page + 0x28, 4).hex()
            out.update(trap=trap, scroll=page)
        if scene == "gift":
            cpu.mem_write(part(slot) + 0xB9 + owner, b"\1")
            cpu.mem_write(part(owner) + 0xB9 + slot, b"\1")
            cpu.mem_write(part(slot) + 0xCD, bytes(own) + bytes(18))
            cpu.mem_write(part(owner) + 0xCD, b"\x08" + bytes(19))
        elif scene == "mercy":
            send(5, slot, owner)
            if read(part(slot) + 0xB9 + owner, 1) != b"\2":
                raise ValueError("No war")
            entry = part(owner) + 0x34 + 14 * 7  # the last place of the queue of the player: the answer to 25h as the window leaves it
            cpu.mem_write(entry, b"\x26" + bytes(8) + bytes([slot]) + bytes(4))
        out["start"] = list(read(0x19EB, 3))
        sizes, rng, digests, masks, held, step = {}, [], [], [], [], [0]

        def digest():
            h = hashlib.sha256()
            for at, r in sorted(x for o in range(count) for x in chain(o)):
                kind = (r[0], r[14])
                if kind not in sizes:
                    sizes[kind] = read(u(0x6CE + r[0] * 86) + r[14] * 171, 1)[0]
                h.update(struct.pack("<I", at) + masked(read(pool + at, sizes[kind])))
            return h.hexdigest()[:16]

        def end(uc, *_):
            step[0] += 1
            if step[0] > STEPS:
                return
            rng.append(read(0x19EB, 3).hex())
            if marks:
                masks.append(marks())
            if step[0] % DIGEST_EVERY == 0:
                digests.append(digest())
                held.append(hashlib.sha256("".join(items()).encode()).hexdigest()[:16])
            if look:
                look(step[0], {at: read(pool + at, sizes.get((r[0], r[14]), 50)) for o in range(count) for at, r in chain(o)})
            if scene == "death" and step[0] == DEATH_AT:
                cpu.mem_write(pool + hermit + 0x19, b"\0")

        hook = cpu.hook_add(UC_HOOK_CODE, end, begin=BASE + 0x110BD, end=BASE + 0x110BD)
        cpu.ctl_remove_cache(BASE, BASE + 0x40000)
        for _ in range(0, STEPS, 50):
            run(cpu, 0x11087, eax=50, count=0)
        cpu.hook_del(hook)
        changes = [[n, m] for n, m in enumerate(masks) if not n or masks[n - 1] != m]
        fallen = sorted([r[14], u(pool + at + 4) >> 5, u(pool + at + 8) >> 5] for at, r in chain(slot) if r[0] == 0)
        out.update(rng="".join(rng), digests=digests, held=held, masks=changes, items=items(), fallen=fallen)
        return False

    core.generate(game, players=(owner,), route=(mission,), initialize=initialize if mutation else load, observe=observe)
    return out


def generate(game):
    return dict(
        format_version=1,
        digest_every=DIGEST_EVERY,
        death_at=DEATH_AT,
        sources={n: hashlib.sha256((game / n).read_bytes()).hexdigest() for n in ["NORWIND.EXE", "ARMY__03.DAT", "ARMY__03.WRK"]},
        rows=[trace(game, s, m) for s, m in CASES],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
