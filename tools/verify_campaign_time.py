"""C123: native world-time cadence and the actual 3321 arrival branches.

Real LE:2/LE:3, 285E, 3396, 2D9E, WRK, AI, effects and 11087; only DOS/DPMI hosted.
Stops before 10802; no live game. All clocks are observed, never advanced by the host.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX
import verify_campaign_revisit as core
from campaign_runtime import initializer, run
from scenario_full_load import L3
from scenario_campaign_read import FS
from verify_campaign_marks import BASE

STEPS = [1, 2, 5, 100, 0x800]
AWAY = [None, 0, 100, 0x800, 5000]
MUTATIONS = [(0x42DA, 2, 3), (0x9C0E, 0xFF, 0xFE), (0x3385, 5, 4)]
TARGETS = [
    0x42BB,
    0x42D4,
    0x96CD,
    0xD3E5,
    0x1E7EA,
    0x9BF9,
    0x10BD4,
    0x11087,
    0x1E6C2,
    0x1E740,
    0x2D9E,
    0xFC63,
    0x10E19,
]


def snapshot(cpu):
    u = lambda a: struct.unpack("<I", cpu.mem_read(a, 4))[0]
    b = lambda a: cpu.mem_read(a, 1)[0]
    return dict(
        time=u(0x1CA9),
        budget=u(L3 + 0x3E83),
        campaign_counter=u(L3 + 0x3E8B),
        countdown=b(0x1C4F),
        tick=b(0x19EA),
        wind_tick=b(0x19E8),
        running_tick=b(0x19E9),
        rng=list(cpu.mem_read(0x19EB, 2)),
        fs_time=u(FS + 0x17F),
        fs_tick=b(FS + 0x10),
        ai_player=b(L3 + 0x9091),
    )


def generate(game, mutation=None, short=False):
    rows = []
    maps = [1, 7, 9]
    for kind, values in [("world", STEPS), ("arrival", AWAY)]:
        for player in (range(1) if short else range(3)):
            for value in values:

                def observe(cpu, state, case, _, place):
                    if mutation:
                        at, old, new = mutation
                        if cpu.mem_read(BASE + at, 1)[0] != old:
                            raise ValueError("Mutation guard")
                        cpu.mem_write(BASE + at, bytes([new]))
                    loaded = snapshot(cpu)
                    if kind == "arrival":
                        # A genuine record (place,11), then the current campaign time is ahead.
                        # No 22 record/10802 is used; 3321 returns immediately before arrival.
                        target = place
                        if value is None:
                            epi = (game / "GAME.EPI").read_bytes()
                            cell = list(epi[0x166 : 0x166 + epi[0] * epi[1]]).index([2, 8, 8][player])
                            target = [cell % epi[0], cell // epi[0]]
                        cpu.mem_write(0x1F00, bytes(target))
                        cpu.mem_write(0x1CA9, struct.pack("<I", 10_000 + (value or 0)))
                        cpu.mem_write(FS + 0x17F, struct.pack("<I", 10_000 + (value or 0)))
                        if value is not None:
                            # Save a base time of 10000 and restore its native state on the return.
                            cpu.mem_write(0x1CA9, struct.pack("<I", 10_000))
                            cpu.mem_write(FS + 0x17F, struct.pack("<I", 10_000))
                            run(cpu, 0xFAB4)
                            cpu.mem_write(0x1CA9, struct.pack("<I", 10_000 + value))
                            cpu.mem_write(FS + 0x17F, struct.pack("<I", 10_000 + value))
                        state.update(cursor=0x3000000, ordinal=0, next=5)
                    before = snapshot(cpu)
                    hits = {a: 0 for a in TARGETS}
                    events = []
                    trace = []
                    handles = []
                    for at in TARGETS:

                        def enter(uc, pc, sz, data, at=at):
                            hits[at] += 1
                            trace.append(at)
                            if at in [0x11087, 0x2D9E, 0xFC63, 0x10E19, 0x1E6C2, 0x1E740]:
                                events.append(
                                    dict(address=at, eax=uc.reg_read(UC_X86_REG_EAX), state=snapshot(uc))
                                )

                        handles.append(cpu.hook_add(UC_HOOK_CODE, enter, begin=BASE + at, end=BASE + at))
                    run(
                        cpu,
                        0x11087 if kind == "world" else 0x3321,
                        value if kind == "world" else 0,
                        count=1_000_000_000,
                    )
                    for h in handles:
                        cpu.hook_del(h)
                    after = snapshot(cpu)
                    read = lambda a, n: bytes(cpu.mem_read(a, n))
                    rows.append(
                        dict(
                            kind=kind,
                            player=player,
                            map=case["map"],
                            destination_map=cpu.mem_read(0x1EC5, 1)[0],
                            steps=value,
                            loaded=loaded,
                            before=before,
                            after=after,
                            hits={f"{a:X}": n for a, n in hits.items()},
                            events=events,
                            trace_sha256=hashlib.sha256(
                                b"".join(struct.pack("<I", a) for a in trace)
                            ).hexdigest(),
                            blocks=[
                                dict(name=n, bytes=z, sha256=hashlib.sha256(read(a, z)).hexdigest())
                                for n, a, z in core.blocks(read)
                            ],
                        )
                    )
                    return False

                core.generate(
                    game,
                    players=(player,),
                    route=(maps[player],),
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
