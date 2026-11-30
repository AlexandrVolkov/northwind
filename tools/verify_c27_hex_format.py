#!/usr/bin/env python3
"""Execute LE:1 BDB with its real 151A/14D0 hexadecimal formatter."""
import argparse
import hashlib
import json
from pathlib import Path

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_EDX, UC_X86_REG_EIP, UC_X86_REG_ESP
from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects


def generate(game):
    executable = (game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(executable).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown original executable')
    code = read_le_objects(executable, INNER_MZ)[1][0]['payload']
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    cpu.mem_map(0, 0x10000)
    cpu.mem_map(0x10000, 0x30000)
    cpu.mem_map(0x500000, 0x1000)
    cpu.mem_write(0x10000, code)
    # CS is zero in this isolated oracle; copy the source digit alphabet there.
    cpu.mem_write(0x14ab, code[0x14ab:0x14bb])
    values = [0, 1, 15, 16, 255, 0xabc, 0x12345678, 0xffffffff]
    seed = 0x1a2b3c4d
    for _ in range(40):
        seed = (seed * 1664525 + 1013904223) & 0xffffffff
        values.append(seed)
    cases = []
    digest = hashlib.sha256()
    for value in values:
        for width in range(0, 13):
            cpu.mem_write(0x1ff0, bytes(64))
            cpu.reg_write(UC_X86_REG_ESP, 0x500800)
            cpu.reg_write(UC_X86_REG_EAX, value)
            cpu.reg_write(UC_X86_REG_EBX, width)
            cpu.reg_write(UC_X86_REG_EDX, 0x2000)
            cpu.emu_start(0x10000 + 0x0bdb, 0x10000 + 0x0c3b, count=1000)
            if cpu.reg_read(UC_X86_REG_EIP) != 0x10000 + 0x0c3b:
                raise ValueError(f'Hex formatter did not reach return for {value:X}/{width}')
            digest.update(bytes(cpu.mem_read(0x2000, width + 1)))
            cases.append([value, width])
    # Two plausible but wrong replacements must be distinguishable from the native routine.
    for mutation in ('ordinary_truncation', 'uppercase'):
        altered = hashlib.sha256()
        for value, width in cases:
            digits = format(value, 'X' if mutation == 'uppercase' else 'x')
            ordinary = digits.rjust(width, '0')[:width]
            altered.update(ordinary.encode('ascii') + b'\0')
        if altered.hexdigest() == digest.hexdigest():
            raise ValueError(f'Undetected hex formatting mutation: {mutation}')
    return dict(format_version=1, source_sha256=EXE_SHA256, cases=cases, output_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.game)
    arguments.fixture.write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS: {len(result["cases"])} hex formats; {result["output_sha256"]}')
