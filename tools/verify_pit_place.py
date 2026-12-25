#!/usr/bin/env python3
"""DE0C on the machine code over the real layout of the planes (4259..4269): three planes of dwords one behind the other and, behind them, [18DA], a byte of fog for every cell.

The row step of the planes is twice too long (DEBB), so near the bottom of the map the last reads fall behind the third plane, into the fog. The fixture holds places all over the map, most of them there
(docs/worker-orders.md, «Вырыть яму»; replayed through Skirmish.PitGround by tests/WorkerPitChecks.cs).
"""
import argparse
import json
from pathlib import Path
import random
import struct

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EFLAGS, UC_X86_REG_EIP, UC_X86_REG_ESP
from fs_initialization_audit import extract_le1_fixups, load_verified_exe

CODE, MAP, PROPERTIES, PLANES, STACK, STOP = 0x100000, 0x200000, 0x240000, 0x300000, 0x4f0000, 0x4ff000


class PitPlace:
    def __init__(self, game):
        raw, le, objects = load_verified_exe(game); code = bytearray(objects[0]['payload'])
        for f in extract_le1_fixups(raw, le, objects, 0xde0c, 0xdec8):
            struct.pack_into('<I', code, f.site, {1: CODE, 2: 0}[f.target_obj] + f.target_off)
        self.cpu = Uc(UC_ARCH_X86, UC_MODE_32); self.cpu.mem_map(0, 0x500000); self.cpu.mem_write(CODE, bytes(code))
        self.cpu.mem_write(PROPERTIES, bytes([0, 0, 0x11, 0x11, 0, 0, 0, 0, 0, 0, 0x12, 0x12, 0, 0, 0, 0, 0, 0, 0x12, 0x21, 0, 0, 0, 0]))   # the tile 0 is flat; 1: the halves of the byte differ; 2: the bytes differ

    def run(self, case):
        width, height, cells = case['width'], case['height'], case['width'] * case['height']; cpu = self.cpu
        cpu.mem_write(0x18de, struct.pack('<II', width, height)); cpu.mem_write(0x18ee, struct.pack('<I', MAP)); cpu.mem_write(0x18fe, struct.pack('<I', PROPERTIES))
        cpu.mem_write(0x18ce, struct.pack('<4I', *(PLANES + 4 * cells * k for k in range(4))))
        ground = bytearray(4 * cells); planes = bytearray(12 * cells); fog = bytearray([case['fog']]) * cells
        for cell in case['rough']: ground[4 * cell] = case['tile']
        for cell in case['objects']: struct.pack_into('<I', planes, 4 * cell, 0x900)
        for cell in case['fog_cells']: fog[cell] ^= 0xff
        cpu.mem_write(MAP, bytes(ground)); cpu.mem_write(PLANES, bytes(planes) + bytes(fog) + bytes(0x400))
        cpu.mem_write(STACK, struct.pack('<I', STOP))
        for register, value in ((UC_X86_REG_ESP, STACK), (UC_X86_REG_EFLAGS, 2), (UC_X86_REG_EAX, 0x400), (UC_X86_REG_EBX, 0x404), (UC_X86_REG_ECX, case['x'] * 32 + case['px']), (UC_X86_REG_EDX, case['y'] * 32 + case['py'])):
            cpu.reg_write(register, value)
        cpu.emu_start(CODE + 0xde0c, STOP, count=10000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP: raise RuntimeError('DE0C did not return')
        al, zero = cpu.reg_read(UC_X86_REG_EAX) & 255, cpu.reg_read(UC_X86_REG_EFLAGS) >> 6 & 1
        if (al == 0) != (zero == 1): raise RuntimeError('AL and ZF differ')
        return al != 0


def cases(width, height, count=600):
    rng = random.Random(0xde0c)
    for n in range(count):
        x = rng.choice([1, 2, 3, 13, 14, 15, width - 3, width - 2, width - 1, rng.randrange(width), rng.randrange(width)])
        y = rng.choice([height - k for k in range(1, 7)] + [height - 3, height - 2, 1, 2, 3, rng.randrange(height)])
        case = {'width': width, 'height': height, 'x': x, 'y': y, 'px': rng.randrange(32), 'py': rng.randrange(32), 'fog': 0xff if n % 4 == 0 else 0, 'fog_cells': [], 'objects': [], 'rough': [], 'tile': 1 + n % 2}
        near = [(k * height + max(0, min(height - 1, y - 2 + r))) * width + max(0, min(width - 1, x + rng.randrange(-15, 3))) for k in range(3) for r in range(7)]
        if n % 3 == 1: case['objects'] = sorted(set(rng.sample(near, rng.randrange(1, 4))))
        if n % 5 == 2: case['rough'] = [max(0, min(height - 1, y + rng.randrange(-3, 3))) * width + max(0, min(width - 1, x + rng.randrange(-3, 3)))]
        if n % 2 == 1:   # the dwords behind the third plane which the reads of the last two rows can meet
            case['fog_cells'] = sorted({4 * max(0, (y - 2 + 2 * r - height) * width + x - 2 - 4 * r + rng.randrange(-1, 5)) + rng.randrange(4) for r in (2, 3)})
        yield case


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--game', type=Path, required=True); parser.add_argument('--fixture', type=Path, default=Path(__file__).resolve().parents[1] / 'tests/fixtures/pit-place.json')
    parser.add_argument('--check', action='store_true', help='compare with the fixture instead of writing it'); args = parser.parse_args()
    ground = json.loads((Path(__file__).resolve().parents[1] / 'assets/imported/map.json').read_text(encoding='utf-8')); size = [next(v for k, v in ground.items() if k.lower() == name) for name in ('width', 'height')]
    host = PitPlace(args.game); rows = []
    for case in cases(*size): rows.append({**case, 'free': host.run(case)})
    text = json.dumps({'cases': rows}, separators=(',', ':')) + '\n'
    edge = [r for r in rows if size[1] - 4 <= r['y'] <= size[1] - 2]
    print(f"{len(rows)} cases, {sum(r['free'] for r in rows)} free; in the three rows that read the fog {len(edge)}, free {sum(r['free'] for r in edge)}")
    if args.check:
        if args.fixture.read_text(encoding='utf-8') != text: raise SystemExit('The fixture is stale')
    else: args.fixture.write_text(text, encoding='utf-8')


if __name__ == '__main__':
    main()
