"""C94. Full LE:1 1D616 frame on synthetic DAT, SPR, effect and participant lists."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from analyze_executable import read_le_objects, INNER_MZ
from unicorn import UC_HOOK_CODE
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


def dense_cases():
    for count in (503, 504, 505, 506, 507, 512):
        entries = [[-1, i%4, 1, 2, 10+i%24*16, 10+i//24*16, 0] for i in range(count)]
        # A tie with unit 0, a separate effect and an overlay outside the sorted list.
        entries.extend([[0, 3, 1, 2, 10, 10, 0], [2, 2, 1, 2, 420, 400, 0],
                        [4, 1, 1, 2, 420, 420, 0]])
        yield 0, entries


def generate(game, dense=False):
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
    for mode, entries in (dense_cases() if dense else cases()):
        w(2, bytes([mode]))
        w(FRAME, BACKGROUND)
        w(0x33c, bytes([0xa5]) * (28*28))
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
        cpu.emu_start(BASE+0x1d616, STOP, count=2000000 if dense else 500000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
            raise ValueError(entries)
        actual = cpu.mem_read(FRAME, len(BACKGROUND))
        if dense:
            count, = struct.unpack('<I', cpu.mem_read(0xed10, 4))
            order = cpu.mem_read(0x1f45, count*4)
            results.append([len(entries)-3, count, hashlib.sha256(order).hexdigest(),
                            hashlib.sha256(actual).hexdigest(),
                            hashlib.sha256(cpu.mem_read(0x33c, 784)).hexdigest()])
            continue
        changed = [[i,b] for i,b in enumerate(actual) if BACKGROUND[i] != b]
        dirty = cpu.mem_read(0x33c, 28*28)
        if set(dirty) - {0xa5, 255}:
            raise ValueError('Unexpected damage to dirty map')
        results.append(dict(mode=mode, entries=entries, changed=changed,
                            dirty=[i for i, v in enumerate(dirty) if v == 255]))
    if dense:
        return results
    # 1D659 selects the layer, 1D6E3 walks the line. Record calls at the drawing boundary.
    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][1]['payload']
    for start, end in ((0x19c7, 0x19d7), (0x287e, 0x297e)):
        w(start, data[start:end])
    preview = []
    points = []

    def visit(uc, *_):
        points.append([uc.mem_read(0x1c48, 1)[0], *struct.unpack('<II', uc.mem_read(0x2841, 8))])

    w(BASE+0xaea8, bytes([0xc3]))
    cpu.hook_add(UC_HOOK_CODE, visit, begin=BASE+0xaea8, end=BASE+0xaea8)
    put(0x6c6, 1)
    put(0x97a+9, 64)
    put(0x19e0, 0x40000)
    put(0x2849, 0x55000)
    w(0x55003, bytes([1, 1]))
    for mode in (0, 3, 5, 9, 10):
        for layer in range(4):
            for line in range(3):
                points.clear()
                w(2, bytes([mode]))
                w(0x55077, bytes([layer, int(line == 2)]))
                w(0x4f0, bytes(16))
                w(0x2841, bytes(8))
                w(0x27f4, bytes(1))
                if line:
                    put(0x4f0, 160)
                    put(0x4f4, 192)
                put(0x1932, 0x100a7)
                put(0x1936, 95)
                put(0x27ec, 16)
                put(0x27f0, 16)
                put(0x80000, STOP)
                cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                cpu.emu_start(BASE+0x1d616, STOP, count=50000)
                if cpu.reg_read(UC_X86_REG_EIP) != STOP:
                    raise ValueError((mode, layer, line))
                preview.append([mode, layer, line, points.copy(), cpu.mem_read(0x27f4,1)[0],
                                cpu.mem_read(0x4f8,8).hex(), cpu.mem_read(0x2841,8).hex()])
    return dict(sprites=[s.hex() for s in frames], cases=results, preview=preview)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    parser.add_argument('--dense', action='store_true')
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game, args.dense), separators=(',', ':'))+'\n')
