"""C99. Leader loss through camera, notification, and next-tick defeat."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EBP, UC_X86_REG_EIP, UC_X86_REG_ESP
from point_order import relocate_tools
from verify_campaign_marks import BASE, machine


def generate(game):
    cpu = machine(game)
    shift, data = relocate_tools(cpu, game)
    w = cpu.mem_write
    entry = 0xefb + 19*14
    w(shift+entry, data[entry:entry+19])
    handler = struct.unpack_from('<I', data, entry+8)[0]
    w(shift+entry+8, struct.pack('<I', BASE+handler))
    digest = hashlib.sha256()
    cases = notices = 0
    for player, hp, timer, block, cell, layout in itertools.product(
            (0, 3, 6), (0, 1, 127, 128, 255), (-1, 1), (0, 1), (0, 7, 8, 63), range(4)):
        w(0x1972, bytes([player]))
        w(0x1974, struct.pack('<I', 0x40000))
        w(0x40004, struct.pack('<II', cell*32+31, cell*32))
        w(0x40019, bytes([hp]))
        w(0x1cad, struct.pack('<i', timer))
        w(0x19ea, bytes([block]))
        w(0x1ec6, bytes(1))
        w(0x1ccb+22*player, bytes([player]))
        w(0x18de, struct.pack('<II', 64, 32))
        w(0x1906, bytes(16))
        w(0x33c, b'\xa5'*784)
        w(0x1ca9, struct.pack('<I', 0xffffff00 if block else 100))
        queue = 0x9ae+245*player
        w(queue, (b'\xff'+bytes(13))*8)
        if layout == 1:
            w(queue, bytes([14]))
            w(queue+9, bytes([player]))
        if layout >= 2:
            for slot in range(5+layout):
                w(queue+14*slot, bytes([6]))
        for step in range(2):
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.reg_write(UC_X86_REG_EBP, 0x12345678)
            cpu.emu_start(BASE+0x44c0, BASE+0x4543, count=3000)
            assert cpu.reg_read(UC_X86_REG_EIP) == BASE+0x4543
            for at, size in [(0x1974,4), (0x1cad,4), (0x1ec6,1), (0x1ccb+22*player,1),
                             (0x1906,16), (0x33c,784), (queue,112)]:
                digest.update(cpu.mem_read(at, size))
            if step == 0:
                notices += any(cpu.mem_read(queue+14*i+1, 4) != bytes(4) for i in range(8))
            cases += 1
    return dict(events=cases, notices=notices, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(generate(parser.parse_args().game), indent=2))
