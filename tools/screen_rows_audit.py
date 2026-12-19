"""C77. Rebuild LE:3 91AE and use the relocated table for both screen readers."""
import argparse
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_ECX, UC_X86_REG_EDX
from analyze_executable import INNER_MZ, read_le_objects
from music_source import checked_fixup
from verify_campaign_marks import BASE, machine, run

WIDTH, HEIGHT = 640, 480
FRAME, BACKGROUND, RLE, DIRTY = 0x20000, 0x90000, 0x70000, 0x71000


def check(game):
    cpu = machine(game)
    raw = (game/'NORWIND.EXE').read_bytes()
    le, objects = read_le_objects(raw, INNER_MZ)
    shift = objects[2]['preferred_base']-objects[1]['preferred_base']
    w = cpu.mem_write

    def put(at, value):
        w(at, struct.pack('<I', value))

    for site, obj, offset in [(0x14d42, 3, 0x91ae), (0x18713, 3, 0x91ae), (0x19474, 3, 0x91ae),
                              (0x1871d, 3, 0xa06f), (0x1870c, 2, 0x68e), (0x1947c, 2, 0x68e),
                              (0x3f12, 2, 0x64c)]:
        checked_fixup(raw, le, site, obj, offset)
        put(BASE+site, offset+(shift if obj == 3 else 0))
    table = shift+0x91ae
    if any(objects[2]['payload'][0x91ae:0x992e]):
        raise ValueError('Expected a zero-initialized row table')
    w(table-1, b'\xa5'*(4*HEIGHT+2))
    run(cpu, 0x14d3c, 0x777, 0, 0)
    expected = struct.pack('<480I', *range(0, WIDTH*HEIGHT, WIDTH))
    if cpu.mem_read(table-1, len(expected)+2) != b'\xa5'+expected+b'\xa5':
        raise ValueError('Row offset mismatch')

    put(0x68e, FRAME)
    put(0x64c, DIRTY)
    put(shift+0xa06f, BACKGROUND)
    bg = bytes((i*13+(i//WIDTH)*19) & 255 for i in range(WIDTH*HEIGHT))
    w(BACKGROUND, bg)
    for entry in (0x186f7, 0x19465):
        pixels = bytearray([0xa5])*(WIDTH*HEIGHT)
        flags = bytearray(1200)
        w(FRAME-1, b'\x44'+pixels+b'\x77')
        w(DIRTY-1, b'\x11'+flags+b'\x22')
        for y in range(HEIGHT):
            width = 3+y%19
            x = (0, WIDTH-width, 15, 320)[y%4]
            at = WIDTH*y+x
            if entry == 0x186f7:
                pixels[at:at+width] = bg[at:at+width]
            else:
                line = bytes((y*11+k) & 255 for k in range(width-2))
                w(RLE, bytes([1, 128+len(line)])+line+bytes([1]))
                pixels[at+1:at+width-1] = line
            for col in range(x//16, (x+width-1)//16+1):
                flags[y//16*40+col] = 255
            cpu.reg_write(UC_X86_REG_ECX, width)
            cpu.reg_write(UC_X86_REG_EDX, 1)
            run(cpu, entry, x, y, RLE)
        if cpu.mem_read(FRAME-1, len(pixels)+2) != b'\x44'+pixels+b'\x77':
            raise ValueError(f'Frame mismatch at {entry:X}')
        if cpu.mem_read(DIRTY-1, 1202) != b'\x11'+flags+b'\x22':
            raise ValueError(f'Damage mismatch at {entry:X}')
    return 2*HEIGHT


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(check(parser.parse_args().game), 'draws')
