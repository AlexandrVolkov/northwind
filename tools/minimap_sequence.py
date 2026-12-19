"""C98. Consecutive full 4580 calls, retaining the previous hit and mode."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from analyze_executable import INNER_MZ, read_le_objects
from le3_references import references
from verify_campaign_marks import BASE, machine, run


def generate(game, frame=False):
    cpu = machine(game)
    w = cpu.mem_write

    def put(at, *values):
        w(at, struct.pack(f'<{len(values)}I', *values))

    raw = (game/'NORWIND.EXE').read_bytes()
    le, objects = read_le_objects(raw, INNER_MZ)
    shift = objects[2]['preferred_base']-objects[1]['preferred_base']
    for target, sites in references(raw, le, objects).items():
        for site in sites:
            if 0x4543 <= site < 0x4b03 or 0xe559 <= site < 0xe570:
                put(BASE+site, shift+target)
    if frame:
        handler = struct.unpack_from('<I', objects[2]['payload'], 0x14)[0]
        if handler != 0x4965:
            raise ValueError('Unexpected default map handler')
        put(shift+0x14, BASE+handler)
        put(shift+0xdce, shift+0x7f2)
        put(0x6ba, 0x50000-0x1a35)
        put(0x1942, 0x12345678)
    origin = 510 if frame else 310
    pool = 0x40000
    put(0x18ce, 0x20000, 0x23000, 0x26000, 0x29000, 48, 48)
    put(0x18ee, 0x2a000)
    put(0x18fe, 0x2d000)
    put(0x1c58, origin, 120)
    put(0x6aa, pool)
    put(0x6ce, 0x60000)
    put(0x1969, pool+64)
    put(shift+0xed20, 0 if frame else 0x50000)
    put(0x983+245, 192)
    put(0x988+245, 64)
    w(0x1972, b'\x01')
    w(0x1ca8, b'\x02')
    w(0x1c87, b'\x25')
    w(0x1986, b'\x01')
    w(0x198a, b'\x01')
    digest = hashlib.sha256()
    count = 0
    for mode in range(3):
        for group in range(2):
            for flags in (0, 4, 0x20020, 0x8000):
                for hidden in (0, 2):
                    w(shift, bytes(20))
                    w(shift+18, bytes([mode]))
                    w(0x1c89, bytes([group]))
                    w(0x19c0, b'\x48\x00\x00')
                    w(0x1a1b, b'\x42')
                    w(0x509df, bytes([1, 0, 37])+b'\xa5'*80)
                    w(pool, bytes(256))
                    for offset in (64, 128):
                        w(pool+offset+15, b'\x02')
                        put(pool+offset+16, 64)
                        w(pool+offset+27, b'\x25')
                    w(pool+195, b'\x02')
                    w(pool+224, b'\x02')
                    put(0x60040, flags)
                    put(0x26000+4*(48*12+10), 192)
                    w(0x29000+48*12+10, bytes([hidden]))
                    put(0x1906, 0, 0, 0, 0)
                    put(0x1946, 0)
                    put(0x1965, 0)
                    w(0x33c, bytes(784))
                    for x, y, buttons, enabled in [(10,12,0,1), (11,12,9,0), (11,12,9,1),
                                                    (10,12,17,1), (47,47,3,1), (0,0,3,1)]:
                        put(0x194d, origin+x, 120+y)
                        w(0x194b, bytes([buttons >> 3]))
                        w(0x193a, bytes([(buttons >> 1) & 3]))
                        w(0x1c60, bytes([enabled]))
                        run(cpu, 0x4543 if frame else 0x4580, 0, 0, 0)
                        if frame:
                            digest.update(cpu.mem_read(shift+0xed20, 4))
                        for at, size in [(shift,20), (0x1906,16), (0x1946,4), (0x1965,4),
                                         (0x19c0,3), (0x1a1b,1), (0x33c,784), (pool,256), (0x509df,83)]:
                            digest.update(cpu.mem_read(at, size))
                        count += 1
    return dict(cases=count, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--frame', action='store_true')
    args = parser.parse_args()
    print(json.dumps(generate(args.game, args.frame), indent=2))
