#!/usr/bin/env python3
"""Verify the send of an object to another map of the campaign (LE:1 0x103EC..0x10798, docs/campaign-transition.md) with Unicorn: the real code runs with the real save container
(F8E1..FA88), the template lookup 6885 and the file size 36F0; 9A8E (leaving the world) and 43B0 (occupancy) are stubbed and their registers recorded. The DOS files are
emulated by name (the save file, the map objects file MAP_n.OBE built from the case, a file of a size)."""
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

ENTRY = 0x103ec
OBJECT, TEMPLATES, BUFFER = 0x400100, 0x401000, 0x410000
SAVE_NAME = b'save\\game_00 .sav\0'
SIZE_NAME = b'data\\sizefile.bin\0'
DS_CLEAR = 0x4000
GLOBALS = (0x3cfc, 0x3d00, 0x3d04, 0x3d08, 0x3d0c, 0x3d10)


class Lcg:
    """The memory fill of a case: the same generator in tests/OriginalCampaignTransferChecks.cs."""
    def __init__(self, seed): self.state = seed & 0xffffffff
    def byte(self):
        self.state = (self.state * 1103515245 + 12345) & 0xffffffff
        return (self.state >> 16) & 255
    def u32(self): return int.from_bytes(bytes(self.byte() for _ in range(4)), 'little')


class SendOracle(CombatOracle):
    RANGES = {'send': ([(0x103ec, 0x10799), (0xf8e1, 0xfab4), (0x6885, 0x68a0), (0x36f0, 0x371b)], [])}

    def run(self, address):
        self.stopped = False
        self.cpu.mem_write(self.STACK + 0xf00, struct.pack('<I', self.STOP))
        self.cpu.reg_write(UC_X86_REG_ESP, self.STACK + 0xf00); self.cpu.reg_write(UC_X86_REG_EFLAGS, 2)
        self.cpu.emu_start(address, self.STOP, count=60000)


def body(items):
    out = bytearray()
    for item in items: out += bytes(item) if isinstance(item, int) else bytes.fromhex(item)
    return bytes(out)


def container(records):
    out = bytearray(struct.pack('<I', len(records)))
    for key, items in records:
        data = body(items); out += struct.pack('<II', len(data), key) + data
    return bytes(out)


def rle(data):
    items = []; i = 0
    while i < len(data):
        j = i
        while j < len(data) and data[j] == 0: j += 1
        if j - i >= 8: items.append(j - i); i = j; continue
        k = max(j, i + 1)
        while k < len(data) and not (k + 8 <= len(data) and not any(data[k:k + 8])): k += 1
        if k + 8 > len(data): k = len(data)
        items.append(bytes(data[i:k]).hex()); i = k
    return items


def state_record(rng, width, height, owner):
    header = bytearray(0xf9d)
    header[0x22], header[0x23] = width, height
    base = owner << 16
    chain = []
    if owner == 0 and rng.random() < 0.7:
        position = 0x40 + 0x10 * rng.randrange(0, 4)
        for _ in range(rng.randrange(0, 5)): chain.append((position, rng.choice([0x10, 0x20, 0x31, 0x62, 0x63, 0x90, 0x100]))); position += chain[-1][1]
        start, end = base + (chain[0][0] if chain else 0x40), base + position
    else: start = end = base + 0x40 + rng.randrange(0, 4)
    at = 0xf5 * owner
    struct.pack_into('<I', header, at + 0x56, end); struct.pack_into('<I', header, at + 0x5b, start)
    items = rle(header) + [width * height * 17]
    if chain:
        seg = bytearray(chain[-1][0] + chain[-1][1] + 0x14)
        for offset, size in chain: struct.pack_into('<I', seg, offset + 0x10, size)
        items += rle(seg)
    return [0x11, items]


