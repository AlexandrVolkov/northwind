#!/usr/bin/env python3
"""Verify the reader of the state record 0x11 (LE:1 0xFC63..0xFEC5, docs/state-record.md) with Unicorn: the real code with the real save container (F8E1..FA88). The file is written by the real
writer (FAB4, see tools/verify_state_writer.py) from the memory of the case, the memory is spoiled and read back; some cases cut the file, change the sizes of the map or the place, or fail the
load of the map. Stubbed with their registers recorded: 10CA0 (snapshot, at the writer), 15501 (a message) and 2D9E (the load of the map: CF from the case)."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
from unicorn import UC_HOOK_INTR
from unicorn.x86_const import *
from analyze_executable import analyze
from forestry_source import source_constants
import verify_campaign_transfer as vt
import verify_state_writer as sw

WRITE, READ = 0xfab4, 0xfc63


class ReaderOracle(vt.SendOracle):
    RANGES = {'state': ([(0xfab4, 0xfec6), (0xf8e1, 0xfab4)], [])}


def cases():
    rng = random.Random(0xfc63)
    out = []
    for _ in range(500):
        case = {'seed': rng.randrange(1 << 30), 'w': rng.randrange(1, 7), 'h': rng.randrange(1, 7), 'segments': rng.randrange(1, 3), 'armies': rng.randrange(1, 4), 'players': rng.randrange(1, 9),
                'before': 'none', 'old_size': 0, 'place': rng.randrange(0, 1 << 16), 'player': rng.randrange(0, 8), 'map_cf': rng.random() < 0.1,
                'spoil': rng.choice(['none', 'none', 'none', 'w', 'h', 'segments', 'armies', 'players', 'place']), 'cut': rng.choice([0, 0, 0, 0x30, 0x2000, 0x50000]), 'noise': rng.randrange(1 << 30)}
        out.append(case)
    return out


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = ReaderOracle(code, report['fs_assignments'], constants)
    state = {'files': {}, 'open': {}, 'pos': {}}; log = []; flags = {'cf': False}
    reg = lambda r: o.cpu.reg_read(r)
    o.cpu.hook_add(UC_HOOK_INTR, vt.make_dos(o, state, log))
    regs6 = lambda: struct.pack('<IIIIII', *[reg(r) for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI)])
    def map_stub():
        log.append(b'S2D' + regs6()); f = reg(UC_X86_REG_EFLAGS); o.ret(); o.cpu.reg_write(UC_X86_REG_EFLAGS, (f & ~1) | (1 if flags['cf'] else 0))
    o.stubs = {0x10ca0: lambda: (log.append(b'S10' + regs6()), o.ret()), 0x15501: lambda: (log.append(b'SM' + regs6()), o.ret()), 0x2d9e: map_stub}
    digest = hashlib.sha256(); kept = []
    for case in cases():
        o.prepare(32, 32); o.mode = 'state'; log.clear()
        o.cpu.mem_write(0, bytes(vt.DS_CLEAR)); o.cpu.mem_write(0x400000, bytes(0x100000)); o.cpu.mem_write(0x9000, bytes(0x100))
        rng = vt.Lcg(case['seed']); state['files'] = {}; state['open'] = {}; state['pos'] = {}
        sw.fill(o.cpu.mem_write, case, rng); o.cpu.mem_write(0x1972, bytes([case['player']]))
        for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP): o.cpu.reg_write(r, 0)
        try: o.run(o.CODE + WRITE)
        except Exception: continue
        if reg(UC_X86_REG_EIP) != o.STOP: continue
        if case['cut']: del state['files']['save'][max(len(state['files']['save']) - case['cut'], 1):]
        # spoil the memory and the sizes
        log.clear(); o.cpu.mem_write(0, bytes(vt.DS_CLEAR)); o.cpu.mem_write(0x400000, bytes(0x100000))
        noise = vt.Lcg(case['noise']); spoiled = dict(case)
        if case['spoil'] in ('w', 'h'): spoiled[case['spoil']] = case[case['spoil']] % 6 + 1
        if case['spoil'] in ('segments', 'armies', 'players'): spoiled[case['spoil']] = case[case['spoil']] % 2 + 1 if case['spoil'] != 'players' else case['players'] % 8 + 1
        if case['spoil'] == 'place': spoiled['place'] = case['place'] ^ 0x0101
        sw.fill(o.cpu.mem_write, spoiled, noise); o.cpu.mem_write(0x1972, bytes([case['player']])); flags['cf'] = case['map_cf']
        for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP): o.cpu.reg_write(r, 0)
        try: o.run(o.CODE + READ)
        except Exception: continue
        if reg(UC_X86_REG_EIP) != o.STOP: continue
        out = (struct.pack('<IIIIII', *[reg(r) for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI)]) + struct.pack('<I', reg(UC_X86_REG_EFLAGS) & 0x41)
               + bytes(o.cpu.mem_read(0, vt.DS_CLEAR)) + bytes(o.cpu.mem_read(0x9000, 0x100)) + bytes(o.cpu.mem_read(sw.HEADER, 0xf9d)) + bytes(o.cpu.mem_read(sw.FOG, 0x100)) + bytes(o.cpu.mem_read(sw.POOL, 0x400))
               + bytes(o.cpu.mem_read(sw.PARTICIPANTS, 0x1a35)) + b''.join(log))
        case['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]; digest.update(out); kept.append(case)
    return {'format_version': 1, 'source_sha256': {k: report['source_sha256'][k] for k in ['NORWIND.EXE']}, 'cases': kept, 'results': {'state': {'case_count': len(kept), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
