"""C98. Minimap hover 4580 through 67BD and 6885 before tool dispatch."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
from analyze_executable import INNER_MZ, read_le_objects
from music_source import checked_fixup
from verify_campaign_marks import BASE, machine


def generate(game):
    cpu = machine(game)
    w = cpu.mem_write

    def put(at, *values):
        w(at, struct.pack(f'<{len(values)}I', *values))

    raw = (game/'NORWIND.EXE').read_bytes()
    le, objects = read_le_objects(raw, INNER_MZ)
    shift = objects[2]['preferred_base']-objects[1]['preferred_base']
    for site, target in [(0x4590, 19), (0x4596, 0), (0x459e, 0), (0x45ba, 19),
                         (0x45ef, 19), (0x45fd, 5), (0x4603, 9), (0x4654, 13)]:
        checked_fixup(raw, le, site, 3, target)
        put(BASE+site, shift+target)

    put(0x18ce, 0x20000, 0x21000, 0x22000, 0x23000, 16, 12)
    put(0x18ee, 0x24000)
    put(0x18fe, 0x25000)
    put(0x6aa, 0x30000)
    put(0x6ce, 0x40000)
    put(0x1c58, 310, 120)
    w(0x1971, bytes([7, 1]))
    w(0x1ca8, b'\x02')
    w(0x98c+245, b'\x08')
    digest = hashlib.sha256()
    for i in range(2048):
        case = i % 16
        w(shift, bytes([1 if case == 1 else 42 if case == 2 else 0]))
        w(shift+5, b'\xa5'*15)
        w(0x1c60, bytes([case != 0]))
        w(0x194b, bytes([i % 3]))
        w(0x193a, bytes([(i//3) % 3]))
        x = {3: 309, 4: 326}.get(case, 315)
        y = {5: 119, 6: 132}.get(case, 123)
        put(0x194d, x, y)
        cell = 53
        for layer in range(3):
            put(0x20000+4096*layer+cell*4, 64*(layer+1) if layer <= case % 3 and case != 7 else 0)
            obj = 0x30000+64*(layer+1)
            w(obj+3, bytes([(1, 2, 3, 7)[i//16 % 4]]))
            w(obj+14, bytes([layer]))
            w(obj+25, bytes([i % 2]))
            w(obj+32, bytes([0 if case == 8 else 2]))
            flags = (4 if i & 64 else 0) | (0x10000 if i & 128 else 0)
            flags |= (0, 32, 0x20000, 0x20020)[i//256 % 4]
            put(0x40040+171*layer, flags | (0x8000 if i & 1024 else 0))
        w(0x23000+cell, bytes([2 if case == 9 else 0]))
        w(0x25000, bytes([1 if case == 10 else 0]))
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        stop = BASE+(0x4671 if case == 0 else 0x4658)
        cpu.emu_start(BASE+0x4580, stop, count=500)
        if cpu.reg_read(UC_X86_REG_EIP) != stop:
            raise ValueError('Unexpected minimap branch')
        digest.update(cpu.mem_read(shift+5, 15))
    return dict(cases=2048, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(generate(parser.parse_args().game), indent=2))
