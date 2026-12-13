"""C45: INT 33h function 3, button transitions and actual defeat wait loop."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE, UC_HOOK_INTR
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_ESP, UC_X86_REG_EIP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    cpu.mem_write(BASE+0x3db5, b'\xc3')
    hashes = {}

    def service(uc, *_):
        nonlocal polls
        polls += 1
        if polls == 5:
            uc.mem_write(0x1c35, b'\x01\0')

    def mouse(uc, number, _):
        if number != 0x33 or uc.reg_read(UC_X86_REG_EAX) != 3:
            raise ValueError(number)
        buttons = mask if polls >= delay else 0
        uc.reg_write(UC_X86_REG_EBX, buttons)
        uc.reg_write(UC_X86_REG_ECX, i*193 % 65536)
        uc.reg_write(UC_X86_REG_EDX, i*43 % 65536)

    cpu.hook_add(UC_HOOK_INTR, mouse)
    cpu.hook_add(UC_HOOK_CODE, service, begin=BASE+0x3db5, end=BASE+0x3db5)
    for entry in (0x114e8, 0x19cd5):
        digest = hashlib.sha256()
        for i in range(512):
            polls = 0
            delay = 0 if entry == 0x114e8 else 1+i//8%4
            mask = (i%8) | (0xabcd0000 if i & 256 else 0)
            cpu.mem_write(0x1930, b'\xa5'*64)
            cpu.mem_write(0x1c35, b'\xff\xff')
            cpu.mem_write(0x193a, struct.pack('<I', 0x12340000 | (i//8%8)))
            cpu.mem_write(0x18e6, struct.pack('<II', 2048, 1024))
            cpu.mem_write(0x190e, struct.pack('<II', i, 2*i))
            cpu.mem_write(0x1965, struct.pack('<HH', 2*i, i))
            cpu.reg_write(UC_X86_REG_ESP, 0x8000)
            cpu.emu_start(BASE+entry, STOP, count=1000)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP:
                raise ValueError((entry, i))
            digest.update(cpu.mem_read(0x1930, 64))
            digest.update(cpu.mem_read(0x1c35, 2))
            digest.update(bytes([polls]))
        hashes[f'{entry:X}'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
