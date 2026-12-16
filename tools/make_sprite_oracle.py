"""C94. Full LE:1 1D616 frame on synthetic DAT, SPR, effect and participant lists."""
import argparse
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, STOP, machine

FRAME = 0x90000
BACKGROUND = bytes(range(256))*1200
PALETTES = [bytes((i+owner*57) & 255 for i in range(256)) for owner in (0,1)]


def sprite(seed):
    data = bytearray()
    for y in range(7):
        left = (y+seed) % 4
        right = (y+2*seed) % 3
        if left:
            data.append(left)
        count = 9-left-right
        data.append(128+count)
        data.extend((seed*37+x+y*9) & 255 for x in range(count))
        if right:
            data.append(right)
    return bytes(data)


def cases():
    # kind (-1 for a unit), frame, owner, layer, screen centre x, y, elevation
    for flag in range(8):
        yield 0, [[-1, 1, 0, 1, 12, 14, 0], [flag, 2, 1, 1, 12, 13, 0]]
    for x in (-4, 0, 1, 4, 444, 447, 451, 452):
        yield 0, [[-1, 0, 1, 0, x, 0, 0], [2, 1, 1, 1, x, 447, 0],
                  [4, 2, 0, 2, x, 225, 2]]
    for y in (-3, -2, 1, 446, 450, 451):
        yield 0, [[0, 2, 0, 0, 20, y, 0], [-1, 3, 1, 1, 45, y, 0],
                  [6, 0, 1, 2, 88, y, 0]]
    for mode in (0, 9):
        yield mode, [[-1, 0, 1, 1, 120, 122, 2], [-1, 1, 0, 1, 120, 122, 1],
                     [2, 2, 1, 1, 120, 122, 2], [6, 3, 1, 1, 119, 121, 0],
                     [-1, 2, 1, 2, 122, 123, 2], [0, 0, 1, 0, 124, 123, 3]]


def generate(game):
    cpu = machine(game)
    w = cpu.mem_write

    def put(addr, value):
        w(addr, struct.pack('<I', value))

    frames = [sprite(i) for i in range(4)]
    offsets = [sum(map(len, frames[:i])) for i in range(len(frames))]
    w(0x50000, struct.pack('<H', len(frames))+b''.join(i.to_bytes(3,'little') for i in offsets)+b''.join(frames))
    for p, v in [(0x68e, FRAME), (0x6aa, 0x30000), (0x6b2, 0x40000), (0x6c2, 0x41000),
                 (0x6ca, 0x50000), (0x6ce, 0x51000), (0x6d7, 0x52000),
                 (0x18ee, 0x60000), (0x18fe, 0x62000), (0x18de, 32),
                 (0x190e, 128), (0x1912, 128)]:
        put(p, v)
    w(0x6c6, bytes([2]))
    w(0x51001, bytes([9,7]))
    for i in range(8):
        w(0x52000+i*7, bytes([9,7,0,0,0,0,i]))
    for i, palette in enumerate(PALETTES):
        put(0x97b+245*i, 0x53000+i*256)
        w(0x53000+i*256, palette)
    results = []
    for mode, entries in cases():
        w(2, bytes([mode]))
        w(FRAME, BACKGROUND)
        pos = [64, 1024]
        fx = 0x40000
        for kind, frame, owner, layer, x, y, z in entries:
            if kind < 0:
                a = 0x30000+pos[owner]
                pos[owner] += 49
                w(a, bytes(49))
                w(a+1, struct.pack('<HBII BB', frame, owner, x+128, y+128, z, layer))
                put(a+16, 49)
                w(a+32, bytes([1]))
            else:
                w(fx, struct.pack('<BBBHBBIBIxB', kind, 0, owner, frame, layer, 0, x+128, 0, y+128, z))
                fx += 34
        for owner, start in enumerate((64,1024)):
            put(0x97a+245*owner+9, pos[owner])
            put(0x97a+245*owner+14, start)
        put(0x19e0, fx)
        put(0x80000, STOP)
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE+0x1d616, STOP, count=500000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
            raise ValueError(entries)
        actual = cpu.mem_read(FRAME, len(BACKGROUND))
        changed = [[i,b] for i,b in enumerate(actual) if BACKGROUND[i] != b]
        results.append(dict(mode=mode, entries=entries, changed=changed))
    return dict(sprites=[s.hex() for s in frames], cases=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), separators=(',', ':'))+'\n')
