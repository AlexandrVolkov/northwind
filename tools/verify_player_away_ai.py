"""C125: player settlement with character 0/1 for 800h genuine native world steps.

Full real-image host C123; the absent leader is detached with 98CC from a synthetic
departure state. This is not a replay of 103EC or the transfer container 22.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE, UC_HOOK_BLOCK
from unicorn.x86_const import UC_X86_REG_ESI
import verify_campaign_revisit as core
from campaign_runtime import initializer, run
from scenario_full_load import L3
from verify_campaign_marks import BASE

MUTATIONS = [(0x1E74E, 0x90, 0x91), (0x1E76E, 0x43, 0x44), (0x1E77F, 0xE4, 0xE5)]
CALL_SITES = [
    0x1E832,
    0x1E837,
    0x1E83C,
    0x1E841,
    0x1E846,
    0x1E84B,
    0x1E850,
    0x1E855,
    0x1E85A,
    0x1E85F,
    0x1E864,
    0x1E869,
]


def generate(game, mutation=None, short=False):
    rows = []
    for player in range(1 if short else 3):
        for character in ([1] if short else [0, 1]):

            def observe(cpu, state, case, _, place):
                read = lambda a, n: bytes(cpu.mem_read(a, n))
                u = lambda a: struct.unpack("<I", read(a, 4))[0]
                put = lambda a, v: cpu.mem_write(a, struct.pack("<I", v))
                pool = u(0x6AA)
                part = 0x97A + player * 245
                ai = u(0x6BA) + player * 0x1A35
                run(cpu, 0x1E6C2)
                # A consistent synthetic departed record; only the real detachment is under test here.
                at = u(part + 14)
                end = u(part + 9)
                leader = None
                while at != end:
                    r = read(pool + at, 26)
                    if r[0] == 2 and r[14] == 20:
                        leader = pool + at
                        break
                    at += u(pool + at + 16)
                if leader is None:
                    raise ValueError("Leader not found")
                template = u(0x6CE + 2 * 86) + 20 * 171
                put(0x1C49, template)
                cpu.mem_write(0x273F, read(template + 3, 2))
                cpu.mem_write(leader + 25, b"\0")
                flags = struct.unpack("<H", read(leader + 23, 2))[0] | 0x280
                cpu.mem_write(leader + 23, struct.pack("<H", flags))
                put(0x1974, 0)
                put(0x1969, 0)
                run(cpu, 0x98CC, esi=leader)

                def snapshot():
                    objects = []
                    at = u(part + 14)
                    end = u(part + 9)
                    for _ in range(4096):
                        if at == end:
                            break
                        r = read(pool + at, 26)
                        t = u(0x6CE + r[0] * 86) + r[14] * 171
                        size = read(t, 1)[0]
                        objects.append(
                            dict(
                                army=r[0],
                                template=r[14],
                                health=r[25],
                                x=u(pool + at + 4),
                                y=u(pool + at + 8),
                                raw=read(pool + at, size).hex(),
                            )
                        )
                        at += u(pool + at + 16)
                    else:
                        raise ValueError("Player chain loop")
                    return dict(
                        ai=read(ai, 0x1A35).hex(),
                        participant=read(part, 245).hex(),
                        rng=list(read(0x19EB, 2)),
                        time=u(0x1CA9),
                        objects=objects,
                    )

                before = snapshot()
                if mutation:
                    at, old, new = mutation
                    if read(BASE + at, 1)[0] != old:
                        raise ValueError("Mutation guard")
                    cpu.mem_write(BASE + at, bytes([new]))
                run(cpu, 0x1E740, eax=(character << 8) | player)
                assigned = snapshot()
                own = [False]
                calls = {a: 0 for a in CALL_SITES}
                blocks = {}
                trace = hashlib.sha256()

                def select(uc, pc, sz, data):
                    own[0] = uc.reg_read(UC_X86_REG_ESI) == ai

                hs = [cpu.hook_add(UC_HOOK_CODE, select, begin=BASE + 0x1E808, end=BASE + 0x1E808)]
                for at in calls:
                    hs.append(
                        cpu.hook_add(
                            UC_HOOK_CODE,
                            lambda uc, pc, sz, data, at=at: calls.__setitem__(at, calls[at] + int(own[0])),
                            begin=BASE + at,
                            end=BASE + at,
                        )
                    )

                def block(uc, pc, sz, data):
                    if own[0]:
                        at = pc - BASE
                        blocks[at] = blocks.get(at, 0) + 1
                        trace.update(struct.pack("<I", at))

                hs.append(cpu.hook_add(UC_HOOK_BLOCK, block, begin=BASE + 0x1E87A, end=BASE + 0x23D1C))
                steps = 0 if short else 0x800
                if steps:
                    run(cpu, 0x11087, eax=steps, count=1_000_000_000)
                for h in hs:
                    cpu.hook_del(h)
                after = snapshot()
                run(cpu, 0x1E6C2)
                restored = snapshot()
                rows.append(
                    dict(
                        map=case["map"],
                        player=player,
                        character=character,
                        steps=steps,
                        before=before,
                        assigned=assigned,
                        after_world=after,
                        restored=restored,
                        calls={f"{a:X}": v for a, v in calls.items()},
                        blocks={f"{a:X}": v for a, v in sorted(blocks.items())},
                        trace_sha256=trace.hexdigest(),
                    )
                )
                return False

            core.generate(
                game,
                players=(player,),
                route=([1, 7, 9][player],),
                initialize=initializer(game),
                observe=observe,
            )
    return dict(
        format_version=1,
        source_sha256=hashlib.sha256((game / "NORWIND.EXE").read_bytes()).hexdigest(),
        rows=rows,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
