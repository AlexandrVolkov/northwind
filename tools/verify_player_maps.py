"""The troop of the player against the AI on the maps 2 to 9 (docs/player-maps.md): whole updates of the original.

The stand of verify_ai_maps (real 319F frames, no sound). A troop of the player with a leader is put near the castle of an enemy (A758, and 43E5 as every
caller of A758 does), the war is declared by F000. "stand": no orders, the enemy comes; "attack": everybody is ordered to attack the castle;
"army": a big army goes for the buildings around the castle;
"ore": the workers of the horde at a mine.
Recorded: the three random indices of every update and, every 60 updates, a digest of all the records of the pool and of the fog.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import *
import verify_campaign_revisit as core
from campaign_runtime import initializer, run
from scenario_full_load import L3
from verify_build_events import masked
from verify_campaign_marks import BASE, STOP
from verify_start_phantom import BOUNDARIES

DIGEST_EVERY = 60
OWNERS = {2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 1, 8: 0, 9: 2}
SCREEN = 0x5000000
# Templates of ARMY__02: the leader, militia, archers, an incendiary, knights, horsemen, a catapult with its crew.
TROOP = [20] + [0] * 6 + [1] * 5 + [17] + [18] * 4 + [21] * 3 + [16]
DISTANCE = 13
# "army": three such troops with the ballista, the invincible and two workers against all the buildings of the enemy near the castle.
SCENES = {"stand": (3000, TROOP), "attack": (3000, TROOP), "army": (9000, TROOP * 3 + [26, 26, 27, 10, 10])}
# "ore", only on a map of the horde: a mine of the horde (ARMY__02 6) near its castle and three of its workers (ARMY__01 15) with the order 60h: the ore, the way, the castle (docs/player-maps.md).
ORE_MAPS, ORE = [3], (6000, [6, 15, 15, 15])
# the reference of a fallen target stays (436E), the last point of health is not taken (912E).
MUTATIONS = [(0x436E, bytes.fromhex("c7461c00000000"), b"\x90" * 7), (0x912E, bytes.fromhex("fe4e19"), b"\x90" * 3)]


def trace(game, mission, scene, updates=None, mutation=None, look=None):
    owner = OWNERS[mission]
    out = dict(map=mission, owner=owner, scene=scene, actors=[])
    length, troop = ORE if scene == "ore" else SCENES[scene]
    updates = out["updates"] = updates or length
    load = initializer(game)

    def initialize(cpu, *a, **k):
        done = load(cpu, *a, **k)
        cpu.mem_write(0x30000, bytes(4096))  # the ninth participant of map 5 lies partly beyond the 1024 bytes the loader reads
        return done

    def observe(cpu, state, case, player, place):
        run(cpu, 0x1E6C2)
        read = lambda a, n: bytes(cpu.mem_read(a, n))
        u = lambda a: struct.unpack("<I", read(a, 4))[0]
        pool, sizes = u(0x6AA), {}
        cpu.mem_map(SCREEN, 0x200000)
        cpu.mem_write(0x68E, struct.pack("<I", SCREEN))  # 6BC1 writes the text of the autosave there

        width, planes = u(0x18DE), u(0x18CE)
        def call(entry, **regs):
            for name in ("EAX", "EBX", "ECX", "EDX", "ESI", "EDI", "EBP"):
                cpu.reg_write(globals()["UC_X86_REG_" + name], regs.get(name, 0))
            cpu.mem_write(0x80000, struct.pack("<I", STOP))
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.reg_write(UC_X86_REG_EFLAGS, 2)
            cpu.emu_start(BASE + entry, STOP, count=10_000_000)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
                raise ValueError(("Call", mission, scene, hex(entry)))
            return cpu.reg_read(UC_X86_REG_EDI)

        army = lambda k: 1 if k == 15 else 2
        template = lambda k: u(0x6CE + army(k) * 86) + 171 * k

        def free(k, x, y):
            t = template(k)
            w, h = read(t + 3, 2)
            cells = [(i, j) for i in range(x - w // 2, x - w // 2 + w) for j in range(y - h // 2, y - h // 2 + h)]
            if any(u(planes + 4 * ((width + j) * width + i)) for i, j in cells):
                return False
            # 91C5: the ground whose class has 0 in DAT[58h + class] takes the health of a unit that stands on it.
            kinds = [read(u(0x18FE) + 8 * (u(u(0x18EE) + 4 * (j * width + i)) & 0xFFFF), 1)[0] & 7 for i, j in cells]
            return all(read(t + 0x58 + c, 1)[0] for c in kinds)

        def taken():
            # The objects of the map write their footprints only in their first step (81D9).
            cells = set()
            for at, r in objects():
                t = u(0x6CE + r[0] * 86) + r[14] * 171
                w, h = read(t + 3, 2)
                x, y = u(pool + at + 4) // 32 - w // 2, u(pool + at + 8) // 32 - h // 2
                cells |= {(i, j) for i in range(x, x + w) for j in range(y, y + h)}
            return cells

        def spawn(k, slot, x, y):
            w, h = read(template(k) + 3, 2)
            at = call(0xA758, EAX=army(k) + 256 * slot, EBX=k + 256, ECX=x * 32 + w % 2 * 16, EDX=y * 32 + h % 2 * 16)
            if (r := read(at, 15))[0] != army(k) or r[3] != slot or r[14] != k:
                raise ValueError(("Spawn", k, x, y))
            call(0x43E5, EAX=at - pool, ESI=at)  # B181: whoever calls A758 writes the footprint
            return at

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
        castles = [(r[3], pool + at) for at, r in objects() if r[0] in (1, 2) and r[14] == 2 and r[3] != owner and r[3] < 6]
        if scene == "ore":
            castles = [c for c in castles if read(c[1], 1)[0] == 1]
        enemy, castle = castles[0]
        out["enemy"] = enemy
        cpu.mem_write(0x50000, b"\x05" + bytes(8) + bytes([enemy]) + bytes(22))
        call(0xF000, EBX=owner, EDI=0x50000)
        x, y = u(castle + 4) // 32, u(castle + 8) // 32
        rows = u(0x18E2)
        centre = min(((i - width // 2) ** 2 + (j - rows // 2) ** 2, i, j) for i in range(8, width - 8) for j in range(8, rows - 8) if max(abs(i - x), abs(j - y)) == (8 if scene == "ore" else DISTANCE) and free(16, i, j))
        actors = []
        for k in troop:
            units = taken()
            near = sorted((max(abs(i - centre[1]), abs(j - centre[2])), i, j) for i in range(centre[1] - 14, centre[1] + 15) for j in range(centre[2] - 14, centre[2] + 15) if 2 < i < width - 3 and 2 < j < rows - 3)
            wide = 1 if k in (16, 26) else 2 if k == 6 else 0
            _, i, j = next(c for c in near if free(k, c[1], c[2]) and not any((c[1] + a, c[2] + b) in units for a in range(-wide, wide + 1) for b in range(-wide, wide + 1)))
            actors.append((spawn(k, enemy if scene == "ore" else owner, i, j), k, i, j))
        targets = [castle]
        if scene == "army":
            walls = lambda r: u(u(0x6CE + r[0] * 86) + r[14] * 171 + 0x40) & 8
            near = lambda at: max(abs(u(pool + at + 4) // 32 - x), abs(u(pool + at + 8) // 32 - y))
            targets = [pool + at for _, at in sorted((near(at), at) for at, r in objects() if r[3] == enemy and walls(r))[:12]]
        for n, (at, k, i, j) in enumerate(actors):
            goal = targets[n % len(targets)]
            if scene in ("attack", "army") and k != 10:  # 485D..4864: the order to attack
                cpu.mem_write(at + 0x1C, struct.pack("<I", goal - pool))
                cpu.mem_write(at + 0x14, bytes([read(at + 0x14, 1)[0] & 7 | 0x50]))
            if k == 6:  # a finished mine with gold
                cpu.mem_write(at + 0x14, b"\0\0")
                cpu.mem_write(at + 0x23, b"\1" + struct.pack("<I", 0x2000))
            if k == 15:  # 53D3: to the mine
                goal = actors[0][0]
                cpu.mem_write(at + 0x1C, struct.pack("<I", goal - pool))
                cpu.mem_write(at + 0x14, b"\x60")
            if k in (16, 26):  # a crew: the militiaman (template 0 of the army 2) has gone aboard
                cpu.mem_write(at + 0x31, b"\0\2")
            out["actors"].append(dict(place=at - pool, k=k, army=army(k), slot=read(at + 3, 1)[0], x=i, y=j, goal=goal - pool, raw=read(at, read(template(k), 1)[0]).hex()))
        out["castle"] = castle - pool
        out["start"] = list(read(0x19EB, 3))
        for at in list(BOUNDARIES) + [0xC06E, 0xC0A4]:
            cpu.mem_write(BASE + at, b"\xc3")
        cpu.mem_write(0x1C89, b"\0")
        cpu.mem_write(L3 + 4, b"\0")
        rng, digests, now = [], [], [0]
        digest()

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
        out.update(rng="".join(rng), digests=digests)
        return False

    core.generate(game, players=(owner,), route=(mission,), initialize=initialize, observe=observe)
    return out


def generate(game):
    return dict(
        format_version=1,
        digest_every=DIGEST_EVERY,
        sources={n: hashlib.sha256((game / n).read_bytes()).hexdigest() for n in ["NORWIND.EXE", "ARMY__01.WRK", "ARMY__02.WRK", "ARMY__03.WRK"]},
        rows=[trace(game, m, s) for m in OWNERS for s in SCENES] + [trace(game, m, "ore") for m in ORE_MAPS],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
