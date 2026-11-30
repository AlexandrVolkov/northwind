#!/usr/bin/env python3
"""Execute the s/S branches of original LE:1 D1E formatter."""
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
    for specifier, null_pointer, first, width, precision, flags, fill in itertools.product(
            ('s', 'S'), (False, True), (0, 65, 128), (0, 1, 4, 9),
            (-1, 0, 2), (0, 1, 0x20, 0x40, 0x80, 0xa0), (0, ord('*'))):
        wide = bool(flags & 0x20)
        descriptor = bytearray(32)
        descriptor[0x14] = flags
        descriptor[0x15] = ord(specifier)
        descriptor[0x16] = fill
        struct.pack_into('<ii', descriptor, 4, width, precision)
        source = bytes((first, 0, 66, 0, 67, 0, 0, 0)) if wide else bytes((first, 66, 67, 0))
        fallback = b'N\0\0\0\0\0\0\0'
        cpu.mem_write(0x3000, bytes(descriptor))
        cpu.mem_write(0x2000, bytes(32))
        cpu.mem_write(0x2100, fallback)
        cpu.mem_write(0x2200, source + bytes(32 - len(source)))
        cpu.mem_write(0x4000, struct.pack('<I', 0x4100))
        cpu.mem_write(0x4100, struct.pack('<II', 0 if null_pointer else 0x2200, 0))
        cpu.reg_write(UC_X86_REG_ESP, 0x500800)
        cpu.reg_write(UC_X86_REG_EAX, 0x2000)
        cpu.reg_write(UC_X86_REG_EBX, 0x3000)
        cpu.reg_write(UC_X86_REG_ECX, 0x2100)
        cpu.reg_write(UC_X86_REG_EDX, 0x4000)
        cpu.emu_start(0x10000 + 0x0d1e, 0x10000 + 0x1166, count=2000)
        if cpu.reg_read(UC_X86_REG_EIP) != 0x10000 + 0x1166:
            raise ValueError(f'String formatter did not return: {specifier}/{flags}/{precision}')
        digest.update(bytes(cpu.mem_read(0x2000, 2)))
        digest.update(bytes(cpu.mem_read(0x3000, 28)))
        digest.update(bytes(cpu.mem_read(0x4000, 4)))
        digest.update(struct.pack('<I', cpu.reg_read(UC_X86_REG_EAX)))
        cases.append([specifier, int(null_pointer), first, width, precision, flags, fill])
    for mutation in ('none', 'keep_width', 'ignore_null', 'single_byte_wide', 'keep_precision'):
        modeled = hashlib.sha256()
        for specifier, null_pointer, first, width, precision, flags, fill in cases:
            wide = bool(flags & 0x20)
            source_pointer = 0x2100 if null_pointer and mutation != 'ignore_null' else 0x2200
            value = 78 if source_pointer == 0x2100 else first
            if specifier == 's':
                length = (1 if source_pointer == 0x2100 else (0 if first == 0 else 3))
                if mutation == 'single_byte_wide' and wide and source_pointer == 0x2200 and first != 0:
                    length = 1
                actual = length if precision < 0 else min(length, precision)
                result_pointer = source_pointer
            else:
                actual = value if precision < 0 else min(value, precision)
                result_pointer = source_pointer + (1 if mutation == 'single_byte_wide' or not wide else 2)
            descriptor = bytearray(28)
            struct.pack_into('<I', descriptor, 4, width if mutation == 'keep_width' else (width - actual) & 0xffffffff)
            struct.pack_into('<i', descriptor, 8, precision if mutation == 'keep_precision' else actual)
            descriptor[0x14] = flags & 0xf9
            descriptor[0x15] = ord(specifier)
            descriptor[0x16] = fill
            modeled.update(b'\0\0')
            modeled.update(descriptor)
            modeled.update(struct.pack('<II', 0x4108 if flags & 0x80 else 0x4104, result_pointer))
        if (modeled.hexdigest() == digest.hexdigest()) != (mutation == 'none'):
            raise ValueError(f'String formatter mutation not distinguished: {mutation}')
    return dict(format_version=1, source_sha256=EXE_SHA256, cases=cases, output_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.game)
    arguments.fixture.write_text(json.dumps(result, separators=(',', ':')) + '\n')
    print(f'PASS: {len(result["cases"])} string formats; {result["output_sha256"]}')
