#!/usr/bin/env python3
"""Verify the widget callbacks of the laboratory screen «Вход» (ARMY__02.WRK BBD rate slider, BE5 staff slider, C2E animation) with Unicorn.
FS:139 runs the original BF55 of NORWIND.EXE, FS:135 points at DS:1969 (the selected laboratory), FS:6D is a stub that returns the participant in ECX,
FS:13D is the speed gate byte. Every case keeps its whole result (laboratory, widget, participant, DS:1946, DS:1965, EAX) for tests/OriginalLabScreenChecks.cs."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
from unicorn.x86_const import *
from analyze_executable import analyze
from verify_combat import CombatOracle
from forestry_source import source_constants

ENTRIES = {'rate': 0xbbd, 'staff': 0xbe5, 'animation': 0xc2e}
LAB, WIDGET, PART = 0x800, 0x900, 0xa00


class LabScreenOracle(CombatOracle):
    RANGES = {'lab': ([(0xbf55, 0xbfc9)], [(0xbbd, 0xc4a), (0xc82, 0xc83)])}


def cases():
    rng = random.Random(0x1ab5)
    out = []
    for n in range(600):
        kind = list(ENTRIES)[n % 3]
        base = {'rate': 0x69a, 'staff': 0x6a4, 'animation': 0x6b3}[kind]
        c = {'kind': kind, 'lab': rng.randbytes(0x30).hex(), 'widget': rng.randbytes(0x20).hex(), 'part': rng.randbytes(0x30).hex(),
             'ds1951': rng.choice([0, 0x100, 0x200, rng.randrange(1 << 32)]), 'fs13d': rng.randrange(256)}
        lab, w, p = bytearray.fromhex(c['lab']), bytearray.fromhex(c['widget']), bytearray.fromhex(c['part'])
        lab[0x22] = rng.choice([0, 1, 5, 0xe, 0xff, rng.randrange(256)]); lab[0x23] = rng.choice([0, 1, 9, 0xa, 0xff, rng.randrange(256)])
        w[3] = rng.choice([0, 1, 8, 9, 9, 0xb, rng.randrange(256)]); w[0x1c] = rng.choice([1, 0xa, 0xf, 0, rng.randrange(256)])
        struct.pack_into('<H', w, 0x1a, rng.choice([base, base + 1, base - 1, rng.randrange(0x10000)]))
        struct.pack_into('<H', w, 0x14, rng.choice([0x20, 0x40, rng.randrange(0x10000)]))
        struct.pack_into('<I', w, 8, rng.choice([0x100, 0x1f0, rng.randrange(1 << 32)]))
        if kind == 'animation': struct.pack_into('<H', w, 0x17, rng.choice([0x6b3, 0x6cf, 0x6d0, 0x6d1, 0x6d2, 0, 0xffff, rng.randrange(0x10000)]))
        struct.pack_into('<I', p, 0x24, rng.choice([0, 1, 3, 0xd, 0xe, 0xf, 0xffffffff, rng.randrange(1 << 32)]))
        c['lab'], c['widget'], c['part'] = lab.hex(), w.hex(), p.hex()
        out.append(c)
    return out


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = LabScreenOracle(code, report['fs_assignments'], constants)
    slots = {x['fs_slot']: x['target_offset'] for x in report['fs_assignments']}
    wrk = (game / 'ARMY__02.WRK').read_bytes()
    o.stubs = {slots[0x6d]: lambda: o.ret(ecx=o.POOL + PART)}
    digest = hashlib.sha256(); all_cases = cases()
    for c in all_cases:
        o.mode = 'lab'
        o.cpu.mem_write(o.WRK, wrk); o.cpu.ctl_flush_tb(); o.cpu.mem_write(o.POOL, bytes(0x1000))
        o.cpu.mem_write(o.FS + 0x135, struct.pack('<I', 0x1969)); o.cpu.mem_write(0x1969, struct.pack('<I', o.POOL + LAB)); o.cpu.mem_write(o.FS + 0x13d, bytes([c['fs13d']]))
        o.cpu.mem_write(0x1951, struct.pack('<I', c['ds1951'])); o.cpu.mem_write(0x1946, bytes(4)); o.cpu.mem_write(0x1965, bytes(4))
        for at, key in ((LAB, 'lab'), (WIDGET, 'widget'), (PART, 'part')): o.cpu.mem_write(o.POOL + at, bytes.fromhex(c[key]))
        for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EDI): o.cpu.reg_write(r, 0)
        o.cpu.reg_write(UC_X86_REG_ESI, o.POOL + WIDGET)
        o.run(o.WRK + ENTRIES[c['kind']])
        out = (bytes(o.cpu.mem_read(o.POOL + LAB, 0x30)) + bytes(o.cpu.mem_read(o.POOL + WIDGET, 0x20)) + bytes(o.cpu.mem_read(o.POOL + PART, 0x30))
               + bytes(o.cpu.mem_read(0x1946, 4)) + bytes(o.cpu.mem_read(0x1965, 4)) + struct.pack('<I', o.cpu.reg_read(UC_X86_REG_EAX)))
        assert o.cpu.reg_read(UC_X86_REG_ESI) == o.POOL + WIDGET
        digest.update(out); c['out'] = out.hex()
    return {'format_version': 1, 'source_sha256': {'NORWIND.EXE': report['source_sha256']['NORWIND.EXE'], 'ARMY__02.WRK': hashlib.sha256(wrk).hexdigest()},
            'entries': ENTRIES, 'cases': all_cases, 'results': {'lab': {'case_count': len(all_cases), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
