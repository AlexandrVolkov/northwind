"""C94. Hash the sequence of actual ESI offsets returned by 1E133."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_ESI
from verify_campaign_marks import machine, run


def generate(game):
    cpu = machine(game)
    base = 0x200000
    cpu.mem_map(base, 0x600000)
    rows = {}
    for path in sorted(game.glob('*.SPR')):
        data = path.read_bytes()
        cpu.mem_write(base, data)
        count, = struct.unpack_from('<H', data)
        digest = hashlib.sha256()
        for index in range(count):
            run(cpu, 0x1e133, index, 0, base)
            pos = cpu.reg_read(UC_X86_REG_ESI) - base
            if not 2+3*count <= pos < len(data):
                raise ValueError((path.name, index, pos))
            digest.update(struct.pack('<I', pos))
        rows[path.name] = [count, digest.hexdigest()]
    if len(rows) != 10:
        raise ValueError('Expected all ten SPR files')
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(generate(args.game), indent=2))
