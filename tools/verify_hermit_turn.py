"""The turn of the AI of the hermits and of the beasts on the real map 4 (docs/hermit-turn.md).

Real LE:1 on the objects of the scenario loaded by 2D9E: the census 1E87A, then the garrison 209B0 with chosen
random indices and turn counters. Slot 6 is Miron (character 2, +19E4 = 3), slot 7 the beasts (character 6, 5).
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import verify_campaign_revisit as core
from campaign_runtime import initializer, run
from scenario_full_load import L3
from verify_campaign_marks import BASE

MUTATIONS = [(0x20CB7, 0x48, 0x58), (0x20D84, 7, 3), (0x20D9B, 0, 1)]
SEEDS = [(i * 37 & 255, i * 91 + 5 & 255, i * 53 + 11 & 255) for i in range(64)]


def generate(game, mutation=None):
    result = {}

    def observe(cpu, state, case, player, place):
        if mutation:
            at, old, new = mutation
            if cpu.mem_read(BASE + at, 1)[0] != old:
                raise ValueError("Mutation guard")
            cpu.mem_write(BASE + at, bytes([new]))
        read = lambda a, n: bytes(cpu.mem_read(a, n))
        u = lambda a: struct.unpack("<I", read(a, 4))[0]
        pool = u(0x6AA)

        def chain(slot):
            at, end = u(0x988 + slot * 245), u(0x983 + slot * 245)
            while at != end:
                yield at
                at += u(pool + at + 16)

        def template(at):
            army, index = read(pool + at, 1)[0], read(pool + at + 14, 1)[0]
            return u(0x6CE + army * 86) + index * 0xAB

        rows = []
        for slot, turns in [(6, [0x400, 0x401, 0x800]), (7, [0x400, 0x800])]:
            block = u(0x6BA) + slot * 0x1A35
            cpu.mem_write(L3 + 0xED20, struct.pack("<I", block))
            cpu.mem_write(L3 + 0xED2C, bytes([slot]))
            cpu.mem_write(L3 + 0xED2D, struct.pack("<I", 0x97A + slot * 245))
            run(cpu, 0x1E87A, esi=block)
            # After the loading the objects hold their first states; the units are put at rest, as after the first updates.
            for at in chain(slot):
                if not u(template(at) + 0x40) & 8:
                    cpu.mem_write(pool + at + 0x14, b"\0")
            kept = {at: read(pool + at, 52) for at in chain(slot)}
            first = next(at for at in kept if not u(template(at) + 0x40) & 8)
            weight = u(block + 0x5D)
            for turn in turns:
                for busy in [0, 1]:
                    for a, b, c in SEEDS:
                        for at, r in kept.items():
                            cpu.mem_write(pool + at, r)
                            # an object with an order of its own is passed over by the beasts, and by the hermits on their land
                            if busy and at == first:
                                cpu.mem_write(pool + at + 0x14, b"\x01")
                        cpu.mem_write(block + 1, struct.pack("<I", turn))
                        cpu.mem_write(0x19EB, bytes([a, b, c]))
                        run(cpu, 0x209B0, esi=block)
                        orders = []
                        for n, (at, r) in enumerate(kept.items()):
                            q = read(pool + at, 52)
                            if q[0x14] & 0x40 and not r[0x14] & 0x40:
                                x, y = struct.unpack_from("<II", q, 4)
                                orders.append([n, q[0], q[14], x >> 5, y >> 5, q[0x14], q[0x22], q[0x23]])
                        rows.append([slot, turn, busy, a, b, c, orders, list(read(0x19EB, 3))])
                for at, r in kept.items():
                    cpu.mem_write(pool + at, r)
            result.setdefault("blocks", []).append(
                dict(slot=slot, weight=weight, land=list(read(block + 0x63, 4)), garrison=read(block + 0x19E4, 1)[0])
            )
        result["rows"] = rows
        return False

    core.generate(game, players=(0,), route=(4,), initialize=initializer(game), observe=observe)
    return dict(
        format_version=1,
        sources={
            n: hashlib.sha256((game / n).read_bytes()).hexdigest()
            for n in ["NORWIND.EXE", "ARMY__03.DAT", "ARMY__04.DAT", "SCENA_04.SCN"]
            if (game / n).exists()
        },
        **result,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