def make_case(rng):
    width, height = rng.randrange(2, 9), rng.randrange(2, 9)
    cl = rng.randrange(0, width + 1) if rng.random() < 0.9 else rng.randrange(0, 12)
    ch = rng.randrange(0, height + 1) if rng.random() < 0.9 else rng.randrange(0, 12)
    owner = rng.randrange(0, 8); owners = rng.randrange(owner + 1, 9)
    case = {'w': width, 'h': height, 'cl': cl, 'ch': ch, 'owner': owner, 'owners': owners, 'army': rng.randrange(0, 3), 'template': rng.randrange(0, 4),
            'size': rng.choice([0, 0x10, 0x30, 0x46, 0x60, 0x80, rng.randrange(0, 256)]),
            'flags': rng.choice([0, 0x40000, 0xf00, 0x40f00, 0x300, rng.randrange(0, 1 << 20)]) & ~0x0 | 0, 'eax': rng.randrange(0, 1 << 20), 'ebx': rng.randrange(0, 1 << 20),
            'current': rng.choice([owner, rng.randrange(0, 8)]), 'counters': [rng.choice([0, 0x100, 0x1f00, 0x1fc0, 0x2000, rng.randrange(0, 0x2100)]) for _ in range(16)],
            'place': rng.randrange(0, 1 << 20), 'obe_k': rng.randrange(1, 0x40), 'size_file': rng.randrange(0, 0x20000),
            'table': rng.choice([0, 3, 7, 12, 19, 25]), 'seed': rng.randrange(1 << 30)}
    records = []
    if rng.random() < 0.5: records.append(state_record(rng, width, height, owner))
    if rng.random() < 0.5:
        header = bytearray(0xf50); counters = bytearray(0x40)
        for i, c in enumerate(case['counters']): struct.pack_into('<I', counters, 4 * i, c)
        records.append([0x22, [0xf50, counters.hex()]])
    rng.shuffle(records)
    # keys: (place y << 24 | place x << 16 | type); the place is the destination
    case['records'] = records
    case['file'] = None if rng.random() < 0.08 else True
    return case


def cases():
    rng = random.Random(0x10461)
    return [make_case(rng) for _ in range(900)]


def real_key(case, kind): return (case['ch'] << 24) | (case['cl'] << 16) | kind


