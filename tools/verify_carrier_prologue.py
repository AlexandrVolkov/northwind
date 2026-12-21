#!/usr/bin/env python3
"""C103: execute the four carrier AH=1 prefixes, including native worker AH=0.

Appearance, redraw, cargo effects and vitals are recorded no-op collaborators.
Stop at FS:E1 (8227), before inline state-table dispatch. Random FS:109 is native.
Only generated inputs, hashes and addresses are exported, never original bytes.
"""
import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import random
import struct

from unicorn.x86_const import *
from analyze_executable import analyze
from forestry_source import source_constants
from verify_unit_scripts import UnitOracle

VARIANTS = [
    ('ARMY__02.WRK', 0x8fe, 0x9ed, 0x7f5, 0x833, 11),
    ('ARMY__02.WRK', 0x9ed, 0xace, 0x7f5, 0x833, 8),
    ('ARMY__01.WRK', 0xb4f, 0xc1c, 0xa77, 0xab0, 16),
    ('ARMY__01.WRK', 0xc1c, 0xce3, 0xa77, 0xab0, 17),
]


def cases():
    rng = random.Random(0xc103)
    out = []
    def add(variant, hp, cargo, flags):
        out.append(dict(variant=variant, hp=hp, cargo=cargo, flags=flags,
                        phase=rng.choice([0, 1, 2, 3, 0x7f, 0x80, 0xff]),
                        direction=rng.randrange(256), seed=rng.randrange(256),
                        salt=rng.randrange(256), x=rng.getrandbits(32),
                        y=rng.getrandbits(32), bl=rng.randrange(256)))
    for v, hp, cargo, flags in product(range(4), [0, 1, 0x7e, 0x7f, 0x80, 0x81, 0xfe, 0xff],
                                      [0, 1, 2, 3, 0x7f, 0x80, 0xff],
                                      [0, 4, 0x58, 0x60, 0x7f, 0x80, 0x84, 0xff]):
        add(v, hp, cargo, flags)
    for v in range(4):
        for _ in range(128):
            add(v, rng.randrange(256), rng.randrange(256), rng.randrange(256))
    return out


def record(c):
    r = bytearray((i * 29 + c['salt']) & 255 for i in range(0x50))
    r[0] = 2 if c['variant'] < 2 else 1
    r[0x0e] = VARIANTS[c['variant']][5]
    r[0x14], r[0x15], r[0x19] = c['flags'], c['phase'], c['hp']
    r[0x25], r[0x31] = c['direction'], c['cargo']
    struct.pack_into('<II', r, 4, c['x'], c['y'])
    return r


class CarrierPrologueOracle(UnitOracle):
    def __init__(self, game, mutation=None):
        constants = source_constants(game)
        report, code = analyze(game)
        super().__init__(code, report['fs_assignments'], constants)
        self.constants, self.report = constants, report
        self.wrks = {name: (game / name).read_bytes() for name in {v[0] for v in VARIANTS}}
        self.hashes = {name: hashlib.sha256(data).hexdigest() for name, data in self.wrks.items()}
        if mutation:
            name, at, old, new = mutation
            data = bytearray(self.wrks[name])
            if data[at] != old:
                raise ValueError(f'Mutation guard mismatch at {name}:{at:X}')
            data[at] = new
            self.wrks[name] = bytes(data)
        self.log = bytearray()
        slots = {x['fs_slot']: x['target_offset'] for x in report['fs_assignments']}
        def note(letter):
            def call():
                self.log.extend(letter + self.snapshot())
                self.ret()
            return call
        def appearance():
            self.log.extend(b'N' + struct.pack('<I', self.cpu.reg_read(UC_X86_REG_EAX) & 255) + self.snapshot())
            self.ret()
        def effect():
            ax, bx = self.cpu.reg_read(UC_X86_REG_EAX), self.cpu.reg_read(UC_X86_REG_EBX)
            self.log.extend(b'E' + struct.pack('<BBBII', ax & 255, bx & 255, (bx >> 8) & 255,
                                              self.cpu.reg_read(UC_X86_REG_ECX), self.cpu.reg_read(UC_X86_REG_EDX)) + self.snapshot())
            self.ret()
        def actions():
            self.log.extend(b'U' + self.snapshot())
            self.reached_actions = True
            self.cpu.emu_stop()
        self.stubs = {slots[0x1d]: note(b'D'), slots[0x4d]: appearance,
                      slots[0x19]: effect, slots[0xdd]: note(b'V'), slots[0xe1]: actions}

    def snapshot(self):
        if self.cpu.reg_read(UC_X86_REG_ESI) != self.POOL + 0x800:
            raise AssertionError('Carrier callback lost ESI')
        return bytes(self.cpu.mem_read(self.POOL + 0x800, 0x50))

    def execute(self, c):
        self.log.clear()
        self.reached_actions = False
        self.prepare(32, 32)
        name, entry, end, init, init_end, _ = VARIANTS[c['variant']]
        self.mode = 'unit'
        self.RANGES = {'unit': ([(0x9e41, 0x9e55)], [(entry, end), (init, init_end)])}
        self.cpu.mem_write(self.WRK, self.wrks[name])
        self.cpu.ctl_flush_tb()
        self.cpu.mem_write(self.POOL + 0x7e0, bytes([0xa5]) * 0x90)
        self.cpu.mem_write(self.POOL + 0x800, bytes(record(c)))
        self.cpu.mem_write(0x19eb, bytes([c['seed']]))
        for register in [UC_X86_REG_ESI, UC_X86_REG_EDI]:
            self.cpu.reg_write(register, self.POOL + 0x800)
        for register in [UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBP]:
            self.cpu.reg_write(register, 0x12345678)
        self.cpu.reg_write(UC_X86_REG_EAX, 0xfeed0100)
        self.cpu.reg_write(UC_X86_REG_EBX, 0x12340000 | c['bl'])
        self.run(self.WRK + entry)
        if not self.reached_actions:
            raise AssertionError('Carrier did not reach FS:E1')
        if self.cpu.reg_read(UC_X86_REG_ESP) != self.STACK + 0xefc:
            raise AssertionError('Unbalanced carrier stack at FS:E1')
        if bytes(self.cpu.mem_read(self.POOL + 0x7e0, 0x20)) != bytes([0xa5]) * 0x20 or \
                bytes(self.cpu.mem_read(self.POOL + 0x850, 0x20)) != bytes([0xa5]) * 0x20:
            raise AssertionError('Carrier wrote outside its record')
        return self.snapshot() + bytes(self.cpu.mem_read(0x19eb, 1)) + bytes(self.log)


def generate(game):
    o = CarrierPrologueOracle(game)
    all_cases = cases()
    digest = hashlib.sha256()
    for c in all_cases:
        output = o.execute(c)
        c['sha256_prefix'] = hashlib.sha256(output).hexdigest()[:10]
        digest.update(output)
    return dict(format_version=1, variants=[list(v) for v in VARIANTS],
                source_sha256={'NORWIND.EXE': o.report['source_sha256']['NORWIND.EXE']} | o.hashes,
                random_values=o.constants['random_values'], cases=all_cases,
                results=dict(case_count=len(all_cases), sha256=digest.hexdigest()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    fixture = generate(args.game)
    args.fixture.write_text(json.dumps(fixture) + '\n', encoding='utf-8')
    print(json.dumps(fixture['results']))
