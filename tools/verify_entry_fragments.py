"""C42: replay split instructions at their real starts and check the outgoing machine state."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP, UC_X86_REG_ESP,
                               UC_X86_REG_EFLAGS, UC_X86_REG_EIP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine

REGS = [UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBX,
        UC_X86_REG_ESP, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_EDI]
ENDS = {0x246f: 0, 0x2480: 0x2481, 0x390e: 0x391b, 0x68d8: 0x68df, 0xb394: 0,
        0xc5d7: 0xc5dc, 0xdeda: 0xdee4, 0xe65a: 0, 0xeffb: 0xef3f, 0x11b4d: 0,
        0x132e4: 0, 0x19cd5: 0x19cde, 0x1c93e: 0x1c93f, 0x1c9eb: 0, 0x1ebea: 0, 0x21c9a: 0}


def generate(game):
    cpu = machine(game)
    hashes = {}

    def add(*values):
        digest.update(struct.pack(f'<{len(values)}I', *values))

    def call(uc, address, *_):
        nonlocal polls
        if address == BASE+0x132ed:
            polls += 1
            add(struct.unpack('<H', uc.mem_read(0x1c35, 2))[0])
            if polls == 2+i%5:
                uc.mem_write(0x1c35, struct.pack('<H', 1 << (i%16)))
            return
        add(address-BASE, *(uc.reg_read(REGS[k]) for k in (0, 1, 2, 6)))
        if address == BASE+0xdf2a:
            uc.reg_write(UC_X86_REG_ESI, 0)
        else:
            pos = uc.reg_read(UC_X86_REG_ESI)
            uc.reg_write(UC_X86_REG_ESI, pos+bytes(uc.mem_read(pos, 8)).index(0))

    for target in (0xdf2a, 0x6c66, 0x132ed):
        if target != 0x132ed:
            cpu.mem_write(BASE+target, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, call, begin=BASE+target, end=BASE+target)
    for entry, end in ENDS.items():
        digest = hashlib.sha256()
        for i in range(32):
            polls = 0
            for j, reg in enumerate(REGS):
                cpu.reg_write(reg, 0xa5000000+i*256+j)
            cpu.reg_write(UC_X86_REG_ESI, 0x3000)
            cpu.reg_write(UC_X86_REG_ESP, 0x8000)
            cpu.reg_write(UC_X86_REG_EFLAGS, 0x403 if entry == 0x2480 else 3)
            pop = {0x246f: 1, 0x1c9eb: 8, 0x21c9a: 5}.get(entry, 0)
            cpu.mem_write(0x8000, struct.pack(f'<{pop+1}I', *(i*100+j for j in range(pop)), STOP))
            cpu.mem_write(2, bytes([i]))
            cpu.mem_write(0x4d, bytes([255-i]))
            cpu.mem_write(0x3008, bytes([i]))
            cpu.mem_write(0x1c35, b'\xff'*4)
            if entry == 0xb394:
                cpu.reg_write(UC_X86_REG_EDX, (0x4000-STOP) & 0xffffffff)
                records = b''.join(struct.pack('<HH', 30*j, 70+i)+b'A'*j+b'\0' for j in range(i%8))
                cpu.mem_write(0x4000, records+b'\xff\xff')
            dest = 0x3a74 if entry == 0x390e and i == 9 else end
            stop = BASE+dest if dest else STOP
            cpu.emu_start(BASE+entry, stop, count=500)
            if cpu.reg_read(UC_X86_REG_EIP) != stop:
                raise ValueError((entry, i))
            add(dest or STOP, *(cpu.reg_read(reg) for reg in REGS), cpu.reg_read(UC_X86_REG_EFLAGS) & 0xcc5)
            digest.update(cpu.mem_read(0x1c35, 4))
            if entry == 0x1c93e:
                digest.update(cpu.mem_read(0x7fe0, 32))
        hashes[f'{entry:X}'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
