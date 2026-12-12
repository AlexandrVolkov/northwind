#!/usr/bin/env python3
"""Execute LE:1 B94/BB8 bounded zero-terminated string scans."""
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
    cases = []
    digest = hashlib.sha256()
    for width in (1, 2):
        for length in range(0, 49):
            for limit in (0, 1, length // 2, length, length + 1, 64, 0xffffffff):
                raw = b''.join(struct.pack('<H', (i % 65534) + 1) if width == 2 else bytes([(i % 254) + 1])
                               for i in range(length)) + bytes(width * 2)
                cpu.mem_write(0x2000, raw + bytes(128))
                cpu.reg_write(UC_X86_REG_ESP, 0x500800)
                cpu.reg_write(UC_X86_REG_EAX, 0x2000)
                cpu.reg_write(UC_X86_REG_EBX, limit)
                cpu.reg_write(UC_X86_REG_EDX, 0)  # ES selector 0, mapped at linear base 0.
                cpu.emu_start(0x10000 + (0x0b94 if width == 1 else 0x0bb8), 0x10000 + 0x0bb7, count=1000)
                if cpu.reg_read(UC_X86_REG_EIP) != 0x10000 + 0x0bb7:
                    raise ValueError('String scan did not reach shared return')
                result = cpu.reg_read(UC_X86_REG_EAX)
                digest.update(struct.pack('<I', result))
                cases.append([width, length, limit])
    native_hash = digest.hexdigest()
    for mutation in ('off_by_one', 'ignore_limit', 'return_bytes'):
        altered = hashlib.sha256()
        for width, length, limit in cases:
            expected = min(length, limit)
            value = (expected + 1 if mutation == 'off_by_one' else
                     length if mutation == 'ignore_limit' else expected * width)
            altered.update(struct.pack('<I', value))
        if altered.hexdigest() == native_hash:
            raise ValueError(f'Undetected string length mutation: {mutation}')
    return dict(format_version=1, source_sha256=EXE_SHA256, cases=cases, output_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.game)
    arguments.fixture.write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS: {len(result["cases"])} string scans; {result["output_sha256"]}')
