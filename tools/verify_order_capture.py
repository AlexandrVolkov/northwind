#!/usr/bin/env python3
"""C105: real 52A6 -> 20232 -> 1FB9C -> 4938, with recorded sound only.

LE:3 operands are relocated by the existing fixup-based UI loader. Unit records,
squad arrays and globals are compared, including a missing or duplicate squad id.
"""
import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.x86_const import *
from analyze_executable import EXE_SHA256
from point_order import relocate_tools
from verify_campaign_marks import BASE, STOP, machine

POOL, AI = 0x40000, 0x50000
SCHEMES = [[], [1], [1, 37, 255], [37, 1, 37], list(range(1, 51))]
UNIT_TEMPLATES = [0, 1, 10, 20]


def cases():
    result = []
    for grouped, scheme, group, kind, buttons in product([0, 1], range(5), [0, 1, 37, 50, 255],
                                                        [0x10, 0x11, 0x12, 0x13], [1, 9]):
        i = len(result)
        result.append(dict(grouped=grouped, scheme=scheme, group=group, kind=kind,
                           buttons=buttons, target=True, salt=(i * 17 + 9) & 255, slot=0x58, scan=0))
    return result


def inputs(c):
    ai = bytearray((i * 13 + c['salt']) & 255 for i in range(0x1a35))
    ids = SCHEMES[c['scheme']]
    ai[0x9df] = len(ids)
    for k, group in enumerate(ids):
        ai[0x9e0 + k * 0x52] = 0
        ai[0x9e1 + k * 0x52] = group
    pool = bytearray((i * 29 + c['salt']) & 255 for i in range(0x400))
    for k, template in enumerate(UNIT_TEMPLATES):
        at = (k + 1) * 0x40
        pool[at], pool[at + 3], pool[at + 0x0e], pool[at + 0x1b] = 2, 0, template, c['group']
        struct.pack_into('<I', pool, at + 0x10, 0x40)
    return ai, pool


class CaptureOracle:
    def __init__(self, game, mutation=None):
        self.cpu = machine(game)
        self.shift, _ = relocate_tools(self.cpu, game)
        self.sounds = []
        self.pool_reads = 0
        if mutation:
            at, old, new = mutation
            if bytes(self.cpu.mem_read(BASE + at, 1)) != bytes([old]):
                raise ValueError(f'Mutation guard {at:X}')
            self.cpu.mem_write(BASE + at, bytes([new]))
            self.cpu.ctl_flush_tb()
        def observe(cpu, address, size, user):
            if address == BASE + 0xa4a9:
                self.sounds.append(cpu.reg_read(UC_X86_REG_EAX))
                esp = cpu.reg_read(UC_X86_REG_ESP)
                target = struct.unpack('<I', bytes(cpu.mem_read(esp, 4)))[0]
                cpu.reg_write(UC_X86_REG_ESP, esp + 4)
                cpu.reg_write(UC_X86_REG_EIP, target)
                return
            allowed = [(0x52a6, 0x538d), (0x20232, 0x2024d), (0x1fb9c, 0x1fbb1), (0x4938, 0x4965)]
            if not any(BASE + a <= address < BASE + b for a, b in allowed):
                raise AssertionError(f'Capture escaped to {address:X}')
        def read(cpu, access, address, size, value, user):
            self.pool_reads += 1
        self.cpu.hook_add(UC_HOOK_CODE, observe)
        self.cpu.hook_add(UC_HOOK_MEM_READ, read, begin=POOL, end=POOL + 0x3ff)

    def execute(self, c):
        cpu, shift = self.cpu, self.shift
        def put(at, *values): cpu.mem_write(at, struct.pack(f'<{len(values)}I', *values))
        ai, pool = inputs(c)
        cpu.mem_write(AI, bytes(ai)); cpu.mem_write(POOL, bytes(pool))
        cpu.mem_write(shift + 2, bytes([6, 7, c['buttons']]))
        put(shift + 5, POOL + 0x300 if c['target'] else 0)
        cpu.mem_write(shift + 13, bytes([c['kind']]))
        cpu.mem_write(shift + 18, b'\x02')
        put(shift + 0xed20, AI)
        put(0x6aa, POOL); put(0x1969, POOL + 0x40)
        put(0x1946, 0x11223344); put(0x1965, 0x55667788)
        cpu.mem_write(0x19c0, bytes([c['slot'], 0x55, 0]))
        cpu.mem_write(0x1a1b, b'\x42')
        cpu.mem_write(0x1c87, bytes([c['group'], 0, c['grouped']]))
        cpu.mem_write(0x1c35, struct.pack('<H', c['scan']))
        self.sounds.clear(); self.pool_reads = 0
        put(0x80000, STOP)
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.reg_write(UC_X86_REG_EFLAGS, 2)
        for register in [UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI]:
            cpu.reg_write(register, 0x12345678)
        cpu.emu_start(BASE + 0x52a6, STOP, count=2000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
            raise AssertionError('Capture did not return with a balanced stack')
        if c['grouped'] and (self.pool_reads or bytes(cpu.mem_read(POOL, len(pool))) != bytes(pool)):
            raise AssertionError('Grouped click accessed individual unit records')
        self.last_cursor = struct.unpack('<I', bytes(cpu.mem_read(0x1946, 4)))[0]
        self.last_hotspot = struct.unpack('<I', bytes(cpu.mem_read(0x1965, 4)))[0]
        chunks = [bytes(cpu.mem_read(AI, len(ai))), bytes(cpu.mem_read(POOL, len(pool)))]
        for at, size in [(shift + 2, 2), (shift + 18, 1), (0x19c0, 3), (0x1a1b, 1), (0x1946, 4), (0x1965, 4)]:
            chunks.append(bytes(cpu.mem_read(at, size)))
        return b''.join(chunks) + bytes([len(self.sounds)]) + b''.join(struct.pack('<I', s) for s in self.sounds)


def generate(game):
    oracle = CaptureOracle(game)
    all_cases = cases()
    digest = hashlib.sha256()
    for c in all_cases:
        output = oracle.execute(c)
        digest.update(output); c['sha256_prefix'] = hashlib.sha256(output).hexdigest()[:10]
    return dict(format_version=1, source_sha256=EXE_SHA256, cases=all_cases,
                results=dict(case_count=len(all_cases), sha256=digest.hexdigest()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game', type=Path, required=True)
    p.add_argument('--fixture', type=Path, required=True)
    a = p.parse_args(); fixture = generate(a.game)
    a.fixture.write_text(json.dumps(fixture) + '\n', encoding='utf-8')
    print(json.dumps(fixture['results']))
