"""C77. Execute 183BA and 1847A with independent LE:3 relocation."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EBP
from analyze_executable import INNER_MZ, read_le_objects
from music_source import checked_fixup
from verify_campaign_marks import BASE, machine, run


def generate(game):
    cpu = machine(game)
    raw = (game/'NORWIND.EXE').read_bytes()
    le, objects = read_le_objects(raw, INNER_MZ)
    shift = objects[2]['preferred_base']-objects[1]['preferred_base']
    for site, offset in [(0x183bf, 0x9a84), (0x183ca, 0x9a90), (0x183dd, 0x9a88),
                         (0x183e8, 0x9a94), (0x18413, 0x9a90), (0x18421, 0x9a8c),
                         (0x18485, 0x9b49)]:
        checked_fixup(raw, le, site, 3, offset)
        cpu.mem_write(BASE+site, struct.pack('<I', shift+offset))
    context, output = 0x40000, shift+0x9b49
    digest = hashlib.sha256()
    count = 0
    for flags in range(4):
        for width in (4, 5, 6, 7, 320, 639, 640, 644):
            for height in (4, 5, 6, 7, 200, 479, 480, 484):
                x = -1 if flags & 1 else 17
                y = -1 if flags & 2 else 23
                cpu.mem_write(shift+0x9a84, struct.pack('<iiIII', x, y, 0x90000, 640, 480))
                cpu.mem_write(context+4, struct.pack('<II', width, height))
                cpu.mem_write(context+0x3f0, b'\xaa'*50)
                cpu.mem_write(output-1, b'\x55'*34)
                cpu.reg_write(UC_X86_REG_EBP, context)
                run(cpu, 0x183ba, 0, 0, 0)
                run(cpu, 0x1847a, 0, 0, 0)
                header = cpu.mem_read(context+0x3f0, 50)
                copied = cpu.mem_read(output-1, 34)
                if header[0] != 170 or header[-1] != 170 or copied != b'\x55'+header[17:49]+b'\x55':
                    raise ValueError('Geometry bounds or copy')
                digest.update(header)
                digest.update(copied)
                count += 1
    return dict(cases=count, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(generate(parser.parse_args().game), indent=2))
