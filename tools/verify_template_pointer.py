"""C114: real 3396 DAT bases -> 68A0 -> 1EB5C, all episode templates.

Host-selected DPMI bases cover all sixteen aligned low-word pages. These are
conditional bytes for that host, not a claim about an unobserved DOS/4GW heap.
"""

import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import struct
from unicorn.x86_const import *
import verify_campaign_revisit as host
from verify_campaign_marks import BASE, STOP

EPISODES = [("game.epi", list(range(1, 11))), ("demo.epi", [21]), ("demo2.epi", [22])]
MUTATIONS = [(0x68B3, 0xAB, 0xAA), (0x1EB15, 6, 7), (0x1EB18, 7, 6)]


def table(cpu, state, case):
    read = lambda at, n: bytes(cpu.mem_read(at, n))
    u = lambda at: struct.unpack("<I", read(at, 4))[0]
    epi = state["files"][case["episode"]]
    codes = epi[0x166 + epi[0] * epi[1] :][: epi[4]]
    base = u(0x6A2)
    armies = []
    for slot, code in enumerate(codes):
        count = read(0x6CA + slot * 86 + 0x55, 1)[0]
        ptr = u(0x6CE + slot * 86)
        armies.append(dict(slot=slot, file=int(code), templates=count, pointer=ptr, relative=ptr - base))
    return dict(base=base, armies=armies)


def generate(game, mutation=None, all_bases=True):
    rows = []
    maps = []
    for (episode, missions), sound, page in product(EPISODES, [0, 1], range(16) if all_bases else [0]):
        base = 0x400000 + 0x1000 * page

        def observe(cpu, state, case):
            metadata = table(cpu, state, case)
            if mutation:
                at, old, new = mutation
                if cpu.mem_read(BASE + at, 1)[0] != old:
                    raise ValueError("Mutation guard")
                cpu.mem_write(BASE + at, bytes([new]))
                cpu.ctl_flush_tb()

            def run(entry, **regs):
                cpu.mem_write(0x80000, struct.pack("<I", STOP))
                cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                cpu.reg_write(UC_X86_REG_EFLAGS, 2)
                for key, value in regs.items():
                    cpu.reg_write(globals()["UC_X86_REG_" + key.upper()], value)
                cpu.emu_start(BASE + entry, STOP, count=5000)
                if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
                    raise ValueError("Return")

            digest = hashlib.sha256()
            words = []
            blank = bytearray([0xA5] * 420)
            for i in range(20):
                blank[21 * i] = 255
            for army in metadata["armies"]:
                values = []
                for template in range(army["templates"]):
                    run(0x68A0, eax=(army["slot"] << 8) | template, ecx=0x11223344)
                    pointer = cpu.reg_read(UC_X86_REG_EDI)
                    cpu.mem_write(0x50000, bytes(blank))
                    run(
                        0x1EB5C,
                        eax=0x6A,
                        ebx=0x7F50,
                        ecx=0x11223344,
                        edx=pointer,
                        edi=0x50000,
                        ebp=0x12345678,
                    )
                    record = bytes(cpu.mem_read(0x50000, 21))
                    digest.update(struct.pack("<I", pointer) + record)
                    values.append(list(record[6:8]))
                words.append(values)
            rows.append(
                dict(
                    episode=episode,
                    sound=sound,
                    page=page,
                    case=case,
                    **metadata,
                    words=words,
                    sha256=digest.hexdigest()
                )
            )
            return False

        host.generate(
            game,
            players=(sound,),
            route=[missions[0]],
            module_base=base,
            episode_for_map=lambda m: episode,
            observe_episode=observe,
        )
    for episode, missions in EPISODES:
        for sound in [0, 1]:

            def after_map(cpu, state, case, player, place):
                maps.append(dict(map=case["map"], episode=episode, sound=sound, **table(cpu, state, case)))
                return False

            host.generate(
                game, players=(sound,), route=missions, episode_for_map=lambda m: episode, observe=after_map
            )
    return dict(
        format_version=1,
        source_sha256={
            name: hashlib.sha256((game / name).read_bytes()).hexdigest()
            for name in ["NORWIND.EXE", "GAME.EPI", "DEMO.EPI", "DEMO2.EPI"]
        },
        rows=rows,
        maps=maps,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
