#!/usr/bin/env python3
"""Execute d/i branches of original LE:1 D1E formatter."""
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
    cpu.mem_write(0x1547, code[0x1547:0x156c])
    cases = []
    native_records = []
    digest = hashlib.sha256()
    for specifier, value, width, precision, flags, fill in itertools.product(
            ('d', 'i'), (0, 1, 10, 0x7fff, 0x8000, 0xffffffff, 0x80000000),
            (0, 1, 4, 12), (-1, 0, 3), (0, 1, 2, 4, 0x10, 0x20), (0, ord('*'))):
        descriptor = bytearray(32)
        descriptor[0x14] = flags
        descriptor[0x15] = ord(specifier)
        descriptor[0x16] = fill
        struct.pack_into('<ii', descriptor, 4, width, precision)
        cpu.mem_write(0x3000, bytes(descriptor))
        cpu.mem_write(0x2000, bytes(48))
        cpu.mem_write(0x2100, bytes(48))
        cpu.mem_write(0x4000, struct.pack('<I', 0x4100))
        cpu.mem_write(0x4100, struct.pack('<I', value))
        cpu.reg_write(UC_X86_REG_ESP, 0x500800)
        cpu.reg_write(UC_X86_REG_EAX, 0x2000)
        cpu.reg_write(UC_X86_REG_EBX, 0x3000)
        cpu.reg_write(UC_X86_REG_ECX, 0x2100)
        cpu.reg_write(UC_X86_REG_EDX, 0x4000)
        cpu.emu_start(0x10000 + 0x0d1e, 0x10000 + 0x1166, count=2000)
        if cpu.reg_read(UC_X86_REG_EIP) != 0x10000 + 0x1166:
            raise ValueError(f'Decimal formatter did not return: {specifier}/{value:X}/{flags}')
        record = (bytes(cpu.mem_read(0x2000, 24)) + bytes(cpu.mem_read(0x3000, 28))
                  + bytes(cpu.mem_read(0x4000, 4)) + struct.pack('<I', cpu.reg_read(UC_X86_REG_EAX)))
        native_records.append(record)
        digest.update(record)
        cases.append([specifier, value, width, precision, flags, fill])
    for mutation in ('none', 'ignore_precision', 'ignore_short', 'ignore_sign', 'ignore_fill'):
        modeled = hashlib.sha256()
        for index, (specifier, value, width, precision, flags, fill) in enumerate(cases):
            if mutation == 'ignore_short':
                numeric = value
            elif flags & 0x20:
                numeric = value
            elif flags & 0x10:
                numeric = (value & 0xffff) | (0xffff0000 if value & 0x8000 else 0)
            else:
                numeric = value
            negative = numeric & 0x80000000 != 0 and mutation != 'ignore_sign'
            magnitude = (-numeric & 0xffffffff) if negative else numeric
            digits = str(magnitude).encode('ascii')
            suppressed = precision == 0 and digits == b'0'
            output = (b'-' if negative else b'') + (b'' if suppressed else digits)
            output = (output + b'\0').ljust(24, b'\0')
            digit_count = 0 if suppressed else len(digits)
            effective = digit_count
            padding = max(0, precision - digit_count)
            prefix = b'-' if negative else (b' ' if flags & 2 else (b'+' if flags & 4 else b''))
            actual_fill = ord(' ') if precision != -1 else fill
            actual_flags = flags
            if actual_fill == ord('*') and mutation != 'ignore_fill':
                prefix = b''
                actual_flags &= 0xf9
            descriptor = bytearray(28)
            struct.pack_into('<I', descriptor, 4, (width - effective - padding - len(prefix)) & 0xffffffff)
            struct.pack_into('<i', descriptor, 8, precision if mutation == 'ignore_precision' else effective)
            struct.pack_into('<I', descriptor, 12, padding)
            descriptor[0x14] = actual_flags
            descriptor[0x15] = ord(specifier)
            descriptor[0x16] = actual_fill
            if prefix:
                descriptor[0x17] = prefix[0]
            record = output + descriptor + struct.pack('<II', 0x4104, 0x2001 if negative else 0x2000)
            if mutation == 'none' and record != native_records[index]:
                raise ValueError(f'First model mismatch {cases[index]}: modeled {record.hex()}, native {native_records[index].hex()}')
            modeled.update(record)
        if (modeled.hexdigest() == digest.hexdigest()) != (mutation == 'none'):
            raise ValueError(f'Decimal formatter mutation not distinguished: {mutation}: {modeled.hexdigest()} != {digest.hexdigest()}')
    return dict(format_version=1, source_sha256=EXE_SHA256, cases=cases, output_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.game)
    arguments.fixture.write_text(json.dumps(result, separators=(',', ':')) + '\n')
    print(f'PASS: {len(result["cases"])} decimal formats; {result["output_sha256"]}')
