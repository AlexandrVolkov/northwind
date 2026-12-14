#!/usr/bin/env python3
"""Verify the production step A879 (LE:1 A879..AA64, FS:49) with Unicorn, called from the WRK lines of the castle (ARMY__02.WRK 251, table 221) and the barracks (32A, table 336).
6877, 6885, 68A0, 68BD and 1EAD8 run as original code; AC63 (the place check), A758 (the new object), 43E5 (its registration) and A6AE (the event) are recorded stubs.
Every case keeps its result (the producer, the participant stores, the obstacle, the new object, the statistics, ZF and the log of the stubs) for tests/OriginalProductionStepChecks.cs."""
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

ENTRIES = {'castle': (0x251, 0x221), 'barracks': (0x32a, 0x336)}
PROD, OBST, NEW = 0x800, 0x900, 0xa00
STUBS = (0xac63, 0xa758, 0x43e5, 0xa6ae)


class StepOracle(CombatOracle):
    RANGES = {'step': ([(0xa879, 0xaab3), (0x6877, 0x68d8), (0x1ead8, 0x1eaed)], [(0x251, 0x25d), (0x32a, 0x336)])}


def table_templates(wrk, base):
    out, at = [], base + 7
    while wrk[at] != 0xff: out.append(wrk[at]); at += 4
    return out


FIELDS = [(3, 2), (0x40, 6), (0x53, 4), (0x70, 1), (0x77, 1), (0x7c, 16)]   # the template bytes A879 reads; the rest are zero


def template_bytes(rng, unit):
    t = bytearray(rng.randbytes(0xab))
    struct.pack_into('<I', t, 0x40, rng.choice([0, 0, 0, 8, rng.randrange(1 << 32)]))
    for k in range(4): struct.pack_into('<I', t, 0x7c + 4 * k, rng.choice([0, 1, 5, 30, 100, 0x1ff, 0x10003, rng.randrange(1 << 32)]))
    t[0x45] = rng.choice([1, 2, 6, 10, 0x46, rng.randrange(1, 256)]) if unit else max(t[0x45], 1)
    t[3], t[4] = rng.choice([1, 2, 3, 4]), rng.choice([1, 2, 3, 4])
    return ''.join(t[a:a + n].hex() for a, n in FIELDS)


def expand(packed):
    t, at = bytearray(0xab), 0
    for a, n in FIELDS: t[a:a + n] = bytes.fromhex(packed[at:at + 2 * n]); at += 2 * n
    return bytes(t)


