#!/usr/bin/env python3
"""Verify the calls over the widget tables of the campaign screens (LE:1 0x1B588..0x1B5FC, docs/campaign-map.md) with Unicorn: the real code, the handlers called through the pointers of the records
are stubbed (their AL and EDI recorded). Tables: records of 0x1B bytes from DS:B1C4 and from DS:B3C9, ended by a record whose first dword is -1; a handler pointer at +0x11, a state byte at +0x10.
Entries: 1B588 (the table by [B50F] bit 0, AL = 2), 1B5AD (state 0Eh in both tables), 1B5D8 (the table by [B50F] bit 0, AL = 1)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import struct
from unicorn.x86_const import *
from analyze_executable import analyze
from verify_combat import CombatOracle
from forestry_source import source_constants

ENTRIES = {'call2': 0x1b588, 'mark': 0x1b5ad, 'call1': 0x1b5d8}; TABLES = (0xb1c4, 0xb3c9); HANDLERS = (0x1000, 0x1010, 0x1020)


class WidgetOracle(CombatOracle):
    RANGES = {'widgets': ([(0x1b588, 0x1b5fd)], [])}


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = WidgetOracle(code, report['fs_assignments'], constants)
    reg = lambda r: o.cpu.reg_read(r)
    log = []
    def stub(k):
        def run():
            log.append(struct.pack('<BBI', k, reg(UC_X86_REG_EAX) & 255, reg(UC_X86_REG_EDI))); o.ret()
        return run
    o.stubs = {h: stub(i) for i, h in enumerate(HANDLERS)}
    rng = random.Random(0x1b588); done = []; digest = hashlib.sha256()
    for n in range(300):
        c = {'entry': rng.choice(list(ENTRIES)), 'flag': rng.randrange(256), 'tables': []}
        for t in TABLES:
            c['tables'].append([{'key': rng.randrange(0, 0xffffffff) if rng.random() < 0.9 else 0, 'state': rng.randrange(256), 'handler': rng.choice(HANDLERS)} for _ in range(rng.choice([0, 0, 1, 2, 3, 6, 10]))])
        log.clear(); o.prepare(32, 32); o.mode = 'widgets'
        o.cpu.mem_write(0, bytes(0x10000))
        for t, recs in zip(TABLES, c['tables']):
            for i, r in enumerate(recs):
                key = r['key']
                o.cpu.mem_write(t + 0x1b * i, struct.pack('<I', key) + bytes(0x0c) + bytes([r['state']]) + struct.pack('<I', o.CODE + r['handler']) + bytes(6))
            o.cpu.mem_write(t + 0x1b * len(recs), struct.pack('<I', 0xffffffff))
        o.cpu.mem_write(0xb50f, bytes([c['flag']]))
        for r in (UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP): o.cpu.reg_write(r, 0x11111111 * (1 + r % 7))
        o.cpu.reg_write(UC_X86_REG_EAX, 0x22222222)
        keep = {r: reg(r) for r in (UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP)}
        o.run(o.CODE + ENTRIES[c['entry']])
        for r, v in keep.items():
            if reg(r) != v: raise ValueError('registers not kept')
        out = struct.pack('<I', reg(UC_X86_REG_EAX)) + bytes(o.cpu.mem_read(0xb1c4, 0x400)) + b''.join(log)
        if os.environ.get('DEBUG_CASE') == str(n): print('PYTHON', out.hex())
        digest.update(out); c['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]; done.append(c)
    return {'format_version': 1, 'source_sha256': {k: report['source_sha256'][k] for k in ['NORWIND.EXE']}, 'code_base': o.CODE, 'cases': done, 'results': {'widgets': {'case_count': len(done), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
