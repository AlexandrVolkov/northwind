#!/usr/bin/env python3
"""Verify the push-apart of the flags of the campaign map (LE:1 0x1A7AC..0x1A83D, docs/campaign-map.md) with Unicorn: the real code with the real 1A83E (the flag near a point) and C331 (the larger
coordinate distance). The list at [B1BC] is a count byte followed by records of 0x58 bytes (x at +0, y at +4, the handler at +0x14); ESI is the record the flag is pushed away from. Cases that do not
settle within the step limit are dropped (the loop repeats while a flag moved). Outputs: the list, the registers (kept, checked)."""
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

ENTRY = 0x1a7ac; LIST = 0x400000; WIN = 0x410000; HANDLER = 0x1a8d1


class FitOracle(CombatOracle):
    RANGES = {'fit': ([(0x1a7ac, 0x1a88d), (0xc331, 0xc344)], [])}

    def run(self, address):
        self.cpu.mem_write(self.STACK + 0xf00, struct.pack('<I', self.STOP))
        self.cpu.reg_write(UC_X86_REG_ESP, self.STACK + 0xf00); self.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
        self.cpu.emu_start(address, self.STOP, count=60000)


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = FitOracle(code, report['fs_assignments'], constants)
    reg = lambda r: o.cpu.reg_read(r)
    digest = hashlib.sha256(); done = []
    rng = random.Random(0x1a7ac)
    while len(done) < 300:
        n = rng.choice([0, 1, 2, 3, 5, 8, 12, rng.randrange(0, 30)]); span = rng.choice([20, 40, 80, 200])
        c = {'recs': [{'x': rng.randrange(0, span), 'y': rng.randrange(0, span), 'h': rng.choice([HANDLER, HANDLER, 0x1a901, rng.randrange(1 << 20)])} for _ in range(n)], 'wx': rng.randrange(0, span), 'wy': rng.randrange(0, span)}
        o.prepare(32, 32); o.mode = 'fit'
        o.cpu.mem_write(0, bytes(0x10000)); o.cpu.mem_write(LIST, bytes(0x10000)); o.cpu.mem_write(WIN, bytes(0x100))
        o.cpu.mem_write(LIST, bytes([len(c['recs'])]) + b''.join(struct.pack('<II', r['x'], r['y']) + bytes(0x0c) + struct.pack('<I', r['h']) + bytes(0x58 - 0x18) for r in c['recs']))
        o.cpu.mem_write(WIN, struct.pack('<II', c['wx'], c['wy'])); o.cpu.mem_write(0xb1bc, struct.pack('<I', LIST))
        init = {}
        for i, r in enumerate((UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EDI, UC_X86_REG_EBP)):
            init[r] = 0x11111111 * (1 + i); o.cpu.reg_write(r, init[r])
        o.cpu.reg_write(UC_X86_REG_ESI, WIN)
        try: o.run(o.CODE + ENTRY)
        except Exception: continue
        if reg(UC_X86_REG_EIP) != o.STOP: continue
        for r, v in init.items():
            if reg(r) != v: raise ValueError('registers not kept')
        if reg(UC_X86_REG_ESI) != WIN: raise ValueError('esi not kept')
        out = bytes(o.cpu.mem_read(LIST, 1 + 0x58 * len(c['recs'])))
        digest.update(out); c['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]; done.append(c)
    return {'format_version': 1, 'source_sha256': {k: report['source_sha256'][k] for k in ['NORWIND.EXE']}, 'cases': done, 'results': {'flagfit': {'case_count': len(done), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