def make_dos(o, state, log):
    def reg(r): return o.cpu.reg_read(r)
    def set_cf(cf): o.cpu.reg_write(UC_X86_REG_EFLAGS, (reg(UC_X86_REG_EFLAGS) & ~1) | (1 if cf else 0))
    def name_at(address):
        out = bytearray()
        while True:
            b = bytes(o.cpu.mem_read(address + len(out), 1))[0]
            if b == 0: break
            out.append(b)
        return bytes(out)
    def dos(uc, intno, user):
        if intno != 0x21: raise ValueError(f'int {intno:#x}')
        eax, ebx, ecx, edx = reg(UC_X86_REG_EAX), reg(UC_X86_REG_EBX), reg(UC_X86_REG_ECX), reg(UC_X86_REG_EDX)
        ah = (eax >> 8) & 255; al = eax & 255
        files = state['files']
        if ah == 0x3d:
            name = name_at(edx); log.append(b'I' + struct.pack('<BBIII', ah, al, ebx, ecx, edx) + name)
            if name == SAVE_NAME[:-1]: key = 'save'
            elif name == SIZE_NAME[:-1]: key = 'size'
            else: key = 'obe'
            if key not in files: set_cf(1); o.cpu.reg_write(UC_X86_REG_EAX, 2); return
            handle = {'save': 5, 'obe': 6, 'size': 7}[key]; state['open'][handle] = key; state['pos'][handle] = 0
            set_cf(0); o.cpu.reg_write(UC_X86_REG_EAX, handle); return
        log.append(b'I' + struct.pack('<BBIII', ah, al, ebx, ecx, edx))
        if ah == 0x3c:
            files['save'] = bytearray(); state['open'][5] = 'save'; state['pos'][5] = 0; set_cf(0); o.cpu.reg_write(UC_X86_REG_EAX, 5); return
        key = state['open'].get(ebx)
        if key is None: set_cf(1); o.cpu.reg_write(UC_X86_REG_EAX, 6); return
        f = files[key]
        if ah == 0x3e: state['open'].pop(ebx); set_cf(0)
        elif ah == 0x3f:
            p = state['pos'][ebx]; data = bytes(f[p:p + ecx]); o.cpu.mem_write(edx, data); state['pos'][ebx] += len(data); set_cf(0); o.cpu.reg_write(UC_X86_REG_EAX, len(data))
        elif ah == 0x40:
            data = bytes(o.cpu.mem_read(edx, ecx)); p = state['pos'][ebx]
            if p > 0x100000: set_cf(1); o.cpu.reg_write(UC_X86_REG_EAX, 5); return
            if p > len(f): f.extend(bytes(p - len(f)))
            f[p:p + len(data)] = data; state['pos'][ebx] += len(data); set_cf(0); o.cpu.reg_write(UC_X86_REG_EAX, len(data))
        elif ah == 0x42:
            offset = ((ecx & 0xffff) << 16) | (edx & 0xffff)
            p = offset if al == 0 else state['pos'][ebx] + offset if al == 1 else len(f) + offset
            state['pos'][ebx] = p; pos = p & 0xffffffff; set_cf(0)
            o.cpu.reg_write(UC_X86_REG_EAX, (eax & ~0xffff) | (pos & 0xffff)); o.cpu.reg_write(UC_X86_REG_EDX, (edx & ~0xffff) | (pos >> 16))
        else: raise ValueError(f'DOS function {ah:#x}')
    return dos


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = SendOracle(code, report['fs_assignments'], constants)
    state = {'files': {}, 'open': {}, 'pos': {}, 'case': None}; log = []
    def reg(r): return o.cpu.reg_read(r)
    dos = make_dos(o, state, log)
    o.cpu.hook_add(UC_HOOK_INTR, dos)
    o.stubs = {0x9a8e: lambda: (log.append(b'S9' + struct.pack('<II', reg(UC_X86_REG_ESI), reg(UC_X86_REG_EAX))), o.ret()),
               0x43b0: lambda: (log.append(b'S4' + struct.pack('<II', reg(UC_X86_REG_ESI), reg(UC_X86_REG_EAX))), o.ret())}
    digest = hashlib.sha256(); kept = []
    for case in cases():
        o.prepare(32, 32); o.mode = 'send'; log.clear()
        o.cpu.mem_write(0, bytes(DS_CLEAR)); o.cpu.mem_write(0x400000, bytes(0x100000))
        files = {}
        if case['file']:
            files['save'] = bytearray(container([(real_key(case, kind), items) for kind, items in case['records']]))
        rng = Lcg(case['seed'])
        # the name of the map objects file as the code builds it: any other name is the objects file of the case
        obe = bytearray(0x400); obe[1] = case['obe_k']
        at = case['obe_k'] + 0xf + 0x72 * case['owner'] + 2; obe[at:at + len(SIZE_NAME)] = SIZE_NAME
        files['obe'] = obe; files['size'] = bytearray(case['size_file'])
        state['files'] = files; state['open'] = {}; state['pos'] = {}
        w = o.cpu.mem_write
        w(0x2b8, SAVE_NAME); w(0x190, b'data\\MAP_00.OBE\0')
        w(0x1cc5, bytes([case['w'], case['h']])); w(0x6c6, bytes([case['owners']])); w(0x1972, bytes([case['current']]))
        w(0x696, struct.pack('<I', BUFFER))
        for i in range(0x30): w(0x1e2b + i, bytes([rng.byte() % 100]))
        w(0x97a, bytes(rng.byte() for _ in range(0xf5 * 8)))
        w(0x1f45, b''.join(struct.pack('<I', c) for c in case['counters']))
        w(0x1f00, bytes([rng.byte(), rng.byte()]))
        w(0x1cc7, struct.pack('<I', rng.u32())); w(0x19c7, bytes(rng.byte() for _ in range(16)))
        for army in range(3):
            w(0x6ca + army * 0x56 + 4, struct.pack('<I', TEMPLATES + army * 0x400))
        template = bytearray(rng.byte() for _ in range(0xab)); template[0] = case['size']; struct.pack_into('<I', template, 0x40, case['flags'])
        w(TEMPLATES + case['army'] * 0x400 + case['template'] * 0xab, bytes(template))
        record = bytearray(rng.byte() for _ in range(0x100)); record[0] = case['army']; record[3] = case['owner']; record[0xe] = case['template']
        w(OBJECT, bytes(record))
        for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EDI, UC_X86_REG_EBP): o.cpu.reg_write(r, 0)
        o.cpu.reg_write(UC_X86_REG_ESI, OBJECT); o.cpu.reg_write(UC_X86_REG_EAX, case['eax']); o.cpu.reg_write(UC_X86_REG_EBX, case['ebx'])
        o.cpu.reg_write(UC_X86_REG_ECX, case['cl'] | (case['ch'] << 8))
        try: o.run(o.CODE + ENTRY)
        except Exception: continue
        if reg(UC_X86_REG_EIP) != o.STOP: continue
        out = struct.pack('<III', reg(UC_X86_REG_EAX), reg(UC_X86_REG_EFLAGS) & 0xc1, reg(UC_X86_REG_ESI))
        out += bytes(o.cpu.mem_read(0, DS_CLEAR)) + bytes(o.cpu.mem_read(BUFFER, 0x3000)) + bytes(o.cpu.mem_read(OBJECT, 0x100)) + b''.join(log)
        out += b'F' + (bytes(files['save']) if 'save' in files else b'\xff')
        case['ret'] = reg(UC_X86_REG_EAX) & 255; case['sha256_prefix'] = hashlib.sha256(out).hexdigest()[:10]; digest.update(out); kept.append(case)
    return {'format_version': 1, 'source_sha256': {k: report['source_sha256'][k] for k in ['NORWIND.EXE']}, 'cases': kept,
            'results': {'send': {'case_count': len(kept), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
