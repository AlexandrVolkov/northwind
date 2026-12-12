#!/usr/bin/env python3
"""Execute original 7A36 (the probe of the neighbour cell: 7A36 -> 7B79 footprint scan -> 7C63 step admission) on synthetic states.
Outputs per case: AL, the zero flag, ECX (the plane pointer of the first blocker) and DL/EBX low byte."""
import argparse, hashlib, json, struct
from itertools import product
from pathlib import Path
from unicorn.x86_const import *
from analyze_executable import analyze, read_le_objects, INNER_MZ
from verify_movement_admission import AdmissionOracle


class ProbeOracle(AdmissionOracle):
    def guard(self, cpu, address, size, user_data):
        if not any(self.CODE + a <= address < self.CODE + b for a, b in [(0x7a36, 0x7f34), (0x43b0, 0x43e5), (0x4409, 0x4473)]):
            raise ValueError(f'Probe escape: {address:#x}')

    def probe_step(self, fw, fh, x, y, layer, direction, terrain, pattern, mask, obstacle, field=9, values=None):
        """The mover stands at (x, y) with its footprint in the occupancy; the cell next to it in `direction` is probed."""
        self.prepare(8, 8)
        raw = bytearray(54); raw[0] = 2; raw[3] = 2; raw[0x0d] = layer; raw[0x19] = 5
        struct.pack_into('<II', raw, 4, x * 32 + 16, y * 32 + 16)
        own = bytearray(171); own[3:5] = bytes([fw, fh]); own[0x3f] = field; own[0x58:0x68] = bytes(values or [8] * 16)
        templates = [own]
        for ref, index, owner, flags, rank, condition, threshold, state, phase, heading, work in [
                (100, 1, *obstacle), (200, 2, 1, 0, 9, 70, 10, 0x22, 4, 4, 0), (300, 3, 0, 10, 60, 20, 15, 0, 0, 0, 0)]:
            obj = bytearray(54); obj[0] = 2; obj[3] = owner; obj[0x0e] = index; obj[0x19] = condition; obj[0x2d] = state; obj[0x24] = phase; obj[0x25] = heading; obj[0x14] = work
            self.cpu.mem_write(self.POOL + ref, bytes(obj)); t = bytearray(171); t[0x3f] = rank; t[0x46] = threshold; struct.pack_into('<I', t, 0x40, flags); templates.append(t)
        self.cpu.mem_write(self.DAT, b''.join(templates)); self.cpu.mem_write(0x6ca + 2 * 0x56 + 4, struct.pack('<I', self.DAT))
        self.cpu.mem_write(0x98c + 2 * 0xf5, struct.pack('<I', mask)); self.cpu.mem_write(self.POOL + 1, bytes(raw))
        cells = [i % len(terrain) for i in range(64)]; properties = b''.join(bytes([v]) + bytes(7) for v in terrain)
        self.cpu.mem_write(self.MAP, struct.pack('<64I', *cells)); self.cpu.mem_write(self.SEG, properties)
        self.cpu.mem_write(0x18ee, struct.pack('<I', self.MAP)); self.cpu.mem_write(0x18fe, struct.pack('<I', self.SEG))
        grid = [0] * 192
        grid[(layer & 3) * 64:((layer & 3) + 1) * 64] = [pattern[i % len(pattern)] for i in range(64)]
        left, top = x - fw // 2, y - fh // 2
        for yy in range(top, top + fh):
            for xx in range(left, left + fw): grid[(layer & 3) * 64 + yy * 8 + xx] = 1
        self.cpu.mem_write(self.GRID, struct.pack('<192I', *grid))
        self.cpu.mem_write(0x273f, bytes([fw, fh]))
        self.cpu.reg_write(UC_X86_REG_ESI, self.POOL + 1); self.cpu.reg_write(UC_X86_REG_EDI, self.DAT)
        self.cpu.reg_write(UC_X86_REG_EAX, 0); self.execute(0x43b0)   # A38A removes the own footprint (43B0, AL = 0) before the probe
        self.cpu.reg_write(UC_X86_REG_EAX, direction); self.cpu.reg_write(UC_X86_REG_ECX, 0); self.cpu.reg_write(UC_X86_REG_EBX, 0); self.cpu.reg_write(UC_X86_REG_EDX, 0)
        self.execute(0x7a36)
        r = self.cpu.reg_read
        return dict(al=r(UC_X86_REG_EAX) & 255, zf=(r(UC_X86_REG_EFLAGS) >> 6) & 1, ecx=r(UC_X86_REG_ECX), ebx=r(UC_X86_REG_EBX) & 255)


def generate(game):
    report, code = analyze(game); o = ProbeOracle(code, report['fs_assignments'])
    _, objects = read_le_objects((game / 'NORWIND.EXE').read_bytes(), INNER_MZ); o.cpu.mem_write(0x19c7, objects[1]['payload'][0x19c7:0x19d7])
    ordinary = [0, 0, 9, 70, 10, 0x22, 4, 0, 0]
    cases = []
    def run(fw, fh, x, y, layer, direction, terrain, pattern, mask, obstacle, field):
        r = o.probe_step(fw, fh, x, y, layer, direction, terrain, pattern, mask, obstacle, field)
        free = r['zf'] == 1
        pointer = 0 if free or r['ecx'] == 0 else r['ecx'] - o.GRID   # the plane cell pointer of the first blocker (a byte offset from the plane table)
        cases.append([fw, fh, x, y, layer, direction, terrain, pattern, mask, obstacle, field, int(free), pointer, r['al']])
    for fw, fh in [(1, 1), (2, 2), (3, 2)]:
        xs = sorted({fw // 2, 3, 8 - fw + fw // 2}); ys = sorted({fh // 2, 3, 8 - fh + fh // 2})
        for x, y in product(xs, ys):
            for direction, layer, pattern, terrain in product(range(8), range(3), [[0], [100], [0, 100], [200, 100], [0, 300]], [[0], [0, 2, 3]]):
                run(fw, fh, x, y, layer, direction, terrain, pattern, 0, ordinary, 9)
    for owner, mask, field, flags, work, state in product([0, 1, 31], [0, 1, 0xffffffff], [0, 9, 255], [0, 8], [0, 64], [0, 34]):
        for direction in (0, 2, 5):
            run(1, 1, 3, 3, 1, direction, [0], [100], mask, [owner, flags, 9, 70, 10, state, 4, 0, work], field)
    return {'format_version': 1, 'source_sha256': report['source_sha256']['NORWIND.EXE'], 'columns': ['fw', 'fh', 'x', 'y', 'layer', 'direction', 'terrain', 'pattern', 'mask', 'obstacle', 'field', 'free', 'pointer', 'al'], 'cases': cases}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--game', type=Path, required=True); p.add_argument('--fixture', type=Path, required=True); a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(',', ':')) + '\n', encoding='utf-8')
