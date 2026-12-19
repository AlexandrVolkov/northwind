"""C98. Minimap target selection through the original B851 member loop."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from analyze_executable import INNER_MZ, read_le_objects
from music_source import checked_fixup
from verify_campaign_marks import BASE, machine, run


def generate(game):
    cpu = machine(game)
    w = cpu.mem_write

    def put(at, value):
        w(at, struct.pack('<I', value))

    raw = (game/'NORWIND.EXE').read_bytes()
    le, objects = read_le_objects(raw, INNER_MZ)
    shift = objects[2]['preferred_base']-objects[1]['preferred_base']
    for site, target in [(0x4659, 18), (0x478f, 19), (0x47b0, 5), (0x47bd, 13),
                         (0x4824, 19), (0x4941, 2), (0x4948, 3), (0x494f, 18)]:
        checked_fixup(raw, le, site, 3, target)
        put(BASE+site, shift+target)

    pool = 0x40000
    put(0x6aa, pool)
    put(0x1969, pool+64)
    w(0x1972, b'\x03')
    w(0x1c87, b'\x25')
    put(0x983+245*3, 640)
    digest = hashlib.sha256()
    count = 0
    for mode in range(3):
        for target in range(5):
            for kind in range(16):
                for buttons in (0, 1, 8, 9):
                    for slot in (0x40, 0x48, 0x58, 0x78):
                        w(shift+2, b'\x03\x04')
                        put(shift+5, (0, pool+64, pool+128, pool+192, pool+256)[target])
                        w(shift+13, bytes([kind]))
                        w(shift+18, bytes([2, buttons]))
                        put(0x1946, 0)
                        put(0x1965, 0)
                        w(0x19c0, bytes([slot, 0, 0]))
                        w(0x1a1b, b'\x42')
                        w(0x1c89, bytes([mode != 0]))
                        put(0x988+245*3, 640 if mode == 2 else 64)
                        w(pool, b'\xa5'*704)
                        for j in range(1, 10):
                            obj = pool+64*j
                            w(obj+3, bytes([4 if j == 4 else 3]))
                            w(obj+15, bytes([1 << (j % 8)]))
                            put(obj+16, 64)
                            w(obj+27, bytes([38 if j == 3 else 37]))
                        run(cpu, 0x4658, 0, 0, 0)
                        for at, length in [(shift+2, 18), (0x1946, 4), (0x1965, 4),
                                           (0x19c0, 3), (0x1a1b, 1), (pool, 704)]:
                            digest.update(cpu.mem_read(at, length))
                        count += 1
    return dict(cases=count, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(generate(parser.parse_args().game), indent=2))
