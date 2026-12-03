#!/usr/bin/env python3
"""Verify the slot record 0x99 of the save file (LE:1 0xFEC6..0xFF39 write, 0xFF3A..0x10004 read, docs/campaign-slot.md) with Unicorn: the real code with the real save container (F8E1..FA88).
Stubbed with their registers recorded: FAB4 (the state record 0x11, whose first call is the snapshot 10CA0), 15501 (a message), 33C0 (the check of the tables: CF from the case) and 3321 (the
load of the place). The DOS files are emulated by name like in tools/verify_campaign_transfer.py. Every case writes the record (FEC6), then the memory is spoiled and read back (FF3A)."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
from unicorn import UC_HOOK_INTR
from unicorn.x86_const import *
from analyze_executable import analyze
from verify_combat import CombatOracle
from forestry_source import source_constants
import verify_campaign_transfer as vt

WRITE, READ = 0xfec6, 0xff3a
REGIONS = 0x420000


class SlotOracle(vt.SendOracle):
    RANGES = {'slot': ([(0xfec6, 0x10005), (0xf8e1, 0xfab4)], [])}


def make_case(rng, index):
    return {'seed': rng.randrange(1 << 30), 'count': rng.choice([0, 1, 2, 5, 12, 24, rng.randrange(0, 26)]), 'player': rng.randrange(0, 8),
            'message': rng.choice([-1 & 0xffffffff, 0, 7, rng.randrange(0, 1 << 32)]), 'before': rng.choice(['none', 'other', 'old', 'old']), 'read_cf': rng.random() < 0.15,
            'read_first': rng.random() < 0.12, 'flag': rng.randrange(0, 256), 'other': rng.choice([0x11, 0x22, 0x7001, 0x66]), 'old_size': rng.choice([0, 0x19, 0x219, 0x300, 0x6000, 0x1000])}


def cases():
    rng = random.Random(0xfec6)
    return [make_case(rng, i) for i in range(700)]


def fill(o, case, rng):
    w = o.cpu.mem_write
    w(0x2b8, vt.SAVE_NAME)
    w(0x1972, bytes([case['player']])); w(0x1cad, struct.pack('<I', case['message'])); w(0x1cb1, struct.pack('<I', rng.u32()))
    w(0x1cb5, bytes(rng.byte() for _ in range(16))); w(0x1cc5, bytes(rng.byte() for _ in range(0x200))); w(0x6c9, bytes([case['count']]))
    w(0x3e87, struct.pack('<I', REGIONS)); w(0x1f45, bytes(rng.byte() for _ in range(0x20))); w(0x1ca9, struct.pack('<I', rng.u32()))
    w(0x1cdf, bytes(rng.byte() for _ in range(0x16 * 8 + 2))); w(0x1f00, bytes([rng.byte(), rng.byte()])); w(0x908d, bytes([case['flag']]))
    w(REGIONS, bytes(rng.byte() for _ in range(0x841 * max(case['count'], 1))))


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = SlotOracle(code, report['fs_assignments'], constants)
    state = {'files': {}, 'open': {}, 'pos': {}}; log = []
    reg = lambda r: o.cpu.reg_read(r)
    o.cpu.hook_add(UC_HOOK_INTR, vt.make_dos(o, state, log))
    def stub(tag, **after):
        def run():
            log.append(tag + struct.pack('<IIIIII', *[reg(r) for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI)]))
            o.ret(**after)
        return run
    def check33c0():
        log.append(b'S33' + struct.pack('<I', reg(UC_X86_REG_EAX)))
        flags = reg(UC_X86_REG_EFLAGS); o.ret()
        o.cpu.reg_write(UC_X86_REG_EFLAGS, (flags & ~1) | (1 if state['cf'] else 0))
    o.stubs = {0xfab4: stub(b'SF'), 0x15501: stub(b'SM'), 0x3321: stub(b'S3'), 0x33c0: check33c0}
    digest = hashlib.sha256(); kept = []
    for case in cases():
        o.prepare(32, 32); o.mode = 'slot'; log.clear()
        o.cpu.mem_write(0, bytes(vt.DS_CLEAR)); o.cpu.mem_write(0x400000, bytes(0x100000)); o.cpu.mem_write(0x9000, bytes(0x100))
        rng = vt.Lcg(case['seed'])
        if case['before'] == 'none': files = {}
        else:
            records = [(case['other'], [4])]
            if case['before'] == 'old': records.insert(rng.byte() % 2, (0x99, [case['old_size']]))
            files = {'save': bytearray(vt.container(records))}
        state['files'] = files; state['open'] = {}; state['pos'] = {}; state['cf'] = False
        out = b''
        def stage(entry, cf):
            state['cf'] = cf
            for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP): o.cpu.reg_write(r, 0)
            o.run(o.CODE + entry)
            if reg(UC_X86_REG_EIP) != o.STOP: raise ValueError('no return')
            return (struct.pack('<IIIIIII', *[reg(r) for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI)], reg(UC_X86_REG_EFLAGS) & 0x41)
                    + bytes(o.cpu.mem_read(0, vt.DS_CLEAR)) + bytes(o.cpu.mem_read(0x9000, 0x100)) + bytes(o.cpu.mem_read(REGIONS, 0x841 * max(case['count'], 1))) + b''.join(log)
                    + b'F' + (bytes(files['save']) if 'save' in files else b'\xff'))
        try:
            fill(o, case, rng)
            if not case['read_first']: out += stage(WRITE, False)
            log.clear()
            o.cpu.mem_write(0, bytes(vt.DS_CLEAR)); o.cpu.mem_write(REGIONS, bytes(0x841 * 26)); fill(o, {**case, 'message': case['message'] ^ (0 if case['read_first'] else 0x5a5a5a5a)}, vt.Lcg(case['seed'] ^ 0x1234567))
            out += stage(READ, case['read_cf'])
        except Exception as e: continue
        case['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]; digest.update(out); kept.append(case)
    return {'format_version': 1, 'source_sha256': {k: report['source_sha256'][k] for k in ['NORWIND.EXE']}, 'cases': kept, 'results': {'slot': {'case_count': len(kept), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
