"""The voice A444 of an object at rest: the distance [6AA] - DAT of the army (A45B..A463) and the random bytes at the start of map 1.

The real 285E, 3396 and 2D9E load the campaign and map 1 for the player 0, without and with the sound ([9090] of LE:3 decides whether 3396 puts
ARMY__xx.FX between the armies). The DPMI host gives blocks that begin on a page, as DOS/4GW does in the running game (LIVE below).
Then the real frames 319F..3221 run; the fixture keeps [19EB]/[19EC] after every update, the turns of A46D and the frames in which 42BB walks the objects.

  python3 tools/verify_voice_phase.py --game DIR [--write]   (without --write: compares)
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESI, UC_X86_REG_ESP
import verify_campaign_revisit as core
from campaign_runtime import initializer, run
from scenario_full_load import L3
from verify_campaign_marks import BASE
from verify_start_phantom import BOUNDARIES

FIXTURE = Path(__file__).resolve().parents[1] / "tests/fixtures/voice-phase.json"
ARMIES = 5
UPDATES = 300
# Valid faults of A444: the distance as a sum, the clock [19EA] subtracted, the test of BL inverted.
MUTATIONS = [(0xA45D, 0x2B, 0x03), (0xA463, 0x02, 0x2A), (0xA46B, 0x75, 0x74)]
# Read out of the running NORWIND.EXE (DOSBox-X, 26.12, map 1 of Oleg loaded): [6A2], [6AA] and [6CE + 56h * army].
LIVE = [
    dict(sound=0, options="-nosound -noearth", block=0x295000, pool=0xD81000, dat=[0x29B30E, 0x338A95, 0x6523DF, 0xB4D211, 0xD7108D]),
    dict(sound=1, options="-noearth", block=0x2B6000, pool=0x10C1000, dat=[0x2BC30E, 0x3DDAB6, 0x7C5081, 0xDC15F3, 0x1088EC7]),
]


def phases(pool, dat):
    return [(pool - d) & 255 for d in dat]


def trace(game, sound, seed, updates=UPDATES, mutation=None):
    out = {}
    fresh = initializer(game)

    def initialize(cpu, case):
        fresh(cpu, case)
        cpu.mem_write(L3 + 0x9090, bytes([sound]))

    def observe(cpu, state, case, player, place):
        u = lambda a: struct.unpack("<I", bytes(cpu.mem_read(a, 4)))[0]
        cpu.mem_write(L3 + 0x9090, b"\0")  # the armies stand in their places; the driver itself is not run
        run(cpu, 0x1E6C2)
        first = cpu.mem_read(0x1C4F, 1)[0]
        cpu.mem_write(0x19EB, bytes([seed, seed]))
        for at in BOUNDARIES:
            cpu.mem_write(BASE + at, b"\xc3")
        if mutation:
            at, old, new = mutation
            assert cpu.mem_read(BASE + at, 1)[0] == old
            cpu.mem_write(BASE + at, bytes([new]))
        pool, block = u(0x6AA), u(0x6A2)
        dat = [u(0x6CE + 0x56 * k) for k in range(ARMIES)]
        voices, walks, at = [], [], [0]

        def voice(uc, *_):
            r = bytes(uc.mem_read(uc.reg_read(UC_X86_REG_ESI), 15))
            voices.append([at[0] // 2 + 1, r[3], r[0], r[14]])

        hooks = [
            cpu.hook_add(UC_HOOK_CODE, voice, begin=BASE + 0xA46D, end=BASE + 0xA46D),
            cpu.hook_add(UC_HOOK_CODE, lambda *_: walks.append(at[0]), begin=BASE + 0x42D4, end=BASE + 0x42D4),
        ]
        cpu.ctl_remove_cache(BASE, BASE + 0x40000)
        rng = []
        for frame in range(updates * 2):
            at[0] = frame
            cpu.mem_write(0x19E4, bytes([((frame + 1) * 2) & 255]))
            cpu.mem_write(0x1C35, bytes(4))
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.emu_start(BASE + 0x319F, BASE + 0x3221, count=5_000_000)
            if cpu.reg_read(UC_X86_REG_EIP) != BASE + 0x3221 or cpu.reg_read(UC_X86_REG_ESP) != 0x80000:
                raise ValueError(("Frame", frame))
            if frame % 2:
                rng.append(list(cpu.mem_read(0x19EB, 2)))
        for h in hooks:
            cpu.hook_del(h)
        out.update(
            sound=sound,
            seed=seed,
            offsets=[d - block for d in dat],
            phases=phases(pool, dat),
            first_1c4f=first,
            walks_on_even_frames=walks == list(range(0, updates * 2, 2)),
            voices=voices,
            rng=rng,
        )
        return False

    core.generate(game, players=(0,), route=(1,), initialize=initialize, observe=observe)
    return out


def generate(game):
    rows = [trace(game, sound, seed) for sound in (0, 1) for seed in (0, 1, 255)]
    names = ["NORWIND.EXE", "GAME.EPI", "SCENA_01.SCN", "MAP_1_01.OBE"]
    names += [f"ARMY__0{k}.{ext}" for k in (0, 1, 2, 3, 5) for ext in ("DAT", "FX")]
    return dict(
        format_version=1,
        sources={n: hashlib.sha256((game / n).read_bytes()).hexdigest() for n in names},
        live=LIVE,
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
    print("OK", [(r["sound"], r["seed"], r["phases"], r["first_1c4f"], r["walks_on_even_frames"], len(r["voices"])) for r in made["rows"]])
