"""C99. Full corpse and blood decay through 96CD and the original WRK tables."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EDI
from leader_wrk import prepare
from point_order import relocate_tools
from verify_campaign_marks import BASE, run


def prepare_effects(game):
    cpu, wrk = prepare(game)
    relocate_tools(cpu, game)
    w = cpu.mem_write
    def put(at, value):
        w(at, struct.pack('<I', value))
    for army, address, code in [(0,0xa0000,0xc0000),(2,0xb0000,wrk)]:
        dat = (game/f'ARMY__{army:02}.DAT').read_bytes()
        at = 2+struct.unpack_from('<H',dat)[0]
        w(address,dat[at:at+35])
        put(0x6d7+86*army,address)
        put(0x6d3+86*army,code)
    w(0xc0000,(game/'ARMY__00.WRK').read_bytes())
    for site, target in [(0x28c7,0x982b),(0x28d1,0x9727),(0x2b15,0x9e41)]:
        put(BASE+site+6,BASE+target)
        cpu.emu_start(BASE+site,BASE+site+10,count=1)
    put(0x6b2,0xd0000)
    put(0x18de,32)
    put(0x18e6,1024)
    put(0x18ea,1024)
    put(0x18ee,0x51000)
    put(0x18fe,0x52000)
    put(0x18ce,0x50000)
    w(0x297e,bytes([0x93]))
    return cpu


def generate(game):
    cpu = prepare_effects(game)
    w = cpu.mem_write
    def put(at, value):
        w(at, struct.pack('<I', value))
    digest=hashlib.sha256()
    events=freed=0
    for kind, facing in itertools.product(range(4),(0,3,7)):
        w(0xd0000,(b'\xff'+bytes(33))*962)
        put(0x19e0,0xd0000)
        w(0x19eb,bytes(1))
        w(0x40000,bytes(64))
        w(0x40001,struct.pack('<H',1000))
        w(0x40003,bytes([1]))
        w(0x40017,bytes([kind << 3]))
        w(0x40025,bytes([facing]))
        cpu.reg_write(UC_X86_REG_ECX,80)
        cpu.reg_write(UC_X86_REG_EDX,112)
        cpu.mem_write(0x80004,struct.pack('<III',0x40000,0,0))
        run(cpu,0x9727,2,1,0)
        for tick in range(2402):
            active = tick % 101 != 0
            w(0x1c4e,bytes([active]))
            run(cpu,0x96cd,0,0,0)
            digest.update(cpu.mem_read(0xd0000,68))
            digest.update(cpu.mem_read(0x19e0,4))
            events+=1
        # 2378 active ticks, both stages still have a few ticks or are already free.
        for tick in range(30):
            w(0x1c4e,b'\x01')
            run(cpu,0x96cd,0,0,0)
            digest.update(cpu.mem_read(0xd0000,68))
            digest.update(cpu.mem_read(0x19e0,4))
            events+=1
        freed += cpu.mem_read(0xd0000,1)==b'\xff' and cpu.mem_read(0xd0022,1)==b'\xff'
    return dict(events=events,freed=freed,sha256=digest.hexdigest())


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--game',type=Path,required=True)
    print(json.dumps(generate(parser.parse_args().game),indent=2))
