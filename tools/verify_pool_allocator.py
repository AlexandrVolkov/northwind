"""C67. Test A758 at 64 KiB and verify that a hole can rescue a full chain."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_ECX as CX,
                               UC_X86_REG_EDX as DX, UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP)
from verify_campaign_marks import machine, BASE, STOP


def generate(game):
    cpu = machine(game)
    w = cpu.mem_write

    def put(addr, value):
        w(addr, struct.pack('<I', value))

    put(0x6aa, 0x40000)
    put(0x6ca+4, 0x20000)
    put(0x6ca+9, 0x60000)
    w(0x60030, b'\xc3')
    w(0x20000, b'\x40')
    hashes = []
    for gap in (0, 64):
        for size in (63, 64, 65):
            row = 0x20000+171
            w(row, bytes([size]))
            put(row+0x3b, 0x30)
            w(row+0x45, b'\x45')
            w(row+0x48, b'\x34\x12')
            w(0x40000, bytes(0x10000))
            for i in range(1023):
                put(0x40000+i*64+16, 64+(gap if i == 1 else 0))
            put(0x97a+5, 0x40000)
            put(0x97a+9, 1023*64)
            put(0x97a+14, 0)
            w(0x80000, struct.pack('<4I', STOP, 11, 12, 13))
            for r, v in [(AX, 0), (BX, 0x201), (CX, 333), (DX, 444), (SP, 0x80000)]:
                cpu.reg_write(r, v)
            cpu.emu_start(BASE+0xa758, STOP, count=30000)
            if cpu.reg_read(IP) != STOP:
                raise ValueError((size, gap))
            digest = hashlib.sha256(cpu.mem_read(0x40000, 65536))
            digest.update(cpu.mem_read(0x97a+9, 4))
            digest.update(bytes([cpu.reg_read(AX)&255]))
            hashes.append(digest.hexdigest())
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n', encoding='utf-8')
