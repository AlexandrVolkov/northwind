"""C42: 1E048 reject path and two horizontal palette-translation tails."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EDI,
                               UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EIP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0x8000, struct.pack('<II', 0x6000, STOP))
    cpu.mem_write(0x6000, bytes((n*91+47)%256 for n in range(256)))
    cpu.mem_write(0x30000, bytes((n*13+89)%256 for n in range(2048)))
    hashes = {}
    for start in (0x1e048, 0x1e04a, 0x1e072):
        digest = hashlib.sha256()
        for i in range(256):
            width, height = 2+i%254, 1+i%7
            cut = 1+(i*59)%(width-1)
            cpu.mem_write(0x40000, b'\xa5'*4480)
            for reg, value in [(UC_X86_REG_EAX, width), (UC_X86_REG_EDX, height*256+width),
                               (UC_X86_REG_ECX, width-cut if start == 0x1e04a else cut*256),
                               (UC_X86_REG_ESI, 0x30000+i), (UC_X86_REG_EDI, 0x40000+i),
                               (UC_X86_REG_ESP, 0x8000)]:
                cpu.reg_write(reg, value)
            cpu.emu_start(BASE+start, STOP, count=20000)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x8008:
                raise ValueError((start, i))
            digest.update(cpu.mem_read(0x40000, 4480))
            digest.update(struct.pack('<II', cpu.reg_read(UC_X86_REG_ESI)-0x30000,
                                      cpu.reg_read(UC_X86_REG_EDI)-0x40000))
        hashes[f'{start:X}'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
