"""C54: execute 12588 -> 12546 -> A758 and 12406 with the actual army zero scripts."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDI,
                               UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_EFLAGS)
from analyze_executable import read_le_objects, INNER_MZ
from verify_campaign_marks import BASE, STOP, machine, EXE_SHA256


def generate(game):
    cpu = machine(game)
    ds = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    dat = (game/'ARMY__00.DAT').read_bytes()[2:]
    wrk = (game/'ARMY__00.WRK').read_bytes()
    w, read = cpu.mem_write, cpu.mem_read
    w(0x40000, dat)
    w(0x50000, wrk)
    w(0x4191, ds[0x4191:0x4191+36*25])

    def put(address, value):
        w(address, struct.pack('<I', value))

    def run(entry):
        put(0x80000, STOP)
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE+entry, STOP, count=60000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP:
            raise ValueError(entry)

    put(0x6aa, 0x20000)
    put(0x6ce, 0x40000)
    put(0x6d3, 0x50000)
    digest = hashlib.sha256()
    templates = {}
    visits = 0
    for item in range(36):
        t = ds[0x419d+25*item]
        if t:
            d = dat[t*171:(t+1)*171]
            templates[t] = [d[0], d[0x45], int.from_bytes(d[0x48:0x4a], 'little'),
                            int.from_bytes(d[0x3b:0x3f], 'little'), d[0x77]&3]
        for slot in range(20):
            owner = slot%3
            p = 0x97a+owner*245
            full = slot == 19
            put(p+5, 0x20000)
            put(p+9, 65500 if full else 0)
            put(p+14, 0)
            if full:
                w(0x20000, (bytes(14)+bytes([2,0])+struct.pack('<I', 50)+bytes(30))*1310)
            w(p+0xcd, bytes(slot)+bytes([item])+bytes(19-slot))
            cpu.reg_write(UC_X86_REG_EAX, owner<<8)
            cpu.reg_write(UC_X86_REG_ECX, (255-slot)<<8 | item)
            run(0x12588)
            digest.update(read(p+0xcd, 20))
            digest.update(read(p+9, 4))
            if not t or full:
                continue
            digest.update(read(0x20000, 50))
            cpu.reg_write(UC_X86_REG_EDI, 0x20000)
            run(0x12406)
            if not cpu.reg_read(UC_X86_REG_EFLAGS)&64:
                raise ValueError((item, slot))
            digest.update(bytes([cpu.reg_read(UC_X86_REG_EAX)&255]))
            digest.update(read(0x20000, 50))
            visits += 1
    return dict(exe=EXE_SHA256, dat=hashlib.sha256(dat).hexdigest(), wrk=hashlib.sha256(wrk).hexdigest(),
                templates=templates, visits=visits, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
