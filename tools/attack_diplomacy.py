"""C98. Run two attack clicks with the real EDD5 table and the war handler."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EBP
from point_order import relocate_tools
from verify_campaign_marks import BASE, machine, run


def generate(game, third=False):
    cpu = machine(game)
    shift, data = relocate_tools(cpu, game)
    w = cpu.mem_write

    def put(at, value):
        w(at, struct.pack('<I', value))

    count = 3 if third else 2
    if third:
        w(shift+0xddb, data[0xddb:0xe23])
        # EFEC stores the CS-relative address of the deferred return.
        put(BASE+0xefee, BASE+0xeff9)
    for kind in (5, 20, 21, 22, 23, 147):
        entry = 0xefb+19*kind
        w(shift+entry, data[entry:entry+19])
        put(shift+entry+8, BASE+struct.unpack_from('<I', data, entry+8)[0])
    w(BASE+0xa4a9, bytes([195]))
    wars = []
    cpu.hook_add(UC_HOOK_CODE, lambda *_: wars.append(1), begin=BASE+0xf000, end=BASE+0xf000)
    put(0x6aa, 0x30000)
    put(0x6ba, 0x50000)
    w(0x6c6, bytes([count]))
    put(0x1969, 0x40000)
    w(0x19c0, bytes([80]))
    digest = hashlib.sha256()
    cases = orders = 0
    inputs = itertools.product(
            range(2), range(2), (0, 2499, 2500, 2501, 9000), (17, 0xffffff00), range(5))
    if third:
        inputs = itertools.product(range(2), range(2), (9000,), (17,), range(36))
    for player, dead, reputation, tick, layout in inputs:
        other = 1-player
        w(0x1972, bytes([player]))
        w(0x42003, bytes([other]))
        w(0x40000, b'\xfe'*64)
        w(shift+2, struct.pack('<BBBIIBIB', 2, 7, 9, 0x42000, 0, 2, 0, 2))
        w(0x19c2, bytes(1))
        put(0x1ca9, tick)
        for p in range(count):
            base = 0x97a+245*p
            w(base, bytes(245))
            queue = base+52
            w(queue, (b'\xff'+bytes(13))*8)
            if third and p == 2:
                w(base+185+player, bytes([layout % 6]))
                w(base+185+other, bytes([layout // 6]))
            if p == player and not third:
                if layout in (1, 2):
                    for slot in range(7 if layout == 1 else 8):
                        w(queue+14*slot, bytes([6]))
                if layout in (3, 4):
                    w(queue, bytes([147 if layout == 3 else 5]))
                    w(queue+9, bytes([player if layout == 3 else other]))
            stats = 0x50000+0x1a35*p
            w(stats+5, bytes([dead if p == (2 if third else other) else 0]))
            put(stats+115, reputation)
        for step in range(2):
            cpu.reg_write(UC_X86_REG_EBP, 0x12345678)
            run(cpu, 0x4e40, 0, 0, 0)
            for at, size in [(shift+2,17), (0x19c2,1), (0x40000,64)]:
                digest.update(cpu.mem_read(at, size))
            for p in range(count):
                base = 0x97a+245*p
                for at, size in [(base+18,4), (base+185,count), (base+52,112), (0x50000+0x1a35*p+115,4)]:
                    digest.update(cpu.mem_read(at, size))
            cases += 1
            orders += cpu.mem_read(0x40014, 1)[0] == 0x56
    result = dict(events=cases, orders=orders, wars=len(wars), sha256=digest.hexdigest())
    if third:
        result['reaction_base'] = shift+0xddb
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--third', action='store_true')
    args = parser.parse_args()
    print(json.dumps(generate(args.game, args.third), indent=2))
