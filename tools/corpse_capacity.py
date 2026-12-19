"""C99. Effect allocation at pool capacity during corpse and blood creation."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EIP
from corpse_decay import prepare_effects
from verify_campaign_marks import BASE, STOP


def generate(game):
    cpu = prepare_effects(game)
    w = cpu.mem_write
    pool = 0xd0000
    limit = 0x7fde
    slots = limit//34+1
    digest = hashlib.sha256()
    cases = corpses = blood = 0
    for free, kind, terrain in itertools.product((0,1,2,slots),range(4),(0,2)):
        raw = bytearray(b'\x07'+bytes(33))*slots
        for slot in range(slots-free,slots):
            raw[slot*34] = 255
        w(pool,bytes(raw))
        w(0x19e0,struct.pack('<I',pool+slots*34 if free != slots else pool))
        w(0x52000,bytes([terrain]))
        w(0x19eb,bytes(1))
        w(0x40000,bytes(64))
        w(0x40001,struct.pack('<H',1000))
        w(0x40003,b'\x01')
        w(0x40017,bytes([kind << 3]))
        w(0x40025,b'\x07')
        w(0x80000,struct.pack('<IIII',STOP,0x40000,0,0))
        for reg,value in [(UC_X86_REG_EAX,2),(UC_X86_REG_EBX,1),(UC_X86_REG_ECX,80),
                          (UC_X86_REG_EDX,112),(UC_X86_REG_ESI,0),(UC_X86_REG_ESP,0x80000)]:
            cpu.reg_write(reg,value)
        cpu.emu_start(BASE+0x9727,STOP,count=30000)
        assert cpu.reg_read(UC_X86_REG_EIP)==STOP
        result = bytes(cpu.mem_read(pool,slots*34))
        corpses += result[::34].count(1)
        blood += result[::34].count(3)
        digest.update(result)
        digest.update(cpu.mem_read(0x19e0,4))
        digest.update(cpu.mem_read(0x19eb,1))
        cases += 1
    return dict(cases=cases,slots=slots,corpses=corpses,blood=blood,sha256=digest.hexdigest())


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--game',type=Path,required=True)
    print(json.dumps(generate(parser.parse_args().game),indent=2))
