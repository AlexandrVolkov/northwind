#!/usr/bin/env python3
"""Verify the writer of the state record 0x11 of the save file (LE:1 0xFAB4..0xFC62, docs/state-record.md) with Unicorn: the real code with the real save container (F8E1..FA88). 10CA0 (the snapshot
of the campaign, ported separately) is a stub with its registers recorded. The memory (header, fog, tables, planes, pool, routes, participants, tables of the armies) is filled from the case
with the generator of tools/verify_campaign_transfer.py (Lcg)."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
from unicorn import UC_HOOK_INTR
from unicorn.x86_const import *
from verify_combat import CombatOracle
from analyze_executable import analyze
from forestry_source import source_constants
import verify_campaign_transfer as vt

WRITE = 0xfab4
HEADER, FOG, TABLE, PLANES, POOL, ROUTES, EXTRA, PARTICIPANTS, ARMIES = 0x410000, 0x420000, 0x421000, 0x422000, 0x430000, 0x450000, 0x460000, 0x470000, 0x480000


class StateOracle(vt.SendOracle):
    RANGES = {'state': ([(0xfab4, 0xfc63), (0xf8e1, 0xfab4)], [])}


def cases():
    rng = random.Random(0xfab4)
    out = []
    for _ in range(400):
        out.append({'seed': rng.randrange(1 << 30), 'w': rng.randrange(1, 7), 'h': rng.randrange(1, 7), 'segments': rng.randrange(1, 3), 'armies': rng.randrange(1, 4), 'players': rng.randrange(1, 9),
                    'before': rng.choice(['none', 'other', 'old']), 'old_size': rng.choice([0, 0x100, 0x5000, 0x30000]), 'place': rng.randrange(0, 1 << 16)})
    return out


def fill(w, case, rng):
    w(0x2b8, vt.SAVE_NAME)
    w(0x696, struct.pack('<I', HEADER)); w(0x18da, struct.pack('<I', FOG)); w(0x18ee, struct.pack('<I', TABLE)); w(0x18ce, struct.pack('<I', PLANES))
    w(0x6aa, struct.pack('<I', POOL)); w(0x6b6, struct.pack('<I', ROUTES)); w(0x6b2, struct.pack('<I', EXTRA)); w(0x6ba, struct.pack('<I', PARTICIPANTS))
    w(0x18de, struct.pack('<II', case['w'], case['h'])); w(0x6c6, bytes([case['segments']])); w(0x6c7, bytes([case['armies']])); w(0x6c8, bytes([case['players']]))
    w(0x9099, bytes(rng.byte() for _ in range(0x13))); w(0x180, bytes(rng.byte() for _ in range(0xd))); w(0x97a, bytes(rng.byte() for _ in range(0xf50)))
    w(0x1ec5, bytes([rng.byte()])); w(0x190e, struct.pack('<I', rng.u32())); w(0x1912, struct.pack('<I', rng.u32())); w(0x1ca9, struct.pack('<I', rng.u32())); w(0x3cda, struct.pack('<I', rng.u32()))
    w(0x19e8, bytes(rng.byte() for _ in range(5))); w(0x1c8e, bytes(rng.byte() for _ in range(9))); w(0x1c97, bytes(rng.byte() for _ in range(8)))
    w(0x1cc7, bytes([case['place'] & 255, case['place'] >> 8]))
    for name, at, size in (('fog', FOG, case['w'] * case['h']), ('table', TABLE, 4 * case['w'] * case['h']), ('planes', PLANES, 12 * case['w'] * case['h'])): w(at, bytes(rng.byte() for _ in range(size)))
    w(POOL, bytes(rng.byte() for _ in range(case['segments'] * 0x10000)))
    w(ROUTES, bytes(rng.byte() for _ in range(case['segments'] * 0x2000))); w(EXTRA, bytes(rng.byte() for _ in range(0x8000))); w(PARTICIPANTS, bytes(rng.byte() for _ in range(case['players'] * 0x1a35)))
    for k in range(case['armies']):
        start = ARMIES + k * 0x2000; size = rng.u32() % 0x300
        w(0x6ca + 0x56 * k, struct.pack('<I', start + size)); w(0x6ca + 0x56 * k + 0x51, struct.pack('<I', start)); w(start, bytes(rng.byte() for _ in range(size)))


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = StateOracle(code, report['fs_assignments'], constants)
    state = {'files': {}, 'open': {}, 'pos': {}}; log = []
    reg = lambda r: o.cpu.reg_read(r)
    o.cpu.hook_add(UC_HOOK_INTR, vt.make_dos(o, state, log))
    o.stubs = {0x10ca0: lambda: (log.append(b'S10' + struct.pack('<IIIIII', *[reg(r) for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI)])), o.ret())}
    digest = hashlib.sha256(); kept = []
    for case in cases():
        o.prepare(32, 32); o.mode = 'state'; log.clear()
        o.cpu.mem_write(0, bytes(vt.DS_CLEAR)); o.cpu.mem_write(0x400000, bytes(0x100000)); o.cpu.mem_write(0x9000, bytes(0x100))
        rng = vt.Lcg(case['seed'])
        if case['before'] == 'none': files = {}
        else:
            records = [(0x22, [4])]
            if case['before'] == 'old': records.insert(rng.byte() % 2, (((case['place'] >> 8) << 24) | ((case['place'] & 255) << 16) | 0x11, [case['old_size']]))
            files = {'save': bytearray(vt.container(records))}
        state['files'] = files; state['open'] = {}; state['pos'] = {}
        fill(o.cpu.mem_write, case, rng)
        for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP): o.cpu.reg_write(r, 0)
        try: o.run(o.CODE + WRITE)
        except Exception: continue
        if reg(UC_X86_REG_EIP) != o.STOP: continue
        out = (struct.pack('<IIIIII', *[reg(r) for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI)]) + struct.pack('<I', reg(UC_X86_REG_EFLAGS) & 0x41)
               + bytes(o.cpu.mem_read(0, vt.DS_CLEAR)) + bytes(o.cpu.mem_read(0x9000, 0x100)) + bytes(o.cpu.mem_read(HEADER, 0xf9d)) + b''.join(log) + b'F' + (bytes(files['save']) if 'save' in files else b'\xff'))
        case['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]; digest.update(out); kept.append(case)
    return {'format_version': 1, 'source_sha256': {k: report['source_sha256'][k] for k in ['NORWIND.EXE']}, 'cases': kept, 'results': {'state': {'case_count': len(kept), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
