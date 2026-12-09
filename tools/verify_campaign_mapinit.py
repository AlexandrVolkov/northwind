#!/usr/bin/env python3
"""Verify the load of the campaign map window (LE:1 0x1A24E..0x1A3E2, docs/campaign-map.md) with Unicorn: the real code with the services stubbed and their registers recorded: 1C399 (the name
of the picture), 14ADE (memory block: ZF = failure), 1A71F (the window record: CF = failure), F8E1 (the record 0x99 opens: CF = failure), F995 (a read: fills memory from a generator), F967 (close)
and 1A3E3 (the drawing of one square of the 3x3 grid). The outputs are the globals, the window record, the block and the log."""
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

ENTRY = 0x1a24e; BLOCK = 0x400000; WINDOW = 0x4ff000


class MapInitOracle(CombatOracle):
    RANGES = {'mapinit': ([(0x1a24e, 0x1a3e3)], [])}

    def run(self, address):
        self.cpu.mem_write(self.STACK + 0xf00, struct.pack('<I', self.STOP))
        self.cpu.reg_write(UC_X86_REG_ESP, self.STACK + 0xf00); self.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
        self.cpu.emu_start(address, self.STOP, count=20000000)


def gen(seed, count):
    x = seed & 0xffffffff; out = bytearray()
    for _ in range(count):
        x = (x * 1103515245 + 12345) & 0xffffffff; out.append((x >> 16) & 255)
    return bytes(out), x


def cases():
    rng = random.Random(0x1a24e); out = []
    for _ in range(300):
        cols = rng.choice([1, 2, 3, 4, 6, 8, rng.randrange(0, 16)]); rows = rng.choice([1, 2, 3, 4, rng.randrange(0, 16)])
        if cols * rows > 440: rows = 1
        out.append({'cols': cols, 'rows': rows, 'player': rng.randrange(0, 12), 'seed': rng.randrange(1 << 30),
                    'alloc_fail': rng.random() < 0.12, 'window_fail': rng.random() < 0.12, 'open_fail': rng.random() < 0.12, 'shr': [rng.randrange(1 << 32), rng.randrange(1 << 32)]})
    return out


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = MapInitOracle(code, report['fs_assignments'], constants)
    log = []; state = {}
    reg = lambda r: o.cpu.reg_read(r)
    def flags(**kw):
        f = reg(UC_X86_REG_EFLAGS)
        for name, on in kw.items():
            bit = 0x40 if name == 'zf' else 1
            f = (f | bit) if on else (f & ~bit)
        o.cpu.reg_write(UC_X86_REG_EFLAGS, f)
    def prepare():
        log.append(b'P' + struct.pack('<I', reg(UC_X86_REG_EAX))); o.ret()
    def alloc():
        log.append(b'A' + struct.pack('<I', reg(UC_X86_REG_ECX)))
        if state['alloc_fail']: flags(zf=True); o.ret()
        else: flags(zf=False); o.ret(eax=BLOCK)
    def window():
        log.append(b'W')
        if state['window_fail']: flags(cf=True); o.ret()
        else: flags(cf=False); o.ret(eax=WINDOW)
    def opener():
        log.append(b'O' + struct.pack('<I', reg(UC_X86_REG_EDX))); flags(cf=state['open_fail']); o.ret()
    def reader():
        n, at = reg(UC_X86_REG_ECX), reg(UC_X86_REG_EDX)
        log.append(b'R' + struct.pack('<II', n, at))
        data, state['x'] = gen(state['x'], n); o.cpu.mem_write(at, data); o.ret()
    def closer(): log.append(b'C'); o.ret()
    def square():
        log.append(b'Q' + struct.pack('<IIII', reg(UC_X86_REG_EAX), reg(UC_X86_REG_ECX) & 0xffff, struct.unpack('<I', bytes(o.cpu.mem_read(0x1f31, 4)))[0], struct.unpack('<I', bytes(o.cpu.mem_read(0x1f35, 4)))[0])); o.ret()
    o.stubs = {0x1c399: prepare, 0x14ade: alloc, 0x1a71f: window, 0xf8e1: opener, 0xf995: reader, 0xf967: closer, 0x1a3e3: square}
    digest = hashlib.sha256(); all_cases = cases()
    for case in all_cases:
        log.clear(); state.update(case); state['x'] = case['seed']; o.prepare(32, 32); o.mode = 'mapinit'
        o.cpu.mem_write(0, bytes(0x10000)); o.cpu.mem_write(BLOCK, bytes(0x100000))
        rnd = lambda seed, n: gen(seed, n)[0]
        o.cpu.mem_write(0x1ef0, rnd(case['seed'] + 1, 32)); o.cpu.mem_write(0x9fb2, rnd(case['seed'] + 2, 32))
        o.cpu.mem_write(0xafb0, rnd(case['seed'] + 3, 0x220)); o.cpu.mem_write(0xafbc, bytes([case['cols'], case['rows']])); o.cpu.mem_write(0xb1bc, bytes(8))
        o.cpu.mem_write(0x1972, bytes([case['player']])); o.cpu.mem_write(0xc9cd, rnd(case['seed'] + 4, 0x40)); o.cpu.mem_write(0x1f31, bytes(8))
        o.cpu.mem_write(BLOCK, rnd(case['seed'] + 5, 0x1000)); o.cpu.mem_write(WINDOW, rnd(case['seed'] + 6, 0x60))
        o.cpu.mem_write(WINDOW + 0x38, struct.pack('<II', *case['shr']))
        init = {}
        for i, r in enumerate((UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP)):
            init[r] = 0x11111111 * (1 + i); o.cpu.reg_write(r, init[r])
        o.run(o.CODE + ENTRY)
        size = (case['cols'] * case['rows']) * 0x841
        out = (struct.pack('<I', reg(UC_X86_REG_EFLAGS) & 1) + bytes(o.cpu.mem_read(0x9fb2, 32)) + bytes(o.cpu.mem_read(0xafb0, 0x230)) + bytes(o.cpu.mem_read(0x1f31, 8)) + bytes(o.cpu.mem_read(WINDOW, 0x60))
               + hashlib.sha256(bytes(o.cpu.mem_read(BLOCK, size))).digest() + b''.join(log))
        for r, v in init.items():
            if reg(r) != v: raise ValueError('the function does not keep its registers')
        if os.environ.get('DEBUG_CASE') == str(all_cases.index(case)): print('PYTHON', out.hex())
        digest.update(out); case['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]
    return {'format_version': 1, 'source_sha256': {k: report['source_sha256'][k] for k in ['NORWIND.EXE']}, 'cases': all_cases, 'results': {'mapinit': {'case_count': len(all_cases), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
