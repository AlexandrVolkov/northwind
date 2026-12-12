"""Run D1E with f/F and flag 10h through the original 16.16 converter."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBX, UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0x14ab, bytes(cpu.mem_read(BASE+0x14ab, 37)))
    values = [0, 1, 0x7fff, 0x8000, 0xffff, 0x18000, 0x9ffff, 0x7fffffff,
              0x80000000, 0xffff0000, 0xffffffff]
    hashes = {}
    for spec in 'fF':
        digest = hashlib.sha256()
        for i in range(1936):
            descriptor = bytearray(28)
            descriptor[20:23] = bytes([0x10 | ((i//11) % 8), ord(spec), 42 if i >= 968 else 32])
            struct.pack_into('<ii', descriptor, 4, i%19, (i//88)%11-1)
            cpu.mem_write(0x3000, bytes(descriptor))
            cpu.mem_write(0x2000, bytes(32))
            cpu.mem_write(0x4000, struct.pack('<I', 0x4100))
            cpu.mem_write(0x4100, struct.pack('<I', values[i%11]))
            cpu.reg_write(UC_X86_REG_ECX, 0x2100)
            cpu.reg_write(UC_X86_REG_EDX, 0x4000)
            cpu.reg_write(UC_X86_REG_ESP, 0x80800)
            cpu.reg_write(UC_X86_REG_EAX, 0x2000)
            cpu.reg_write(UC_X86_REG_EBX, 0x3000)
            cpu.emu_start(BASE+0xd1e, BASE+0x1166, count=5000)
            if cpu.reg_read(UC_X86_REG_EIP) != BASE+0x1166 or cpu.reg_read(UC_X86_REG_ESP) != 0x80800:
                raise ValueError(f'Bad formatter return at {spec}, {i}')
            data = cpu.mem_read(0x2000, 32)
            digest.update(data[:data.index(0)+1])
            digest.update(cpu.mem_read(0x3000, 28))
            digest.update(cpu.mem_read(0x4000, 4))
            digest.update(struct.pack('<I', cpu.reg_read(UC_X86_REG_EAX)))
        hashes[spec] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, values=values, count=1936, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
