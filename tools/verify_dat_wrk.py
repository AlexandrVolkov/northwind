"""C41: DOS boundary registers, owner fields and real DAT-relative WRK calls."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE, UC_HOOK_INTR
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EIP, UC_X86_REG_ESP)
from verify_campaign_marks import BASE, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    hashes = {}

    def collect(*regs):
        digest.update(struct.pack(f'<{len(regs)}I', *(cpu.reg_read(r) for r in regs)))

    def interrupt(uc, number, _):
        if number == 0:
            uc.emu_stop()
            return
        if number != 0x21:
            raise ValueError(number)
        collect(UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_EDX)
        uc.reg_write(UC_X86_REG_EAX, 0xabcd0000 + i)

    def callback(uc, target, *_):
        digest.update(struct.pack('<I', target))
        collect(UC_X86_REG_EAX, UC_X86_REG_ESI)
        uc.reg_write(UC_X86_REG_ESI, 0)

    cpu.hook_add(UC_HOOK_INTR, interrupt)
    cpu.hook_add(UC_HOOK_CODE, callback, begin=0x7000, end=0x70ff)
    cpu.mem_write(0x7000, b'\xc3'*256)
    initial = cpu.context_save()
    digest = hashlib.sha256()
    for i in range(256):
        cpu.context_restore(initial)
        size = (0xffff if i == 255 else 43776) if i >= 254 else (43775 if i == 253 else i*171+i%171)
        cpu.mem_write(0x3000, b'\xa5'*86)
        cpu.mem_write(0x5000, struct.pack('<H', size))
        cpu.mem_write(0x1f31, struct.pack('<I', 0x7000+i))
        cpu.reg_write(UC_X86_REG_EDI, 0x3000)
        cpu.reg_write(UC_X86_REG_EDX, 0x5000)
        cpu.reg_write(UC_X86_REG_EBX, i+7)
        cpu.emu_start(BASE+0x3593, BASE+0x35c2, count=100)
        end = cpu.reg_read(UC_X86_REG_EIP)
        if end == BASE+0x35c2:
            collect(UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_EDX)
        elif end != BASE+0x35a3:
            raise ValueError(hex(end))
        digest.update(cpu.mem_read(0x3000, 86))
    hashes['3593'] = digest.hexdigest()

    digest = hashlib.sha256()
    for i in range(256):
        base = 0x8000 if i%2 else 0x6000
        cpu.mem_write(0x303b, struct.pack('<I', (0x7000+i-base) & 0xffffffff))
        cpu.reg_write(UC_X86_REG_EAX, 0x1234ff00+i)
        cpu.reg_write(UC_X86_REG_ECX, base)
        cpu.reg_write(UC_X86_REG_ESI, 0x5000+i)
        cpu.reg_write(UC_X86_REG_EDI, 0x3000)
        cpu.reg_write(UC_X86_REG_ESP, 0x8000)
        cpu.emu_start(BASE+0x433a, BASE+0x434d, count=100)
        if cpu.reg_read(UC_X86_REG_EIP) != BASE+0x434d or cpu.reg_read(UC_X86_REG_ESP) != 0x8000:
            raise ValueError(i)
        digest.update(cpu.mem_read(0x19c3, 4))
        collect(UC_X86_REG_ESI)
    hashes['433A'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
