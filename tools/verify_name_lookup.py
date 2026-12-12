#!/usr/bin/env python3
"""Verify the search of a name in the pages of records (LE:1 0x19799..0x19810) with Unicorn: the real code, no stubs. [9FA1] is the first page and [9FA5] the number of pages; a page is 0x168 bytes
(8 of header, then 8 records of 0x16 bytes; a record that starts with FFh is empty); the name at ESI and the names in the records end with FFh; two letters match when they are equal or when
the table at DS:ACBC maps the one of the name onto the one of the record. Found: CF = 0, EAX = the number of the record in the page, ESI = the page; else CF = 1. The other registers are kept."""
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

ENTRY = 0x19799; PAGES = 0x400000; NAME = 0x410000; ALPHA = b'ABCabc'


class LookupOracle(CombatOracle):
    RANGES = {'lookup2': ([(0x19799, 0x19811)], [])}


def word(rng):
    return bytes(rng.choice(ALPHA) for _ in range(rng.choice([0, 1, 2, 3, 5, 8, 14, 20])))


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = LookupOracle(code, report['fs_assignments'], constants)
    reg = lambda r: o.cpu.reg_read(r)
    rng = random.Random(0x19799); done = []; digest = hashlib.sha256()
    xlat = bytes(((c ^ 0x20) if 65 <= c <= 90 or 97 <= c <= 122 else c) for c in range(256))
    for n in range(300):
        pages = rng.choice([0, 1, 1, 2, 3, 5]); recs = []; blob = bytearray(rng.randrange(256) for _ in range(0x168 * max(pages, 1)))
        names = []
        for p in range(pages):
            for r in range(8):
                at = p * 0x168 + 8 + r * 0x16
                if rng.random() < 0.3: blob[at] = 0xff; continue
                w = word(rng)[:20]; names.append(w); blob[at:at + len(w) + 1] = w + b'\xff'
        pick = rng.choice(names) if names and rng.random() < 0.6 else word(rng)
        query = bytes(c ^ 0x20 if rng.random() < 0.4 and 65 <= (c & 0xdf) <= 90 else c for c in pick)
        c = {'pages': pages, 'blob': blob.hex(), 'name': query.hex(), 'eax': rng.randrange(1 << 32), 'esi_junk': rng.randrange(1 << 20)}
        o.prepare(32, 32); o.mode = 'lookup2'
        o.cpu.mem_write(0, bytes(0x10000)); o.cpu.mem_write(PAGES, bytes(0x1000)); o.cpu.mem_write(NAME, bytes(0x100))
        o.cpu.mem_write(0xacbc, xlat); o.cpu.mem_write(PAGES, bytes(blob)); o.cpu.mem_write(NAME, query + b'\xff')
        o.cpu.mem_write(0x9fa1, struct.pack('<I', PAGES)); o.cpu.mem_write(0x9fa5, struct.pack('<I', pages))
        init = {}
        for i, r in enumerate((UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EDI, UC_X86_REG_EBP)):
            init[r] = 0x11111111 * (1 + i); o.cpu.reg_write(r, init[r])
        o.cpu.reg_write(UC_X86_REG_EAX, c['eax']); o.cpu.reg_write(UC_X86_REG_ESI, NAME)
        o.run(o.CODE + ENTRY)
        for r, v in init.items():
            if reg(r) != v: raise ValueError('registers not kept')
        out = struct.pack('<III', reg(UC_X86_REG_EFLAGS) & 1, reg(UC_X86_REG_EAX), reg(UC_X86_REG_ESI))
        if os.environ.get('DEBUG_CASE') == str(n): print('PYTHON', out.hex())
        digest.update(out); c['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]; done.append(c)
    return {'format_version': 1, 'source_sha256': {k: report['source_sha256'][k] for k in ['NORWIND.EXE']}, 'cases': done, 'results': {'lookup2': {'case_count': len(done), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
