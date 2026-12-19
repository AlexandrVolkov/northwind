"""C99. Six AH=1 calls from the ARMY__02.DAT leader script entry."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from leader_wrk import prepare
from point_order import relocate_tools
from verify_campaign_marks import BASE, run


def generate(game):
    cpu, wrk = prepare(game)
    relocate_tools(cpu, game)
    w = cpu.mem_write
    dat = (game/'ARMY__02.DAT').read_bytes()[2:]
    leader = dat[20*171:21*171]
    entry = struct.unpack_from('<I', leader, 59)[0]
    w(0x60000, dat)

    def put(at, value):
        w(at, struct.pack('<I', value))

    for site, target in [(0x2aa7,0x90e9), (0x2ab1,0x8227), (0x2b97,0x89f1)]:
        assert cpu.mem_read(BASE+site+6, 4) == struct.pack('<I', target)
        put(BASE+site+6, BASE+target)
        cpu.emu_start(BASE+site, BASE+site+10, count=1)
    put(0x6ce+86*2, 0x60000)
    put(0x1c49, 0x60000+20*171)
    put(0x18de, 32)
    put(0x18ce, 0x50000)
    put(0x273f, 0x101)
    w(0x6c6, bytes([2]))
    w(0x1972, bytes([1]))
    w(0x1cb5, bytes([1,0,255]))
    # A live template 2 satisfies 1ECA0 in the owner's chain.
    put(0x6aa, 0x30000)
    put(0x983+245, 128)
    put(0x988+245, 64)
    w(0x30040, bytes([2]))
    w(0x3004e, bytes([2]))
    put(0x30050, 64)
    w(0x30054, bytes([1]))
    w(0x30059, bytes([1]))
    visits = []
    for site in (0x8a54, 0xa416, 0x43b0):
        cpu.hook_add(UC_HOOK_CODE, lambda _, address, *_args: visits.append(address-BASE),
                     begin=BASE+site, end=BASE+site)
    digest = hashlib.sha256()
    events = 0
    for hp, kind, facing, lost in itertools.product((0, 244, 245, 255), range(4), range(8), range(2)):
        w(0x40000, bytes(64))
        w(0x40000, bytes([2, 0, 0, 1]))
        put(0x40004, 80)
        put(0x40008, 112)
        w(0x4000e, bytes([20, 0x37]))
        w(0x40017, bytes([kind << 3, 0, hp]))
        w(0x40025, bytes([facing]))
        put(0x50000+98*4, 65536)
        put(0x1cad, 300)
        w(0x1ccb, bytes([255 if lost else 0]))
        w(0x1ce1, bytes([1]))
        for step in range(6):
            run(cpu, wrk+entry-BASE, 0x100, 0, 0x40000)
            for at, size in [(0x40000,64), (0x50000+98*4,4), (0x1cad,4), (0x1ce1,1)]:
                digest.update(cpu.mem_read(at, size))
            events += 1
    return dict(events=events, drops=visits.count(0x8a54), voices=visits.count(0xa416),
                clears=visits.count(0x43b0), frames=leader[72:83].hex(), sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(generate(parser.parse_args().game), indent=2))
