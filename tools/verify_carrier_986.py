#!/usr/bin/env python3
"""Verify the carrier state 0 of ARMY__02.WRK (986..9B2: a hit +17 bit 0 goes to 9B2, with the cargo +31 and +2E = 0 the order +14 = (+14 & 7) | 60h, ZF = (BL == 40h)) with Unicorn.
The code is run from 986 up to its return (9A5) or to the jump target 9B2 (hit); the reference records the way, +14 and ZF."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import *
from analyze_executable import analyze
from verify_combat import CombatOracle
from forestry_source import source_constants


class CarrierOracle(CombatOracle):
    RANGES = {'unit': ([(0x9e41, 0x9e69)], [(0, 0x4000)])}


def cases():
    rng = random.Random(0x986)
    out = []
    for _ in range(600):
        out.append({'f14': rng.choice([0, 1, 7, 0x58, 0x60, 0x61, 0xff, rng.randrange(256)]), 'f17': rng.choice([0, 1, 0x100, 0x101, 0x8000, rng.randrange(1 << 16)]),
                    'f31': rng.choice([0, 0, 1, 3, rng.randrange(256)]), 'f2e': rng.choice([0, 0, 1, 0xff, rng.randrange(256)]), 'bl': rng.choice([0x40, 0x40, 0, 0x41, rng.randrange(256)])})
    return out


def return_cases(seed):
    rng = random.Random(seed)
    return [{'f0': rng.randrange(256), 'f0e': rng.randrange(256), 'f14': rng.randrange(256), 'f15': rng.randrange(256), 'f25': rng.randrange(256), 'f31': rng.choice([0, 0, 1, 3, rng.randrange(256)]),
             'x': rng.randrange(1 << 32), 'y': rng.randrange(1 << 32)} for _ in range(300)]


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = CarrierOracle(code, report['fs_assignments'], constants)
    wrk = (game / 'ARMY__02.WRK').read_bytes()
    digest = hashlib.sha256(); all_cases = cases()
    for c in all_cases:
        o.prepare(32, 32); o.mode = 'unit'
        o.cpu.mem_write(o.WRK, wrk); o.cpu.ctl_flush_tb()
        r = bytearray(0x50); r[0x14] = c['f14']; struct.pack_into('<H', r, 0x17, c['f17']); r[0x31] = c['f31']; r[0x2e] = c['f2e']
        o.cpu.mem_write(o.POOL + 0x800, bytes(r))
        o.cpu.reg_write(UC_X86_REG_ESI, o.POOL + 0x800); o.cpu.reg_write(UC_X86_REG_EBX, c['bl']); o.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
        o.cpu.mem_write(o.STACK + 0xf00, struct.pack('<I', o.STOP)); o.cpu.reg_write(UC_X86_REG_ESP, o.STACK + 0xf00)
        reached = []
        h = o.cpu.hook_add(UC_HOOK_CODE, lambda uc, a, sz, ud: (reached.append(a), uc.emu_stop()) if a == o.WRK + 0x9b2 else None)
        o.cpu.emu_start(o.WRK + 0x986, o.STOP, count=100)
        o.cpu.hook_del(h); hit = bool(reached)
        out = struct.pack('<BBB', 1 if hit else 0, bytes(o.cpu.mem_read(o.POOL + 0x814, 1))[0], 0 if hit else o.zf())
        digest.update(out); c['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]
    # the return to the worker 9B2: 7F5 (the worker init) and FS:19 (the effect) are recorded stubs
    slots = {x['fs_slot']: x['target_offset'] for x in report['fs_assignments']}
    log = []; rdigest = hashlib.sha256(); rcases = return_cases(0x9b2); odigest = hashlib.sha256(); ocases = return_cases(0xa9b)
    def reg(r): return o.cpu.reg_read(r)
    def effect():
        log.append(b'E' + struct.pack('<BBBII', reg(UC_X86_REG_EAX) & 255, reg(UC_X86_REG_EBX) & 255, (reg(UC_X86_REG_EBX) >> 8) & 255, reg(UC_X86_REG_ECX), reg(UC_X86_REG_EDX))); o.ret()
    o.stubs = {slots[0x19]: effect}
    def run_return(entry, c):
        log.clear(); o.prepare(32, 32); o.mode = 'unit'
        o.cpu.mem_write(o.WRK, wrk); o.cpu.ctl_flush_tb()
        r = bytearray(0x50); r[0] = c['f0']; r[0x0e] = c['f0e']; r[0x14] = c['f14']; r[0x15] = c['f15']; r[0x25] = c['f25']; r[0x31] = c['f31']; struct.pack_into('<II', r, 4, c['x'], c['y'])
        o.cpu.mem_write(o.POOL + 0x800, bytes(r))
        def init(uc, address, size, user):
            if address == o.WRK + 0x7f5:
                log.append(b'I' + struct.pack('<BBBB', reg(UC_X86_REG_EBX) & 255, (reg(UC_X86_REG_EAX) >> 8) & 255, bytes(uc.mem_read(o.POOL + 0x80e, 1))[0], reg(UC_X86_REG_EDI) == o.POOL + 0x800)); o.ret()
        h = o.cpu.hook_add(UC_HOOK_CODE, init)
        o.cpu.reg_write(UC_X86_REG_ESI, o.POOL + 0x800); o.cpu.reg_write(UC_X86_REG_EAX, 0x1234); o.cpu.reg_write(UC_X86_REG_EBX, 0x40); o.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
        o.cpu.mem_write(o.STACK + 0xf00, struct.pack('<I', o.STOP)); o.cpu.reg_write(UC_X86_REG_ESP, o.STACK + 0xf00)
        o.cpu.emu_start(o.WRK + entry, o.STOP, count=200); o.cpu.hook_del(h)
        out = b''.join(log) + bytes(o.cpu.mem_read(o.POOL + 0x800, 0x50)) + struct.pack('<BB', reg(UC_X86_REG_EAX) & 255, o.zf())
        c['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]
        return out
    for c in rcases: rdigest.update(run_return(0x9b2, c))
    for c in ocases: odigest.update(run_return(0xa9b, c))
    o.stubs = {}
    # the inline tables of the unit steps (after the call of FS:E1): the entry is the offset from the table start; the target is an own script, the empty handler (XOR AL, AL; RET) or a jump to a service
    sl = {x['fs_slot']: x['target_offset'] for x in report['fs_assignments']}
    def table(base):
        out = []
        for k in range(6):
            t = base + struct.unpack_from('<i', wrk, base + 4 * k)[0]; seg = wrk[t:t + 6]
            if seg[:3] == bytes.fromhex('32c0c3'): out.append(['empty', 0])
            elif seg[:4] == bytes.fromhex('6467ff26'): out.append(['fs', sl[seg[4] | seg[5] << 8]])
            else: out.append(['own', t])
        return out
    tables = {'timber_carrier_965': table(0x965), 'ore_carrier_a54': table(0xa54), 'worker_88f': table(0x88f)}
    return {'format_version': 1, 'tables': tables, 'source_sha256': {'NORWIND.EXE': report['source_sha256']['NORWIND.EXE'], 'ARMY__02.WRK': hashlib.sha256(wrk).hexdigest()}, 'cases': all_cases,
            'return_cases': rcases, 'ore_return_cases': ocases, 'results': {'unit': {'case_count': len(all_cases), 'sha256': digest.hexdigest()}, 'return': {'case_count': len(rcases), 'sha256': rdigest.hexdigest()}, 'ore_return': {'case_count': len(ocases), 'sha256': odigest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
