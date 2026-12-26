"""The mutiny 1188F -> 117C5 on the real maps 1..10 (docs/mutiny.md).

The real 285E, 3396 and 2D9E load the map for its hero, D3E5, 1E7EA and 9BF9 run for START steps without the objects.
Then the counter +73 of one participant gets 2711h (as 21E99 writes it when the wages are not paid), [19EB] a byte that
answers the 1/64 of 1190D, and one more D3E5 runs the mutiny; TAIL steps follow. Every map gives two rebels: the player
and the strongest other settlement.

  python3 tools/verify_mutiny.py --game DIR [--write]   (without --write: compares)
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
from verify_turn_order import FLAGS, HEROES

FIXTURE = Path(__file__).resolve().parents[1] / "tests/fixtures/mutiny.json"
START, TAIL = 64, 256
# Valid faults: half of the stores stays whole, the price of a unit is not taken from the budget, the strength of the new settlement.
MUTATIONS = [(0x117E2, 0x6A, 0x62), (0x1185D, 0x29, 0x39), (0x117A1, 0xD0, 0xD1)]


def trace(game, number, strong, mutation=None, tail=TAIL):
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
        block = lambda p: blocks + p * 0x1A35
        part = lambda p: 0x97A + p * 245
        messages, now = [], [0]

        def message(uc, *_):
            a, b = uc.reg_read(UC_X86_REG_EAX), uc.reg_read(UC_X86_REG_EBX)
            messages.append([now[0], a & 255, a >> 8 & 255, b & 255])

        turns, drawn = [], [read(0x19EB, 3)]

        def start(*_):
            drawn[0] = read(0x19EB, 3)

        def end(*_):
            left = read(0x19EB, 3)
            if left != drawn[0]:
                turns.append([now[0], read(L3 + 0xED2C, 1)[0], *left])

        hooks = [
            cpu.hook_add(UC_HOOK_CODE, start, begin=BASE + 0x1E826, end=BASE + 0x1E826),
            cpu.hook_add(UC_HOOK_CODE, end, begin=BASE + 0x1E86E, end=BASE + 0x1E86E),
            cpu.hook_add(UC_HOOK_CODE, message, begin=BASE + 0xEDD5, end=BASE + 0xEDD5),
            cpu.hook_add(
                UC_HOOK_CODE,
                lambda *_: cpu.mem_write(0x19ED, bytes([read(0x19ED, 1)[0] + 1 & 255])),
                begin=BASE + 0x1416B,
                end=BASE + 0x1416B,
            ),
        ]

        def step(clock):
            now[0] += 1
            cpu.mem_write(0x19EA, bytes([clock]))
            for service in (0xD3E5, 0x1E7EA, 0x9BF9):
                run(cpu, service)

        def objects(p):
            at, stop = u(part(p) + 14), u(part(p) + 9)
            while at != stop:
                r = read(pool + at, 52)
                x, y = struct.unpack_from("<II", r, 4)
                yield [at, r[0], r[14], x, y, r[13], r[0x14], r[0x19]]
                at += u(pool + at + 16)

        def snapshot():
            return dict(
                random=list(read(0x19EB, 3)),
                slots=[
                    dict(
                        flags=[read(block(p) + f, 1)[0] for f in FLAGS],
                        kind=read(block(p) + 5, 1)[0],
                        strength=u(block(p) + 0x19F1),
                        discontent=u(block(p) + 0x73),
                        stores=[u(part(p) + f) for f in (0x18, 0x1C, 0x20, 0x24)],
                        war=u(part(p) + 0x12),
                        relations=list(read(part(p) + 0xB9, count)),
                        queue=[[read(part(p) + 0x34 + 14 * s, 1)[0], read(part(p) + 0x3D + 14 * s, 1)[0]] for s in range(8)],
                        objects=list(objects(p)),
                    )
                    for p in range(count)
                ],
            )

        for n in range(START):
            step(1 + n // 2)
        rebel = player
        if strong:
            rebel = max(
                (p for p in range(count) if p != player and not read(block(p) + 5, 1)[0]), key=lambda p: u(block(p) + 0x19F1)
            )
        before = snapshot()
        for p in range(count):  # 81D9 of the first turn of the objects, which do not run here: they stand on the planes
            for at, army, *_, flags, _ in list(objects(p)):
                if army in (1, 2, 3) and flags & 0x80:
                    run(cpu, 0x43E5, eax=at, esi=pool + at)
        cpu.mem_write(block(rebel) + 0x73, struct.pack("<I", 0x2711))
        for seed in range(256):
            cpu.mem_write(0x19EB, bytes([seed]))
            run(cpu, 0x9E41)
            if not cpu.reg_read(UC_X86_REG_EAX) & 0x3F:
                break
        cpu.mem_write(0x19EB, bytes([seed]))
        messages.clear()
        turns.clear()
        now[0] += 1
        cpu.mem_write(0x19EA, b"\0")
        run(cpu, 0xD3E5)
        after = snapshot()
        for service in (0x1E7EA, 0x9BF9):
            run(cpu, service)
        for n in range(tail):
            step(1 + n // 2)
        later = snapshot()
        for h in hooks:
            cpu.hook_del(h)
        changed = [p for p in range(count) if before["slots"][p]["objects"] != after["slots"][p]["objects"]]
        for state in (before, after, later):  # the whole records of the two who share the army, the number of the others
            for p, slot in enumerate(state["slots"]):
                if p not in changed or state is later:
                    slot["objects"] = len(slot["objects"])
        out.update(
            map=number, player=player, rebel=rebel, seed=seed, before=before, after=after, later=later, messages=messages, turns=turns
        )
        return False

    core.generate(
        game, players=(HEROES[number],), route=(number,), initialize=initializer(game), observe=observe
    )
    return out


def generate(game):
    cases = [(m, s) for m in HEROES for s in (False, True)]
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(trace, [game] * len(cases), *zip(*cases)))
    names = ["NORWIND.EXE", "GAME.EPI"] + [f"SCENA_{m:02}.SCN" for m in HEROES]
    return dict(
        format_version=1,
        start=START,
        tail=TAIL,
        sources={n: hashlib.sha256((game / n).read_bytes()).hexdigest() for n in names},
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
    for r in made["rows"]:
        print(r["map"], "player" if r["rebel"] == r["player"] else "AI", r["rebel"], r["messages"][:2])
