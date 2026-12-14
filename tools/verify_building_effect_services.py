"""C55: D77A/996F, D6E6, D740/982B, 68BD and A47E in the original LE."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_ECX as CX,
                              UC_X86_REG_EDX as DX, UC_X86_REG_ESI as SI, UC_X86_REG_EDI as DI,
                              UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_EFLAGS)
from verify_campaign_marks import BASE, STOP, machine, EXE_SHA256


def generate(game):
    cpu = machine(game)
    w, read, reg = cpu.mem_write, cpu.mem_read, cpu.reg_read
    effect, victim, dat = 0x20000, 0x31000, 0x40000

    def put(p, value):
        w(p, struct.pack('<I', value))

    def run(address, ax=0, bx=0, stop=STOP):
        put(0x80000, STOP)
        for r, v in [(AX, ax), (BX, bx), (SI, effect), (DI, effect), (UC_X86_REG_ESP, 0x80000)]:
            cpu.reg_write(r, v)
        cpu.emu_start(BASE+address, stop, count=1000)
        if reg(UC_X86_REG_EIP) != stop:
            raise ValueError(address)

    w(0x18de, bytes([8]))
    put(0x18e6, 256)
    put(0x18ea, 256)
    put(0x6aa, 0x30000)
    put(0x6ce, dat)
    put(0x18ee, 0x50000)
    put(0x18fe, 0x52000)
    for layer in range(4):
        put(0x18ce+layer*4, 0x60000+layer*1024)
    sums = {k: hashlib.sha256() for k in ('sound', 'flight', 'strike', 'template')}
    # Keep stub instructions constant so cached Unicorn blocks see each new byte.
    for off, p in [(0x9e41, 0x7500), (0x9e55, 0x7501)]:
        w(BASE+off, b'\xa0'+struct.pack('<I', p)+b'\xc3')
    for i in range(256):
        w(effect, bytes(34))
        army = 1+i%2
        w(effect+1, bytes([army]))
        put(0x6db+86*army, 0x70000+army)
        put(effect+7, i)
        put(effect+12, 255-i)
        run(0xa47e, 7+i%2, stop=BASE+0x1416b)
        sums['sound'].update(struct.pack('<5I', *(reg(r) for r in (AX, BX, CX, DX, SI))))
        w(0x7500, bytes([i, i*73&255]))
        run(0xd77a, [1, 4, 5][i%3], 2+i%3)
        sums['flight'].update(read(effect, 34))
        for _ in range(4):
            run(0xd6e6)
            sums['flight'].update(read(effect, 34)+bytes([reg(UC_X86_REG_EFLAGS)>>6&1]))
        put(effect+7, 48)
        put(effect+12, 80)
        w(effect+5, bytes([i]))
        put(0x60000+(i%4)*1024+17*4, 0 if i%5 == 0 else 0x1000)
        w(0x52000, bytes([i]))
        w(victim, bytes(50))
        put(victim+4, 48+i%20)
        put(victim+8, 80)
        w(victim+0x19, bytes([i%13]))
        w(dat+3, bytes([1, 1]))
        put(dat+0x40, 0x8000 if i%7 == 0 else 0)
        w(dat+0x44, bytes([i//3%8]))
        run(0xd740, [2, 5, 6][i%3])
        sums['strike'].update(read(victim, 50)+bytes([reg(AX)&255]))
        w(effect, bytes([army]))
        w(effect+14, bytes([i%22]))
        put(0x6ce+86*army, dat+army*0x1000)
        run(0x68bd)
        sums['template'].update(struct.pack('<I', reg(DX)))
    return dict(exe=EXE_SHA256, **{k: v.hexdigest() for k, v in sums.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
