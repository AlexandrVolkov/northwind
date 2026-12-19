#!/usr/bin/env python3
"""Execute the four framebuffer writes at LE:1 176BE..17704 with a controlled source."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EDI, UC_X86_REG_EIP, UC_X86_REG_ESP
from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects


def generate(game, *, exhaustive=False):
    executable = (game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(executable).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown original executable')
    objects = read_le_objects(executable, INNER_MZ)[1]
    code, data = objects[0]['payload'], objects[2]['payload']
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    for address, size in [(0, 0x10000), (0x10000, 0x30000), (0x800000, 0x1000),
                          (0x900000, 0x1000), (0xa00000, 0x1000)]:
        cpu.mem_map(address, size)
    cpu.mem_write(0x10000, code)
    cpu.mem_write(0, data[:0x10000])
    cpu.mem_write(0x9b69, b''.join(struct.pack('<I', 0x10000 + struct.unpack_from('<I', data, 0x9b69 + 4*i)[0])
                                    for i in range(256)))
    cpu.mem_write(0x9f6d, struct.pack('<I', 0x900100))
    cpu.mem_write(0x900100, b'\xa1' + struct.pack('<I', 0x900000) + b'\xc3')
    cpu.mem_write(0x9b4d, struct.pack('<I', 16))
    values = [0, 0xffffffff, 0x44332211, 0xdeadbeef]
    seed = 0x12345678
    for _ in range(508):
        seed = (seed * 1664525 + 1013904223) & 0xffffffff
        values.append(seed)
    if exhaustive:
        values = [0xe3170000 | pair for pair in range(65536)]
    digest = hashlib.sha256()
    guard = b'\xa5'*64
    for value in values:
        cpu.mem_write(0x900000, struct.pack('<I', value))
        cpu.mem_write(0x800000, guard)
        cpu.reg_write(UC_X86_REG_EDI, 0x800000)
        cpu.reg_write(UC_X86_REG_ESP, 0xa00800)
        cpu.emu_start(0x10000 + 0x176be, 0x10000 + 0x17704, count=100)
        if cpu.reg_read(UC_X86_REG_EIP) != 0x10000 + 0x17704:
            raise ValueError('Caller did not reach fourth write')
        frame = cpu.mem_read(0x800000, 64)
        for row in range(0, 64, 16):
            if frame[row+4:row+16] != guard[row+4:row+16]:
                raise ValueError(f'Row padding changed at {value:08X}')
            digest.update(frame[row:row+4])
    if exhaustive:
        return dict(pairs=len(values), output_sha256=digest.hexdigest())
    return dict(format_version=1, source_sha256=EXE_SHA256,
                values=[f'{value:08X}' for value in values], output_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    parser.add_argument('--exhaustive', action='store_true')
    arguments = parser.parse_args()
    result = generate(arguments.game, exhaustive=arguments.exhaustive)
    arguments.fixture.write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS: {result["pairs"] if arguments.exhaustive else len(result["values"])} native caller cases; {result["output_sha256"]}')
