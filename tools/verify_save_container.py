#!/usr/bin/env python3
"""Verify the save container of the original (LE:1 F8E1 find a record, F967 close, F995 read, F9B7 write, F9DA create, FA79 find or create, FA88 seek in the record) with Unicorn.
The DOS calls (int 21h: open 3Dh, create 3Ch, close 3Eh, read 3Fh, write 40h, seek 42h) are emulated over one in-memory file and recorded in the log."""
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

ENTRIES = {'find': 0xf8e1, 'close': 0xf967, 'read': 0xf995, 'write': 0xf9b7, 'create': 0xf9da, 'findorcreate': 0xfa79, 'seek': 0xfa88}
BUFFER = 0x6000
GLOBALS = (0x3cfc, 0x3d00, 0x3d04, 0x3d08, 0x3d0c, 0x3d10)


class SaveOracle(CombatOracle):
    RANGES = {'save': ([(0xf8e1, 0xfab4)], [])}

    def run(self, address):
        self.cpu.mem_write(self.STACK + 0xf00, struct.pack('<I', self.STOP))
        self.cpu.reg_write(UC_X86_REG_ESP, self.STACK + 0xf00); self.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
        self.cpu.emu_start(address, self.STOP, count=20000)


def container(rng):
    records = []
    for _ in range(rng.randrange(0, 4)):
        records.append((rng.choice([0x11, 0x99, 0x00030011, 0x00020099, 7]), bytes(rng.randrange(256) for _ in range(rng.randrange(0, 40)))))
    out = bytearray(struct.pack('<I', len(records)))
    for key, body in records:
        out += struct.pack('<II', len(body), key) + body
    return bytes(out), [k for k, _ in records]


