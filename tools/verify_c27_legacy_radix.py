#!/usr/bin/env python3
"""Verify original LE:1 14D0/151A against the portable radix implementation."""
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
    cpu.mem_write(0x14ab, code[0x14ab:0x14d0])
    values = [0, 1, 9, 10, 15, 16, 255, 0x7fffffff, 0x80000000, 0xffffffff]
    seed = 0x1a2b3c4d
    for _ in range(40):
        seed = (seed * 1664525 + 1013904223) & 0xffffffff
        values.append(seed)
    cases = [[value, radix] for value in values for radix in range(2, 37)]
    hashes = {}
    for name, start, stop in [('unsigned', 0x14d0, 0x1519), ('signed', 0x151a, 0x1534)]:
        digest = hashlib.sha256()
        for value, radix in cases:
            cpu.mem_write(0x2000, bytes(40))
            cpu.reg_write(UC_X86_REG_ESP, 0x500800)
            cpu.reg_write(UC_X86_REG_EAX, value)
            cpu.reg_write(UC_X86_REG_EBX, radix)
            cpu.reg_write(UC_X86_REG_EDX, 0x2000)
            cpu.emu_start(0x10000 + start, 0x10000 + stop, count=1200)
            if cpu.reg_read(UC_X86_REG_EIP) != 0x10000 + stop:
                raise ValueError(f'{name} did not return for {value:X}/{radix}')
            raw = bytes(cpu.mem_read(0x2000, 40))
            digest.update(raw[:raw.index(0) + 1])
            digest.update(struct.pack('<I', cpu.reg_read(UC_X86_REG_EAX)))
        hashes[name] = digest.hexdigest()
    # Compare to a separately calculated model and deliberate sign mutations.
    alphabet = b'0123456789abcdefghijklmnopqrstuvwxyz'
    for name in hashes:
        for mutation in ('none', 'uppercase', 'always_signed', 'never_signed'):
            modeled = hashlib.sha256()
            for value, radix in cases:
                negative = name == 'signed' and value >= 0x80000000 and radix == 10
                if mutation == 'always_signed':
                    negative = value >= 0x80000000
                if mutation == 'never_signed':
                    negative = False
                n = (-value & 0xffffffff) if negative else value
                digits = bytearray()
                while True:
                    digits.append(alphabet[n % radix]); n //= radix
                    if n == 0: break
                digits.reverse()
                if mutation == 'uppercase': digits = digits.upper()
                modeled.update((b'-' if negative else b'') + digits + b'\0')
                modeled.update(struct.pack('<I', 0x2000))
            expected = mutation == 'none' or (name == 'unsigned' and mutation == 'never_signed')
            if (modeled.hexdigest() == hashes[name]) != expected:
                raise ValueError(f'{name}: mutation {mutation} not distinguished')
    return dict(format_version=1, source_sha256=EXE_SHA256, cases=cases, output_sha256=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.game)
    arguments.fixture.write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS: {len(result["cases"])} cases per routine; {result["output_sha256"]}')
