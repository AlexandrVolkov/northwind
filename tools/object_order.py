"""C98. Movement and object targeting through 4D50, 50F4, 52A6, 53A8 and 53D3."""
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


def generate(game, movement=False):
    cpu = machine(game)
    shift, _ = relocate_tools(cpu, game)
    w = cpu.mem_write
    w(BASE+0xa4a9, b'\xc3')
    sounds = []
    cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: sounds.append(uc.reg_read(UC_X86_REG_EAX)),
                 begin=BASE+0xa4a9, end=BASE+0xa4a9)
    digest = hashlib.sha256()
    cases = 0
    for mode, group, flags, event, scan in itertools.product(
            (1, 4) if movement else (6, 7, 8), (0, 37, 38, 39), (-1, 0, 1, 2, 3, 16, 17, 18, 19, 20, 255),
            (0, 1, 8, 9, 16, 25), (0, 1, 257, 29, 285) if movement else (0, 1, 257)):
        w(shift+2, struct.pack('<BBBIIB', mode, 7, event, 0 if flags < 0 else 0x42345,
                               0x41000, flags & 255))
        w(shift+18, b'\x02')
        w(0x1946, bytes(4))
        w(0x1965, struct.pack('<II', 0, 0x40000))
        w(0x41040, struct.pack('<I', ((flags & 15) | 0xa0) << 8))
        w(0x40000, b'\xfe'*64)
        w(0x19c0, b'\x58\x00\x00')
        w(0x1a1b, b'\x42')
        w(0x1c87, bytes([group, 0, group != 0]))
        w(0x1c35, struct.pack('<H', scan))
        w(0x6aa, struct.pack('<I', 0x30000))
        w(shift+0xed20, struct.pack('<I', 0x50000))
        w(0x509df, b'\x02'+b'\xa5'*164)
        w(0x509e1, b'\x25')
        w(0x50a33, b'\x26')
        if movement:
            w(0x1955, struct.pack('<II', (flags & 255)*32+31, ((20-flags) & 255)*32))
            w(0x18de, struct.pack('<II', 21, 19))
        run(cpu, {1: 0x4d50, 4: 0x50f4, 6: 0x52a6, 7: 0x53a8, 8: 0x53d3}[mode], 0, 0, 0)
        for at, size in [(shift+2,12), (shift+18,1), (0x1946,4), (0x1965,4),
                         (0x19c0,3), (0x1a1b,1), (0x40000,64), (0x509df,165)]:
            digest.update(cpu.mem_read(at, size))
        cases += 1
    assert all(sound == 4 for sound in sounds)
    return dict(cases=cases, sounds=len(sounds), sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--movement', action='store_true')
    args = parser.parse_args()
    print(json.dumps(generate(args.game, args.movement), indent=2))
