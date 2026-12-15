"""C58. Verify all writes of LE:1 9F38, including both planes of the tile cache."""
import argparse
import hashlib
import json
from pathlib import Path

from verify_fog_raster import FogOracle, exploration
from verify_campaign_marks import EXE_SHA256


def generate(game):
    o = FogOracle(game)
    cpu = o.cpu
    cases = []
    for width, height in [(14, 14), (15, 18), (33, 27), (160, 160), (14, 18), (19, 14)]:
        for x, y in [(0, 0), (width-14, 0), (0, height-14), (width-14, height-14),
                     ((width-14)//2, (height-14)//2)]:
            for player in (0, 3, 7, 8):
                cases.append([width, height, x, y, player, len(cases)%3])
    sums = {k: hashlib.sha256() for k in ('cache', 'pixels', 'scratch')}
    o.put32(0x18da, o.MAP)
    # Invalid object plane pointers would fault if this pass tried to read them.
    o.put32(0x18ce, 0xffffffff, 0xffffffff, 0xffffffff)
    for width, height, x, y, player, salt in cases:
        o.put32(0x18de, width, height)
        o.put32(0x1906, x, y)
        cpu.mem_write(0x1972, bytes([player]))
        cpu.mem_write(o.MAP-256, bytes([255])*(width*height+512))
        cpu.mem_write(o.MAP, exploration(width, height, salt))
        cpu.mem_write(o.FRAME, bytes((i*37+19*salt)&255 for i in range(256))*1200)
        cpu.mem_write(0x33c, bytes(range(256))*3+bytes(range(16)))
        o.run()
        sums['cache'].update(cpu.mem_read(0x33c, 784))
        sums['pixels'].update(cpu.mem_read(o.FRAME, 640*480))
        sums['scratch'].update(cpu.mem_read(0x1f45, 256))
        sums['scratch'].update(cpu.mem_read(0x1f41, 2))
        if int.from_bytes(cpu.mem_read(0x1f31, 4), 'little') != o.FRAME+0x2810+448*640:
            raise ValueError('Unexpected framebuffer pointer')
    return dict(exe=EXE_SHA256, cases=cases, **{k: v.hexdigest() for k, v in sums.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
