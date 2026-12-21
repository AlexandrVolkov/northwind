#!/usr/bin/env python3
"""C107: native AE3A + 6885 on real ARMY__03 templates 3 and 32, no stubs."""
import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import struct

from unicorn.x86_const import *
from analyze_executable import analyze
from forestry_source import source_constants
from verify_combat import CombatOracle


def cases():
    result = []
    for template, owner, direction, previous in product([3, 32], range(8), list(range(8)) + [8, 15, 0x80, 0xff], [0, 7, 0xf8, 0xff]):
        result.append(dict(template=template, owner=owner, direction=direction, previous=previous,
                           salt=(len(result) * 17 + 11) & 255))
    return result


def record(c):
    r = bytearray((i * 29 + c['salt']) & 255 for i in range(0x50))
    r[0], r[3], r[0x0e], r[0x25] = 3, c['owner'], c['template'], c['previous']
    return r


class AppearanceOracle(CombatOracle):
    RANGES = {'appearance': ([(0xae3a, 0xae57), (0x6885, 0x68a0)], [])}

    def __init__(self, game, mutation=None):
        self.report, code = analyze(game)
        self.dat = (game / 'ARMY__03.DAT').read_bytes()
        if mutation:
            at, old, new = mutation
            code = bytearray(code)
            if code[at] != old: raise ValueError(f'Mutation guard {at:X}')
            code[at] = new; code = bytes(code)
        super().__init__(code, self.report['fs_assignments'], source_constants(game))
        self.cpu.mem_write(self.DAT, self.dat)
        self.cpu.mem_write(0x6ca + 3 * 0x56 + 4, struct.pack('<I', self.DAT + 2))
        self.mode = 'appearance'

    def execute(self, c):
        self.cpu.mem_write(self.POOL + 0x7e0, bytes([0xa5]) * 0x90)
        self.cpu.mem_write(self.POOL + 0x800, bytes(record(c)))
        self.cpu.reg_write(UC_X86_REG_ESI, self.POOL + 0x800)
        self.cpu.reg_write(UC_X86_REG_EAX, 0xabcdef00 | c['direction'])
        self.run(self.CODE + 0xae3a)
        if self.cpu.reg_read(UC_X86_REG_ESP) != self.STACK + 0xf04:
            raise AssertionError('AE3A unbalanced stack')
        for at in [self.POOL + 0x7e0, self.POOL + 0x850]:
            if bytes(self.cpu.mem_read(at, 0x20)) != bytes([0xa5]) * 0x20:
                raise AssertionError('AE3A wrote outside record')
        if bytes(self.cpu.mem_read(self.DAT, len(self.dat))) != self.dat:
            raise AssertionError('AE3A mutated DAT')
        return bytes(self.cpu.mem_read(self.POOL + 0x800, 0x50))


def generate(game):
    oracle = AppearanceOracle(game)
    all_cases = cases(); digest = hashlib.sha256()
    for c in all_cases:
        output = oracle.execute(c)
        digest.update(output); c['sha256_prefix'] = hashlib.sha256(output).hexdigest()[:10]
    templates = {str(i): hashlib.sha256(oracle.dat[2 + i * 171:2 + (i + 1) * 171]).hexdigest() for i in [3, 32]}
    return dict(format_version=1, source_sha256={'NORWIND.EXE': oracle.report['source_sha256']['NORWIND.EXE'],
                'ARMY__03.DAT': hashlib.sha256(oracle.dat).hexdigest()}, templates_sha256=templates, cases=all_cases,
                results=dict(case_count=len(all_cases), sha256=digest.hexdigest()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game', type=Path, required=True)
    p.add_argument('--fixture', type=Path, required=True)
    a = p.parse_args(); fixture = generate(a.game)
    a.fixture.write_text(json.dumps(fixture) + '\n', encoding='utf-8')
    print(json.dumps(fixture['results']))
