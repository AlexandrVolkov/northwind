"""C6. Replay fog-dependent branches, transfer sizes and mask update in NORWIND.EXE."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_EIP, UC_X86_REG_ESP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    fog, obj = 0x30000, 0x40000
    digests = {k: hashlib.sha256() for k in ['5B1E', '67EA', 'AFBD', 'FBAC', 'FE02', '121D1']}

    def put(at, *words):
        cpu.mem_write(at, struct.pack('<'+'I'*len(words), *words))

    def run(start, end=STOP):
        cpu.reg_write(UC_X86_REG_ESP, 0x8000)
        cpu.emu_start(BASE+start, end, count=10000)
        if cpu.reg_read(UC_X86_REG_EIP) != end:
            raise ValueError(hex(start))

    # Collect branch destinations with a marker, before any downstream actions.
    for at, marker in [(0x5b38, 1), (0x5b44, 0), (0x6820, 0), (0x6824, 1)]:
        cpu.mem_write(BASE+at, bytes([0xb0, marker, 0xc3]))
    put(0x18ce, 0x50000, 0x60000, 0x70000, fog)
    for i in range(512):
        width, height = 16+i%13, 16+i%9
        player = i%16
        x, y = i*7%12, (i//7)%12
        cell = y*width+x
        put(0x18de, width, height)
        cpu.mem_write(0x1972, bytes([player]))
        cpu.mem_write(fog, bytes((j*37+i*11)&255 for j in range(width*height)))
        put(obj+4, x*32+3, y*32+7)
        cpu.mem_write(obj+0x17, bytes([128 if i%5 == 0 else 0, 0, 255 if i%7 == 0 else 1]))
        put(0x8000, STOP)
        cpu.reg_write(UC_X86_REG_EDI, obj)
        run(0x5b04)
        digests['5B1E'].update(bytes([cpu.reg_read(UC_X86_REG_EAX)&255]))

        for plane in range(3):
            put(0x50000+plane*0x10000+cell*4, 1+plane if (i//16) & (1 << plane) else 0)
        cpu.reg_write(UC_X86_REG_EAX, x)
        cpu.reg_write(UC_X86_REG_EBX, y)
        run(0x67bd)
        found = cpu.reg_read(UC_X86_REG_EAX)&255
        digests['67EA'].update(bytes([cpu.reg_read(UC_X86_REG_ESI) if found else 0]))

        put(0x8000, 0, y*32+7, x*32+3, player)
        run(0xafa6, BASE+0xafd1)
        digests['AFBD'].update(bytes([cpu.reg_read(UC_X86_REG_EAX)&255]))
        for key, end in [('FBAC', 0xfbbf), ('FE02', 0xfe15)]:
            run(int(key, 16), BASE+end)
            if cpu.reg_read(UC_X86_REG_EDX) != fog:
                raise ValueError(key)
            digests[key].update(struct.pack('<I', cpu.reg_read(UC_X86_REG_ECX)))
        put(0x8000, STOP)
        cpu.reg_write(UC_X86_REG_EDX, player)
        run(0x121c0)
        digests['121D1'].update(cpu.mem_read(fog, width*height))
    return dict(source_sha256=EXE_SHA256, cases=512, hashes={k: h.hexdigest() for k,h in digests.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
