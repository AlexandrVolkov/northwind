#!/usr/bin/env python3
"""Execute the 'c' branch of original formatter LE:1 D1E..1166."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EIP, UC_X86_REG_ESP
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
    for character, width, precision, flags, fill in itertools.product(
            (0, ord('a'), ord('Z'), 255), (0, 1, 2, 4, 8), (-1, 0, 3),
            (0, 1, 2, 4, 0x20, 0x40, 0x80), (0, ord(' '), ord('*'))):
        descriptor = bytearray(32)
        descriptor[0x14] = flags
        descriptor[0x15] = ord('c')
        descriptor[0x16] = fill
        struct.pack_into('<ii', descriptor, 4, width, precision)
        cpu.mem_write(0x3000, bytes(descriptor))
        cpu.mem_write(0x2000, bytes(32))
        cpu.mem_write(0x4000, struct.pack('<I', 0x4100))
        cpu.mem_write(0x4100, struct.pack('<I', character))
        cpu.reg_write(UC_X86_REG_ESP, 0x500800)
        cpu.reg_write(UC_X86_REG_EAX, 0x2000)
        cpu.reg_write(UC_X86_REG_EBX, 0x3000)
        cpu.reg_write(UC_X86_REG_ECX, 0x2100)
        cpu.reg_write(UC_X86_REG_EDX, 0x4000)
        cpu.emu_start(0x10000 + 0x0d1e, 0x10000 + 0x1166, count=2000)
        if cpu.reg_read(UC_X86_REG_EIP) != 0x10000 + 0x1166:
            raise ValueError(f'Char formatter did not reach return: {character}/{width}/{flags}')
        digest.update(bytes(cpu.mem_read(0x2000, 2)))
        digest.update(bytes(cpu.mem_read(0x3000, 28)))
        digest.update(bytes(cpu.mem_read(0x4000, 4)))
        digest.update(struct.pack('<I', cpu.reg_read(UC_X86_REG_EAX)))
        cases.append([character, width, precision, flags, fill])
    for mutation in ('none', 'keep_width', 'keep_precision', 'keep_flags', 'wrong_character'):
        modeled = hashlib.sha256()
        for character, width, precision, flags, fill in cases:
            descriptor = bytearray(28)
            struct.pack_into('<i', descriptor, 4, width if mutation == 'keep_width' else width - 1)
            struct.pack_into('<i', descriptor, 8, precision if mutation == 'keep_precision' else 1)
            descriptor[0x14] = flags if mutation == 'keep_flags' else flags & 0xf9
            descriptor[0x15] = ord('c')
            descriptor[0x16] = fill
            modeled.update(bytes([(character + (mutation == 'wrong_character')) & 255, 0]))
            modeled.update(descriptor)
            modeled.update(struct.pack('<II', 0x4104, 0x2000))
        if (modeled.hexdigest() == digest.hexdigest()) != (mutation == 'none'):
            raise ValueError(f'Char branch mutation not distinguished: {mutation}')
    return dict(format_version=1, source_sha256=EXE_SHA256, cases=cases, output_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.game)
    arguments.fixture.write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS: {len(result["cases"])} char formats; {result["output_sha256"]}')
