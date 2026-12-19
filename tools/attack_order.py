"""C98. Replay target confirmation and attack dispatch from 4E40."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX
from point_order import relocate_tools
from verify_campaign_marks import BASE, machine, run


def generate(game, context=False, raw=False):
    cpu = machine(game)
    w = cpu.mem_write
    shift, data = relocate_tools(cpu, game)
    if raw:
        from unicorn.x86_const import UC_X86_REG_ECX, UC_X86_REG_EDX
        context = True
        w(shift+20, struct.pack('<I', BASE+struct.unpack_from('<I', data, 20)[0]))
        w(0x18ce, struct.pack('<IIII', 0x46000, 0x47000, 0x48000, 0x49000))
        w(0x18e6, struct.pack('<II', 672, 608))
        w(0x6ce, struct.pack('<I', 0x43000))
        w(0x1ca8, bytes([1]))
        w(0x1971, bytes([255]))
    sounds, messages = [], []
    for site, log in [(0xa4a9, sounds), (0xedd5, messages)]:
        w(BASE+site, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, lambda uc, _, size, out: out.append(uc.reg_read(UC_X86_REG_EAX) & 65535),
                     user_data=log, begin=BASE+site, end=BASE+site)
    digest = hashlib.sha256()
    cases = 0
    inputs = itertools.product(
            (0, 37, 38), (0, 0x40000, 0x41000, 0x42000), (1, 2, 3, 6, 8, 17),
            (5,) if raw else (5, 17) if context else (0, 1, 8, 9, 16, 25), range(16) if context else (0, 1, 257))
    for group, target, kind, event, key in inputs:
        w(shift+2, struct.pack('<BBBIIBIB', 2, 7, event, target, 0, kind, 0, 2))
        w(0x1946, bytes(4))
        w(0x1965, struct.pack('<II', 0, 0x40000))
        w(0x40000, b'\xfe'*64)
        for obj, owner in [(0x41000, 3), (0x42000, 4)]:
            w(obj+3, struct.pack('<BII', owner, 31, 0x1fe0))
            w(obj+27, bytes([37]))
        w(0x1972, bytes([3]))
        w(0x19c0, b'\x50\x00\x00')
        w(0x1a1b, b'\x42')
        w(0x1c87, bytes([group, 0, group != 0]))
        w(0x1c35, struct.pack('<H', key))
        w(0x6aa, struct.pack('<I', 0x30000))
        w(0x18de, struct.pack('<II', 21, 19))
        w(shift+0xed20, struct.pack('<I', 0x50000))
        w(0x509df, b'\x01'+b'\xa5'*82)
        w(0x509e1, bytes([37]))
        queue = 0x9ae+3*245
        w(queue, bytes(112))
        w(queue+98, bytes([147]))
        w(queue+107, bytes([3]))
        if context:
            w(shift+2, bytes([0]))
            w(shift+9, struct.pack('<I', 0x43000))
            w(0x43040, struct.pack('<I', 0x400 if kind & 1 else 0))
            w(0x1c35, bytes(2))
            w(0x1955, struct.pack('<II', 95, 127))
            w(0x18ee, struct.pack('<I', 0x44000))
            w(0x18fe, struct.pack('<I', 0x45000))
            w(0x44000+4*65, struct.pack('<H', 7))
            w(0x45038, struct.pack('<I', 0x101 if kind == 1 else 1))
            for at, enabled, handler in [(0x1986,key&1,1), (0x1992,key&2,2),
                                         (0x199e,key&4,6 if key&1 else 4), (0x19aa,key&8,8)]:
                w(at, bytes([enabled]))
                w(at+4, bytes([handler]))
        for step in range(2):
            if step and (context or cpu.mem_read(shift+2, 1)[0] != 2):
                break
            if step:
                w(shift+4, bytes([9]))
            n = len(messages)
            if raw:
                w(shift+3, bytes([key & 1]))
                w(0x193a, bytes(4))
                w(0x48000+4*65, struct.pack('<I', target-0x30000 if target else 0))
                if target:
                    w(0x45038, bytes(4))
                if target:
                    w(target, bytes(1))
                    w(target+14, bytes(1))
                    w(target+25, bytes([1]))
                    w(target+32, bytes([1]))
                w(0x43040, struct.pack('<I', {1: 0x400, 2: 0, 3: 4, 6: 0x10000,
                                             8: 0x8000, 17: 0x10400}[kind]))
                for button in (2, 0):
                    cpu.reg_write(UC_X86_REG_ECX, 111)
                    cpu.reg_write(UC_X86_REG_EDX, 143)
                    run(cpu, 0x11538, 0, button, 0)
                    run(cpu, 0x486d, 0, 0, 0)
                    digest.update(cpu.mem_read(shift+2, 17))
                    digest.update(cpu.mem_read(0x1946, 35))
            else:
                run(cpu, 0x4a6e if context else 0x4e40, 0, 0, 0)
            for at, size in [(shift+2,17), (0x1946,4), (0x1965,4), (0x19c0,3),
                             (0x1a1b,1), (0x40000,64), (0x509df,83), (queue,112)]:
                digest.update(cpu.mem_read(at, size))
            digest.update(struct.pack('<H', messages[-1] if len(messages) > n else 0))
            cases += 1
    assert all(sound == 4 for sound in sounds)
    return dict(cases=cases, messages=len(messages), sounds=len(sounds), sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--context', action='store_true')
    parser.add_argument('--raw', action='store_true')
    args = parser.parse_args()
    print(json.dumps(generate(args.game, args.context, args.raw), indent=2))
