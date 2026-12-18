#!/usr/bin/env python3
"""Execute the complete original 9F38 fog viewport, including real SPR lookup 1E133.

Native 640x480 outputs are hashed both as palette indices and COLOR1 DAC RGB.
Only synthetic parameters and hashes are saved; input code and raw banks stay local.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, STOP, machine


class FogOracle:
    MAP, FRAME, COLORS, SPRITES = 0x30000, 0x90000, 0x50000, 0x160000

    def __init__(self, game):
        self.cpu = machine(game)
        self.cpu.mem_map(self.SPRITES, 0x100000)
        self.cpu.mem_write(self.SPRITES, (game/'WORK.SPR').read_bytes())
        self.cpu.mem_write(self.COLORS, (game/'FADE_COL.TAB').read_bytes())
        self.put32(0x191a, self.SPRITES)
        self.put32(0x19f6, self.COLORS)
        self.put32(0x68e, self.FRAME)

    def put32(self, p, *values):
        self.cpu.mem_write(p, struct.pack(f'<{len(values)}I', *values))

    def run(self):
        self.put32(0x80000, STOP)
        self.cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        self.cpu.emu_start(BASE+0x9f38, STOP, count=4000000)
        if self.cpu.reg_read(UC_X86_REG_EIP) != STOP:
            raise ValueError('9F38 failed to return')


def cases():
    out = []
    for width, height in [(16, 16), (31, 23), (160, 160)]:
        for x, y in [(0, 0), (width - 14, 0), (0, height - 14), (width - 14, height - 14), ((width - 14) // 2, (height - 14) // 2)]:
            for participant in [0, 7, 8]:
                for salt in [0, 1, 2]:
                    out.append([width, height, x, y, participant, salt])
    return out


def exploration(width, height, salt):
    return bytes(255 if salt == 0 else
                 (0 if width // 3 <= i % width < 2 * width // 3 and height // 3 <= i // width < 2 * height // 3 else 255)
                 if salt == 1 else (i * 37 + 19) & 255 for i in range(width * height))


def generate(game):
    o = FogOracle(game)
    c = o.cpu
    palette = bytes((v & 252) | (v >> 6) for v in (game / 'COLOR1.PAL').read_bytes())
    digest, rgb_digest = hashlib.sha256(), hashlib.sha256(); all_cases = cases(); preview = None
    for number, (width, height, x, y, participant, salt) in enumerate(all_cases):
        o.put32(0x18de, width, height); o.put32(0x18da, o.MAP); o.put32(0x1906, x, y)
        c.mem_write(0x1972, bytes([participant]))
        c.mem_write(o.MAP - 256, b'\xff' * (width * height + 512))
        c.mem_write(o.MAP, exploration(width, height, salt))
        c.mem_write(o.FRAME, bytes((i * 37 + salt * 19) & 255 for i in range(640 * 480)))
        o.run()
        pixels = bytes(c.mem_read(o.FRAME, 640 * 480)); digest.update(pixels)
        rgb = bytearray(3*len(pixels))
        for k in range(3):
            rgb[k::3] = pixels.translate(palette[k::3])
        rgb_digest.update(rgb)
        if number == 82: preview = dict(case=all_cases[number], rgb_sha256=hashlib.sha256(rgb).hexdigest())
        if number % 15 == 14: print(f'Native fog viewport: {number + 1}/{len(all_cases)}', flush=True)
    return dict(format_version=1, source_sha256={name: hashlib.sha256((game / name).read_bytes()).hexdigest()
                for name in ['NORWIND.EXE', 'WORK.SPR', 'FADE_COL.TAB', 'COLOR1.PAL']},
                cases=all_cases, case_count=len(all_cases), indices_sha256=digest.hexdigest(), rgb_sha256=rgb_digest.hexdigest(), preview=preview)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2) + '\n', encoding='utf-8')
