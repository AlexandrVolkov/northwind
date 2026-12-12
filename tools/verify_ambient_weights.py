"""Compare LE:1 1495C and 149C3 on all shipped MAP2/SEG2 pairs."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    cpu.mem_write(0x18ee, struct.pack('<I', 0x20000))
    cpu.mem_write(0x18fe, struct.pack('<I', 0x40000))
    hashes = {}
    for number in [*range(1, 11), 21, 22, 0]:
        raw = (game/f'MAP_{number or 1}.MAP').read_bytes()
        w, h = struct.unpack_from('<II', raw, 17)
        seg = (game/Path(raw[4:17].split(b'\0')[0].decode('ascii')).name.upper()).read_bytes()
        count, = struct.unpack_from('<I', seg, 4)
        if raw[:4] != b'MAP2' or seg[:4] != b'SEG2' or (w, h) != (128, 128):
            raise ValueError(number)
        cpu.mem_write(0x18de, raw[17:25])
        cpu.mem_write(0x20000, raw[25:])
        cpu.mem_write(0x40000, seg[21+count:21+9*count])
        if number == 0:
            # A 24x24 rectangle with 0..15 occurrences per bin and a saturated last bin.
            cells = [15]* (w*h)
            for n in range(120):
                cells[n//24*w+n%24] = next(k for k in range(16) if n < k*(k+1)//2)
            cpu.mem_write(0x20000, struct.pack('<16384I', *cells))
            cpu.mem_write(0x40000, b''.join(struct.pack('<Q', k<<12) for k in range(16)))
        digest = hashlib.sha256()
        cpu.mem_write(0x6bcf, bytes(32)+bytes([255])*8)
        for i in range(300):
            x, y = [(0, 0), (113, 113), (0, 113), (113, 0), (12, 5),
                    (i*23%114, i*37%114)][min(i, 5)]
            if number == 0 and i%3 == 0:
                x, y = 12, 5
            cpu.mem_write(0x1906, struct.pack('<II', x, y))
            cpu.mem_write(0x9091, bytes([int(i%17 != 6), int(i%19 != 7)]))
            if i%13 == 8:
                cpu.mem_write(0x1906, bytes(cpu.mem_read(0x6bef, 8)))
            cpu.reg_write(UC_X86_REG_ESP, 0x8000)
            cpu.emu_start(BASE+0x1495c, STOP, count=30000)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x8004:
                raise ValueError((number, i))
            digest.update(cpu.mem_read(0x6bcf, 40))
        hashes[str(number)] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
