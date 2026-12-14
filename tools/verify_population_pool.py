"""C69. Execute D453, 68BD, 219C3 and D40C with up to 16 linked owner chains."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP
from verify_campaign_marks import machine, BASE, STOP


def generate(game):
    cpu = machine(game)
    w = cpu.mem_write

    def put(addr, value):
        w(addr, struct.pack('<I', value))

    put(0x6aa, 0x40000)
    put(0x18de, 72)
    put(0x18e2, 56)
    for army in range(2):
        base = 0x50000+army*1024
        put(0x6ca+army*86+4, base)
        for kind, flags in enumerate([8, 0x108, 0x28, 0]):
            p = base+kind*171
            put(p+0x40, flags)
            w(p+0x46, bytes([army]))
            put(p+0x78, 32+army*33)
            put(p+0x88, kind+army)

    hashes = []
    for count in (2, 7, 16):
        digest = hashlib.sha256()
        w(0x6c6, bytes([count]))
        for i in range(128):
            put(0x1ca9, (i%8)*128)
            for owner in range(count):
                p = 0x97a+245*owner
                w(p, bytes([owner+i])*245)
                pos = owner*1024+32
                put(p+14, pos)
                put(p+0x24, i%4)
                for j in range((owner+i)%10):
                    obj = 0x40000+pos
                    step = 48+(j%3)*13
                    w(obj, bytes([(owner+j)%2]))
                    w(obj+14, bytes([(j+i)%4]))
                    w(obj+25, bytes([[0, 1, 2, 127, 128][(i+owner+j)%5]]))
                    put(obj+4, ((i+j*17)%72)*32)
                    put(obj+8, ((owner+j*13)%56)*32)
                    put(obj+16, step)
                    pos += step
                put(p+9, pos)
            for entry in (0xd453, 0xd40c):
                put(0x80000, STOP)
                cpu.reg_write(SP, 0x80000)
                cpu.emu_start(BASE+entry, STOP, count=20000)
                if cpu.reg_read(IP) != STOP:
                    raise ValueError((entry, i))
                digest.update(cpu.mem_read(0x97a, count*245))
                digest.update(cpu.mem_read(0x1c6e, 16))
        hashes.append(digest.hexdigest())
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n', encoding='utf-8')
