"""C98. Enter from 4965 until selection finalization at 4B79, or RET on failure."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP
from analyze_executable import INNER_MZ, read_le_objects
from verify_campaign_marks import BASE, STOP, machine


def generate(game, panels=False):
    cpu = machine(game)
    w = cpu.mem_write

    def put(at, value):
        w(at, struct.pack('<I', value))

    def before_finish(uc, *_):
        if pause:
            uc.emu_stop()

    cpu.hook_add(UC_HOOK_CODE, before_finish, begin=BASE+0x4b79, end=BASE+0x4b79)
    put(0x6aa, 0x40000)
    put(0x6ce, 0x50000)
    put(0x18ce, 0x30000)
    put(0x18de, 32)
    put(0x18e2, 32)
    put(0xed20, 0x60000)
    put(0x1c35, 0x1c)
    stubs = (0x1df08, 0xd182, 0xa4a9) if panels else (0x6a73, 0x6acd, 0xa4a9)
    for entry in stubs:
        w(BASE+entry, b'\xc3')
    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    w(0x2be, data[0x2be:0x2dc])
    if panels:
        for address in (0x4e, 0x147, 0x37b):
            size, callback = struct.unpack_from('<II', data, address)
            w(address, data[address:address+9+size])
            put(address+4, BASE+callback)
            w(BASE+callback, b'\xc3')
    final = hashlib.sha256()
    digest = hashlib.sha256()
    counts = Counter()
    for i in range(128):
        owner = i % 4
        x, y = i*7 % 19, i*11 % 19
        put(0x983+245*owner, 64*25)
        put(0x988+245*owner, 64)
        put(0xdce, 0x7f2)
        w(0x7f2, bytes(30))
        w(0x4c, bytes([i%16]))
        w(0x1c87, b'\x00')
        put(0x1969, 0x40040 if panels else 0)
        w(0x1c89, b'\x00')
        w(0x1a1b, b'\x00')
        put(0x1906, x)
        put(0x190a, y)
        w(0x1972, bytes([owner]))
        w(0x60000, bytes([owner])+bytes(0x1a34))
        used = 255 if i % 8 == 7 else i % 7
        w(0x6007b+256-used, b'\x01'*used)
        w(0x1c88, b'\x00')
        w(0x30000, bytes(3*4096))
        for j in range(24):
            col = (x+(-1, 0, 13, 14, 4, 8)[j%6]) % 32
            row = (y+(-1, 0, 13, 14)[j//6]) % 32
            offset = 64*(j+1)
            p = 0x40000+offset
            put(p+4, 32*col+5)
            put(p+8, 32*row+11)
            put(p+16, 64)
            w(p+20, bytes([j*7]))
            w(p+23, bytes([j%2]))
            w(p+25, b'\x01')
            w(0x50000+171*j+0x74, bytes([1 << (j%8), 0, j+3]))
            w(p+3, bytes([(owner+int((j+i)%5 == 0)) % 4]))
            w(p+14, bytes([j, int(i%11 != 0 and (j+i)%7 != 0)]))
            w(p+27, b'\x00')
            put(0x50040+171*j, (0, 0, 4, 8, 0)[(j+i)%5])
            put(0x30000+4*(1024*(j%3)+32*row+col), offset)
        if i % 3 == 1:
            put(0x30000+4*(1024+32*y+x), 64*8)
            put(0x30000+4*(2048+32*y+x), 64*8)
        put(0x80000, STOP)
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        pause = True
        cpu.emu_start(BASE+0x4965, STOP, count=50000)
        pc = cpu.reg_read(UC_X86_REG_EIP)
        if pc not in (STOP, BASE+0x4b79) or cpu.reg_read(UC_X86_REG_ESP) != 0x80000+4*(pc == STOP):
            raise ValueError(f'Unexpected selection exit {pc:X}')
        hits = -1 if pc == STOP else cpu.reg_read(UC_X86_REG_EAX)
        counts[hits] += 1
        digest.update(struct.pack('<i', hits))
        digest.update(cpu.mem_read(0x1c88, 1))
        digest.update(cpu.mem_read(0x60000, 0x1a35))
        digest.update(cpu.mem_read(0x40040, 24*64)[27::64])
        if pc != STOP:
            pause = False
            cpu.emu_start(BASE+0x4b79, STOP, count=50000)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
                raise ValueError(f'Finalization failed {i}')
        if panels:
            actual = cpu.mem_read(0x1c89, 1)[0], cpu.mem_read(0x1a1b, 1)[0]
            if actual != (int(hits > 1), int(hits > 0)):
                raise ValueError(f'Panel flags {i}')
            size = 150 if hits == 1 else 210 + 30*(i%16 < 15) if hits > 1 else 0
            if cpu.mem_read(0xdce, 4) != struct.pack('<I', 0x7f2+size):
                raise ValueError(f'Panel records {i}')
        final.update(cpu.mem_read(0x60000, 0x1a35))
        final.update(cpu.mem_read(0x40040, 24*64)[27::64])
        for at, size in [(0x1969, 4), (0x1c87, 1), (0x4c, 1), (0x7f2+24, 4)]:
            final.update(cpu.mem_read(at, size))
    return dict(final_sha256=final.hexdigest(), histogram={str(k): v for k, v in sorted(counts.items())}, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--panels', action='store_true')
    args = parser.parse_args()
    print(json.dumps(generate(args.game, args.panels), indent=2))
