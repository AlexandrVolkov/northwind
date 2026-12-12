#!/usr/bin/env python3
"""Exhaustively execute the ASCII character conversion at LE:1 15D0."""
import argparse
import hashlib
import json
from pathlib import Path

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP
from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects


def generate(game):
    executable = (game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(executable).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown original executable')
    code = read_le_objects(executable, INNER_MZ)[1][0]['payload']
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    cpu.mem_map(0x10000, 0x30000)
    cpu.mem_write(0x10000, code)
    output = bytearray()
    for value in range(256):
        cpu.reg_write(UC_X86_REG_EAX, value)
        cpu.emu_start(0x10000 + 0x15d0, 0x10000 + 0x15dd, count=10)
        if cpu.reg_read(UC_X86_REG_EIP) != 0x10000 + 0x15dd:
            raise ValueError(f'Uppercase byte failed: {value}')
        output.append(cpu.reg_read(UC_X86_REG_EAX) & 255)
    return dict(format_version=1, source_sha256=EXE_SHA256, count=256,
                output_sha256=hashlib.sha256(output).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.game)
    arguments.fixture.write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS: {result["count"]} bytes; {result["output_sha256"]}')
