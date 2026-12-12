"""Replay LE:1 13C56..13DE1 with a DOS environment and simulated DPMI driver."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_INTR
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX,
                               UC_X86_REG_EDX, UC_X86_REG_EDI, UC_X86_REG_ESI,
                               UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_EFLAGS,
                               UC_X86_REG_GDTR, UC_X86_REG_DS, UC_X86_REG_ES)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine
from analyze_executable import read_le_objects, INNER_MZ


def generate(game):
    cpu = machine(game)
    segment = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    case = segment[0xacbc:0xadbc]
    cpu.mem_write(0xacbc, case)
    cpu.reg_write(UC_X86_REG_GDTR, (0, 0x88000, 0xff, 0))
    for index, base in enumerate([0, 0x60000, 0x70000], 1):
        cpu.mem_write(0x88000+8*index, struct.pack('<HHBBBB', 65535, 0, base >> 16, 0x93, 0xcf, 0))
    cpu.reg_write(UC_X86_REG_DS, 8)
    cpu.reg_write(UC_X86_REG_ES, 8)
    cpu.mem_write(0x6002c, struct.pack('<H', 24))
    cpu.mem_write(0x69e5, struct.pack('<I', 0x4000))
    cpu.mem_write(0x4003, struct.pack('<I', 0x5000))
    cpu.mem_write(0x5012, struct.pack('<HH', 0x20, 0x300))
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    hashes = []

    def interrupt(uc, number, _):
        if number == 0x21 and uc.reg_read(UC_X86_REG_EAX) == 0x6200:
            uc.reg_write(UC_X86_REG_EBX, 16)
        elif number == 0x31:
            regs = [uc.reg_read(r) for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDI)]
            if regs != [0x300, 0x66, 0, 0x650]:
                raise ValueError(regs)
            digest.update(uc.mem_read(0x650, 50))
            uc.mem_write(0x66c, struct.pack('<H', 0xffff if i%2 else 0))
        else:
            raise ValueError(number)

    cpu.hook_add(UC_HOOK_INTR, interrupt)
    for group in range(5):
        digest = hashlib.sha256()
        for i in range(300):
            letter = 1+i%255
            name = b'V' + bytes([letter])
            key = b'v' + bytes([case[letter]])
            value = bytes([letter])*(i%151)
            env = [key+b'=', b'Q=1\0'+key+b'=', b'X'+key+b'=', key+b'X=', b'Q=1\0'][group]
            cpu.mem_write(0x70000, env+value+b'\0\0')
            cpu.mem_write(0x3020, name+b'\0')
            cpu.mem_write(0x5032, b'\xcc'*137)
            cpu.mem_write(0x650, b'\xcc'*50)
            for reg, val in [(UC_X86_REG_EAX, 0x4000), (UC_X86_REG_EBX, 0x1111),
                             (UC_X86_REG_ECX, 0x2222), (UC_X86_REG_EDX, 0x3333),
                             (UC_X86_REG_ESI, 0x4444), (UC_X86_REG_EDI, 0x5555),
                             (UC_X86_REG_ESP, 0x8000), (UC_X86_REG_EFLAGS, 2 | ((i%2)<<9))]:
                cpu.reg_write(reg, val)
            cpu.emu_start(BASE+0x13c56, STOP, count=10000)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x8004:
                raise ValueError((group, i))
            digest.update(cpu.mem_read(0x5032, 137))
            digest.update(bytes([cpu.reg_read(UC_X86_REG_EFLAGS)&1]))
        hashes.append(digest.hexdigest())
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
