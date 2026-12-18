"""C94. Native 1D616 with selection and hidden markers, including 1D970 and 1D7AF."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
from analyze_executable import INNER_MZ, read_le_objects
from make_sprite_oracle import BACKGROUND, FRAME, PALETTES, sprite
from verify_campaign_marks import BASE, STOP, machine


def scenarios():
    # x, y, layer, owner, visible, hp, maxhp, flags, selected, group, allied, enabled, z
    for owner, allied in [(0, 0), (1, 0), (1, 1)]:
        for flags in (0, 8):
            for hp in (0, 1, 24, 25, 49, 50, 99, 128, 255):
                for visible in (0, 1):
                    yield [210, 130, 1, owner, visible, hp, 99, flags, 1, 0, allied, 1, 2]
    for x in (-4, 0, 1, 4, 6, 440, 445, 447, 448, 451):
        for y in (-2, 0, 4, 200, 444, 447, 450):
            for visible in (0, 1):
                yield [x, y, 0, 0, visible, 42, 100, 8, visible, 0, 0, 1, 0]
    for group in (0, 1, 2):
        for enabled in (0, 1):
            for selected in (0, 1):
                for owner in (0, 1):
                    yield [8, 14, 2, owner, 0, 7, 15, 0, selected, group, 0, enabled, 1]


    # Fully transparent frames expose every line of the underlying marker.
    for width, height in ((32, 32), (41, 63), (96, 31), (127, 126)):
        for owner, allied in ((0, 0), (1, 0), (1, 1)):
            for flags in (0, 8):
                for x, y in ((0, 0), (447, 447), (1, 223), (321, 442), (200, 200), (440, 3)):
                    yield [x, y, 1, owner, 1, 25, 100, flags, 1, 0, allied, 1, 3, width, height]


def generate(game):
    cpu = machine(game)
    ds = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][1]['payload']
    w = cpu.mem_write
    def put(addr, v):
        w(addr, struct.pack('<I', v))
    w(0x1b06, ds[0x1b06:0x1c34])
    w(0x50000, b'\x01\0\0\0\0'+sprite(1))
    for addr, value in [(0x68e, FRAME), (0x6aa, 0x30000), (0x6b2, 0x40000), (0x19e0, 0x40000),
                        (0x6ca, 0x50000), (0x6ce, 0x51000), (0x18ee, 0x60000), (0x18fe, 0x62000),
                        (0x18de, 32), (0x190e, 128), (0x1912, 128)]:
        put(addr, value)
    w(0x6c6, bytes([2]))
    w(0x51001, bytes([9, 7]))
    w(0x1c87, bytes([5]))
    w(0x1ca8, bytes([1]))
    for i, palette in enumerate(PALETTES):
        put(0x97b+245*i, 0x53000+i*256)
        w(0x53000+i*256, palette)
    calls = []
    for addr in (0x1dce4, 0x1dd88):
        cpu.hook_add(UC_HOOK_CODE, lambda uc, pc, *_: calls.append(pc-BASE),
                     begin=BASE+addr, end=BASE+addr)
    result = []
    for row in scenarios():
        x, y, layer, owner, visible, hp, maximum, flags, selected, group, allied, enabled, z = row[:13]
        if len(row) == 15:
            width, height = row[13:]
            w(0x51001, bytes([width, height]))
            w(0x50005, bytes([width])*height)
        w(FRAME, BACKGROUND)
        w(0x33c, bytes(28*28))
        w(0x1a1b, bytes([enabled]))
        w(0x1c89, bytes([group != 0]))
        put(0x1969, 0x30040 if selected else 0)
        put(0x98c, allied << 1)
        put(0x51040, flags)
        w(0x51045, bytes([maximum]))
        w(0x30041, struct.pack('<HBII BB', 0, owner, x+128, y+128, z, layer))
        put(0x30050, 49)
        w(0x30059, bytes([hp, 0, 6 if group == 2 else 5]))
        w(0x30060, bytes([visible]))
        for i in range(2):
            put(0x97a+245*i+9, 64 + 49*(owner == i))
            put(0x97a+245*i+14, 64)
        calls.clear()
        put(0x80000, STOP)
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE+0x1d616, STOP, count=500000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
            raise ValueError(f'Bad return from 1D616: {row}')
        digest = hashlib.sha256(cpu.mem_read(FRAME, len(BACKGROUND))).hexdigest()
        dirty = cpu.mem_read(0x33c, 28*28)
        if set(dirty) - {0, 255}:
            raise ValueError('Unexpected dirty map byte')
        result.append([row, calls.count(0x1dce4), calls.count(0x1dd88), digest,
                       [i for i, value in enumerate(dirty) if value == 255]])
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    rows = generate(args.game)
    args.fixture.write_text(json.dumps(rows, separators=(',', ':'))+'\n')
    print(len(rows), sum(r[1] for r in rows), sum(r[2] for r in rows))
