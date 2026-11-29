#!/usr/bin/env python3
"""Check the original pixel row counters and EDI adjustment at 17704."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EDI, UC_X86_REG_EIP
from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects


def generate(game, variant='masked'):
    executable = (game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(executable).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown original executable')
    code = read_le_objects(executable, INNER_MZ)[1][0]['payload']
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    cpu.mem_map(0, 0x10000)
    cpu.mem_map(0x10000, 0x30000)
    cpu.mem_map(0x900000, 0x1000)
    cpu.mem_write(0x10000, code)
    cpu.mem_write(0x9f71, struct.pack('<I', 0x900000))
    if variant not in ('masked', 'direct'):
        raise ValueError('Unknown row loop')
    start = 0x17704 if variant == 'masked' else 0x17781
    repeat = 0x176be if variant == 'masked' else 0x1774f
    final = 0x1774a if variant == 'masked' else 0x177c3
    destinations = {0x10000 + repeat: 0, 0x10000 + final: 1, 0x900000: 2}
    def stop_at_target(machine, address, _size, _user):
        if address in destinations:
            machine.emu_stop()
    cpu.hook_add(UC_HOOK_CODE, stop_at_target)
    cases = []
    digest = hashlib.sha256()
    for row, lines, budget, stride in itertools.product((0, 1, 2, 3), (0, 1, 2, 3), (0, 1, 2, 3), (4, 16)):
        cpu.reg_write(UC_X86_REG_EDI, 0x800800)
        for address, value in ((0x9b1e, budget), (0x9b51, 12), (0x9b55, stride),
                               (0x9b5d, 3), (0x9b61, row), (0x9b65, lines)):
            cpu.mem_write(address, struct.pack('<I', value))
        cpu.emu_start(0x10000 + start, 0x900001, count=30)
        target = cpu.reg_read(UC_X86_REG_EIP)
        if target not in destinations:
            raise ValueError(f'Unexpected row step destination {target:X}')
        outcome = [destinations[target], cpu.reg_read(UC_X86_REG_EDI)]
        outcome += [struct.unpack('<I', cpu.mem_read(address, 4))[0] for address in (0x9b1e, 0x9b61, 0x9b65)]
        digest.update(struct.pack('<5I', *outcome))
        cases.append([row, lines, budget, stride])
    return dict(format_version=1, source_sha256=EXE_SHA256, variant=variant,
                cases=cases, output_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    parser.add_argument('--variant', choices=('masked', 'direct'), default='masked')
    arguments = parser.parse_args()
    result = generate(arguments.game, arguments.variant)
    arguments.fixture.write_text(json.dumps(result, indent=2) + '\n')
    print(f'PASS: {len(result["cases"])} row-step cases; {result["output_sha256"]}')
