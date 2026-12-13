"""C44: victory screen background, cursor reset and 99h reads with in-memory DOS."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_INTR
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_EFLAGS, UC_X86_REG_ESP, UC_X86_REG_EIP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    hashes = {}

    def run(entry, stop=STOP):
        cpu.reg_write(UC_X86_REG_ESP, 0x8000)
        cpu.emu_start(BASE+entry, stop, count=100000)
        if cpu.reg_read(UC_X86_REG_EIP) != stop:
            raise ValueError(hex(entry))

    digest = hashlib.sha256()
    for i in range(8):
        dest = (0x80000, 0x20000, 0x20004, 0x20001, 0x1fffc, 0x24000, 0x6b000, 0x6afff)[i]
        cpu.mem_write(0x68e, struct.pack('<I', 0x20000))
        cpu.mem_write(0xa06f, struct.pack('<I', dest))
        cpu.mem_write(0x1fff0, bytes((j*17+i)%251 for j in range(251))*3000)
        run(0x1cca6)
        digest.update(cpu.mem_read(0x1fff0, 251*3000))
    hashes['1CCA6'] = digest.hexdigest()

    digest = hashlib.sha256()
    for i in range(64):
        cpu.mem_write(0x1930, bytes((j*13+i)%256 for j in range(64)))
        run(0x18e05)
        digest.update(cpu.mem_read(0x1930, 64))
    hashes['18E05'] = digest.hexdigest()

    def dos(uc, number, _):
        nonlocal pos
        a, b, c, d = (uc.reg_read(r) for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX))
        ah, al = (a >> 8) & 255, a & 255
        digest.update(struct.pack('<cBBIII', b'I', ah, al, b, c, d))
        if number != 0x21:
            raise ValueError(number)
        uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~1)
        if ah == 0x3d:
            uc.reg_write(UC_X86_REG_EAX, 5)
        elif ah == 0x3f:
            chunk = bytes(file[pos:pos+c])
            if chunk:
                uc.mem_write(d, chunk)
            pos += len(chunk)
            uc.reg_write(UC_X86_REG_EAX, len(chunk))
        elif ah == 0x42:
            pos = (pos if al else 0) + d
            uc.reg_write(UC_X86_REG_EAX, pos)
            uc.reg_write(UC_X86_REG_EDX, 0)
        elif ah == 0x40:
            file[pos:pos+c] = uc.mem_read(d, c)
            pos += c
            uc.reg_write(UC_X86_REG_EAX, c)
        elif ah != 0x3e:
            raise ValueError(ah)

    cpu.hook_add(UC_HOOK_INTR, dos)
    digest = hashlib.sha256()
    for i in range(80):
        pos = 0
        length = (0, 1, 24, 25, 26, 49, 536, 537, 538, 700)[i%10]
        found = i%7 != 0
        file = bytearray(struct.pack('<IIIBII', 2, 1, 0x11, 42, length, 0x99 if found else 0x66))
        file.extend((j*37+i)%256 for j in range(length))
        cpu.mem_write(0x1cc4, b'\xa5'*514)
        cpu.mem_write(0x3cfc, bytes(24))
        for reg in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX):
            cpu.reg_write(reg, 0)
        run(0x1cecd, BASE+(0x1cf00 if found else 0x1cfdb))
        digest.update(bytes([found]))
        digest.update(cpu.mem_read(0x1cc4, 514))
        digest.update(cpu.mem_read(0x3cfc, 24))
        digest.update(file)
    hashes['1CECD'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
