#!/usr/bin/env python3
"""C113: 384 first-contact queue sequences: EE69, EDD5/F250, EEBB, next contact.

All queue/contact code is native with no service stubs. G45's loader relocates
the real message table; D895's contact-call ABI is an explicit input boundary.
"""

import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import struct
from unicorn.x86_const import *
from contact_f250_oracle import (
    _make_cpu,
    _reset_world,
    _put_queue_slot,
    _call_eebb,
    BASE,
    STOP,
    STACK_TOP,
    PART_BASE,
    PART_STRIDE,
)


def cases():
    result = []
    for owner, target, pattern, clock_index in product(range(4), range(4), range(8), range(4)):
        if owner == target:
            continue
        clock = [0, 1000, 0xFFFFFF00, 0xFFFFFFFF][clock_index]
        tick = [17, 16, 49, 1][clock_index]
        third = next(p for p in range(4) if p not in [owner, target])
        result.append(
            dict(
                owner=owner,
                target=target,
                third=third,
                pattern=pattern,
                clock=clock,
                expiry_clock=min(clock + 512, 0xFFFFFFFF),
                tick=tick,
                parameter=0xA0050607,
            )
        )
    return result


def initial_queues(c):
    # [owner,slot,type,other,time,deadline,parameter], all other slots FF/zero.
    owner, target, pattern = c["owner"], c["target"], c["pattern"]
    time = (c["clock"] - 1) & 0xFFFFFFFF
    deadline = min(c["clock"] + 1000, 0xFFFFFFFF)
    entries = []

    def fill(p, count):
        for slot in range(count):
            entries.append([p, slot, 5, (slot + 1) % 4, time, deadline, 0x12340000 + slot])

    if pattern in [1, 6]:
        entries.append([owner, 0, 3, owner, time, c["clock"] if pattern == 6 else deadline, 0x11223344])
    if pattern == 2:
        entries.append([owner, 0, 3, target, time, deadline, 0x11223344])
    if pattern == 3:
        fill(owner, 8)
    if pattern == 4:
        fill(target, 8)
    if pattern == 5:
        entries.append([target, 0, 3, target, time, deadline, 0x55667788])
    if pattern == 7:
        fill(owner, 7)
        fill(target, 7)
    return entries


def call(cpu, at, eax, ebx, parameter=0):
    cpu.mem_write(STACK_TOP, struct.pack("<I", STOP))
    cpu.reg_write(UC_X86_REG_ESP, STACK_TOP)
    cpu.reg_write(UC_X86_REG_EFLAGS, 2)
    cpu.reg_write(UC_X86_REG_EAX, eax)
    cpu.reg_write(UC_X86_REG_EBX, ebx)
    cpu.reg_write(UC_X86_REG_EBP, parameter)
    cpu.emu_start(BASE + at, STOP, count=10000)
    if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != STACK_TOP + 4:
        raise AssertionError("Contact queue call did not return cleanly")
    return cpu.reg_read(UC_X86_REG_EAX) & 255


def snapshot(cpu):
    return b"".join(
        bytes(cpu.mem_read(PART_BASE + p * PART_STRIDE + 0xB9, 16))
        + bytes(cpu.mem_read(PART_BASE + p * PART_STRIDE + 0x34, 112))
        for p in range(4)
    )


def generate(game, mutation=None):
    cpu, _, meta = _make_cpu(game)
    if mutation:
        at, old, new = mutation
        if bytes(cpu.mem_read(BASE + at, 1)) != bytes([old]):
            raise ValueError(f"Mutation guard {at:X}")
        cpu.mem_write(BASE + at, bytes([new]))
    rows = []
    for c in cases():
        _reset_world(cpu, 4, c["clock"])
        queued = initial_queues(c)
        for p, s, t, other, time, deadline, param in queued:
            _put_queue_slot(cpu, p, s, t, other, time, deadline, param)
        owner, target = c["owner"], c["target"]
        call(cpu, 0xEE69, 3 | (owner << 8), owner)
        found = int(not (cpu.reg_read(UC_X86_REG_EFLAGS) & 64))
        # D895 calls contact type 3 about its own owner; BH is the newly met participant.
        status = call(cpu, 0xEDD5, 3 | (owner << 8), owner | (target << 8), c["parameter"])
        frames = [hashlib.sha256(snapshot(cpu) + bytes([found, status])).hexdigest()]
        _call_eebb(cpu, c["tick"], c["expiry_clock"])
        frames.append(hashlib.sha256(snapshot(cpu)).hexdigest())
        status = call(cpu, 0xEDD5, 3 | (owner << 8), owner | (c["third"] << 8), c["parameter"] + 1)
        frames.append(hashlib.sha256(snapshot(cpu) + bytes([status])).hexdigest())
        rows.append(dict(case=c, queued=queued, frames=frames))
    return dict(
        format_version=1,
        source_sha256={k: meta[k] for k in ["NORWIND.EXE", "ARMY__02.DAT"]},
        message3_ttl=meta["msg3_ttl"],
        cases=rows,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    f = generate(a.game)
    a.fixture.write_text(json.dumps(f) + "\n", encoding="utf-8")
    print(f'{len(f["cases"])} sequences / {sum(len(r["frames"]) for r in f["cases"])} snapshots')
