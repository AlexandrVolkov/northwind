"""C98. Execute the original minimap modes 0 and 1 through RET."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from verify_campaign_marks import machine, run


def generate(game):
    cpu = machine(game)
    w = cpu.mem_write

    def put(at, *values):
        w(at, struct.pack(f'<{len(values)}I', *values))

    put(0x18de, 64, 48)
    put(0x1c58, 310, 120)
    put(0x1969, 0x40000)
    put(0xed20, 0x50000)
    digest = hashlib.sha256()
    positions = [(0, 0), (6, 7), (7, 8), (10, 12), (56, 40), (57, 41), (63, 47)]
    count = 0
    for mode in range(2):
        for buttons in range(32):
            for group in range(3):
                for enabled in range(3):
                    for x, y in positions:
                        w(2, bytes([17, 19]))
                        w(18, bytes([mode, buttons]))
                        w(0x33b, b'\xa5'*786)
                        put(0x1906, 3, 5, 96, 160)
                        put(0x1946, 0)
                        put(0x194d, 310+x, 120+y)
                        put(0x1965, 0)
                        w(0x1986, bytes([enabled != 0]))
                        w(0x198a, bytes([enabled]))
                        w(0x19c0, bytes([0x58, 0, 0]))
                        w(0x1a1b, b'\x42')
                        w(0x1c87, bytes([37, 0, group != 0]))
                        w(0x40000, b'\xa5'*64)
                        w(0x509df, bytes([1, 0, 38 if group == 2 else 37])+b'\xa5'*80)
                        run(cpu, 0x4658, 0, 0, 0)
                        for at, length in [(2, 2), (18, 2), (0x33b, 786), (0x1906, 16),
                                           (0x1946, 4), (0x1965, 4), (0x19c0, 3), (0x1a1b, 1),
                                           (0x40000, 64), (0x509df, 83)]:
                            digest.update(cpu.mem_read(at, length))
                        count += 1
    return dict(cases=count, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(generate(parser.parse_args().game), indent=2))
