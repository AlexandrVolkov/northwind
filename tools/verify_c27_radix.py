#!/usr/bin/env python3
"""Execute original LE:1 156C unsigned radix formatter under Unicorn."""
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
    cpu.mem_write(0x1547, code[0x1547:0x156c])
    values = [0, 1, 9, 10, 15, 16, 35, 36, 255, 0x80000000, 0xffffffff]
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
            cpu.emu_start(0x10000 + 0x156c, 0x10000 + 0x15b4, count=1200)
            if cpu.reg_read(UC_X86_REG_EIP) != 0x10000 + 0x15b4:
                raise ValueError(f'Radix routine did not reach return for {value:X}/{radix}')
            raw = bytes(cpu.mem_read(0x2000, 40))
            digest.update(raw[:raw.index(0) + 1])
            cases.append([value, radix])
    alphabet = b'0123456789abcdefghijklmnopqrstuvwxyz'
    for mutation in ('none', 'uppercase', 'reverse'):
        modeled = hashlib.sha256()
        for value, radix in cases:
            digits = bytearray()
            n = value
            while True:
                digits.append(alphabet[n % radix])
                n //= radix
                if n == 0:
                    break
            if mutation != 'reverse':
                digits.reverse()
            if mutation == 'uppercase':
                digits = digits.upper()
            modeled.update(digits + b'\0')
        if (modeled.hexdigest() == digest.hexdigest()) != (mutation == 'none'):
            raise ValueError(f'Radix mutation not distinguished: {mutation}')
    return dict(format_version=1, source_sha256=EXE_SHA256, cases=cases, output_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.game)
    arguments.fixture.write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS: {len(result["cases"])} radix formats; {result["output_sha256"]}')
