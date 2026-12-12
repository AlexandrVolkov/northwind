"""Run 1B0A8, 1B2C9 and 1B301 from the shipped EXE against the exported RGBA atlases."""
import argparse
import json
from pathlib import Path
import struct

from PIL import Image
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_ESI, UC_X86_REG_EIP, UC_X86_REG_ESP)
from analyze_executable import INNER_MZ, read_le_objects
from campaign_window_assets import OUTPUT
from music_source import checked_fixup
from verify_campaign_marks import BASE, STOP, machine


def verify(game, output):
    cpu = machine(game)
    exe = (game/'NORWIND.EXE').read_bytes()
    le, objects = read_le_objects(exe, INNER_MZ)
    for source, obj, offset in [(0x18afe, 2, 0x168), (0x19b0f, 3, 0xa04a),
                                (0x1b0b3, 3, 0xa09f), (0x1b2d0, 3, 0xa08b),
                                (0x1b309, 3, 0xa08b), (0xac29, 2, 0x19fe)]:
        checked_fixup(exe, le, source, obj, offset)
    for obj, offset, expected in [(2, 0x168, b'work.spr'), (3, 0xa04a, b'menu2.fnt')]:
        if objects[obj-1]['payload'][offset:].split(b'\0')[0] != expected:
            raise ValueError('Unexpected window asset')
    cpu.mem_map(0x200000, 0x100000)
    cpu.mem_write(0x200000, (game/'WORK.SPR').read_bytes())
    cpu.mem_write(0x30000, (game/'MENU2.FNT').read_bytes())
    cpu.mem_write(0x19fe, objects[1]['payload'][0x19fe:0x1a1a])
    for address, value in [(0xa09f, 0x200000), (0xa08b, 0x30000), (0x68e, 0x60000),
                           (0x64c, 0x50000), (0x91ae, 0), (0x8000, STOP)]:
        cpu.mem_write(address, struct.pack('<I', value))
    manifest = json.loads((output/'campaign_window.json').read_text(encoding='utf-8'))
    palette = (game/manifest['palette']).read_bytes()
    icons = Image.open(output/manifest['resources']['atlas']).convert('RGBA')
    font = Image.open(output/manifest['font']['atlas']).convert('RGBA')
    entries = manifest['font']['by_code']

    def run(entry, expected, eax=0, esi=0, ecx=0, edx=0):
        width, height = expected.size
        for bg in (0, 255):
            cpu.mem_write(0x60000, bytes([bg])*(height*640))
            for reg, value in [(UC_X86_REG_EAX, eax), (UC_X86_REG_EBX, 0), (UC_X86_REG_ECX, ecx),
                               (UC_X86_REG_EDX, edx), (UC_X86_REG_ESI, esi), (UC_X86_REG_ESP, 0x8000)]:
                cpu.reg_write(reg, value)
            cpu.emu_start(BASE+entry, STOP, count=100000)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x8004:
                raise ValueError(f'Unexpected return at {entry:X}')
            data = cpu.mem_read(0x60000, height*640)
            for y in range(height):
                for x in range(width):
                    r, g, b, alpha = expected.getpixel((x, y))
                    index = data[y*640+x]
                    if (alpha == 0 and index != bg) or (alpha != 0 and palette[index*3:index*3+3] != bytes((r,g,b))):
                        raise ValueError(f'Pixel mismatch {entry:X} {esi:X} {eax} ({x},{y})')

    for i, sprite in enumerate((0x137, 0x138, 0x139)):
        run(0x1b0a8, icons.crop((i*32, 0, i*32+32, 16)), esi=sprite, ecx=32, edx=16)

    def line(codes):
        result = Image.new('RGBA', (sum(entries[c][2]+1 for c in codes), manifest['font']['cell'][1]))
        dest = 0
        for code in codes:
            x, y, w, h, top = entries[code]
            result.paste(font.crop((x, y, x+w, y+h)), (dest, top))
            dest += w+1
        return result

    for code in range(255):
        if code in (13, 126):
            continue
        cpu.mem_write(0x40000, bytes([code, 255]))
        run(0x1b2c9, line([code]), esi=0x40000)
    for i in range(300):
        value = (i*7919*43) % 100000000
        run(0x1b301, line(str(value).encode('ascii')), eax=value)
    print('PASS: 3 resource icons, 253 text bytes and 300 numbers, each on two backgrounds')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    verify(args.game, args.output)
