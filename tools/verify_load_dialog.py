#!/usr/bin/env python3
"""Verify the dialog that finds a record to load (LE:1 0x12E57..0x12FDB) with Unicorn: the real code with all the services stubbed and recorded: 12E20 (locks the code), 15501 (a message),
12FDC / 1310C / 131D0 (three ways to get the record: CF = failure, EAX = the record), 1346C (loads it: CF = failure), 13849, 15450, 14AA7 (cleanups), 13AFA (a number into a field) and the three
handlers of the table at DS:6A3D that 12FC2 calls by the byte [record+0x30]. Outputs: the globals [69E4..69E8], [9090..90C8], CF and the log; the registers are kept (checked)."""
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

ENTRY = 0x12e57; PAGE = 0x400000; HANDLERS = (0x1000, 0x1010, 0x1020)


class DialogOracle(CombatOracle):
    RANGES = {'dialog': ([(0x12e57, 0x12fdc)], [])}


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = DialogOracle(code, report['fs_assignments'], constants)
    reg = lambda r: o.cpu.reg_read(r)
    log = []; state = {}
    def flags(cf):
        f = reg(UC_X86_REG_EFLAGS); o.cpu.reg_write(UC_X86_REG_EFLAGS, (f | 1) if cf else (f & ~1))
    def plain(tag):
        def run(): log.append(tag); o.ret()
        return run
    def message():
        log.append(b'M' + struct.pack('<I', reg(UC_X86_REG_EAX))); o.ret()
    def stage(k):
        def run():
            log.append(b'S' + bytes([k])); cf = state['cf'][k]; flags(cf)
            o.ret(eax=state['junk'][k] if cf else PAGE)
        return run
    def finish():
        log.append(b'F' + struct.pack('<I', reg(UC_X86_REG_EAX))); flags(state['cf'][3]); o.ret()
    def field():
        log.append(b'N' + struct.pack('<III', reg(UC_X86_REG_EAX), reg(UC_X86_REG_ESI), reg(UC_X86_REG_EBX) & 0xffff)); o.ret()
    def handler(k):
        def run(): log.append(b'H' + bytes([k])); o.ret()
        return run
    o.stubs = {0x12e20: plain(b'L'), 0x15501: message, 0x12fdc: stage(0), 0x1310c: stage(1), 0x131d0: stage(2), 0x1346c: finish, 0x13849: plain(b'X'), 0x15450: plain(b'C'), 0x14aa7: plain(b'R'), 0x13afa: field}
    for k, h in enumerate(HANDLERS): o.stubs[h] = handler(k)
    rng = random.Random(0x12e57); done = []; digest = hashlib.sha256()
    for n in range(300):
        c = {'on': rng.random() < 0.75, 'cf': [rng.random() < 0.4 for _ in range(4)], 'junk': [rng.randrange(1 << 32) for _ in range(3)], 'page': [rng.randrange(256) for _ in range(0x40)], 'kind': rng.choice([0, 1, 2, 2, 3, 200]),
             'globals': [rng.randrange(256) for _ in range(0x30)], 'cf4': rng.random() < 0.4}
        c['page'][0x30 - 0x18 + 0x18 - 0x18] = c['page'][0x30 - 0x18]  # no-op, keeps the record byte at +0x30 below
        state.update(c); log.clear(); o.prepare(32, 32); o.mode = 'dialog'
        o.cpu.mem_write(0, bytes(0x10000)); o.cpu.mem_write(PAGE, bytes(0x100))
        page = bytearray(c['page']) + bytes(0x30); page[0x30] = c['kind']
        o.cpu.mem_write(PAGE, bytes(page[:0x40])); o.cpu.mem_write(PAGE + 0x30, bytes([c['kind']]))
        o.cpu.mem_write(0x9090, bytes(c['globals'])); o.cpu.mem_write(0x9091, bytes([1 if c['on'] else 0]))
        o.cpu.mem_write(0x6a3d, b''.join(struct.pack('<I', o.CODE + h) for h in HANDLERS))
        init = {}
        for i, r in enumerate((UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP)):
            init[r] = 0x11111111 * (1 + i); o.cpu.reg_write(r, init[r])
        o.run(o.CODE + ENTRY)
        for r, v in init.items():
            if reg(r) != v: raise ValueError('registers not kept')
        out = struct.pack('<I', reg(UC_X86_REG_EFLAGS) & 1) + bytes(o.cpu.mem_read(0x69e4, 8)) + bytes(o.cpu.mem_read(0x9090, 0x40)) + b''.join(log)
        if os.environ.get('DEBUG_CASE') == str(n): print('PYTHON', out.hex())
        digest.update(out); c['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]; done.append(c)
    return {'format_version': 1, 'source_sha256': {k: report['source_sha256'][k] for k in ['NORWIND.EXE']}, 'code_base': o.CODE, 'cases': done, 'results': {'dialog': {'case_count': len(done), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
