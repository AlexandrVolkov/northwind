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


def generate(game, finish=False, corpse=False):
    finish = finish or corpse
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
    if finish:
        put(0x6aa, 0x3ff80)
        put(0x6ba, 0x70000)
        put(0x18ee, 0x51000)
        put(0x18fe, 0x52000)
        w(0x3ffc0, bytes(cpu.mem_read(0x30040, 64)))
    if corpse:
        for army, address in [(0, 0xa0000), (2, 0xb0000)]:
            table = (game/f'ARMY__{army:02}.DAT').read_bytes()
            at = 2+struct.unpack_from('<H', table)[0]
            w(address, table[at:at+35])
            put(0x6d7+86*army, address)
        put(0x6d3, 0xc0000)
        w(0xc0000, (game/'ARMY__00.WRK').read_bytes())
        put(0x6d3+86*2, wrk)
        w(0x297e, bytes((i*73+19) & 255 for i in range(256)))
        put(0x6b2, 0xd0000)
        put(0x18e6, 1024)
        put(0x18ea, 1024)
        for site, slot, target in [(0x28c7,0xa1,0x982b), (0x28d1,0x19,0x9727),
                                    (0x2b15,0x109,0x9e41)]:
            assert cpu.mem_read(BASE+site+6, 4) == struct.pack('<I', target)
            put(BASE+site+6, BASE+target)
            cpu.emu_start(BASE+site, BASE+site+10, count=1)
    visits = []
    for site in (0x8a54, 0xa416, 0x43b0, 0x98db):
        cpu.hook_add(UC_HOOK_CODE, lambda _, address, *_args: visits.append(address-BASE),
                     begin=BASE+site, end=BASE+site)
    digest = hashlib.sha256()
    events = 0
    for hp, kind, facing, lost in itertools.product((0, 244, 245, 255), range(8 if finish else 4), range(8), range(2)):
        w(0x40000, bytes(64))
        w(0x40000, bytes([2, 0, 0, 1]))
        put(0x40004, 80)
        put(0x40008, 112)
        w(0x4000e, bytes([20, 0x37]))
        w(0x40017, bytes([((kind & 3) << 3) | (128 if kind >= 4 else 0), 0, hp]))
        w(0x40025, bytes([facing]))
        put(0x50000+98*4, 65536)
        put(0x1cad, 300)
        w(0x1ccb, bytes([255 if lost else 0]))
        w(0x1ce1, bytes([1]))
        if finish:
            put(0x40010, 64)
            put(0x983+245, 192)
            put(0x70000+0x1a35+0x19f9, 0)
            w(0x52000, bytes([1+lost]))
        if corpse:
            w(0x52000, bytes([0 if not lost else 3]))
            w(0xd0000, (b'\xff'+bytes(33))*962)
            put(0x19e0, 0xd0000)
            w(0x19eb, bytes([(facing*31+kind*13+hp) & 255]))
        for step in range(32 if finish else 6):
            run(cpu, wrk+entry-BASE, 0x100, 0, 0x40000)
            for at, size in [(0x40000,64), (0x50000+98*4,4), (0x1cad,4), (0x1ce1,1)]:
                digest.update(cpu.mem_read(at, size))
            if corpse:
                digest.update(cpu.mem_read(0xd0000, 68))
                digest.update(cpu.mem_read(0x19e0, 4))
                digest.update(cpu.mem_read(0x19eb, 1))
            events += 1
            if finish:
                digest.update(cpu.mem_read(0x983+245, 4))
                digest.update(cpu.mem_read(0x70000+0x1a35+0x19f9, 4))
                if cpu.mem_read(0x983+245, 4) == struct.pack('<I', 128):
                    break
        if finish and cpu.mem_read(0x983+245, 4) != struct.pack('<I', 128):
            raise ValueError('Leader still in pool')
    if finish:
        assert visits.count(0x98db) == 512
    result = dict(events=events, drops=visits.count(0x8a54), voices=visits.count(0xa416),
                clears=visits.count(0x43b0), frames=leader[72:83].hex(), sha256=digest.hexdigest())
    if corpse:
        result['random'] = list(cpu.mem_read(0x297e, 256))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--finish', action='store_true')
    parser.add_argument('--corpse', action='store_true')
    args = parser.parse_args()
    print(json.dumps(generate(args.game, args.finish, args.corpse), indent=2))
