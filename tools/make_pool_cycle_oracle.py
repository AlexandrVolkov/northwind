"""C84. Alternate A758 and 98DB, then run the census and growth on the same DS."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_ECX as CX,
                              UC_X86_REG_EDX as DX, UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP,
                              UC_X86_REG_EIP as IP)
from verify_campaign_marks import machine, BASE, STOP


def generate(game, mutation=None):
    cpu = machine(game)
    w, read = cpu.mem_write, cpu.mem_read

    def put(p, v):
        w(p, struct.pack('<I', v))

    def word(p):
        return int.from_bytes(read(p, 4), 'little')

    def call(entry):
        w(0x80000, struct.pack('<4I', STOP, 11, 12, 13))
        cpu.reg_write(SP, 0x80000)
        cpu.emu_start(BASE+entry, STOP, count=20000)
        if cpu.reg_read(IP) != STOP:
            raise ValueError((tick, entry))

    put(0x6aa, 0x40000)
    put(0x6ba, 0x70000)
    put(0x6ce, 0x20000)
    put(0x6d3, 0x60000)
    w(0x60030, b'\xc3')
    w(0x6c6, b'\x02')
    put(0x18de, 72)
    put(0x18e2, 56)
    for kind, flags in enumerate([8, 0x108, 0x28, 0]):
        row = 0x20000+171*kind
        w(row, bytes([48+8*kind]))
        put(row+0x3b, 0x30)
        put(row+0x40, flags)
        w(row+0x45, b'\x45')
        put(row+0x78, 32)
        put(row+0x88, kind)
    for owner in range(2):
        p = 0x97a+245*owner
        put(p+5, 0x40000+65536*owner)
        put(p+9, 65536*owner)
        put(p+14, 65536*owner)
    frames = []
    for tick in range(384):
        owner, phase = tick%2, tick//2%12
        p = 0x97a+245*owner
        put(0x1ca9, tick*128)
        if phase in (0, 1, 2, 3, 5, 7):
            kind = (tick//2+owner+tick//24)%4
            for reg, value in [(AX, owner<<8), (BX, 0x100+kind), (CX, 64+tick*3), (DX, 96+tick*2)]:
                cpu.reg_write(reg, value)
            call(0xa758)
        else:
            pos, end = word(p+14), word(p+9)
            chain = []
            while pos < end:
                chain.append(pos)
                stride = word(0x40000+pos+16)
                if not stride:
                    raise ValueError(pos)
                pos += stride
            index = {4: 1, 6: 0, 8: -1, 9: 1, 10: -1, 11: 0}[phase]
            cpu.reg_write(SI, 0x40000+chain[index])
            call(0x98db)
        if mutation and mutation[0] == tick:
            ptr = mutation[1]
            w(ptr, bytes([read(ptr, 1)[0]^1]))
        digest = hashlib.sha256(read(0x40000, 131072))
        for i in range(2):
            digest.update(read(0x719f5+i*0x1a35, 8))
        for entry in (0xd453, 0xd40c):
            call(entry)
            digest.update(read(0x97a, 490)+read(0x1c6e, 16))
        frames.append(digest.hexdigest())
        if mutation and mutation[0] == tick:
            return frames
    return frames


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    frames = generate(args.game)
    for change in [(1, 0x50019), (8, 0x719f5), (22, 0x40010)]:
        bad = generate(args.game, change)
        if bad[:-1] != frames[:change[0]] or bad[-1] == frames[change[0]]:
            raise ValueError(change)
    args.fixture.write_text(json.dumps(frames, indent=2)+'\n')
