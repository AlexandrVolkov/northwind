"""C100. Sample A10B, 42BB and 9BF9 under irregular timer increments."""
import argparse
import json
import struct
from pathlib import Path

from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, STOP, machine


def generate(game):
    cpu = machine(game)
    write = cpu.mem_write
    read = cpu.mem_read
    for pc in (0x42e7, 0x43af, 0x9c1e):
        write(BASE + pc, b'\xc3')
    write(BASE + 0x9c23, b'\xc3')
    rows = []
    for speed in range(240, 255):
        write(0x908e, bytes([speed]))
        write(0x19e4, bytes(7))
        write(0x1c4d, bytes([0, 0, 2]))
        cpu.emu_start(BASE + 0x2577, BASE + 0x257e, count=1)
        assert read(0x1c4f, 1)[0] == 1
        write(0x1ca9, bytes(4))
        write(0x10, bytes(1))
        write(0x13d, bytes(1))
        for i in range(96):
            ticks = (0, 1, 2, 5, 12, 255, 256, 257)[i % 8]
            mode = int(i % 17 in (4, 5))
            key = (0, 74, 78)[i // 32]
            write(0x19e4, bytes([(read(0x19e4, 1)[0] + ticks) & 255]))
            write(0x4169, bytes([mode]))
            write(0x1c35, bytes([key, 0]))
            for pc in (0xa10b, 0x42bb, 0x9bf9):
                cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                write(0x80000, struct.pack('<I', STOP))
                cpu.emu_start(BASE + pc, STOP, count=100)
                assert cpu.reg_read(UC_X86_REG_EIP) == STOP
            rows.append([speed, i, ticks, mode, key, *read(0x19e4, 7), *read(0x1c4d, 3),
                         read(0x908e, 1)[0], read(0x10, 1)[0], read(0x13d, 1)[0],
                         struct.unpack('<I', read(0x1ca9, 4))[0]])
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), separators=(',', ':')) + '\n')