def cases(wrk):
    rng = random.Random(0xa879)
    out = []
    for n in range(2000):
        kind = ('castle', 'barracks')[n % 2]
        units = table_templates(wrk, ENTRIES[kind][1])
        army, owner = rng.randrange(3), rng.randrange(8)
        r = bytearray(rng.randbytes(0x30)); r[0] = army; r[3] = owner; r[0x0e] = rng.randrange(256)
        r[0x22] = rng.choice(units)
        for q in range(0x23, 0x27): r[q] = rng.choice([0xff, 0xff, rng.choice(units)])
        r[0x15] = rng.choice([0, 0, 1, 1, 2, rng.randrange(256)])
        r[0x28] = rng.choice([0, 1, 0x13, 0x1d, 0x1e, 0x27, 0x28, rng.randrange(256)])
        writes = [[army, r[0x0e], template_bytes(rng, False)], [army, r[0x22], template_bytes(rng, True)]]
        unit = expand(writes[1][2])
        r[0x27] = rng.choice([0, 1, unit[0x45] - 1, unit[0x45], unit[0x45]])
        new = bytearray(rng.randbytes(0x20)); new[0] = rng.randrange(3); new[0x0e] = rng.randrange(256)
        if rng.random() < 0.3: new[0], new[0x0e] = army, r[0x22]
        writes.append([new[0], new[0x0e], writes[1][2] if (new[0], new[0x0e]) == (army, r[0x22]) else template_bytes(rng, True)])   # the unit's own template stays (its DAT[45] bounds +27)
        part = bytearray(0x10)
        for k in range(4):
            cost = struct.unpack_from('<I', unit, 0x7c + 4 * k)[0]
            struct.pack_into('<I', part, 4 * k, rng.choice([cost, cost + 1, max(cost, 1) - 1, rng.randrange(1 << 32), 1000]) & 0xffffffff)
        stats = bytearray(rng.randbytes(0x20)); stats[0x16] = rng.choice([0, 1, 2, 4, rng.randrange(256)])   # +1A26 the shift
        stats[0x0e] = rng.choice([9, 10, rng.randrange(256)]); stats[0x0f] = rng.choice([9, 10, rng.randrange(256)])
        bl = rng.choice([0, 0, 0x40, rng.randrange(256)])
        if n % 5 < 2:   # a release is due: paid, the progress at DAT[45], the timer one short of the shifted interval
            at = ENTRIES[kind][1] + 7
            while wrk[at] != r[0x22]: at += 4
            bl &= 0xbf; r[0x15] = 1; r[0x27] = unit[0x45]; r[0x28] = ((wrk[at + 3] >> (stats[0x16] & 31)) - 1) & 0xff if (stats[0x16] & 31) < 8 else 0xff
        out.append({'kind': kind, 'bl': bl, 'r': r.hex(), 'writes': writes, 'new': new.hex(), 'obst': rng.randbytes(0x20).hex(),
                    'part': part.hex(), 'stats': stats.hex(), 'place': rng.choice([0, 0, 1, 2]), 'create': rng.choice([1, 1, 1, 0])})
    return out


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    o = StepOracle(code, report['fs_assignments'], constants)
    wrk = (game / 'ARMY__02.WRK').read_bytes()
    log, state = [], {}
    def reg(x): return o.cpu.reg_read(x)
    def setflags(zf, cf): o.cpu.reg_write(UC_X86_REG_EFLAGS, (reg(UC_X86_REG_EFLAGS) & ~0x41) | (0x40 if zf else 0) | (1 if cf else 0))
    def ac63():
        log.append(b'P' + struct.pack('<IIII', reg(UC_X86_REG_EAX) & 0xffff, reg(UC_X86_REG_EBX) & 0xff, reg(UC_X86_REG_ECX), reg(UC_X86_REG_EDX)))
        p = state['place']; setflags(p == 0, p == 2)
        if p == 2: o.cpu.reg_write(UC_X86_REG_EDI, o.POOL + OBST)
        o.ret()
    def a758():
        arg = struct.unpack('<I', bytes(o.cpu.mem_read(reg(UC_X86_REG_ESP) + 4, 4)))[0] & 0xffff   # the stack argument: A758 hands it to the template script AH = 0 as EBX (BL = DAT[70] of the producer, BH = DAT[77] of the unit)
        log.append(b'C' + struct.pack('<IIIII', reg(UC_X86_REG_EAX) & 0xffff, reg(UC_X86_REG_EBX) & 0xffff, reg(UC_X86_REG_ECX), reg(UC_X86_REG_EDX), arg))
        ok = state['create']; setflags(ok, False)
        if ok: o.cpu.reg_write(UC_X86_REG_EDI, o.POOL + NEW)
        o.ret()
    def r43e5():
        log.append(b'R' + struct.pack('<I', reg(UC_X86_REG_EAX))); o.ret()
    def a6ae():
        log.append(b'E' + struct.pack('<H', reg(UC_X86_REG_EAX) & 0xffff)); o.ret()
    o.stubs = {0xac63: ac63, 0xa758: a758, 0x43e5: r43e5, 0xa6ae: a6ae}
    digest = hashlib.sha256(); all_cases = cases(wrk)
    for c in all_cases:
        log.clear(); state.update(place=c['place'], create=c['create']); o.mode = 'step'
        o.cpu.mem_write(o.WRK, wrk); o.cpu.ctl_flush_tb(); o.cpu.mem_write(o.POOL, bytes(0x40000)); o.cpu.mem_write(0x6aa, struct.pack('<I', o.POOL))
        for a in range(3): o.cpu.mem_write(0x6ca + 0x56 * a + 4, struct.pack('<I', o.POOL + 0x10000 + 0xb000 * a))
        for a, i, t in c['writes']: o.cpu.mem_write(o.POOL + 0x10000 + 0xb000 * a + 0xab * i, expand(t))
        r = bytes.fromhex(c['r']); owner = r[3]
        o.cpu.mem_write(0x97a + 0xf5 * owner + 0x18, bytes.fromhex(c['part']))
        o.cpu.mem_write(o.PARTICIPANTS, bytes(0x1a35 * 8)); o.cpu.mem_write(o.PARTICIPANTS + 0x1a35 * owner + 0x1a10, bytes.fromhex(c['stats']))
        o.cpu.mem_write(o.POOL + PROD, r); o.cpu.mem_write(o.POOL + OBST, bytes.fromhex(c['obst'])); o.cpu.mem_write(o.POOL + NEW, bytes.fromhex(c['new']))
        for x in (UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EDI, UC_X86_REG_EBP): o.cpu.reg_write(x, 0)
        o.cpu.reg_write(UC_X86_REG_EBX, c['bl']); o.cpu.reg_write(UC_X86_REG_ESI, o.POOL + PROD)
        o.run(o.WRK + ENTRIES[c['kind']][0])
        zf = (reg(UC_X86_REG_EFLAGS) >> 6) & 1
        out = (bytes(o.cpu.mem_read(o.POOL + PROD, 0x30)) + bytes(o.cpu.mem_read(0x97a + 0xf5 * owner + 0x18, 0x10)) + bytes(o.cpu.mem_read(o.POOL + OBST, 0x20))
               + bytes(o.cpu.mem_read(o.POOL + NEW, 0x20)) + bytes(o.cpu.mem_read(o.PARTICIPANTS + 0x1a35 * owner + 0x1a10, 0x20)) + bytes([zf]) + b''.join(log))
        digest.update(out); c['out'] = out.hex()
    return {'format_version': 1, 'source_sha256': {'NORWIND.EXE': report['source_sha256']['NORWIND.EXE'], 'ARMY__02.WRK': hashlib.sha256(wrk).hexdigest()},
            'entries': {k: list(v) for k, v in ENTRIES.items()}, 'tables': {k: wrk[v[1]:v[1] + 0x40].hex() for k, v in ENTRIES.items()}, 'cases': all_cases, 'results': {'step': {'case_count': len(all_cases), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
