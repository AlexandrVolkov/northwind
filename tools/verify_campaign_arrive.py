#!/usr/bin/env python3
"""Verify the arrival of the objects on the map of destination (LE:1 0x10802..0x10B74, docs/campaign-transition.md) with Unicorn: the real code with the real save container (F8E1..FA88),
the template lookups 6885/68A0 and the random bytes 9E41/9E55. Stubbed with their registers recorded: A758 (new object: ZF and EDI from the case), AC63 (can the object stand here: ZF from the case)
and 43B0 (occupancy). The DOS files are emulated like in tools/verify_campaign_transfer.py."""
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
import verify_campaign_transfer as vt

ENTRY = 0x10802
OBJECT, TEMPLATES, BUFFER, DEST, NEW = vt.OBJECT, vt.TEMPLATES, vt.BUFFER, 0x430000, 0x440000


class ArriveOracle(vt.SendOracle):
    RANGES = {'arrive': ([(0x10802, 0x10b75), (0xf8e1, 0xfab4), (0x6885, 0x68c0), (0x9e41, 0x9e6a)], [])}
    def run(self, address):
        self.stopped = False
        self.cpu.mem_write(self.STACK + 0xf00, struct.pack('<I', self.STOP))
        self.cpu.reg_write(UC_X86_REG_ESP, self.STACK + 0xf00); self.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
        self.cpu.emu_start(address, self.STOP, count=300000)