def cases():
    rng = random.Random(0xf8e1)
    out = []
    for n in range(800):
        file, keys = container(rng) if rng.random() < 0.85 else (None, [])
        pool = keys + [0x11, 0x99, 0x00030011, 5]
        ops = []
        for _ in range(rng.randrange(1, 7)):
            kind = rng.choice(['find', 'find', 'read', 'read', 'write', 'create', 'findorcreate', 'seek', 'close'])
            if kind in ('find', 'create', 'findorcreate'): ops.append([kind, rng.choice(pool)])
            elif kind == 'read': ops.append([kind, rng.choice([0, 1, 3, 8, 16, 40, 100])])
            elif kind == 'write': ops.append([kind, bytes(rng.randrange(256) for _ in range(rng.choice([0, 1, 4, 9, 30]))).hex()])
            elif kind == 'seek': ops.append([kind, rng.choice([0, 1, 5, 20, 1000])])
            else: ops.append([kind, 0])
        out.append({'file': None if file is None else file.hex(), 'ops': ops, 'g': [rng.randrange(0, 64) for _ in GLOBALS], 'fill': rng.randrange(256)})
    return out


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = SaveOracle(code, report['fs_assignments'], constants)
    state = {'file': None, 'pos': 0}; log = []
    def reg(r): return o.cpu.reg_read(r)
    def set_cf(cf): o.cpu.reg_write(UC_X86_REG_EFLAGS, (reg(UC_X86_REG_EFLAGS) & ~1) | (1 if cf else 0))
    def dos(uc, intno, user):
        if intno != 0x21: raise ValueError(f'int {intno:#x}')
        eax, ebx, ecx, edx = reg(UC_X86_REG_EAX), reg(UC_X86_REG_EBX), reg(UC_X86_REG_ECX), reg(UC_X86_REG_EDX)
        ah = (eax >> 8) & 255; al = eax & 255
        log.append(b'I' + struct.pack('<BBIII', ah, al, ebx, ecx, edx))
        if ah in (0x3e, 0x3f, 0x40, 0x42) and state['file'] is None: set_cf(1); o.cpu.reg_write(UC_X86_REG_EAX, 6); return
        if ah == 0x3d:
            if state['file'] is None: set_cf(1); o.cpu.reg_write(UC_X86_REG_EAX, 2)
            else: state['pos'] = 0; set_cf(0); o.cpu.reg_write(UC_X86_REG_EAX, 5)
        elif ah == 0x3c: state['file'] = bytearray(); state['pos'] = 0; set_cf(0); o.cpu.reg_write(UC_X86_REG_EAX, 5)
        elif ah == 0x3e: set_cf(0)
        elif ah == 0x3f:
            data = bytes(state['file'][state['pos']:state['pos'] + ecx]); o.cpu.mem_write(edx, data); state['pos'] += len(data); set_cf(0); o.cpu.reg_write(UC_X86_REG_EAX, len(data))
        elif ah == 0x40:
            data = bytes(o.cpu.mem_read(edx, ecx)); f = state['file']; p = state['pos']
            if p > 0x100000: set_cf(1); o.cpu.reg_write(UC_X86_REG_EAX, 5); return   # the disk is not filled with megabytes: an error of the emulation (the same rule in the C# replay)
            if p > len(f): f.extend(bytes(p - len(f)))
            f[p:p + len(data)] = data; state['pos'] += len(data); set_cf(0); o.cpu.reg_write(UC_X86_REG_EAX, len(data))
        elif ah == 0x42:
            offset = ((ecx & 0xffff) << 16) | (edx & 0xffff)
            state['pos'] = offset if al == 0 else state['pos'] + offset if al == 1 else len(state['file']) + offset
            pos = state['pos'] & 0xffffffff; set_cf(0)
            o.cpu.reg_write(UC_X86_REG_EAX, (eax & ~0xffff) | (pos & 0xffff)); o.cpu.reg_write(UC_X86_REG_EDX, (edx & ~0xffff) | (pos >> 16))
        else: raise ValueError(f'DOS function {ah:#x}')
    o.cpu.hook_add(UC_HOOK_INTR, dos)
    digest = hashlib.sha256(); kept = []
    for case in cases():
        ok = True
        o.prepare(32, 32); o.mode = 'save'
        state['file'] = None if case['file'] is None else bytearray(bytes.fromhex(case['file'])); state['pos'] = 0
        o.cpu.mem_write(0x2b8, b'save\\game_00 .sav\0')
        for address, value in zip(GLOBALS, case['g']): o.cpu.mem_write(address, struct.pack('<I', value))
        o.cpu.mem_write(BUFFER, bytes([case['fill']]) * 256)
        out = bytearray()
        for kind, arg in case['ops']:
            log.clear()
            for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI): o.cpu.reg_write(r, 0)
            if kind in ('find', 'create', 'findorcreate', 'seek'): o.cpu.reg_write(UC_X86_REG_EDX, arg)
            elif kind == 'read': o.cpu.reg_write(UC_X86_REG_ECX, arg); o.cpu.reg_write(UC_X86_REG_EDX, BUFFER)
            elif kind == 'write':
                data = bytes.fromhex(arg); o.cpu.mem_write(BUFFER, data); o.cpu.reg_write(UC_X86_REG_ECX, len(data)); o.cpu.reg_write(UC_X86_REG_EDX, BUFFER)
            o.run(o.CODE + ENTRIES[kind])
            if reg(UC_X86_REG_EIP) != o.STOP: ok = False; break   # a loop over a corrupted count of records: the case is not kept (the C# replay has no instruction limit)
            out += struct.pack('<III', reg(UC_X86_REG_EAX), reg(UC_X86_REG_EFLAGS) & 0x41, reg(UC_X86_REG_ECX))
            for address in GLOBALS: out += bytes(o.cpu.mem_read(address, 4))
            out += bytes(o.cpu.mem_read(BUFFER, 64)) + b''.join(log)
        if not ok: continue
        out += b'F' + (bytes(state['file']) if state['file'] is not None else b'\xff')
        case['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]; digest.update(out); kept.append(case)
    return {'format_version': 1, 'source_sha256': {k: report['source_sha256'][k] for k in ['NORWIND.EXE']}, 'cases': kept,
            'results': {'save': {'case_count': len(kept), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
