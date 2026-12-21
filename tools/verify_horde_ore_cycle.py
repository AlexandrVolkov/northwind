#!/usr/bin/env python3
"""C108: 240-tick horde ore cycles with native WRK/8227/86B6/grant/mine/castle.

8F70 is a controlled Pending/Completed service (not a route simulation); arrival
requests and fixed-entry occupancy are supplied by the harness every 16 ticks.
The request writes themselves execute 8FFD. Vitals are a recorded no-op service.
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
from verify_ore_extraction import OreOracle

WORKER, MINE, CASTLE = 0x100, 0x200, 0x300


def cases():
    return [dict(cargo=cargo, owner=owner, seed=seed, ticks=240)
            for cargo, owner, seed in product([1, 2], [0, 1, 7], [0, 255])]


class HordeOreOracle(OreOracle):
    RANGES = {'cycle': ([(0x8227, 0x8273), (0x86b6, 0x877f), (0x8d89, 0x8db0),
                        (0xc439, 0xc50c), (0xc58e, 0xc5d7), (0xb47f, 0xb502),
                        (0x123d3, 0x12406), (0xcc7b, 0xccc4), (0x1243a, 0x124a5),
                        (0x11eb0, 0x11ee6), (0x1ead8, 0x1eaed), (0x6885, 0x68d8),
                        (0xae3a, 0xae57), (0x9e41, 0x9e55), (0x8ffd, 0x900d), (0x8fba, 0x8fbd)],
                       [(0xa77, 0xce3)])}

    def __init__(self, game, mutation=None):
        report, code = analyze(game)
        self.report, self.constants = report, source_constants(game)
        self.dat1, self.dat2 = [(game / f'ARMY__0{i}.DAT').read_bytes() for i in [1, 2]]
        self.wrk = (game / 'ARMY__01.WRK').read_bytes()
        if mutation:
            module, at, old, new = mutation
            blob = bytearray(code if module == 'LE:1' else self.wrk)
            if blob[at] != old: raise ValueError(f'Mutation guard {module}:{at:X}')
            blob[at] = new
            if module == 'LE:1': code = bytes(blob)
            else: self.wrk = bytes(blob)
        super().__init__(code, report['fs_assignments'], self.constants)
        self.cpu.mem_write(self.DAT, self.dat1)
        self.cpu.mem_write(self.DAT + 0x8000, self.dat2)
        self.cpu.mem_write(self.WRK, self.wrk)
        for army, address in [(1, self.DAT + 2), (2, self.DAT + 0x8002)]:
            self.put(0x6ce + army * 0x56, address)
            self.put(0x6d3 + army * 0x56, self.WRK)
        self.mode = 'cycle'
        self.effects = 0
        def vitals(): self.ret()
        def approach():
            raw = self.raw(WORKER, 0x50)
            target = struct.unpack_from('<I', raw, 0x1c)[0]
            completed = (target == MINE and raw[0x31] != 0) or (target == CASTLE and raw[0x31] == 0)
            flags = self.cpu.reg_read(UC_X86_REG_EFLAGS) & ~0x40
            self.ret(ebx=0 if completed else 1, eflags=flags | (0x40 if completed else 0))
        def effect(): self.effects += 1; self.ret()
        self.stubs = {0x90e9: vitals, 0x8f70: approach, 0x9727: effect}

    def put(self, at, *values): self.cpu.mem_write(at, struct.pack(f'<{len(values)}I', *values))
    def raw(self, ref, size): return bytes(self.cpu.mem_read(self.POOL + ref, size))
    def template(self, army, index):
        blob = self.dat1 if army == 1 else self.dat2
        return blob[2 + index * 171:2 + (index + 1) * 171]
    def pointer(self, army, index): return self.DAT + (2 if army == 1 else 0x8002) + index * 171

    def initialize(self, c):
        self.prepare(16, 16)
        self.effects = 0
        self.owner = c['owner']
        self.cpu.mem_write(self.POOL, bytes(0x500))
        for ref, army, template, x, y, health in [(WORKER, 1, 15, 80, 80, 40), (MINE, 2, 6, 208, 192, 100), (CASTLE, 2, 2, 320, 272, 100)]:
            raw = bytearray(0x50 if ref == WORKER else 40 if ref == MINE else 49)
            raw[0], raw[3], raw[0x0d], raw[0x0e], raw[0x19] = army, self.owner, 1, template, health
            struct.pack_into('<II', raw, 4, x, y)
            struct.pack_into('<I', raw, 0x10, 0x100)
            if ref == WORKER:
                raw[0x0f], raw[0x14], raw[0x25] = 0x1f, 4, (self.owner << 3) | 6
                struct.pack_into('<I', raw, 0x1c, MINE)
            if ref == MINE:
                raw[0x23] = c['cargo']; struct.pack_into('<I', raw, 0x24, 8191)
            self.cpu.mem_write(self.POOL + ref, bytes(raw))
        part = 0x97a + self.owner * 0xf5
        self.cpu.mem_write(part, bytes(0xf5))
        self.put(part + 9, 0x400); self.put(part + 0xe, WORKER)
        initial = 0xffffffce if c['seed'] else 0
        self.put(part + 0x18, initial, 7, initial, 11)
        self.put(self.PARTICIPANTS + self.owner * 0x1a35 + 0x1a08, initial, initial)
        self.cpu.mem_write(0x19eb, bytes([c['seed']]))
        self.cpu.mem_write(0x1972, b'\xff')
        self.put(0x50e, 0)
        for cargo, entry in [(1, 0x11eb0), (2, 0x11ecb)]: self.put(0x4191 + cargo * 25 + 4, self.CODE + entry)

    def call(self, entry, reference):
        self.cpu.reg_write(UC_X86_REG_ESI, self.POOL + reference)
        self.run(self.CODE + entry)

    def tick(self, c, tick):
        self.cpu.mem_write(0x19ea, bytes([tick & 255]))
        template = self.raw(WORKER, 0x50)[0x0e]
        self.put(0x1c49, self.pointer(1, template))
        self.cpu.reg_write(UC_X86_REG_ESI, self.POOL + WORKER)
        self.cpu.reg_write(UC_X86_REG_EAX, 0x100)
        self.run(self.WRK + (0xa77 if template == 15 else 0xc1c))
        raw = self.raw(WORKER, 0x50)
        target = struct.unpack_from('<I', raw, 0x1c)[0]
        exchange = MINE if tick % 16 == 0 and target == MINE and raw[0x31] == 0 else \
                   CASTLE if tick % 16 == 8 and target == CASTLE and raw[0x31] != 0 else 0
        if exchange:
            # Arrival and the occupancy are test inputs to the already verified approach service.
            self.cpu.reg_write(UC_X86_REG_EDI, self.POOL + exchange)
            self.call(0x8ffd, WORKER)
            tpl_index = 6 if exchange == MINE else 2
            tp = self.template(2, tpl_index); building = self.raw(exchange, 40 if exchange == MINE else 49)
            x, y = struct.unpack_from('<II', building, 4)
            ex = (x + struct.unpack_from('<b', tp, 0x53)[0]) >> 5
            ey = (y + struct.unpack_from('<b', tp, 0x54)[0]) >> 5
            self.cpu.mem_write(self.GRID, bytes(16 * 16 * 12))
            self.put(self.GRID + (256 + ey * 16 + ex) * 4, WORKER)
            self.put(0x1c49, self.pointer(2, tpl_index))
            self.call(0xb47f if exchange == MINE else 0xcc7b, exchange)
        return self.snapshot()

    def snapshot(self):
        return self.raw(WORKER, 0x50) + self.raw(MINE, 40) + self.raw(CASTLE, 49) + \
            bytes(self.cpu.mem_read(0x97a + self.owner * 0xf5 + 0x18, 16)) + \
            bytes(self.cpu.mem_read(self.PARTICIPANTS + self.owner * 0x1a35 + 0x1a08, 8)) + \
            bytes(self.cpu.mem_read(0x19eb, 1)) + bytes(self.cpu.mem_read(0x50e, 4)) + struct.pack('<I', self.effects)


def generate(game, mutation=None):
    oracle = HordeOreOracle(game, mutation)
    outputs = []
    for c in cases():
        oracle.initialize(c)
        frames = [hashlib.sha256(oracle.tick(c, tick)).hexdigest() for tick in range(c['ticks'])]
        outputs.append(dict(case=c, frames=frames))
    tables = {}
    for name, at in [('worker', 0xae6), ('carrier', 0xc7d)]:
        tables[name] = [oracle.WRK + at + struct.unpack_from('<i', oracle.wrk, at + i * 4)[0] for i in range(6)]
    return dict(format_version=1, tables=tables, random_values=oracle.constants['random_values'],
                source_sha256={name: oracle.report['source_sha256'][name] for name in
                               ['NORWIND.EXE', 'ARMY__01.DAT', 'ARMY__01.WRK', 'ARMY__02.DAT']},
                templates_sha256={f'{army}:{index}': hashlib.sha256(oracle.template(army, index)).hexdigest()
                                  for army, index in [(1, 15), (1, 17), (2, 6), (2, 2)]}, cases=outputs)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game', type=Path, required=True)
    p.add_argument('--fixture', type=Path, required=True)
    a = p.parse_args(); fixture = generate(a.game)
    a.fixture.write_text(json.dumps(fixture) + '\n', encoding='utf-8')
    print(len(fixture['cases']), 'cycles')