def make_case(rng):
    n = rng.randrange(1, 5); armies = rng.randrange(1, 4); cur = rng.randrange(0, 8)
    size = rng.choice([0x46, 0x48, 0x50, 0x60, 0x80])
    case = {'px': rng.randrange(0, 6), 'py': rng.randrange(0, 6), 'owners': n, 'armies': armies, 'current': cur, 'size': size,
            'bx': rng.choice([0x1000, 0x1800, 0x400, 0x2000]), 'by': rng.choice([0x1000, 0x1800, 0x400, 0x2000]), 'seed': rng.randrange(1 << 30),
            'zf_probe': [rng.random() < 0.35 for _ in range(8)], 'zf_alloc': [rng.random() < 0.85 for _ in range(8)],
            'prev': rng.choice([0, 1, 1]), 'ppx': rng.randrange(0, 6), 'ppy': rng.randrange(0, 6), 'k1': rng.choice([0, 0, 1]), 'k2': rng.choice([0, 0, 1]),
            'pw': rng.randrange(2, 5), 'ph': rng.randrange(2, 5), 'plen': rng.choice([0x40, 0x100, 0x300, 0x2000]), 'ptable': rng.randrange(0, 0x100)}
    # the record (place, 0x22)
    header = bytearray(0xf50)
    prec = 0xf5 * cur
    prev_word = (case['ppx'] | (case['ppy'] << 8)) | 0xffff0000 if case['prev'] else rng.choice([0, 0x1234])
    struct.pack_into('<I', header, prec + 1, prev_word)
    for off in (0x18, 0x1c, 0x20): struct.pack_into('<I', header, prec + off, rng.randrange(0, 1 << 20))
    for i in range(0x14): header[prec + 0xcd + i] = rng.choice([0, 0, 5, 9, 200])
    counters = [0] * 16; segments = []
    for k in range(n + 1):
        count = 0; data = bytearray()
        if rng.random() < 0.75:
            for _ in range(rng.randrange(1, 4)):
                o = bytearray(rng.randrange(256) for _ in range(size))
                o[0] = rng.randrange(0, armies); o[3] = rng.randrange(0, 8); o[0xe] = rng.randrange(0, 4)
                struct.pack_into('<I', o, 4, rng.choice([rng.randrange(0, 0x2400), 0x3000])); struct.pack_into('<I', o, 8, rng.choice([rng.randrange(0, 0x2400), 0x2fff]))
                data += o
        counters[k] = len(data); segments.append(bytes(0x2000 - len(data)) + bytes(data))
    cb = bytearray(0x40)
    for i, c in enumerate(counters): struct.pack_into('<I', cb, 4 * i, c)
    items = vt.rle(header) + [bytes(cb).hex()]
    for seg in segments: items += vt.rle(seg)
    records = [[0x22, items]]
    if rng.random() < 0.1: records = []
    if case['prev']:
        ph = bytearray(0xf9d); ph[0x22], ph[0x23], ph[0x2c], ph[0x2e] = case['pw'], case['ph'], case['k1'], case['k2']
        offset = case['pw'] * case['ph'] * 17 + (case['k1'] << 16) + case['k1'] * 0x2000 + 0x8f9d + case['k2'] * 0x1a35
        tail = bytes(rng.randrange(256) for _ in range(0x100))
        pitems = vt.rle(ph) + [max(0, offset - 0xf9d), tail.hex()] if rng.random() < 0.8 else vt.rle(ph) + [tail.hex()]
        records.append([0x11, pitems])
    case['records'] = records; case['file'] = None if rng.random() < 0.05 else True
    return case


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = ArriveOracle(code, report['fs_assignments'], constants)
    state = {'files': {}, 'open': {}, 'pos': {}}; log = []
    reg = lambda r: o.cpu.reg_read(r)
    dos = vt.make_dos(o, state, log)
    from unicorn import UC_HOOK_INTR
    o.cpu.hook_add(UC_HOOK_INTR, dos)
    counter = {'probe': 0, 'alloc': 0}; current = {}
    def setzf(zf): o.cpu.reg_write(UC_X86_REG_EFLAGS, (reg(UC_X86_REG_EFLAGS) & ~0x40) | (0x40 if zf else 0))
    def alloc():
        i = counter['alloc']; counter['alloc'] += 1
        zf = current['zf_alloc'][i % 8]
        log.append(b'SA' + struct.pack('<II', reg(UC_X86_REG_EAX), reg(UC_X86_REG_EBX)))
        if zf: o.cpu.reg_write(UC_X86_REG_EDI, NEW + 0x100 * (i % 16))
        setzf(zf); o.ret()
    def probe():
        i = counter['probe']; counter['probe'] += 1
        log.append(b'SP' + struct.pack('<IIII', reg(UC_X86_REG_EAX), reg(UC_X86_REG_EBX), reg(UC_X86_REG_ECX), reg(UC_X86_REG_EDX)))
        setzf(current['zf_probe'][i % 8]); o.ret()
    o.stubs = {0xa758: alloc, 0xac63: probe,
               0x43b0: lambda: (log.append(b'S4' + struct.pack('<II', reg(UC_X86_REG_ESI), reg(UC_X86_REG_EAX))), o.ret())}
    digest = hashlib.sha256(); kept = []
    rng = random.Random(0x10802)
    for _ in range(500):
        case = make_case(rng); current.update(case); counter['probe'] = counter['alloc'] = 0
        o.prepare(32, 32); o.mode = 'arrive'; log.clear()
        o.cpu.mem_write(0, bytes(vt.DS_CLEAR)); o.cpu.mem_write(0x400000, bytes(0x100000))
        files = {}
        if case['file']:
            recs = []
            for kind, items in case['records']:
                key = (case['ppy'] << 24 | case['ppx'] << 16 | kind) if kind == 0x11 else (case['py'] << 24 | case['px'] << 16 | kind)
                recs.append((key, items))
            files['save'] = bytearray(vt.container(recs))
        files['obe'] = bytearray(0x400); files['size'] = bytearray(0)
        state['files'] = files; state['open'] = {}; state['pos'] = {}
        lcg = vt.Lcg(case['seed']); w = o.cpu.mem_write
        w(0x2b8, vt.SAVE_NAME)
        w(0x1cc7, bytes([case['px'], case['py']])); w(0x6c6, bytes([case['owners'], case['armies']])); w(0x1972, bytes([case['current']]))
        w(0x696, struct.pack('<I', BUFFER)); w(0x6aa, struct.pack('<I', 0x400000)); w(0x18e6, struct.pack('<II', case['bx'], case['by']))
        w(0x297e, bytes(lcg.byte() for _ in range(256))); w(0x19eb, bytes([lcg.byte(), lcg.byte()]))
        w(0x97a, bytes(lcg.byte() for _ in range(0xf5 * 8)))
        w(0x1c62, bytes(lcg.byte() for _ in range(12)))
        for army in range(3):
            base = 0x6ca + army * 0x56
            w(base + 4, struct.pack('<I', TEMPLATES + army * 0x400))
            w(base, struct.pack('<I', DEST + case['plen'])); w(base + 0x51, struct.pack('<I', DEST))
            for j in range(8): w(base + 0x15 + 4 * j, struct.pack('<I', DEST + (7 - j) * 0x100)) if base + 0x15 + 4 * j < base + 0x51 else None
        for army in range(3):
            for tmpl in range(4):
                t = bytearray(lcg.byte() for _ in range(0xab)); t[0] = case['size']
                flags = struct.unpack_from('<I', t, 0x40)[0]
                struct.pack_into('<I', t, 0x40, (flags | 0x40000) if lcg.byte() < 80 else flags & ~0x40000)
                w(TEMPLATES + army * 0x400 + tmpl * 0xab, bytes(t))
        for i in range(16): w(NEW + 0x100 * i + 0x10, struct.pack('<I', lcg.u32()))
        for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_EBP): o.cpu.reg_write(r, 0)
        try: o.run(o.CODE + ENTRY)
        except Exception: continue
        if reg(UC_X86_REG_EIP) != o.STOP: continue
        out = b''.join(struct.pack('<I', reg(r)) for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP)) + struct.pack('<I', reg(UC_X86_REG_EFLAGS) & 0x40)
        out += bytes(o.cpu.mem_read(0, vt.DS_CLEAR)) + bytes(o.cpu.mem_read(BUFFER, 0x6000)) + bytes(o.cpu.mem_read(DEST, 0x1000)) + bytes(o.cpu.mem_read(NEW, 0x1000)) + b''.join(log)
        out += b'F' + (bytes(files['save']) if 'save' in files else b'\xff')
        case['arrived'] = counter['alloc']; case['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]; digest.update(out); kept.append(case)
    return {'format_version': 1, 'source_sha256': {k: report['source_sha256'][k] for k in ['NORWIND.EXE']}, 'cases': kept,
            'results': {'arrive': {'case_count': len(kept), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
