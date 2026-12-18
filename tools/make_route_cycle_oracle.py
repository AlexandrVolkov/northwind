"""C83. Two persistent actors sharing the occupancy plane and route storage."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_ECX as CX,
                              UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP)
from verify_campaign_marks import machine, BASE, STOP
from analyze_executable import read_le_objects, INNER_MZ
from verify_route_contact import PLANES, ROUTES

POOL, WRK = 0x20000, 0x60000


def generate(game, sabotage=None):
    cpu = machine(game)
    w, read, reg, put = cpu.mem_write, cpu.mem_read, cpu.reg_read, cpu.reg_write

    def store(p, value):
        w(p, struct.pack('<I', value))

    ds = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][1]['payload']
    w(0x19c7, ds[0x19c7:0x19d7])
    store(0x6aa, POOL)
    store(0x6b6, ROUTES)
    w(0x18ce, struct.pack('<6I', PLANES, PLANES+256, PLANES+512, 0, 8, 8))
    store(0x6ce, 0x50000)
    store(0x6d3, WRK)
    w(0x50003, bytes([1, 1]))
    w(WRK, b'\x90\xc3')
    w(0x1c4e, bytes([1, 2]))
    w(0x6c6, bytes([2]))
    w(0x525, bytes([7, 7]))
    for owner, x in enumerate((2, 5)):
        offset = 256 + 64*owner
        store(0x983+245*owner, offset+64)
        store(0x988+245*owner, offset)
        r = bytearray(64)
        r[3], r[4], r[8], r[16], r[25] = owner, x*32, 128, 64, 40
        r[40:44] = b'\xff'*4
        w(POOL+offset, bytes(r))
        store(PLANES+4*(32+x), offset)
    routes = bytearray(16384)
    routes[::64] = b'\xff'*256
    w(ROUTES, bytes(routes))

    def service(_, addr, size, user):
        if addr == BASE+0x73f5:
            w(0x51000, bytes([inward, inward if tick >= 300 else 8-inward, 8, 0, 0, 0]))
            store(0x2730, 0x51000)
        else:
            cell = old + (1 if reg(AX)&255 == 2 else -1)
            put(CX, PLANES+cell*4)
            put(BX, 3 if any(read(PLANES+cell*4, 4)) else 0)

    for entry in [0x73f5, 0x7c63]:
        w(BASE+entry, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, service, begin=BASE+entry, end=BASE+entry)
    cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(), begin=STOP, end=STOP)
    frames = []
    for tick in range(304):
        w(0x1c61, b'\x02')
        store(0x80000, STOP)
        put(SP, 0x80000)
        pending = []
        visits = 0
        digest = hashlib.sha256()
        entry = BASE+0x42bb
        while True:
            cpu.emu_start(entry, WRK, count=500)
            if reg(IP) == STOP:
                break
            if reg(IP) != WRK or visits >= 2:
                raise ValueError((tick, hex(reg(IP))))
            visits += 1
            actor = reg(SI)
            inward = 2 if actor == POOL+256 else 6
            old = 32 + (read(actor+4, 1)[0] >> 5)
            saved = cpu.context_save()
            store(0x81000, STOP)
            put(SP, 0x81000)
            cpu.emu_start(BASE+0x7fa7, STOP, count=3000)
            if reg(IP) != STOP:
                raise ValueError(tick)
            direction, status = reg(AX)&255, reg(AX)>>8&255
            digest.update(bytes([direction, status])+read(PLANES, 768))
            if status == 32:
                pending.append((actor, old, 1 if direction == 2 else -1))
            cpu.context_restore(saved)
            entry = WRK+1
        for actor, old, dx in pending:
            if sabotage != ('trail', tick):
                store(PLANES+4*old, 0)
            store(actor+4, (old-32+dx)*32)
        if sabotage == ('health', tick):
            w(POOL+320+25, b'\x28')
        digest.update(read(POOL+256, 128)+read(PLANES, 768)+read(ROUTES, 16384))
        digest.update(read(0x1c4f, 1)+read(0x19ea, 1)+read(16, 1)+read(0x1c61, 1))
        frames.append(digest.hexdigest())
        if sabotage and tick == sabotage[1]:
            return frames
    if read(POOL+256+25, 1)[0] or read(POOL+320+25, 1)[0]:
        raise ValueError('No mutual contact')
    return frames


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    frames = generate(args.game)
    for change in [('trail', 101), ('health', 303)]:
        broken = generate(args.game, change)
        if broken[:-1] != frames[:len(broken)-1] or broken[-1] == frames[len(broken)-1]:
            raise ValueError(change)
    args.fixture.write_text(json.dumps(frames, indent=2)+'\n')
