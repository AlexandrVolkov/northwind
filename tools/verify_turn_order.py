"""The walk 1E7F7 over all the participants on the real maps 1..10 (docs/turn-order.md).

The real 285E, 3396 and 2D9E load the campaign and the map for its hero; then every step runs the real D3E5, 1E7EA and
9BF9, as the frame 319F does, without the objects (42BB, 96CD). The fixture keeps the three random indices after every
turn 1E807..1E873 that draws, the messages EDD5 and, at the MARKS, the flags, the stores, the strength and the orders.

  python3 tools/verify_turn_order.py --game DIR [--write]   (without --write: compares)
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX
import verify_campaign_revisit as core
from campaign_runtime import initializer, run
from scenario_full_load import L3
from verify_campaign_marks import BASE

FIXTURE = Path(__file__).resolve().parents[1] / "tests/fixtures/turn-order.json"
HEROES = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 1, 8: 0, 9: 2, 10: 0}
STEPS = 2112
MARKS = [64, 128, 256, 512, 1024, 2112]
FLAGS = [0x19E4, 0x19FF, 0x1A15, 0x1A27, 0x1A34]
# Valid faults (map, address, old, new): the walk stops after the first participant; 1EB10 stores CL, not CH, as the cell of a guard.
MUTATIONS = [(1, 0x1E877, 0x75, 0x74), (8, 0x1EB11, 0x6F, 0x4F)]


def trace(game, number, steps=STEPS, mutation=None):
    out = {}

    def observe(cpu, state, case, player, place):
        run(cpu, 0x1E6C2)
        read = lambda a, n: bytes(cpu.mem_read(a, n))
        u = lambda a: struct.unpack("<I", read(a, 4))[0]
        if mutation:
            at, old, new = mutation
            if read(BASE + at, 1)[0] != old:
                raise ValueError("Mutation guard")
            cpu.mem_write(BASE + at, bytes([new]))
        for at in (0xC06E, 0xC0A4):  # the palette
            cpu.mem_write(BASE + at, b"\xc3")
        cpu.mem_write(0x19EB, bytes(3))
        pool, blocks, count = u(0x6AA), u(0x6BA), read(0x6C6, 1)[0]
        turns, messages, marks = [], [], []
        now, before = [0], [read(0x19EB, 3)]

        def slot():
            return read(L3 + 0xED2C, 1)[0]

        def start(*_):
            before[0] = read(0x19EB, 3)

        def end(*_):
            left = read(0x19EB, 3)
            if left != before[0]:
                turns.append([now[0], slot(), *left])

        def message(uc, *_):
            a, b = uc.reg_read(UC_X86_REG_EAX), uc.reg_read(UC_X86_REG_EBX)
            messages.append([now[0], a & 255, a >> 8 & 255, b & 255])

        def sound(*_):  # the driver is off here ([9091] = 0): the byte 9E69 that 1416B takes at 14188 in a game with sound
            cpu.mem_write(0x19ED, bytes([read(0x19ED, 1)[0] + 1 & 255]))

        hooks = [
            cpu.hook_add(UC_HOOK_CODE, f, begin=BASE + a, end=BASE + a)
            for a, f in ((0x1E826, start), (0x1E86E, end), (0xEDD5, message), (0x1416B, sound))
        ]

        def orders(owner):
            at, stop = u(0x988 + owner * 245), u(0x983 + owner * 245)
            while at != stop:
                r = read(pool + at, 52)
                if r[0x14] & 0x40 and not u(u(0x6CE + r[0] * 86) + r[14] * 0xAB + 0x40) & 8:
                    x, y = struct.unpack_from("<II", r, 4)
                    yield [r[0], r[14], x >> 5, y >> 5, r[0x14], r[0x22], r[0x23]]
                at += u(pool + at + 16)

        for step in range(1, steps + 1):
            now[0] = step
            if step & 1:  # 42BB, the walk of the objects in every second frame, moves its clock [19EA]; the mutiny 1188F of D3E5 asks for it
                cpu.mem_write(0x19EA, bytes([read(0x19EA, 1)[0] + 1 & 255]))
            for service in (0xD3E5, 0x1E7EA, 0x9BF9):
                run(cpu, service)
            if step in MARKS:
                marks.append(
                    dict(
                        step=step,
                        random=list(read(0x19EB, 3)),
                        slots=[
                            dict(
                                turn=u(blocks + p * 0x1A35 + 1),
                                flags=[read(blocks + p * 0x1A35 + f, 1)[0] for f in FLAGS],
                                strength=u(blocks + p * 0x1A35 + 0x19F1),
                                stores=[u(0x97A + p * 245 + f) for f in (0x18, 0x1C, 0x20, 0x24)],
                                orders=sorted(orders(p)),
                            )
                            for p in range(count)
                        ],
                    )
                )
        for h in hooks:
            cpu.hook_del(h)
        out.update(map=number, player=player, count=count, turns=turns, messages=messages, marks=marks)
        return False

    core.generate(
        game, players=(HEROES[number],), route=(number,), initialize=initializer(game), observe=observe
    )
    return out


def generate(game):
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(trace, [game] * len(HEROES), HEROES))
    names = ["NORWIND.EXE", "GAME.EPI"] + [f"SCENA_{m:02}.SCN" for m in HEROES]
    return dict(
        format_version=1,
        sources={n: hashlib.sha256((game / n).read_bytes()).hexdigest() for n in names},
        flags=FLAGS,
        rows=rows,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    made = generate(a.game)
    if a.write:
        FIXTURE.write_text(json.dumps(made, separators=(",", ":")) + "\n")
    elif made != json.loads(FIXTURE.read_text()):
        raise SystemExit("The fixture differs from the machine code")
    print("OK", [(r["map"], len(r["turns"]), len(r["messages"])) for r in made["rows"]])
