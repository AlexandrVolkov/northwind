"""The siege of a settlement of the player on the maps 2, 7 and 9 (docs/siege.md): whole world steps of the original.

Real loading, war by F000, a small castle with a gate and a tower (A758, and 43E5 as
every caller of A758 does), a troop of the slot 3 against it, then 11087. Recorded: the random indices of every step and, every 50 steps,
a digest of all the records of the pool; the changes of the owner and the ends of the buildings show what has happened.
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

DIGEST_EVERY = 50
OWNERS = {2: 0, 7: 1, 9: 2}
# (template, x and y from the castle, the building ordered to be attacked: 0 the castle, 1 the gate, 2 the tower).
GUARD = [(14, 0, 4), (13, -3, 4)]
SMALL = [(0, 0, 6), (0, 1, 6), (1, -1, 7), (1, 2, 7), (16, 0, 9)]
STORM = [(0, x, 7) for x in range(-4, 5)] + [(1, x, 8) for x in range(-3, 4)] + [(16, -4, 10), (16, 0, 10), (16, 4, 10)]
# The buildings are nearly down: the tower and the castle are to be taken or razed.
FALL = [(0, x, 6) for x in range(-5, 6)] + [(1, x, 7) for x in range(-3, 4)] + [(16, -4, 9), (16, 4, 9)]
SCENES = {
    "idle": (600, [(*t, None) for t in SMALL]),
    "gate": (600, [(*t, 1) for t in SMALL]),
    "fall": (2000, [(*t, {0: 2, 1: 1, 16: 0}[t[0]]) for t in FALL]),
    "storm": (3000, [(*t, 0 if t[0] == 16 else 1 + n % 2) for n, t in enumerate(STORM)]),
}
# (scene, map, steps, bytes): 8E0E is reached at +19 of 1 and less instead of 2; the laboratory does not clear the dword behind its record (CD6A).
MUTATIONS = [("storm", 7, 650, (0x916C, b"\x02", b"\x01")), ("storm", 2, 1600, (0xCD6A, bytes.fromhex("c7467300000000"), b"\x90" * 7))]


def trace(game, mission, scene, steps=None, mutation=None, look=None):
    owner = OWNERS[mission]
    length, troop = SCENES[scene]
    steps = steps or length
    out = dict(map=mission, owner=owner, scene=scene, steps=steps, actors=[])

    def observe(cpu, state, case, player, place):
        run(cpu, 0x1E6C2)
        read = lambda a, n: bytes(cpu.mem_read(a, n))
        u = lambda a: struct.unpack("<I", read(a, 4))[0]
        pool, width, planes = u(0x6AA), u(0x18DE), u(0x18CE)

        def call(entry, **regs):
            for name in ("EAX", "EBX", "ECX", "EDX", "ESI", "EDI", "EBP"):
                cpu.reg_write(globals()["UC_X86_REG_" + name], regs.get(name, 0))
            cpu.mem_write(0x80000, struct.pack("<I", STOP))
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.reg_write(UC_X86_REG_EFLAGS, 2)
            cpu.emu_start(BASE + entry, STOP, count=10_000_000)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
                raise ValueError(("Call", mission, hex(entry)))
            return cpu.reg_read(UC_X86_REG_EDI)

        if mutation:
            at, old, new = mutation
            if read(BASE + at, len(old)) != old:
                raise ValueError("Mutation guard")
            cpu.mem_write(BASE + at, new)
            cpu.ctl_remove_cache(BASE, BASE + 0x40000)
        cpu.mem_write(0x50000, b"\x05" + bytes(8) + b"\x03" + bytes(22))
        call(0xF000, EBX=owner, EDI=0x50000)
        if [read(0x97A + 245 * i + 0xB9 + j, 1)[0] for i, j in ((3, owner), (owner, 3))] != [2, 2]:
            raise ValueError("No war")
        template = lambda k: u(0x6CE + 2 * 86) + 171 * k

        def free(k, x, y):
            t = template(k)
            w, h = read(t + 3, 2)
            cells = [(i, j) for i in range(x - w // 2, x - w // 2 + w) for j in range(y - h // 2, y - h // 2 + h)]
            if any(u(planes + 4 * ((width + j) * width + i)) for i, j in cells):
                return False
            # 91C5: the ground whose class has 0 in DAT[58h + class] takes the health of a unit that stands on it.
            kinds = [read(u(0x18FE) + 8 * (u(u(0x18EE) + 4 * (j * width + i)) & 0xFFFF), 1)[0] & 7 for i, j in cells]
            return k in (2, 13, 14) or all(read(t + 0x58 + c, 1)[0] for c in kinds)

        def taken():
            # The units of the map write their footprints only in their first step.
            cells = set()
            for o in range(read(0x6C6, 1)[0]):
                at, end = u(0x988 + o * 245), u(0x983 + o * 245)
                while at != end:
                    r = read(pool + at, 15)
                    if r[13] & 3 == 1:
                        cells.add((u(pool + at + 4) // 32, u(pool + at + 8) // 32))
                    at += u(pool + at + 16)
            return cells

        def spawn(k, slot, x, y):
            w, h = read(template(k) + 3, 2)
            at = call(0xA758, EAX=2 + 256 * slot, EBX=k + 256, ECX=x * 32 + w % 2 * 16, EDX=y * 32 + h % 2 * 16)
            if (r := read(at, 15))[0] != 2 or r[3] != slot or r[14] != k:
                raise ValueError(("Spawn", k, x, y))
            call(0x43E5, EAX=at - pool, ESI=at)  # B181: whoever calls A758 writes the footprint
            return at

        if mission == 2:
            x, y = next((i, j) for i in range(40, 80) for j in range(40, 80) if free(2, i, j))
            castle = spawn(2, owner, x, y)
        else:
            castle = pool + u(0x988 + owner * 245)
            while read(castle + 14, 1)[0] != 2:
                castle += u(castle + 16)
            x, y = u(castle + 4) // 32, u(castle + 8) // 32
        around = lambda x, y: {(i, j) for i in range(x - 1, x + 2) for j in range(y - 1, y + 2)} if k in (13, 14, 16) else {(x, y)}
        actors = [(castle, 2, owner, x, y, None)]
        for k, dx, dy, goal in [(*g, None) for g in GUARD] + troop:
            slot = owner if k in (13, 14) else 3
            places = sorted((abs(i - x - dx) + abs(j - y - dy), i, j) for i in range(x - 9, x + 10) for j in range(y + 3, y + 16))
            units = taken()
            _, i, j = next(c for c in places if free(k, c[1], c[2]) and not (units & around(c[1], c[2])))
            actors.append((spawn(k, slot, i, j), k, slot, i, j, goal))
        for at, k, slot, i, j, goal in actors:
            if goal is not None:  # 485D..4864: the order to attack
                cpu.mem_write(at + 0x1C, struct.pack("<I", actors[goal][0] - pool))
                order = 0x58 if scene == "fall" and k == 0 else 0x50  # the soldiers of «fall» take the building instead
                cpu.mem_write(at + 0x14, bytes([read(at + 0x14, 1)[0] & 7 | order]))
            if scene == "fall" and k in (2, 13, 14):
                cpu.mem_write(at + 0x19, bytes([read(template(k) + 0x46, 1)[0] + 6]))
            if k == 16 and scene in ("storm", "fall"):  # a crew: the militiaman (template 0 of the army 2) has gone aboard
                cpu.mem_write(at + 0x31, b"\0\2")
            size = read(template(k), 1)[0]
            out["actors"].append(dict(place=at - pool, k=k, slot=slot, x=i, y=j, goal=goal, raw=read(at, size).hex()))
        out["start"] = list(read(0x19EB, 3))
        sizes, rng, digests, events, step = {}, [], [], [], [0]
        buildings = {at: n for n, (at, k, *_) in enumerate(actors) if k in (2, 13, 14)}
        seen = {at: (read(at + 3, 1)[0], True) for at in buildings}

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
            return h.hexdigest()[:16]

        def end(uc, *_):
            step[0] += 1
            if step[0] > steps:
                return
            rng.append(read(0x19EB, 3).hex())
            for at, n in buildings.items():
                now = (read(at + 3, 1)[0], seen[at][1] and struct.unpack("b", read(at + 0x19, 1))[0] > 0)
                if now != seen[at] and seen[at][1]:
                    events.append([step[0], n, now[0], now[1]])
                    seen[at] = now
            if step[0] % DIGEST_EVERY == 0:
                digests.append(digest())
            if look:
                look(step[0], {at: read(pool + at, sizes.get((r[0], r[14]), 50)) for at, r in objects()})

        digest()
        hook = cpu.hook_add(UC_HOOK_CODE, end, begin=BASE + 0x110BD, end=BASE + 0x110BD)
        cpu.ctl_remove_cache(BASE, BASE + 0x40000)
        for _ in range(0, steps, 50):
            run(cpu, 0x11087, eax=50, count=0)
        cpu.hook_del(hook)
        out.update(rng="".join(rng), digests=digests, events=events)
        return False

    core.generate(game, players=(owner,), route=(mission,), initialize=initializer(game), observe=observe)
    return out


def generate(game):
    return dict(
        format_version=1,
        digest_every=DIGEST_EVERY,
        sources={n: hashlib.sha256((game / n).read_bytes()).hexdigest() for n in ["NORWIND.EXE", "ARMY__02.DAT", "ARMY__02.WRK"]},
        rows=[trace(game, m, s) for s in SCENES for m in OWNERS],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
