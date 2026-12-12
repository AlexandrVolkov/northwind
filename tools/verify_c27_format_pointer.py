#!/usr/bin/env python3
"""Execute p/P branches of original LE:1 D1E formatter."""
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
    cpu.mem_write(0x14ab, code[0x14ab:0x14d0])
    cases = []
    native_records = []
    digest = hashlib.sha256()
    for specifier, flags, pointer, segment, width, precision, fill in itertools.product(
            ('p', 'P'), (0, 1, 2, 4, 0x10, 0x20, 0x80, 0x81),
            (0, 1, 0xabc, 0x12345678, 0xffffffff), (0, 0x1234, 0xffff),
            (0, 4, 13), (-1, 0, 3), (0, ord('*'))):
        descriptor = bytearray(32)
        descriptor[0x14] = flags
        descriptor[0x15] = ord(specifier)
        descriptor[0x16] = fill
        struct.pack_into('<ii', descriptor, 4, width, precision)
        cpu.mem_write(0x3000, bytes(descriptor))
        cpu.mem_write(0x2000, bytes(32))
        cpu.mem_write(0x2100, bytes(32))
        cpu.mem_write(0x4000, struct.pack('<I', 0x4100))
        cpu.mem_write(0x4100, struct.pack('<II', pointer, segment))
        cpu.reg_write(UC_X86_REG_ESP, 0x500800)
        cpu.reg_write(UC_X86_REG_EAX, 0x2000)
        cpu.reg_write(UC_X86_REG_EBX, 0x3000)
        cpu.reg_write(UC_X86_REG_ECX, 0x2100)
        cpu.reg_write(UC_X86_REG_EDX, 0x4000)
        cpu.emu_start(0x10000 + 0x0d1e, 0x10000 + 0x1166, count=2000)
        if cpu.reg_read(UC_X86_REG_EIP) != 0x10000 + 0x1166:
            raise ValueError(f'Pointer formatter did not return: {specifier}/{pointer:X}/{flags}')
        record = (bytes(cpu.mem_read(0x2000, 20)) + bytes(cpu.mem_read(0x3000, 28))
                  + bytes(cpu.mem_read(0x4000, 4)) + struct.pack('<I', cpu.reg_read(UC_X86_REG_EAX)))
        native_records.append(record)
        digest.update(record)
        cases.append([specifier, flags, pointer, segment, width, precision, fill])
    for mutation in ('none', 'ignore_far', 'ignore_case', 'ignore_width', 'ignore_precision', 'keep_flags'):
        modeled = hashlib.sha256()
        for index, (specifier, flags, pointer, segment, width, precision, fill) in enumerate(cases):
            far = bool(flags & 0x80) and mutation != 'ignore_far'
            digits = (f'{segment & 0xffff:04x}:{pointer:08x}' if far else f'{pointer:08x}')
            if specifier == 'P' and mutation != 'ignore_case':
                digits = digits.upper()
            output = (digits.encode('ascii') + b'\0').ljust(20, b'\0')
            original_width = width if width else (13 if flags & 0x80 else 8)
            count = len(digits)
            padding = max(0, precision - count)
            descriptor = bytearray(28)
            struct.pack_into('<I', descriptor, 4, original_width if mutation == 'ignore_width' else (original_width - count - padding) & 0xffffffff)
            struct.pack_into('<i', descriptor, 8, precision if mutation == 'ignore_precision' else count)
            struct.pack_into('<I', descriptor, 12, padding)
            descriptor[0x14] = flags if mutation == 'keep_flags' else flags & 0xf9
            descriptor[0x15] = ord(specifier)
            descriptor[0x16] = fill
            record = output + descriptor + struct.pack('<II', 0x4108 if flags & 0x80 else 0x4104, 0x2000)
            if mutation == 'none' and record != native_records[index]:
                raise ValueError(f'First model mismatch {cases[index]}: modeled {record.hex()}, native {native_records[index].hex()}')
            modeled.update(record)
        if (modeled.hexdigest() == digest.hexdigest()) != (mutation == 'none'):
            raise ValueError(f'Pointer formatter mutation not distinguished: {mutation}')
    return dict(format_version=1, source_sha256=EXE_SHA256, cases=cases, output_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.game)
    arguments.fixture.write_text(json.dumps(result, separators=(',', ':')) + '\n')
    print(f'PASS: {len(result["cases"])} pointer formats; {result["output_sha256"]}')
