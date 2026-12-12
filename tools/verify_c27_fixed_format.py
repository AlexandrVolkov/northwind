#!/usr/bin/env python3
"""Execute LE:1 C3C fixed-point decimal formatting with real digit helper."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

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
    cpu.mem_write(0x14ab, code[0x14ab:0x14bb])
    values = [0, 1, 0x7fff, 0x8000, 0xffff, 0x10000, 0x18000, 0x1ffff,
              0x9ffff, 0x7fffffff, 0x80000000, 0xffff0000, 0xffffffff]
    seed = 0x50435555
    for _ in range(80):
        seed = (seed * 1664525 + 1013904223) & 0xffffffff
        values.append(seed)
    cases = []
    digest = hashlib.sha256()
    for value in values:
        for precision in (-1, 0, 1, 2, 3, 4, 6):
            cpu.mem_write(0x2000, bytes(64))
            cpu.mem_write(0x3008, struct.pack('<i', precision))
            cpu.reg_write(UC_X86_REG_ESP, 0x500800)
            cpu.reg_write(UC_X86_REG_EAX, 0x2000)
            cpu.reg_write(UC_X86_REG_EBX, 0x3000)
            cpu.reg_write(UC_X86_REG_EDX, value)
            cpu.emu_start(0x10000 + 0x0c3c, 0x10000 + 0x0d16, count=10000)
            if cpu.reg_read(UC_X86_REG_EIP) != 0x10000 + 0x0d16:
                raise ValueError(f'Formatter failed: {value:X}/{precision}')
            data = bytes(cpu.mem_read(0x2000, 32))
            end = data.index(0)
            digest.update(data[:end + 1])
            after = struct.unpack('<i', cpu.mem_read(0x3008, 4))[0]
            cases.append([value, precision, after])
    for mutation in ('none', 'truncate', 'ignore_sign', 'default_zero'):
        modeled = hashlib.sha256()
        for raw, original_precision, after in cases:
            signed = struct.unpack('<i', struct.pack('<I', raw))[0]
            digits = 0 if mutation == 'default_zero' and original_precision == -1 else after
            scale = 10 ** digits
            magnitude = abs(signed)
            rounded = (magnitude * scale + (0 if mutation == 'truncate' else 0x8000)) // 65536
            value = ('-' if signed < 0 and mutation != 'ignore_sign' else '') + str(rounded // scale)
            if digits: value += '.' + str(rounded % scale).zfill(digits)
            modeled.update(value.encode('ascii') + b'\0')
        if (modeled.hexdigest() == digest.hexdigest()) != (mutation == 'none'):
            raise ValueError(f'Fixed formatter mutation not distinguished: {mutation}')
    return dict(format_version=1, source_sha256=EXE_SHA256, cases=cases, output_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.game)
    arguments.fixture.write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS: {len(result["cases"])} fixed formats; {result["output_sha256"]}')
