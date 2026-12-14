"""C66. Run D2D1 including 4409 on all three occupancy planes."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_ECX as CX,
                               UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP)
from verify_campaign_marks import machine, BASE, STOP


def generate(game):
    cpu = machine(game)
    w = cpu.mem_write
    w(0x6aa, struct.pack('<I', 0x40000))
    w(0x18ce, struct.pack('<5I', 0x30000, 0x30100, 0x30200, 0, 8))
    hashes = []
    for mode in (0, 1, 255):
        digest = hashlib.sha256()
        for i in range(256):
            w(0x273f, bytes([1+i%5, 1+i//5%5]))
            w(0x20004, struct.pack('<IIBB', 128+i%32, 128, 0, 0x80+i%3))
            w(0x30000, struct.pack('<192I', *[64*((j*3+i)%7) for j in range(192)]))
            pool = bytearray((i+7*j)&255 for j in range(448))
            for j in range(7):
                pool[64*j+25] = [0, 1, 127, 128, 255][(i+j)%5]
            w(0x40000, bytes(pool))
            w(0x80000, struct.pack('<I', STOP))
            for r, v in [(AX, 64*(i%3)), (BX, 64*(i//3%4)), (CX, i*256+mode),
                         (SI, 0x20000), (SP, 0x80000)]:
                cpu.reg_write(r, v)
            cpu.emu_start(BASE+0xd2d1, STOP, count=2000)
            if cpu.reg_read(IP) != STOP:
                raise ValueError((mode, i))
            digest.update(struct.pack('<I', cpu.reg_read(AX)))
            digest.update(cpu.mem_read(0x30000, 768))
            digest.update(cpu.mem_read(0x40000, 448))
        hashes.append(digest.hexdigest())
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n', encoding='utf-8')
