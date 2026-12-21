"""C122: real 1A8A4 indirect dispatch -> leader/settlement/link input handlers.

Synthetic lists; real 18699 hit test and 1B0D9 placement. Only 186F7 erase is
recorded. Mode 1 is run on hover as the original UI loop does, not just clicks.
"""

import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *
from verify_campaign_marks import BASE, LIST, machine, run, EXE_SHA256

HANDLERS = [0x1A901, 0x1AA12, 0x1AA12, 0x1A8D1]
MUTATIONS = [(0x1A997, 1, 2), (0x1AA8B, 1, 2), (0x1AACE, 2, 1)]


def records(center, overlap):
    coordinates = [(40, 50), (320, 240), (600, 450), (500, 100)]
    if overlap:
        coordinates = [coordinates[center]] * 4
    b = bytearray([4])
    for i, ((x, y), handler) in enumerate(zip(coordinates, HANDLERS)):
        r = bytearray(88)
        struct.pack_into("<6I", r, 0, x, y, 16, 16, 32 + i, BASE + handler)
        r[0x21] = 128 if i == 2 else 0
        b.extend(r)
    return b


def events(index):
    x, y = [(40, 50), (320, 240), (600, 450)][index]

    def e(x, y, press=False, right=False, deliver=True):
        return dict(x=x, y=y, press=press, right=right, deliver=deliver)

    return [
        e(x, y, deliver=False),
        e(x, y, right=True),
        e(x, y, True),
        e(x, y, deliver=False),
        e(0, 0, deliver=False),
        e(x - 8, y, True),
        e(x + 8, y, True),
        e(x - 7, y, True),
        e(0, 0, True),
        e(x, y, right=True),
        e(x, y, True),
        e(x, y, right=True),
        e(500, 100, True),
        e(x, y, True),
        e(639, 479, deliver=False),
        e(x, y, True),
    ]


def generate(game, mutation=None):
    cpu = machine(game)
    if mutation:
        at, old, new = mutation
        if cpu.mem_read(BASE + at, 1)[0] != old:
            raise ValueError(f"Mutation guard {at:X}: {cpu.mem_read(BASE+at,1)[0]:02X} != {old:02X}")
        cpu.mem_write(BASE + at, bytes([new]))
    log = bytearray()
    dispatched = []
    cpu.mem_write(BASE + 0x186F7, b"\xc3")

    def hook(cpu, pc, size, _):
        if pc == BASE + 0x186F7:
            log.extend(
                struct.pack(
                    "<5I",
                    0x186F7,
                    *[
                        cpu.reg_read(r)
                        for r in [UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX]
                    ],
                )
            )
        if pc - BASE in HANDLERS:
            dispatched.append((cpu.reg_read(UC_X86_REG_ESI) - LIST - 1) // 88)

    cpu.hook_add(UC_HOOK_CODE, hook)
    rows = []
    for index, overlap in product(range(3), [False, True]):
        cpu.mem_write(LIST, bytes(records(index, overlap)))
        cpu.mem_write(0xB1BC, struct.pack("<I", LIST))
        cpu.mem_write(0xC94F, bytes(4))
        frames = []
        for event in events(index):
            log.clear()
            dispatched.clear()
            cpu.mem_write(0x193A, struct.pack("<I", int(event["press"])))
            cpu.mem_write(0x194B, bytes([2 if event["right"] else 0]))
            cpu.mem_write(0x194D, struct.pack("<II", event["x"], event["y"]))
            run(cpu, 0x1A8A4, 1, 0, 0)
            b = bytearray(cpu.mem_read(LIST, 1 + 4 * 88))
            for i in range(4):
                struct.pack_into("<I", b, 1 + i * 88 + 20, HANDLERS[i])
            selected = struct.unpack("<I", cpu.mem_read(0xC94F, 4))[0]
            output = bytes(b) + struct.pack("<I", selected) + bytes(dispatched) + log
            frames.append(
                dict(
                    selected=-1 if selected == 0 else (selected - LIST - 1) // 88,
                    open=[bool(b[1 + i * 88 + 33] & 1) for i in range(4)],
                    dispatched=list(dispatched),
                    sha256=hashlib.sha256(output).hexdigest(),
                )
            )
        rows.append(dict(index=index, overlap=overlap, events=events(index), frames=frames))
    return dict(format_version=1, source_sha256=EXE_SHA256, rows=rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
