#!/usr/bin/env python3
"""C110: ten existing WRK action tables, native CALL 8227 -> state-1 FS:E9 -> return.

Only the six-byte tails are closed. Unit prologues and the movement leaf are
outside this proof; the latter is a recorded ABI with a controlled ZF result.
"""
import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import struct
from unicorn.x86_const import *
from analyze_executable import analyze
from forestry_source import source_constants
from verify_unit_scripts import UnitOracle

# The first ten eligible six-byte code ranges after excluding runtime/UI and
# the one-byte scenario-init annotation's explicitly unresolved initial data.
VARIANTS = [
    (1, 0x4c, 0x67, 'standard'), (1, 0xcb, 0xe6, 'standard'),
    (1, 0x53c, 0x557, 'cavalry'), (1, 0xf31, 0xf52, 'cavalry'),
    (2, 0x4c, 0x67, 'standard'), (2, 0xcb, 0xe6, 'standard'),
    (2, 0x104b, 0x1066, 'cavalry'), (2, 0x1200, 0x121b, 'cavalry'),
    (2, 0x1521, 0x153c, 'cavalry'), (2, 0x15f0, 0x160b, 'cavalry'),
]


def cases():
    return [dict(variant=v, request=q, entry=e, zf=z, counter=n, salt=s)
            for v, q, e, z, n, s in product(range(10), range(8), [0, 0x40], [0, 1], [0, 255], [5, 173])]


def record(c):
    r = bytearray((i * 29 + c['salt']) & 255 for i in range(80))
    r[0x14] = 1 | (c['request'] << 3) | c['entry']
    r[0x19] = 1
    r[0x17:0x19] = bytes(2)
    r[0x2e] = c['counter']
    return r


class DispatchTailOracle(UnitOracle):
    RANGES = {'unit': ([(0x8227, 0x8273)], [(0, 0x1700)])}

    def __init__(self, game, mutation=None):
        self.report, code = analyze(game)
        self.wrks = {a: (game / f'ARMY__0{a}.WRK').read_bytes() for a in [1, 2]}
        for army, table, tail, _ in VARIANTS:
            b = self.wrks[army]
            if b[table - 6:table] != bytes.fromhex('6467ff16e100') or b[tail:tail + 6] != bytes.fromhex('6467ff26e900'):
                raise ValueError(f'Unexpected dispatch/tail at ARMY {army}:{tail:X}')
        if mutation:
            army, at, old, new = mutation
            blob = bytearray(self.wrks[army])
            if blob[at] != old: raise ValueError(f'Mutation guard {army}:{at:X}')
            blob[at] = new
            self.wrks[army] = bytes(blob)
        super().__init__(code, self.report['fs_assignments'], source_constants(game))
        self.cpu.mem_write(0xe9, struct.pack('<I', self.CODE + 0x82c3))
        self.log = bytearray()
        self.leaf_zf = 0
        self.loaded_army = None

        def leaf(target):
            def call():
                self.log.extend(struct.pack('<IBBB', target, self.cpu.reg_read(UC_X86_REG_EBX) & 255,
                                            self.cpu.reg_read(UC_X86_REG_EAX) & 255,
                                            self.cpu.reg_read(UC_X86_REG_ESI) == self.POOL + 0x800))
                flags = self.cpu.reg_read(UC_X86_REG_EFLAGS) & ~0x40
                self.ret(eflags=flags | (self.leaf_zf << 6))
            return call
        self.stubs = {target: leaf(target) for target in [0x8273, 0x82c3, 0x839f]}

    def execute(self, c):
        army, table, _, _ = VARIANTS[c['variant']]
        if army != self.loaded_army:
            self.cpu.mem_write(self.WRK, self.wrks[army])
            self.cpu.ctl_flush_tb()
            self.loaded_army = army
        self.mode = 'unit'
        self.log.clear()
        self.leaf_zf = c['zf']
        self.cpu.mem_write(self.POOL + 0x800, bytes(record(c)))
        self.cpu.mem_write(0x50e, bytes(4))
        self.cpu.reg_write(UC_X86_REG_ESI, self.POOL + 0x800)
        self.cpu.reg_write(UC_X86_REG_EAX, 0x100)
        self.run(self.WRK + table - 6)
        if self.cpu.reg_read(UC_X86_REG_EIP) != self.STOP or self.cpu.reg_read(UC_X86_REG_ESP) != self.STACK + 0xf04:
            raise AssertionError('Dispatch tail did not return with a balanced stack')
        if len(self.log) != 7: raise AssertionError('Expected one recorded leaf')
        return bytes(self.cpu.mem_read(self.POOL + 0x800, 80)) + bytes(self.cpu.mem_read(0x50e, 4)) + bytes(self.log)


def generate(game):
    o = DispatchTailOracle(game)
    all_cases = cases()
    digest = hashlib.sha256()
    for c in all_cases:
        out = o.execute(c)
        digest.update(out)
        c['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]
    variants = [dict(army=a, table=o.WRK + table, tail=tail, live=live,
                     handlers=[o.WRK + table + struct.unpack_from('<i', o.wrks[a], table + k * 4)[0] for k in range(6)])
                for a, table, tail, live in VARIANTS]
    return dict(format_version=1,
                source_sha256={name: o.report['source_sha256'][name] for name in ['NORWIND.EXE', 'ARMY__01.WRK', 'ARMY__02.WRK']},
                variants=variants, cases=all_cases, results=dict(case_count=len(all_cases), sha256=digest.hexdigest()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game', type=Path, required=True)
    p.add_argument('--fixture', type=Path, required=True)
    a = p.parse_args()
    f = generate(a.game)
    a.fixture.write_text(json.dumps(f) + '\n', encoding='utf-8')
    print(json.dumps(f['results']))
