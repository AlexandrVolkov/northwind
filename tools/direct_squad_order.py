"""C98. Execute the button at 616F, mode zero, through 622F and B8A2."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from verify_campaign_marks import BASE, machine, run


def generate(game):
    cpu = machine(game)
    w = cpu.mem_write

    def put(at, value):
        w(at, struct.pack('<I', value))

    pool, widget = 0x40000, 0x9000
    put(0x6aa, pool)
    put(0x1969, pool+64)
    put(0xdce, 0x7f2)
    w(0x1c87, b'\x25')
    calls = []
    cpu.hook_add(UC_HOOK_CODE, lambda *_: calls.append(1), begin=BASE+0xb8a2, end=BASE+0xb8a2)
    digest = hashlib.sha256()
    cases = 0
    for player in (0, 1, 3, 7):
        w(0x1972, bytes([player]))
        for slot in range(6):
            for mode in range(4):
                for state in (0, 1, 3, 9):
                    for key in (0, 0x23, 0x123):
                        w(2, bytes([2, 9]))
                        w(18, b'\x02')
                        w(0x1a1b, b'\x42')
                        w(0x19c0, b'\x58\x00\x00')
                        w(0x1c89, bytes([mode != 0]))
                        put(0x983+245*player, 1088)
                        put(0x988+245*player, 1088 if mode == 2 else 64)
                        w(0x1c35, struct.pack('<H', key))
                        w(0x1978+slot*12+9, b'\x23\x00')
                        w(widget, bytes([0, 43, slot, state])+bytes(26))
                        w(pool, b'\xa5'*1152)
                        for j in range(16):
                            obj = pool+64*(j+1)
                            w(obj+15, bytes([1 << (j % 8)]))
                            put(obj+16, 64)
                            w(obj+20, bytes([0xf4 ^ j]))
                            w(obj+27, bytes([38 if mode == 3 or j < 8 else 37]))
                        run(cpu, 0x616f, 0, 0, widget)
                        for at, size in [(2,2), (18,1), (0x19c0,3), (0x1a1b,1),
                                         (widget+2,2), (widget+26,2), (pool,1152)]:
                            digest.update(cpu.mem_read(at, size))
                        cases += 1
    return dict(cases=cases, calls=len(calls), sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(generate(parser.parse_args().game), indent=2))
