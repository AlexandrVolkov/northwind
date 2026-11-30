#!/usr/bin/env python3
"""Execute original LE:1 15B5 signed-decimal wrapper with real 156C."""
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
    cpu.mem_write(0x1547, code[0x1547:0x156c])
    values = [0, 1, 9, 10, 15, 16, 255, 0x7fffffff, 0x80000000, 0xffffffff]
    seed = 0x1a2b3c4d
    for _ in range(40):
        seed = (seed * 1664525 + 1013904223) & 0xffffffff
        values.append(seed)
    cases = []
    digest = hashlib.sha256()
    for value in values:
        for radix in range(2, 37):
            cpu.mem_write(0x2000, bytes(40))
            cpu.reg_write(UC_X86_REG_ESP, 0x500800)
            cpu.reg_write(UC_X86_REG_EAX, value)
            cpu.reg_write(UC_X86_REG_EBX, radix)
            cpu.reg_write(UC_X86_REG_EDX, 0x2000)
            cpu.emu_start(0x10000 + 0x15b5, 0x10000 + 0x15cf, count=1200)
            if cpu.reg_read(UC_X86_REG_EIP) != 0x10000 + 0x15cf:
                raise ValueError(f'Signed radix wrapper did not return for {value:X}/{radix}')
            raw = bytes(cpu.mem_read(0x2000, 40))
            digest.update(raw[:raw.index(0) + 1])
            digest.update(struct.pack('<I', cpu.reg_read(UC_X86_REG_EAX)))
            cases.append([value, radix])
    alphabet = b'0123456789abcdefghijklmnopqrstuvwxyz'
    for mutation in ('none', 'always_signed', 'never_signed'):
        modeled = hashlib.sha256()
        for value, radix in cases:
            signed = value >= 0x80000000 and (radix == 10 or mutation == 'always_signed') and mutation != 'never_signed'
            n = (-value & 0xffffffff) if signed else value
            digits = bytearray()
            while True:
                digits.append(alphabet[n % radix])
                n //= radix
                if not n:
                    break
            digits.reverse()
            modeled.update((b'-' if signed else b'') + digits + b'\0')
            modeled.update(struct.pack('<I', 0x2000))
        if (modeled.hexdigest() == digest.hexdigest()) != (mutation == 'none'):
            raise ValueError(f'Signed wrapper mutation not distinguished: {mutation}')
    return dict(format_version=1, source_sha256=EXE_SHA256, cases=cases, output_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.game)
    arguments.fixture.write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS: {len(result["cases"])} signed wrapper formats; {result["output_sha256"]}')
