#!/usr/bin/env python3
"""Verify the state 0 and the return to the worker of the horde's carriers (ARMY__01.WRK: BD1 timber / C9E ore — a hit +17 bit 0 goes to BE9 / CB0, otherwise ZF = (BL == 40h) and the record is kept;
BE9 / CB0 — +0E = 0Fh, the worker init A77 (AH = 0, BL = +25), a cargo +31 dropped with the effect FS:19 (1Bh / 1Ch), AL = 0) with Unicorn, and the inline handler tables of A77, B4F and C1C."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *
from analyze_executable import analyze
from verify_carrier_986 import CarrierOracle
from forestry_source import source_constants


def zero_cases(seed):
    rng = random.Random(seed)
    return [{'f14': rng.choice([0, 1, 7, 0x58, 0x60, 0x61, 0xff, rng.randrange(256)]), 'f17': rng.choice([0, 1, 0x100, 0x101, 0x8000, rng.randrange(1 << 16)]),
             'f31': rng.choice([0, 0, 1, 3, rng.randrange(256)]), 'f2e': rng.choice([0, 0, 1, 0xff, rng.randrange(256)]), 'bl': rng.choice([0x40, 0x40, 0, 0x41, rng.randrange(256)])} for _ in range(400)]


def return_cases(seed):
    rng = random.Random(seed)
    return [{'f0': rng.randrange(256), 'f0e': rng.randrange(256), 'f14': rng.randrange(256), 'f15': rng.randrange(256), 'f25': rng.randrange(256), 'f31': rng.choice([0, 0, 1, 3, rng.randrange(256)]),
             'x': rng.randrange(1 << 32), 'y': rng.randrange(1 << 32)} for _ in range(300)]


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = CarrierOracle(code, report['fs_assignments'], constants)
    wrk = (game / 'ARMY__01.WRK').read_bytes()
    slots = {x['fs_slot']: x['target_offset'] for x in report['fs_assignments']}
    results = {}; out_cases = []

    def run_zero(entry, hit_target, c):
        o.prepare(32, 32); o.mode = 'unit'
        o.cpu.mem_write(o.WRK, wrk); o.cpu.ctl_flush_tb()
        r = bytearray(0x50); r[0x14] = c['f14']; struct.pack_into('<H', r, 0x17, c['f17']); r[0x31] = c['f31']; r[0x2e] = c['f2e']
        o.cpu.mem_write(o.POOL + 0x800, bytes(r))
        o.cpu.reg_write(UC_X86_REG_ESI, o.POOL + 0x800); o.cpu.reg_write(UC_X86_REG_EBX, c['bl']); o.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
        o.cpu.mem_write(o.STACK + 0xf00, struct.pack('<I', o.STOP)); o.cpu.reg_write(UC_X86_REG_ESP, o.STACK + 0xf00)
        reached = []
        h = o.cpu.hook_add(UC_HOOK_CODE, lambda uc, a, sz, ud: (reached.append(a), uc.emu_stop()) if a == o.WRK + hit_target else None)
        o.cpu.emu_start(o.WRK + entry, o.STOP, count=100)
        o.cpu.hook_del(h); hit = bool(reached)
        return struct.pack('<BBB', 1 if hit else 0, bytes(o.cpu.mem_read(o.POOL + 0x814, 1))[0], 0 if hit else o.zf()) + bytes(o.cpu.mem_read(o.POOL + 0x800, 0x50))

    log = []
    def reg(r): return o.cpu.reg_read(r)
    def effect():
        log.append(b'E' + struct.pack('<BBBII', reg(UC_X86_REG_EAX) & 255, reg(UC_X86_REG_EBX) & 255, (reg(UC_X86_REG_EBX) >> 8) & 255, reg(UC_X86_REG_ECX), reg(UC_X86_REG_EDX))); o.ret()

    def run_return(entry, c):
        log.clear(); o.prepare(32, 32); o.mode = 'unit'; o.stubs = {slots[0x19]: effect}
        o.cpu.mem_write(o.WRK, wrk); o.cpu.ctl_flush_tb()
        r = bytearray(0x50); r[0] = c['f0']; r[0x0e] = c['f0e']; r[0x14] = c['f14']; r[0x15] = c['f15']; r[0x25] = c['f25']; r[0x31] = c['f31']; struct.pack_into('<II', r, 4, c['x'], c['y'])
        o.cpu.mem_write(o.POOL + 0x800, bytes(r))
        def init(uc, address, size, user):
            if address == o.WRK + 0xa77:
                log.append(b'I' + struct.pack('<BBBB', reg(UC_X86_REG_EBX) & 255, (reg(UC_X86_REG_EAX) >> 8) & 255, bytes(uc.mem_read(o.POOL + 0x80e, 1))[0], reg(UC_X86_REG_EDI) == o.POOL + 0x800)); o.ret()
        h = o.cpu.hook_add(UC_HOOK_CODE, init)
        o.cpu.reg_write(UC_X86_REG_ESI, o.POOL + 0x800); o.cpu.reg_write(UC_X86_REG_EAX, 0x1234); o.cpu.reg_write(UC_X86_REG_EBX, 0x40); o.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
        o.cpu.mem_write(o.STACK + 0xf00, struct.pack('<I', o.STOP)); o.cpu.reg_write(UC_X86_REG_ESP, o.STACK + 0xf00)
        o.cpu.emu_start(o.WRK + entry, o.STOP, count=200); o.cpu.hook_del(h); o.stubs = {}
        return b''.join(log) + bytes(o.cpu.mem_read(o.POOL + 0x800, 0x50)) + struct.pack('<BB', reg(UC_X86_REG_EAX) & 255, o.zf())

    for name, entry, target, seed in (('timber_zero', 0xbd1, 0xbe9, 0xbd1), ('ore_zero', 0xc9e, 0xcb0, 0xc9e)):
        cases = zero_cases(seed); digest = hashlib.sha256()
        for c in cases:
            out = run_zero(entry, target, c); digest.update(out); c['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]; c['kind'] = name
        out_cases += cases; results[name] = {'case_count': len(cases), 'sha256': digest.hexdigest()}
    for name, entry in (('timber_return', 0xbe9), ('ore_return', 0xcb0)):
        cases = return_cases(entry); digest = hashlib.sha256()
        for c in cases:
            out = run_return(entry, c); digest.update(out); c['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]; c['kind'] = name
        out_cases += cases; results[name] = {'case_count': len(cases), 'sha256': digest.hexdigest()}

    def table(base):
        out = []
        for k in range(6):
            t = base + struct.unpack_from('<i', wrk, base + 4 * k)[0]; seg = wrk[t:t + 6]
            if seg[:3] == bytes.fromhex('32c0c3'): out.append(['empty', 0])
            elif seg[:4] == bytes.fromhex('6467ff26'): out.append(['fs', slots[seg[4] | seg[5] << 8]])
            else: out.append(['own', t])
        return out
    tables = {'worker_ae6': table(0xae6), 'timber_carrier_bb0': table(0xbb0), 'ore_carrier_c7d': table(0xc7d)}
    return {'format_version': 1, 'tables': tables, 'source_sha256': {'NORWIND.EXE': report['source_sha256']['NORWIND.EXE'], 'ARMY__01.WRK': hashlib.sha256(wrk).hexdigest()},
            'cases': out_cases, 'results': results}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
