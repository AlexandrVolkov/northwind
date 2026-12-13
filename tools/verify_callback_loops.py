"""C41: execute the initializer, panel and menu walkers, including indirect calls."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EDX, UC_X86_REG_EDI, UC_X86_REG_ESI,
                               UC_X86_REG_ESP, UC_X86_REG_EIP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    cpu.mem_write(0x7000, b'\xc3\xc3')

    def callback(uc, target, *_):
        if start == 0x5aa:
            entry = 0x2dcc + (target-0x7000)*6
            if i & 128:
                uc.mem_write(0x2dcd + (0x7001-target)*6, bytes(1))
            uc.reg_write(UC_X86_REG_EDX, 0)
        elif start == 0xe559:
            entry = uc.reg_read(UC_X86_REG_ESI)
            if i & 16:
                uc.mem_write(0xdce, struct.pack('<I', entry+1))
            uc.reg_write(UC_X86_REG_ESI, 0)
        else:
            entry = uc.reg_read(UC_X86_REG_EDI)
            if i & 16 and entry == 0x4000 and count >= 2:
                uc.mem_write(entry, struct.pack('<I', 2*stride))
        digest.update(struct.pack('<II', entry, target))
        if start == 0x5aa:
            digest.update(uc.mem_read(entry, 6))

    cpu.hook_add(UC_HOOK_CODE, callback, begin=0x7000, end=0x7001)
    hashes = {}
    for start, cases in [(0x5aa, 1024), (0xe559, 64), (0x18ec5, 64)]:
        digest = hashlib.sha256()
        for i in range(cases):
            count, stride = i % 16, 10+i//32
            threshold = (0, 1, 127, 255)[i//256]
            if start == 0x5aa:
                addr, size = 0x2dcc, 12
                for j in range(2):
                    state = 2 if i & (1 << j) else 3*j
                    priority = (0, 1, 127, 255)[(i >> (2+2*j)) & 3]
                    target = 0 if i & 64 and j == 0 else 0x7000+j
                    cpu.mem_write(addr+j*6, struct.pack('<BBI', state, priority, target))
            elif start == 0xe559:
                addr, size = 0xdce, 4
                cpu.mem_write(addr, struct.pack('<I', 0x7f2+30*count-(i//32)))
                for j in range(count):
                    cpu.mem_write(0x7f2+j*30+12, struct.pack('<I', 0x7000+j%2))
            else:
                addr, size = 0x4000, 4
                for j in range(count):
                    cpu.mem_write(addr+j*stride, struct.pack('<IHI', stride, j, 0x7000+j%2))
                cpu.mem_write(addr+count*stride, b'\xff'*4)
            cpu.reg_write(UC_X86_REG_EAX, threshold)
            cpu.reg_write(UC_X86_REG_EDI, 0x4000)
            cpu.reg_write(UC_X86_REG_ESP, 0x8000)
            cpu.emu_start(BASE+start, STOP, count=2000)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x8004:
                raise ValueError((hex(start), i))
            digest.update(cpu.mem_read(addr, size))
        hashes[f'{start:X}'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
