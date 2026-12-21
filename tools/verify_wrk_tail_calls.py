#!/usr/bin/env python3
"""C109: actual A77/B4F/C1C state-1 FS:E9 tails through 8227, recorded leaf ABI."""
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

VARIANTS = [(0xa77, 0xae6, 0xb01, 15, 0), (0xb4f, 0xbb0, 0xbcb, 16, 3), (0xc1c, 0xc7d, 0xc98, 17, 1)]


def cases():
    return [dict(variant=v, request=q, entry=entry, zf=zf, counter=counter, hp=hp, salt=(i * 17 + 5) & 255)
            for i, (v, q, entry, zf, counter, hp) in enumerate(product(range(3), range(8), [0, 0x40], [0, 1], [0, 255], [1, 127]))]


def record(c):
    r = bytearray((i * 29 + c['salt']) & 255 for i in range(80))
    r[0], r[0x0e], r[0x31] = 1, VARIANTS[c['variant']][3], VARIANTS[c['variant']][4]
    r[0x14], r[0x19], r[0x2e] = 1 | (c['request'] << 3) | c['entry'], c['hp'], c['counter']
    r[0x17:0x19] = bytes(2)
    return r


class WrkTailOracle(UnitOracle):
    RANGES = {'unit': ([(0x8227, 0x8273)], [(0xa77, 0xce3)])}

    def __init__(self, game, mutation=None):
        self.report, code = analyze(game)
        self.wrk = (game / 'ARMY__01.WRK').read_bytes()
        for _, _, tail, _, _ in VARIANTS:
            if self.wrk[tail:tail + 6] != bytes.fromhex('6467ff26e900'):
                raise ValueError(f'Unexpected FS:E9 tail at {tail:X}')
        if mutation:
            at, old, new = mutation
            blob = bytearray(self.wrk)
            if blob[at] != old: raise ValueError(f'Mutation guard {at:X}')
            blob[at] = new; self.wrk = bytes(blob)
        super().__init__(code, self.report['fs_assignments'], source_constants(game))
        self.cpu.mem_write(self.WRK, self.wrk)
        # A missing FS prefix still reaches valid code, so sabotage cannot pass by crashing.
        self.cpu.mem_write(0xe9, struct.pack('<I', self.CODE + 0x82c3))
        self.log = bytearray(); self.leaf_zf = 0
        def leaf(target):
            def call():
                self.log.extend(struct.pack('<IBBB', target, self.cpu.reg_read(UC_X86_REG_EBX) & 255,
                                            self.cpu.reg_read(UC_X86_REG_EAX) & 255,
                                            self.cpu.reg_read(UC_X86_REG_ESI) == self.POOL + 0x800))
                flags = self.cpu.reg_read(UC_X86_REG_EFLAGS) & ~0x40
                self.ret(eflags=flags | (self.leaf_zf << 6))
            return call
        self.stubs = {target: leaf(target) for target in [0x8273, 0x82c3, 0x839f]}
        self.stubs[0x90e9] = lambda: self.ret()

    def execute(self, c):
        self.mode = 'unit'; self.log.clear(); self.leaf_zf = c['zf']
        self.cpu.mem_write(self.POOL + 0x800, bytes(record(c)))
        self.cpu.mem_write(0x50e, bytes(4))
        for register in [UC_X86_REG_ESI, UC_X86_REG_EDI]: self.cpu.reg_write(register, self.POOL + 0x800)
        self.cpu.reg_write(UC_X86_REG_EAX, 0x100)
        self.run(self.WRK + VARIANTS[c['variant']][0])
        if self.cpu.reg_read(UC_X86_REG_EIP) != self.STOP or self.cpu.reg_read(UC_X86_REG_ESP) != self.STACK + 0xf04:
            raise AssertionError('WRK tail did not return with a balanced stack')
        if len(self.log) != 7: raise AssertionError('Expected exactly one recorded action leaf')
        return bytes(self.cpu.mem_read(self.POOL + 0x800, 80)) + bytes(self.cpu.mem_read(0x50e, 4)) + bytes(self.log)


def generate(game):
    o = WrkTailOracle(game)
    all_cases = cases(); digest = hashlib.sha256()
    for c in all_cases:
        out = o.execute(c); digest.update(out); c['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]
    variants = [dict(entry=entry, table=o.WRK + table, tail=tail,
                     handlers=[o.WRK + table + struct.unpack_from('<i', o.wrk, table + k * 4)[0] for k in range(6)])
                for entry, table, tail, _, _ in VARIANTS]
    return dict(format_version=1, source_sha256={name: o.report['source_sha256'][name] for name in ['NORWIND.EXE', 'ARMY__01.WRK']},
                variants=variants, cases=all_cases, results=dict(case_count=len(all_cases), sha256=digest.hexdigest()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game', type=Path, required=True); p.add_argument('--fixture', type=Path, required=True)
    a = p.parse_args(); f = generate(a.game); a.fixture.write_text(json.dumps(f) + '\n', encoding='utf-8')
    print(json.dumps(f['results']))
