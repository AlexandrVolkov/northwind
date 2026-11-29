#!/usr/bin/env python3
"""Derive and verify the original 256 pixel byte permutation handlers."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct

from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from capstone.x86 import X86_OP_IMM, X86_OP_REG
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_EDX, UC_X86_REG_ESP
from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects


def generate(game):
    executable = (game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(executable).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown original executable')
    objects = read_le_objects(executable, INNER_MZ)[1]
    code, data = objects[0]['payload'], objects[2]['payload']
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    cpu.mem_map(0x400000, 0x30000)
    cpu.mem_write(0x400000, code)
    cpu.mem_map(0x800000, 0x1000)
    cpu.mem_map(0x900000, 0x1000)
    cpu.mem_write(0x800ff0, struct.pack('<I', 0x900000))
    decoder = Cs(CS_ARCH_X86, CS_MODE_32)
    decoder.detail = True
    offsets = [struct.unpack_from('<I', data, 0x9b69 + index * 4)[0] for index in range(256)]
    for start, end in zip(offsets, offsets[1:] + [0x176be]):
        instructions = list(decoder.disasm(code[start:end], start))
        if not instructions or instructions[-1].address + instructions[-1].size != end or instructions[-1].mnemonic != 'ret':
            raise ValueError(f'Invalid pixel handler boundary {start:05X}')
        for instruction in instructions[:-1]:
            if instruction.mnemonic not in ('mov', 'ror', 'xchg') or any(
                    operand.type not in (X86_OP_REG, X86_OP_IMM) for operand in instruction.operands):
                raise ValueError(f'Pixel handler {start:05X} has data-dependent instruction {instruction.mnemonic}')

    def run(address, value):
        cpu.reg_write(UC_X86_REG_ESP, 0x800ff0)
        cpu.reg_write(UC_X86_REG_EDX, value)
        cpu.reg_write(UC_X86_REG_EAX, 0xa5a5a5a5)
        cpu.reg_write(UC_X86_REG_EBX, 0x5a5a5a5a)
        cpu.emu_start(0x400000 + address, 0x900000, count=30)
        return struct.pack('<II', cpu.reg_read(UC_X86_REG_EAX), cpu.reg_read(UC_X86_REG_EBX))

    selectors = bytearray()
    digest = hashlib.sha256()
    samples = [0x44332211, 0xdac7b481, 0x10293847, 0xff00aa55, 0, 0xffffffff]
    for index in range(256):
        address = offsets[index]
        first = run(address, samples[0])
        source = list(struct.pack('<I', samples[0]))
        try:
            select = bytes(source.index(value) for value in first)
        except ValueError as error:
            raise ValueError(f'Handler {index} is not a byte permutation') from error
        selectors.extend(select)
        for value in samples:
            actual = run(address, value)
            expected = bytes(struct.pack('<I', value)[position] for position in select)
            if actual != expected:
                raise ValueError(f'Handler {index} differs at input {value:08X}')
            digest.update(actual)
    return dict(format_version=1, source_sha256=EXE_SHA256, handler_count=256,
                inputs=[f'{value:08X}' for value in samples],
                selectors_base64=base64.b64encode(selectors).decode('ascii'),
                output_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    arguments = parser.parse_args()
    result = generate(arguments.game)
    arguments.fixture.write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS: {result["handler_count"]} handlers, SHA-256 {result["output_sha256"]}')
