"""The troop of the player against the AI on the maps 2 to 9 (docs/player-maps.md): whole updates of the original.

The stand of verify_ai_maps (real 319F frames, no sound). A troop of the player with a leader is put near the castle of an enemy (A758, and 43E5 as every
caller of A758 does), the war is declared by F000. "stand": no orders, the enemy comes; "attack": everybody is ordered to attack the castle;
"army": a big army goes for the buildings around the castle;
"ore": the workers of the horde at a mine; TOWNS: the settlement of the player on the map 1 with his orders; "squads": the boxes and the orders to the squads (docs/squad-orders.md);
"leave": the leader and his men go over the border of the map (docs/campaign-transition.md).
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
TIMBER = 1
# Templates of ARMY__02: the leader, militia, archers, an incendiary, knights, horsemen, a catapult with its crew.
TROOP = [20] + [0] * 6 + [1] * 5 + [17] + [18] * 4 + [21] * 3 + [16]
DISTANCE = 13
# "army": three such troops with the ballista, the invincible and two workers against all the buildings of the enemy near the castle.
SCENES = {"stand": (3000, TROOP), "attack": (3000, TROOP), "army": (9000, TROOP * 3 + [26, 26, 27, 10, 10])}
# "ore", only on a map of the horde: a mine of the horde (ARMY__02 6) near its castle and three of its workers (ARMY__01 15) with the order 60h: the ore, the way, the castle (docs/player-maps.md).
ORE_MAPS, ORE = [3], (6000, [6, 15, 15, 15])
# "cave", the map 10: two troops and three spare catapults against the dragon and his living trees.
CAVE_MAPS, CAVE = [10], (6000, TROOP * 2 + [26, 16, 16])
# The map 1, the castle of Oleg: (update, order, whom, what); whom: a template of the player (the n-th of them) or "castle"; the building and the workers come from the orders before.
TOWN_MAPS = [1]
TOWN = [
    (10, "build", 9), (40, "build", 4), (70, "build", 6), (100, "build", 3), (130, "hire", (2, 0), [10] * 5), (330, "timber", (10, -1)), (520, "timber", (10, -1)),
    (900, "hire", (3, 0), [0] * 5), (1060, "mine", (10, -1)), (1060, "mine", (10, -2)), (1060, "mine", (10, -3)), (1500, "stop", (3, 0)), (1600, "go", (3, 0)),
    (2000, "hurt", (9, 0), 30), (2001, "repair", (9, 0)), (2010, "hurt", (3, 0), 40), (2011, "repair", (3, 0)), (2600, "go", (3, 0)), (3500, "hurt", (2, 0), 100), (3501, "repair", (2, 0)), (4000, "pull", (9, 0)),
]
# "city": the other buildings and units, a repair that is stopped, a building pulled down while it works.
CITY = [
    (10, "build", 9), (20, "build", 9), (30, "build", 12), (40, "build", 15), (50, "build", 22), (65, "build", 23), (75, "build", 24), (85, "build", 3), (130, "hire", (2, 0), [10] * 3),
    (700, "hire", (22, 0), [21] * 3), (710, "hire", (15, 0), [16, 16]), (720, "hire", (3, 0), [18, 1, 17, 0]), (2300, "hurt", (24, 0), 50), (2301, "repair", (24, 0)), (2450, "stop", (24, 0)),
    (2500, "hurt", (15, 0), 60), (2501, "repair", (15, 0)), (3000, "go", (15, 0)), (3100, "pull", (15, 0)), (3500, "pull", (12, 0)), (3900, "hire", (2, 0), [10] * 2), (3950, "stop", (2, 0)), (5000, "pull", (2, 0)),
]
# "squads" (C138), the maps 2 to 9: the boxes and the orders of the player to his squads: (update, order, whom, what). A box goes around the living units of these templates near the place of the start;
# whom: the n-th squad made so far, or a template for one unit; a place: the nearest free cell to this offset from the start, or "tree": into the forest.
FOOT, HORSE = (0, 1, 17, 18, 20), (21,)
AWAY = 24
SQUADS_ARMY = TROOP * 2 + [0] * 4 + [26, 10, 10, 10, 116]  # 116: a catapult of the enemy
SQUADS = [
    (10, "box", FOOT + HORSE), (20, "march", -1, (-12, 4)), (500, "halt", -1), (540, "march", -1, "tree"), (900, "box", HORSE), (910, "march", -1, (14, -10)),
    (1300, "strike", -1, "castle"), (1310, "march", 0, (0, 0)), (1700, "seize", 0, 16), (2100, "box", (0,)), (2110, "strike", -1, "wall"), (2300, "box", (1, 18)), (2310, "march", -1, (20, 20)),
    (2320, "one", 20, (-6, -6)), (2600, "halt", -1), (2650, "seize", -1, 16), (2900, "box", (10,)), (2910, "wood", -1, "tree"), (3000, "box", FOOT + HORSE), (3010, "strike", -1, "castle"),
]
# The map 10 from the arrival to the victory (C134, docs/last-map.md). "road", for every hero: the troop stands where 10AD2 puts it on the way from the map 9 and goes to the exit, nobody is at war;
# "fall" and "slain": the troop of the scene "cave" stands at the very dragon and wakes him, he is hurt and gives in with 10 points of health (279A) or dies at once. On the way the update in which the exit works ([1EC6] = 3) is the last one.
ROADS = {"road": 0, "road-igor": 1, "road-erik": 2}
ARRIVAL, EXIT = (2, 60), (32, 38)
ROAD = [(5, "box", (20, 0, 1, 17, 18)), (10, "march", 0, "exit")]
FALL = {"fall": [(900, "slay", 10)], "slain": [(300, "slay", 0)]}
# scene: updates, orders, the stores (metal, wood, gold, people) or None for those of the map
# "leave": the leader and his men go over the border of the map (92F1, 10799, 103EC) under the arrows of the enemy; the frame in which the leader leaves ([1EC6] = 1) is the last one.
LEAVE = [20, 0, 0, 1, 10, 101, 101, 101, 21]
GRID = [(1, 2, 3, 10), (4, 5, 6, 10), (7, 8, 9, 10)]
GANG = [  # the map 1: squads of workers
    (10, "build", 9), (40, "build", 4), (100, "build", 6), (130, "hire", (2, 0), [10] * 5), (1300, "box", (10,)), (1310, "wood", -1, "tree"), (2600, "ore", -1), (3200, "halt", -1), (3240, "ore", -1), (4300, "march", -1, (4, 9)), (4700, "wood", -1, "tree"),
]
TOWNS = {"gang": (6000, GANG, (3000, 3000, 3000, 30)), "town": (6000, TOWN, (3000, 3000, 3000, 30)), "city": (6000, CITY, (3000, 3000, 3000, 60)), "village": (6000, TOWN, None)}
# the reference of a fallen target stays (436E), the last point of health is not taken (912E).
MUTATIONS = [(0x436E, bytes.fromhex("c7461c00000000"), b"\x90" * 7), (0x912E, bytes.fromhex("fe4e19"), b"\x90" * 3)]


def trace(game, mission, scene, updates=None, mutation=None, look=None, *, campaign=None, research=False, diplomacy=False, on_send=None):
    town = (65000, campaign[1], None) if campaign else TOWNS.get(scene)
    road = scene in ROADS
    cave = scene == "cave" or scene in FALL
    owner = ROADS[scene] if road else 0 if town or cave else OWNERS[mission]
    if campaign:
        owner = campaign[0]
    out = dict(map=mission, owner=owner, scene=scene, actors=[])
    length, troop = (town[0], []) if town else ORE if scene == "ore" else (900, LEAVE) if scene == "leave" else (4500, SQUADS_ARMY) if scene == "squads" else (3000, TROOP * 2) if road else (3000, CAVE[1]) if scene in FALL else CAVE if cave else SCENES[scene]
    updates = out["updates"] = updates or length
    load = initializer(game)

    def initialize(cpu, *a, **k):
        done = load(cpu, *a, **k)
        if campaign:
            cpu.mem_write(L3 + 0x9090, b"\x01")  # load sound banks like verify_world_sounds
        cpu.mem_write(0x30000, bytes(4096))  # the ninth participant of map 5 lies partly beyond the 1024 bytes the loader reads
        return done

    def observe(cpu, state, case, player, place):
        if campaign:
            cpu.mem_write(L3 + 0x9090, b"\0")  # no driver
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

        army = lambda k: 1 if scene == "ore" and k == 15 else 2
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
                record = masked(read(pool + at, sizes[kind]))
                if town and pool + at == castle:  # the click of the player leaves the first corner of the order of building there
                    record = record[:0x2C] + b"\0" + record[0x2D:]
                h.update(struct.pack("<I", at) + record)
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
        castles = [(r[3], pool + at) for at, r in objects() if r[0] in (1, 2) and r[14] == 2 and (r[3] == owner) == bool(town) and r[3] < 6]
        if cave or road:
            castles = [(r[3], pool + at) for at, r in objects() if r[0] == 3 and r[14] == 27]
        if scene == "ore":
            castles = [c for c in castles if read(c[1], 1)[0] == 1]
        enemy, castle = castles[0]
        if campaign:
            enemy = 3  # the target, not the player castle used for the construction orders
        out["enemy"] = enemy
        stores = 0x97A + 245 * owner + 0x18
        if town:
            if town[2]:
                cpu.mem_write(stores, struct.pack("<4I", *town[2]))
            out["rich"] = list(struct.unpack("<4I", read(stores, 16)))
        elif road:
            out["peace"] = True
        else:
            cpu.mem_write(0x50000, b"\x05" + bytes(8) + bytes([enemy]) + bytes(22))
            call(0xF000, EBX=owner, EDI=0x50000)
        x, y = u(castle + 4) // 32, u(castle + 8) // 32
        rows = u(0x18E2)
        centre = min(((i - width // 2) ** 2 + (j - rows // 2) ** 2, i, j) for i in range(8, width - 8) for j in range(8, rows - 8) if max(abs(i - x), abs(j - y)) == (4 if scene in FALL else 8 if scene in ("ore", "cave") else AWAY if scene == "squads" else DISTANCE) and free(16, i, j)) if not road else (0, *ARRIVAL)

        def nth(k, n):
            found = [pool + at for at, r in objects() if r[3] == owner and r[0] == 2 and r[14] == k]
            return found[n] if -len(found) <= n < len(found) else None

        def site(k):
            """The nearest place for a building with a free cell around it; the mine where the ore is the richest."""
            busy, (w, h) = taken(), read(template(k) + 3, 2)
            ore = lambda i, j: max(sum(u(u(0x18EE) + 4 * (b * width + a)) >> 16 & 255 == q for a in range(i - 1, i + 2) for b in range(j - 1, j + 2)) for q in (1, 2)) if k == 6 else 0
            clear = lambda i, j: free(k, i, j) and not any((a, b) in busy for a in range(i - w // 2 - 1, i + w // 2 + 2) for b in range(j - h // 2 - 1, j + h // 2 + 2))
            reach = 30 if k == 6 else 12
            cells = [(i, j) for i in range(max(4, x - reach), min(width - 4, x + reach)) for j in range(max(4, y - reach), min(rows - 4, y + reach))]
            return min((-ore(i, j), (i - x) ** 2 + (j - y) ** 2, i, j) for i, j in cells if ore(i, j) or k != 6 if clear(i, j))[2:]

        def tree():
            """The nearest cell with timber (C35F: the code 1 of the ground)."""
            kind = lambda i, j: u(u(0x18FE) + 8 * (u(u(0x18EE) + 4 * (j * width + i)) & 0xFFFF)) & 0xF07
            return min(((i - x) ** 2 + (j - y) ** 2, i, j) for i in range(2, width - 2) for j in range(2, rows - 2) if kind(i, j) == TIMBER)[1:]

        squads = []

        def group(kind, whom, what=None):
            """The box 4B2F and the orders to a squad (4DE0, 4F5D, 5331, 50F4, 53D3, 6250). Returns the numbers for the port."""
            heart = (x, y) if town else centre[1:]
            block = u(0x6BA) + owner * 0x1A35
            cpu.mem_write(0x1ED20, struct.pack("<I", block))
            cpu.mem_write(0x1972, bytes([owner]))
            if kind == "box":
                found = [(u(pool + at + 4) // 32, u(pool + at + 8) // 32) for at, r in objects() if r[3] == owner and r[0] == 2 and r[14] in whom]
                found = [c for c in found if max(abs(c[0] - heart[0]), abs(c[1] - heart[1])) < 30]
                if not found:
                    return None
                box = [min(c[0] for c in found), min(c[1] for c in found), max(c[0] for c in found), max(c[1] for c in found)]
                cpu.mem_write(0x1C7E, struct.pack("<2I", box[0] * 32, box[1] * 32))
                cpu.mem_write(0x1955, struct.pack("<2I", box[2] * 32, box[3] * 32))
                kept = {a: read(BASE + a, 1) for a in (0x6ACD, 0x6A73, 0xA4A9)}  # the panel and the sound
                seen = {a: read(a, 4) for a in (0x1969, 0x1C87, 0x1004C)}
                for a in kept:
                    cpu.mem_write(BASE + a, b"\xc3")
                cpu.mem_write(0x1004C, b"\x0f")  # no place for one more flag
                cpu.mem_write(0x1C87, b"\0")
                cpu.ctl_remove_cache(BASE, BASE + 0x40000)
                call(0x4B2F)
                made = read(0x1C87, 1)[0]
                for a, b in kept.items():
                    cpu.mem_write(BASE + a, b)
                for a, b in seen.items():
                    cpu.mem_write(a, b)
                cpu.ctl_remove_cache(BASE, BASE + 0x40000)
                squads.append(made)
                return [*box, made]
            def place(p):
                if p == "tree":
                    kind = lambda i, j: u(u(0x18FE) + 8 * (u(u(0x18EE) + 4 * (j * width + i)) & 0xFFFF)) & 0xF07
                    return min(((i - heart[0]) ** 2 + (j - heart[1]) ** 2, i, j) for i in range(2, width - 2) for j in range(2, rows - 2) if kind(i, j) == TIMBER)[1:]
                i, j = EXIT if p == "exit" else (heart[0] + p[0], heart[1] + p[1])
                return min(((a - i) ** 2 + (b - j) ** 2, a, b) for a in range(3, width - 3) for b in range(3, rows - 3) if free(0, a, b))[1:]
            if kind in ("one", "out"):
                at = nth(whom, 0) if kind == "one" else next(a for a, k, _, _ in actors if k == whom)
                if not at:
                    return None
                i, j = place(what) if kind == "one" else (gate[0] + (what if gate[3] else 0), gate[1] + (what if gate[2] else 0))
                cpu.mem_write(at + 0x22, bytes([i, j]))
                order(at, 1)
                return [at - pool, i, j]
            if campaign and not squads:
                return None
            made = squads[whom]
            if not made:
                return None
            if kind == "halt":
                call(0xB8A2, EAX=owner | 0x4000, EBX=made)
                return [made]
            squad = lambda: call(0x20232, EDI=block + 0x9DF, EBX=made)
            if not any(read(block + 0x9E0 + 0x52 * n + 1, 1)[0] == made for n in range(read(block + 0x9DF, 1)[0])):
                return None  # the squad is no more: 20232 gives ZF
            if kind in ("march", "wood"):
                i, j = place(what)
                call(0x1F464 if kind == "march" else 0x1F62B, EDI=squad(), ECX=i | j << 8, EBX=0x80, ESI=block)
                return [made, i, j]
            if kind == "ore":
                goal = nth(6, 0)
            elif what == "castle":
                goal = next((pool + at for at, r in objects() if r[3] == enemy and r[14] == 2 and r[0] in (1, 2)), None)
            else:
                walls = lambda r: u(u(0x6CE + r[0] * 86) + r[14] * 171 + 0x40) & 8
                far = lambda at: max(abs(u(pool + at + 4) // 32 - heart[0]), abs(u(pool + at + 8) // 32 - heart[1]))
                goal = min(((far(at), pool + at) for at, r in objects() if r[3] == enemy and (walls(r) if what == "wall" else r[14] == what)), default=(0, None))[1]
            if not goal:
                return None
            i, j = u(goal + 4) // 32, u(goal + 8) // 32
            if kind == "strike":  # 4F7A..4F93
                at = squad()
                call(0x219C3, EDI=at, ECX=i | j << 8, EDX=0x0A0A)
                area = cpu.reg_read(UC_X86_REG_ECX), cpu.reg_read(UC_X86_REG_EDX)
                call(0x1F306, EDI=at, ECX=area[0], EDX=area[1], EBX=0x80)
            elif kind == "seize":
                call(0x1FB9C, EDI=squad(), EDX=goal, EBX=0x96)
            else:
                call(0x1F71A, EDI=squad(), EDX=goal, ESI=block)
            return [made, goal - pool]

        def act(kind, whom, what=None):
            """What a click of the player writes. Returns the numbers for the port."""
            if kind in ("box", "one", "out", "march", "halt", "strike", "seize", "wood", "ore"):
                return group(kind, whom, what)
            if diplomacy and kind == "shared-war":
                # Scenario setup: the other settlement declares war via the same sender.
                call(0xEDD5, EAX=5 | (what << 8), EBX=whom | (what << 8))
                return [whom, what]
            if diplomacy and kind == "message":
                call(0xEDD5, EAX=whom | (what << 8), EBX=owner | (what << 8))
                return [whom, what]
            if campaign and kind == "war":
                # EDD5, message 5: AH/BH = recipient, BL = sender, EBP = parameter.
                call(0xEDD5, EAX=5 | (whom << 8), EBX=owner | (whom << 8))
                return [whom]
            if kind == "slay":
                if read(castle + 14, 1)[0] != 27:
                    return None
                cpu.mem_write(castle + 0x19, bytes([whom]))
                return [castle - pool, whom]
            if kind == "build":  # 5593: the place into the castle, FS:51 = B030 builds in its next turn
                i, j = site(whom)
                w, h = read(template(whom) + 3, 2)
                cpu.mem_write(castle + 0x22, bytes([whom]))
                cpu.mem_write(castle + 0x29, struct.pack("<4H", *(i * 32 + w % 2 * 16, j * 32 + h % 2 * 16) * 2))
                order(castle, 3)
                return [whom, i, j]
            at = nth(*whom)
            if not at or whom[0] != 10 and read(at + 0xF, 1)[0] == 0:
                return None  # nothing to give the order to yet
            if kind == "timber":  # 50F4
                i, j = tree()
                cpu.mem_write(at + 0x32, bytes([i, j]))
                order(at, 3)
                return [at - pool, i, j]
            if kind == "mine":  # 53D3
                goal = nth(6, 0)
                if not goal:
                    return None
                cpu.mem_write(at + 0x1C, struct.pack("<I", goal - pool))
                order(at, 4)
                return [at - pool, goal - pool]
            if (kind == "hire" and read(at + 0x22, 1) != b"\xff") or (kind == "go" and (read(at + 0x22, 1) == b"\xff" or read(at + 0xF, 1)[0] == 1)) or (kind == "stop" and read(at + 0xF, 1)[0] != 1):
                return None  # the panel has no such button now
            if kind == "hire":  # 6330 and the button «Построить»
                cpu.mem_write(at + 0x22, bytes(what))
            if kind == "hurt":
                cpu.mem_write(at + 0x19, bytes([what]))
            else:  # 623D: the buttons of the panel
                order(at, dict(hire=4, go=4, stop=0, repair=1, pull=5)[kind])
            return [at - pool, *(what if kind == "hire" else [what] if what else [])]

        order = lambda at, slot: cpu.mem_write(at + 0x14, bytes([read(at + 0x14, 1)[0] & 7 | 0x40 | slot << 3]))
        if scene == "leave":
            place = next((a, b) for b, line in enumerate(GRID) for a, q in enumerate(line) if q == mission)
            cpu.mem_write(0x1CC7, bytes(place))
            sides = [(0, -1), (1, 0), (0, 1), (-1, 0)]
            ways = [s for s in sides if 0 <= place[0] + s[0] < 4 and 0 <= place[1] + s[1] < 3]
            def gates():
                for a, b in ways:
                    for q in range(6, (rows if a else width) - 6):
                        i, j = (width - 1 if a > 0 else 0, q) if a else (q, rows - 1 if b > 0 else 0)
                        if all(free(0, i - a * d + (b and e), j - b * d + (a and e)) for d in range(9) for e in range(-3, 4)):
                            yield abs(i - x) + abs(j - y), i, j, a, b
            _, *gate = min(gates())
            centre = 0, gate[0] - gate[2] * 6, gate[1] - gate[3] * 6
        actors = []
        for k in troop:
            slot, k = enemy if scene == "ore" or k > 100 else owner, k % 100  # 116: a catapult of the enemy, to be captured
            units = taken()
            near = sorted((max(abs(i - centre[1]), abs(j - centre[2])), i, j) for i in range(centre[1] - 14, centre[1] + 15) for j in range(centre[2] - 14, centre[2] + 15) if 2 < i < width - 3 and 2 < j < rows - 3)
            wide = 1 if k in (16, 26) else 2 if k == 6 else 0
            _, i, j = next(c for c in near if free(k, c[1], c[2]) and not any((c[1] + a, c[2] + b) in units for a in range(-wide, wide + 1) for b in range(-wide, wide + 1)))
            actors.append((spawn(k, slot, i, j), k, i, j))
        targets = [castle]
        if scene == "army":
            walls = lambda r: u(u(0x6CE + r[0] * 86) + r[14] * 171 + 0x40) & 8
            near = lambda at: max(abs(u(pool + at + 4) // 32 - x), abs(u(pool + at + 8) // 32 - y))
            targets = [pool + at for _, at in sorted((near(at), at) for at, r in objects() if r[3] == enemy and walls(r))[:12]]
        if cave:
            targets += [pool + at for _, at in sorted((max(abs(u(pool + at + 4) // 32 - x), abs(u(pool + at + 8) // 32 - y)), at) for at, r in objects() if r[0] == 3 and r[14] == 7)[:4]]
        for n, (at, k, i, j) in enumerate(actors):
            goal = targets[n % len(targets)]
            if scene in ("attack", "army", "cave", *FALL) and k != 10:  # 485D..4864: the order to attack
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
        if on_send:
            from unicorn import UC_HOOK_CODE

            def sending(uc, *_):
                on_send(now[0], u(uc.reg_read(UC_X86_REG_ESP)), uc.reg_read(UC_X86_REG_EAX),
                        uc.reg_read(UC_X86_REG_EBX), uc.reg_read(UC_X86_REG_EBP))

            cpu.hook_add(UC_HOOK_CODE, sending, begin=BASE + 0xEDD5, end=BASE + 0xEDD5)
        script = town[1] if town else SQUADS if scene == "squads" else [(5, "out", 20, 0), (5, "out", 0, 1), (5, "out", 10, 2), (5, "out", 1, -1), (30, "out", 21, -2)] if scene == "leave" else ROAD if road else FALL[scene] if scene in FALL else []
        digest()

        cpu.ctl_remove_cache(BASE, BASE + 0x40000)
        for frame in range(updates * 2):
            now[0] = frame // 2 + 1
            for o in script if frame % 2 == 0 else []:
                if o[0] == now[0]:
                    if (row := act(*o[1:])) is not None:
                        out.setdefault("orders", []).append([o[0], o[1], *row])
            cpu.mem_write(0x19E4, bytes([((frame + 1) * 2) & 255]))
            cpu.mem_write(0x1C35, bytes(4))
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.emu_start(BASE + 0x319F, BASE + 0x3221, count=5_000_000)
            if cpu.reg_read(UC_X86_REG_EIP) != BASE + 0x3221 or cpu.reg_read(UC_X86_REG_ESP) != 0x80000:
                raise ValueError(("Frame", frame))
            last = scene == "leave" and read(0x1EC6, 1)[0] == 1 or road and read(0x1EC6, 1)[0] == 3
            if frame % 2 or last:
                rng.append(read(0x19EB, 3).hex())
                if now[0] % DIGEST_EVERY == 0 or last or (campaign and now[0] == updates):
                    digests.append(digest())
                    if town:
                        out.setdefault("stores", []).append(list(struct.unpack("<5I", read(stores, 20))))
                    if research:
                        cursor = u(0x6DF + 2 * 86 + owner * 4)
                        tree = bytearray()
                        while read(cursor + 1, 1) != b"\xff":
                            tree.extend(read(cursor, 3))
                            cursor += 16 + 2 * read(cursor + 15, 1)[0]
                        lab = nth(12, 0)
                        out.setdefault("research", []).append([
                            tree.hex(), read(0x97A + 245 * owner + 0xCD, 20).hex(),
                            read(lab + 0x15, 1).hex() + read(lab + 0x22, 7).hex() if lab else "",
                        ])
                if diplomacy:
                    participants = []
                    count = read(0x6C6, 1)[0]
                    for slot in range(count):
                        part = read(0x97A + slot * 245, 245)
                        queue = [[i, part[at:at+14].hex()] for i in range(8)
                                 if part[at := 0x34 + i*14] != 0xff]
                        participants.append([part[0x12:0x16].hex(),part[0xb9:0xb9+count].hex(),queue])
                    changes = out.setdefault("diplomacy", [])
                    if not changes or changes[-1][1] != participants:
                        changes.append([now[0],participants])
                if look:
                    look(now[0], {at: read(pool + at, sizes.get((r[0], r[14]), 50)) for at, r in objects()}, [read(u(0x6BA) + o * 0x1A35, 0x1A35) for o in range(read(0x6C6, 1)[0])])
            if last:
                out.update(updates=now[0], half=frame % 2 == 0)
                if not road:
                    out["wallet"] = list(struct.unpack("<3I", read(stores, 12)))
                break
        out.update(rng="".join(rng), digests=digests)
        return False

    core.generate(game, players=(owner,), route=(mission,), initialize=initialize, observe=observe)
    return out


def generate(game):
    return dict(
        format_version=1,
        digest_every=DIGEST_EVERY,
        sources={n: hashlib.sha256((game / n).read_bytes()).hexdigest() for n in ["NORWIND.EXE", "ARMY__01.WRK", "ARMY__02.WRK", "ARMY__03.WRK"]},
        rows=[trace(game, m, s) for m in OWNERS for s in SCENES] + [trace(game, m, "ore") for m in ORE_MAPS] + [trace(game, m, "cave") for m in CAVE_MAPS] + [trace(game, m, s) for m in CAVE_MAPS for s in [*ROADS, *FALL]] + [trace(game, m, s) for s in ("squads", "leave") for m in OWNERS] + [trace(game, m, s) for m in TOWN_MAPS for s in TOWNS],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
