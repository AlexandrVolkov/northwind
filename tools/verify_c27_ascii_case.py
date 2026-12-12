#!/usr/bin/env python3
"""Execute LE:1 1167 with its real ASCII uppercase helper 15D0."""
import argparse
import hashlib
import json
from pathlib import Path

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP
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
    cases = [b'', b'abcdefghijklmnopqrstuvwxyz', b'ABCDEFGHIJKLMNOPQRSTUVWXYZ', bytes(range(1, 256))]
    seed = 0x116715d0
    for length in range(252):
        raw = bytearray()
        for _ in range(length % 33):
            seed = (seed * 1664525 + 1013904223) & 0xffffffff
            raw.append(seed % 255 + 1)
        cases.append(bytes(raw))
    digest = hashlib.sha256()
    for raw in cases:
        cpu.mem_write(0x2000, raw + b'\0' + bytes(256))
        cpu.reg_write(UC_X86_REG_ESP, 0x500800)
        cpu.reg_write(UC_X86_REG_EAX, 0x2000)
        cpu.emu_start(0x10000 + 0x1167, 0x10000 + 0x117e, count=10000)
        if cpu.reg_read(UC_X86_REG_EIP) != 0x10000 + 0x117e:
            raise ValueError('Uppercase scan did not reach return')
        digest.update(bytes(cpu.mem_read(0x2000, len(raw) + 1)))
    for mutation in ('identity', 'all_high_bits'):
        altered = hashlib.sha256()
        for raw in cases:
            changed = bytes((value if mutation == 'identity' else value & 0x7f) for value in raw)
            altered.update(changed + b'\0')
        if altered.hexdigest() == digest.hexdigest():
            raise ValueError(f'Undetected uppercase mutation: {mutation}')
    return dict(format_version=1, source_sha256=EXE_SHA256,
                cases=[raw.hex() for raw in cases], output_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.game)
    arguments.fixture.write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS: {len(result["cases"])} uppercase strings; {result["output_sha256"]}')
