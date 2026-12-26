"""C128: real loaded world, worker squad setters and ARMY__01/02 WRK for 300 steps.

The work arena is synthetic; DOS/DPMI are the only emulated services. AI tapes
contain native world inputs between calls, not a claim of a closed C# world.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct
import zlib
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *
import verify_campaign_revisit as core
from campaign_runtime import initializer, run
from verify_campaign_marks import BASE, STOP

PROFILES = [(a, job, stress) for a in (1, 2) for job in ("timber", "ore") for stress in (False, True)]
MUTATIONS = [(0x1F5B7, 0x58, 0x50, "timber"), (0x1F6CD, 8, 7, "ore"), (0x1F670, 0x1F, 0x0F, "ore")]
POSITIONS = [(42, 42), (40, 42), (43, 42), (42, 43)]
FOREST = [(x, y) for y in range(44, 48) for x in range(44, 48)]


def generate(game, steps=300, profiles=None, mutation=None, trace=None):
    rows = []
    for army, job, stress in PROFILES if profiles is None else profiles:

        def observe(cpu, state, case, player, place):
            read = lambda a, n: bytes(cpu.mem_read(a, n))
            u = lambda a: struct.unpack("<I", read(a, 4))[0]
            put = lambda a, n: cpu.mem_write(a, struct.pack("<I", n))

            def call(entry, **regs):
                for reg in (
                    UC_X86_REG_EAX,
                    UC_X86_REG_EBX,
                    UC_X86_REG_ECX,
                    UC_X86_REG_EDX,
                    UC_X86_REG_ESI,
                    UC_X86_REG_EDI,
                    UC_X86_REG_EBP,
                ):
                    cpu.reg_write(reg, 0)
                for key, value in regs.items():
                    cpu.reg_write(globals()["UC_X86_REG_" + key.upper()], value)
                put(0x80000, STOP)
                cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                cpu.reg_write(UC_X86_REG_EFLAGS, 2)
                cpu.ctl_remove_cache(BASE, BASE + 0x40000)
                cpu.emu_start(entry if entry >= BASE else BASE + entry, STOP, count=10_000_000)
                if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
                    raise ValueError(("C128 native return", hex(entry), hex(cpu.reg_read(UC_X86_REG_EIP))))

            run(cpu, 0x1E6C2)
            pool, ai, width, cells, props = [u(a) for a in (0x6AA, 0x6BA, 0x18DE, 0x18EE, 0x18FE)]
            ground = next(i for i in range(1000) if u(props + i * 8) & 0xF07 == 0)
            forest = next(i for i in range(1000) if u(props + i * 8) & 0xF07 == 1)
            cpu.mem_write(cells, struct.pack("<I", ground) * width * width)
            for x, y in FOREST:
                put(cells + 4 * (y * width + x), forest)
            cpu.mem_write(u(0x18DA), bytes(width * width))
            # An isolated economy scenario: no war or alarm requests.
            for owner in range(read(0x6C6, 1)[0]):
                put(0x97A + owner * 245 + 0x16, 0)

            def template(a, k):
                return u(0x6CE + a * 86) + k * 171

            def spawn(a, k, x, y):
                tp = template(a, k)
                call(
                    0xA758,
                    eax=a,
                    ebx=k | 256,
                    ecx=x * 32 + (read(tp + 3, 1)[0] & 1) * 16,
                    edx=y * 32 + (read(tp + 4, 1)[0] & 1) * 16,
                )
                at = cpu.reg_read(UC_X86_REG_EDI)
                if at < pool or read(at, 1)[0] != a or read(at + 14, 1)[0] != k:
                    raise ValueError("C128 allocation")
                return at

            castle = spawn(2, 2, 40, 36)
            mill = spawn(army, 13 if army == 1 else 4, 40, 40)
            mine = spawn(2, 6, 40, 47)
            cpu.mem_write(mine + 0x14, b"\0")
            cpu.mem_write(mine + 0x23, b"\1")
            put(mine + 0x24, 8192)
            positions = POSITIONS if job == "timber" else [(40, 48), (40, 38), (41, 48), (42, 48)]
            workers = [spawn(army, 15 if army == 1 else 10, x, y) for x, y in positions]
            for at in workers:
                cpu.mem_write(at + 0x1B, b"\3")
            tp = template(army, 15 if army == 1 else 10)
            put(0x1C49, tp)
            # One naturally initialized loaded worker exercises the return in a short trace.
            call(
                u(0x6D3 + army * 86) + u(tp + 0x3B), eax=0x700 | (3 if job == "timber" else 1), esi=workers[1]
            )
            if read(workers[1] + 0x31, 1)[0] != (3 if job == "timber" else 1):
                raise ValueError("C128 real WRK AH=7 load")
            sq = ai + 0x9E0
            cpu.mem_write(ai + 0x9DF, b"\1")
            cpu.mem_write(sq, bytes(0x52))
            cpu.mem_write(sq, b"\0\3")
            cpu.mem_write(sq + 0x4B, b"\xff")
            call(0x1F62B if job == "timber" else 0x1F71A, esi=ai, edi=sq, ecx=(42 << 8) | 42, edx=mine)
            if mutation:
                at, before, after, _ = mutation
                if read(BASE + at, 1)[0] != before:
                    raise ValueError(("C128 mutation guard", hex(at)))
                cpu.mem_write(BASE + at, bytes([after]))

            def own():
                at, end = u(0x988), u(0x983)
                result = []
                while at != end:
                    record = pool + at
                    size = read(template(read(record, 1)[0], read(record + 14, 1)[0]), 1)[0]
                    result.append((at, read(record, size)))
                    stride = u(record + 16)
                    if stride == 0 or len(result) > 4096:
                        raise ValueError("C128 object chain")
                    at += stride
                return result

            def packed():
                chain = own()
                out = read(ai, 0x1A35) + struct.pack("<I", len(chain))
                for ref, raw in chain:
                    out += struct.pack("<IH", ref, len(raw)) + raw
                return out + read(0x19EB, 2)

            def snapshot():
                return dict(
                    squad=read(sq, 0x52).hex(),
                    squad_count=read(ai + 0x9DF, 1)[0],
                    workers=[read(at, 54).hex() for at in workers],
                    receivers=[
                        read(at, read(template(read(at, 1)[0], read(at + 14, 1)[0]), 1)[0]).hex()
                        for at in (castle, mill, mine)
                    ],
                    resources=[u(0x97A + o) for o in (0x18, 0x1C, 0x20, 0x24)],
                    rng=list(read(0x19EB, 2)),
                    time=u(0x1CA9),
                )

            tapes, current = [], {}
            handles = []

            def before(uc, pc, size, _):
                if uc.reg_read(UC_X86_REG_ESI) != ai:
                    return
                current.clear()
                current["input"] = base64.b64encode(zlib.compress(packed(), 9)).decode()
                # Only the bits observed by worker AI; all other cells are ground.
                current["terrain"] = [
                    [y * width + x, u(props + (u(cells + 4 * (y * width + x)) & 65535) * 8) & 0xF07]
                    for x, y in FOREST
                ]

            def after(uc, pc, size, _):
                if uc.reg_read(UC_X86_REG_ESI) != ai:
                    return
                if not current:
                    raise ValueError("C128 unmatched AI tape")
                tapes.append(dict(current, sha256=hashlib.sha256(packed()).hexdigest()))
                current.clear()

            for at, fn in ((0x1E837, before), (0x1E841, after)):
                handles.append(cpu.hook_add(UC_HOOK_CODE, fn, begin=BASE + at, end=BASE + at))
            hits = {a: 0 for a in (0x42BB, 0x8227, 0x90E9, 0x8F70, 0x123D3, 0x98CC)}
            for at in hits:
                handles.append(
                    cpu.hook_add(
                        UC_HOOK_CODE,
                        lambda uc, pc, size, _, at=at: hits.__setitem__(at, hits[at] + 1),
                        begin=BASE + at,
                        end=BASE + at,
                    )
                )
            if trace is not None:
                calls, voices = [], []
                trace.append(
                    dict(
                        army=army,
                        job=job,
                        voice=[(pool - template(a, 0)) & 255 for a in range(8)],
                        countdown=read(0x1C4F, 1)[0],
                        tick=read(0x19EA, 1)[0],
                        indices=list(read(0x19EB, 3)),
                        calls=calls,
                        voices=voices,
                    )
                )

                def rng(uc, pc, size, _):
                    ret = u(uc.reg_read(UC_X86_REG_ESP))
                    if ret == BASE + 0xA472:
                        actor = uc.reg_read(UC_X86_REG_ESI)
                        a = read(actor, 1)[0]
                        parent = u(uc.reg_read(UC_X86_REG_ESP) + 4)
                        voices.append(
                            [step, a, read(actor + 14, 1)[0], actor - pool, hex(parent - u(0x6D3 + 86 * a))]
                        )
                    stream = (pc - BASE - 0x9E41) // 20
                    calls.append(
                        [
                            step,
                            stream,
                            read(0x19EB + stream, 1)[0],
                            hex(ret - BASE) if BASE <= ret < BASE + 0x40000 else hex(ret),
                        ]
                    )

                for entry in (0x9E41, 0x9E55, 0x9E69):
                    handles.append(cpu.hook_add(UC_HOOK_CODE, rng, begin=BASE + entry, end=BASE + entry))
            loaded = snapshot()
            frames = []
            for step in range(1, steps + 1):
                if stress and step == 161:
                    for x, y in FOREST:
                        put(cells + 4 * (y * width + x), ground)
                    if job == "ore":
                        put(mine + 0x24, 0)
                if stress and step == 225:
                    for at in workers[2:]:
                        cpu.mem_write(at + 25, b"\0")
                for owner in range(read(0x6C6, 1)[0]):
                    put(0x97A + owner * 245 + 0x16, 0)
                call(0x11087, eax=1)
                frames.append(snapshot())
            for hook in handles:
                cpu.hook_del(hook)
            if len(tapes) != steps:
                raise ValueError(("C128 AI calls", len(tapes), steps))
            rows.append(
                dict(
                    army=army,
                    job=job,
                    stress=stress,
                    ground=ground,
                    forest=forest,
                    width=width,
                    positions=[list(v) for v in positions],
                    forest_cells=[list(v) for v in FOREST],
                    references=[at - pool for at in workers + [castle, mill, mine]],
                    loaded=loaded,
                    frames=frames,
                    tapes=tapes,
                    hits={f"{at:X}": n for at, n in hits.items()},
                )
            )
            return False

        core.generate(game, players=(0,), route=(1,), initialize=initializer(game), observe=observe)
    names = [
        "NORWIND.EXE",
        "ARMY__01.DAT",
        "ARMY__01.WRK",
        "ARMY__02.DAT",
        "ARMY__02.WRK",
        "MAPSEG01.SEG",
        "SCENA_01.SCN",
        "MAP_1_01.OBE",
    ]
    return dict(
        format_version=1,
        sources={n: hashlib.sha256((game / n).read_bytes()).hexdigest() for n in names},
        rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), separators=(",", ":")) + "\n")
