"""Exercise all four LE:1 1CC..37D startup paths with synthetic DOS/DPMI replies."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_INTR
from unicorn.x86_const import (UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_GS, UC_X86_REG_LDTR,
                               UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_ESP, UC_X86_REG_EDI, UC_X86_REG_EIP)
from verify_campaign_marks import BASE, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    cpu.reg_write(UC_X86_REG_LDTR, (0, 0x88000, 0xff, 0x8200))
    cpu.mem_write(0x88000, struct.pack('<HHBBBB', 65535, 0, 0, 0xf3, 0xcf, 0)*8)
    read, write = cpu.reg_read, cpu.reg_write

    def reply(uc, number, _):
        ax = read(UC_X86_REG_EAX)&65535
        if number == 0x21 and ax == 0x3000:
            write(UC_X86_REG_EAX, (signature << 16) | i)
            write(UC_X86_REG_EBX, 0x30+i%10)
            write(UC_X86_REG_EDX, 0x5000)
        elif number == 0x21 and ax >> 8 == 0x4a:
            digest.update(struct.pack('<I', read(UC_X86_REG_EBX)))
        elif number == 0x21 and ax == 0xff00:
            write(UC_X86_REG_EAX, int(group == 2))
        elif number == 0x31 and ax == 6:
            write(UC_X86_REG_ECX, int(i%3 == 1))
            write(UC_X86_REG_EDX, int(i%3 == 2))
        else:
            raise ValueError((number, ax))

    cpu.hook_add(UC_HOOK_INTR, reply)
    hashes = []
    for group, signature in enumerate([0x4458, 0x4243, 0, 0]):
        digest = hashlib.sha256()
        for i in range(300):
            cpu.mem_write(0x2ad4, b'\xcc'*0x45)
            cpu.mem_write(0x5c, struct.pack('<I', (0, 1, 4095, 4096, 4097, 0xffffffff)[i%6]))
            cpu.mem_write(0x5010, struct.pack('<I', 0x6000+i))
            cpu.mem_write(0x501c, struct.pack('<I', i*300))
            cpu.mem_write(0x602c+i, struct.pack('<H', i*127))
            cpu.mem_write(0x2c, struct.pack('<H', 0x34))
            write(UC_X86_REG_DS, 0x0c)
            write(UC_X86_REG_ES, 0x1c)
            write(UC_X86_REG_GS, 0x34 if i%2 else 0)
            write(UC_X86_REG_ESP, 0x8000+i)
            cpu.emu_start(BASE+0x1cc, BASE+0x37d, count=200)
            if read(UC_X86_REG_EIP) != BASE+0x37d:
                raise ValueError('Bad entry')
            digest.update(cpu.mem_read(0x2ad4, 0x45))
            digest.update(cpu.mem_read(0x240, 2))
            digest.update(struct.pack('<II', read(UC_X86_REG_ESP), read(UC_X86_REG_EDI)))
        hashes.append(digest.hexdigest())
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
