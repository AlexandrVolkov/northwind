#!/usr/bin/env python3
"""C104: full AF07 for the leader's real castle template, including native WRK AH=4.

No function is stubbed. Compare ZF and the observed castle hook arguments. Maps,
occupancy and fog are synthetic. This is independent of the skirmish adapter.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *
from analyze_executable import analyze
from forestry_source import source_constants
from verify_buildcheck import BuildCheckOracle, FOG

TEMPLATE = 2
SCENARIOS = ['clear', 'own-fog', 'other-fog', 'water', 'plane-0', 'plane-1', 'plane-2',
             'foreign-building', 'left-out', 'left-in', 'right-in', 'right-out',
             'top-out', 'top-in', 'bottom-in', 'bottom-out']


def cases():
    out = []
    for width, height in [(8, 8), (16, 12), (32, 24), (12, 16)]:
        for owner in range(8):
            for name in SCENARIOS:
                x, y = width // 2, height // 2
                if name.startswith('left-'): x = 1 if name.endswith('out') else 2
                if name.startswith('right-'): x = width - (1 if name.endswith('out') else 2)
                if name.startswith('top-'): y = 0 if name.endswith('out') else 1
                if name.startswith('bottom-'): y = height - (1 if name.endswith('out') else 2)
                # Native AE57: the even 4-cell width has NO half-cell x offset.
                point = [x * 32, y * 32 + 16]
                blocks = []
                if name.startswith('plane-') or name == 'foreign-building':
                    plane = int(name[-1]) if name.startswith('plane-') else 1
                    blocks = [dict(plane=plane, cell=[x - 2, y - 1], owner=(owner + 1) % 8 if name == 'foreign-building' else owner,
                                   army=1 if name == 'foreign-building' else 2, template=2)]
                out.append(dict(width=width, height=height, owner=owner, scenario=name, point=point,
                                water=[x + 1, y + 1] if name == 'water' else None,
                                fog=(1 << owner) if name == 'own-fog' else (1 << ((owner + 1) % 8)) if name == 'other-fog' else 0,
                                blockers=blocks))
    return out


class LeaderBuildCheckOracle(BuildCheckOracle):
    RANGES = {'buildcheck': ([(0xaf07, 0xafdb), (0xb1ec, 0xb319), (0xad5f, 0xae3a),
                            (0x6885, 0x68bd)], [(0xfe, 0x117)])}

    def __init__(self, game, mutation=None):
        constants = source_constants(game)
        self.report, code = analyze(game)
        self.dat = (game / 'ARMY__02.DAT').read_bytes()
        self.wrk = (game / 'ARMY__02.WRK').read_bytes()
        tp = self.dat[2 + TEMPLATE * 171:2 + (TEMPLATE + 1) * 171]
        if (list(tp[3:5]), tp[0x4e], struct.unpack_from('<I', tp, 0x3b)[0]) != ([4, 3], 255, 0xfe):
            raise ValueError('Unexpected castle template')
        self.source_hashes = {name: hashlib.sha256(blob).hexdigest() for name, blob in
                              [('ARMY__02.DAT', self.dat), ('ARMY__02.WRK', self.wrk)]}
        if mutation:
            module, at, old, new = mutation
            blobs = {'LE:1': code, 'DAT': self.dat}
            blob = bytearray(blobs[module])
            if blob[at] != old: raise ValueError(f'Mutation guard {module}:{at:X}')
            blob[at] = new
            if module == 'LE:1': code = bytes(blob)
            else: self.dat = bytes(blob)
        super().__init__(code, self.report['fs_assignments'], constants)
        self.cpu.mem_write(self.DAT, self.dat)
        self.cpu.mem_write(self.WRK, self.wrk)
        self.cpu.mem_write(0x6ca + 2 * 0x56 + 4, struct.pack('<I', self.DAT + 2))
        self.cpu.mem_write(0x6ca + 2 * 0x56 + 9, struct.pack('<I', self.WRK))
        self.log = bytearray()
        def observe(cpu, address, size, user):
            if address == self.WRK + 0xfe:
                if (cpu.reg_read(UC_X86_REG_EAX) >> 8) & 255 != 4:
                    raise AssertionError('Castle hook entered with AH != 4')
                self.log.extend(b'H' + struct.pack('<II', cpu.reg_read(UC_X86_REG_ECX), cpu.reg_read(UC_X86_REG_EDX)))
        self.cpu.hook_add(UC_HOOK_CODE, observe)

    def execute(self, c):
        w, h = c['width'], c['height']
        x, y = c['point']
        classes = [0] * (w * h)
        if c['water']:
            wx, wy = c['water']; classes[wy * w + wx] = 2
        self.terrain(w, h, classes)
        self.prepare(w, h)
        grid = bytearray(3 * w * h * 4)
        for i, blocker in enumerate(c['blockers']):
            reference = 0x200 + i * 0x40
            bx, by = blocker['cell']
            raw = bytearray(0x40)
            raw[0], raw[3], raw[0x0e], raw[0x19] = blocker['army'], blocker['owner'], blocker['template'], 100
            struct.pack_into('<II', raw, 4, bx * 32, by * 32 + 16)
            self.cpu.mem_write(self.POOL + reference, bytes(raw))
            struct.pack_into('<I', grid, (blocker['plane'] * w * h + by * w + bx) * 4, reference)
        self.cpu.mem_write(self.GRID, bytes(grid))
        fog = bytearray(w * h)
        fog[(y >> 5) * w + (x >> 5)] = c['fog']
        self.cpu.mem_write(0x18da, struct.pack('<I', FOG))
        self.cpu.mem_write(FOG, bytes(fog))
        # Empty native participant chain. DAT[4E]=FF bypasses it in the unmodified code.
        self.cpu.mem_write(0x97a + 0xf5 * c['owner'], bytes(0xf5))
        self.log.clear()
        self.mode = 'buildcheck'
        for reg, val in [(UC_X86_REG_EAX, TEMPLATE | 2 << 8), (UC_X86_REG_EBX, c['owner']),
                         (UC_X86_REG_ECX, x), (UC_X86_REG_EDX, y)]:
            self.cpu.reg_write(reg, val)
        self.run(self.CODE + 0xaf07)
        expected = [(UC_X86_REG_EAX, TEMPLATE | 2 << 8), (UC_X86_REG_EBX, c['owner']),
                    (UC_X86_REG_ECX, x), (UC_X86_REG_EDX, y), (UC_X86_REG_ESP, self.STACK + 0xf04)]
        if any(self.cpu.reg_read(reg) != value for reg, value in expected):
            raise AssertionError('AF07 did not restore its input registers/stack')
        if bytes(self.cpu.mem_read(self.GRID, len(grid))) != bytes(grid) or bytes(self.cpu.mem_read(FOG, len(fog))) != bytes(fog):
            raise AssertionError('AF07 mutated occupancy/fog')
        return bytes([self.zf()]) + bytes(self.log)


def generate(game):
    oracle = LeaderBuildCheckOracle(game)
    all_cases = cases()
    digest = hashlib.sha256()
    allowed = hooks = 0
    for c in all_cases:
        out = oracle.execute(c)
        allowed += out[0]
        hooks += len(out) > 1
        c['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]
        digest.update(out)
    return dict(format_version=1, source_sha256={'NORWIND.EXE': oracle.report['source_sha256']['NORWIND.EXE']} | oracle.source_hashes,
                template_index=TEMPLATE, template_sha256=hashlib.sha256(oracle.dat[2 + TEMPLATE * 171:2 + (TEMPLATE + 1) * 171]).hexdigest(),
                cases=all_cases, results=dict(case_count=len(all_cases), allowed=allowed, hook_calls=hooks, sha256=digest.hexdigest()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    fixture = generate(args.game)
    args.fixture.write_text(json.dumps(fixture) + '\n', encoding='utf-8')
    print(json.dumps(fixture['results']))
