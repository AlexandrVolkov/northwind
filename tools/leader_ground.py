"""C99. WRK leader death through A758 and the ground item WRK initializer."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EIP
from leader_wrk import prepare
from point_order import relocate_tools
from verify_campaign_marks import BASE, STOP


def generate(game, ground_wrk=None):
    cpu, wrk = prepare(game)
    shift, data = relocate_tools(cpu, game)
    w = cpu.mem_write

    def put(at, value):
        w(at, struct.pack('<I', value))

    w(0x60000, (game/'ARMY__00.DAT').read_bytes()[2:])
    w(0x50000, ground_wrk if ground_wrk is not None else (game/'ARMY__00.WRK').read_bytes())
    put(0x6ce, 0x60000)
    put(0x6d3, 0x50000)
    put(0x6aa, 0x20000)
    w(shift+0x4191, data[0x4191:0x4191+36*25])
    w(0x6c6, bytes([3]))
    w(0x1972, bytes([1]))
    w(0x1cb5, bytes([1, 0, 2, 255]))
    record = bytes(14)+bytes([2,0])+struct.pack('<I', 50)+bytes(30)
    digest = hashlib.sha256()
    cases = created = 0
    for owner, item, filled in itertools.product(range(3), range(36), (0, 1309, 1310)):
        w(0x40003, struct.pack('<BII', owner, 0x2345, 0x7ff))
        put(0x1cad, 1)
        for p in range(3):
            w(0x1ccb+22*p, bytes([p]))
        base = 0x97a+245*owner
        put(base+5, 0x20000)
        put(base+9, filled*50)
        put(base+14, 0)
        w(0x20000, record*filled + bytes(65536-filled*50))
        inv = bytes((item+i) % 36 for i in range(20)) if not filled else bytes([item, 4])+bytes(18)
        w(base+205, inv)
        put(0x80000, STOP)
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.reg_write(UC_X86_REG_ESI, 0x40000)
        cpu.emu_start(wrk+0x116e, STOP, count=300000)
        assert cpu.reg_read(UC_X86_REG_EIP) == STOP
        for at, size in [(base+205,20), (base+9,4), (base+14,4), (0x20000,65536),
                         (0x1ccb+22*owner,1)]:
            digest.update(cpu.mem_read(at, size))
        end = int.from_bytes(cpu.mem_read(base+9, 4), 'little')
        created += end//50-filled
        cases += 1
    return dict(cases=cases, created=created, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(generate(parser.parse_args().game), indent=2))
