"""C68. Replay C4CD, C591 and both template lookups; include the probe order."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EDX as DX, UC_X86_REG_EDI as DI,
                               UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP)
from verify_campaign_marks import machine, BASE, STOP


def generate(game):
    cpu = machine(game)
    w, reg = cpu.mem_write, cpu.reg_read
    w(0x6aa, struct.pack('<I', 0x40000))
    w(0x6ca+4, struct.pack('<I', 0x50000))
    w(0x18ce, struct.pack('<6I', 0x30000, 0x30100, 0x30200, 0, 8, 8))

    def visit(*_):
        digest.update(struct.pack('<I', reg(DI)-0x40000))

    cpu.hook_add(UC_HOOK_CODE, visit, begin=BASE+0xc5d0, end=BASE+0xc5d0)
    hashes = []
    for mode in range(4):
        digest = hashlib.sha256()
        for i in range(256):
            w(0x20004, struct.pack('<IIBB', (i%8)*32+13, (i//8%8)*32+3, 0, 0x80+i%3))
            w(0x50003, bytes([1+i%5, 1+i//5%5]))
            w(0x50040, bytes([8 if mode else 0]))
            w(0x50053, [bytes([224, 35]), bytes([61, 194])][mode-2] if mode >= 2 else bytes(2))
            w(0x30000, struct.pack('<192I', *[64*(1+j) if (j+i)%4 else 0 for j in range(192)]))
            for j in range(192):
                w(0x40000+64*(1+j)+23, bytes([64 if (j+i)%(3+mode*6) == 1 else 0]))
            w(0x80000, struct.pack('<I', STOP))
            cpu.reg_write(SI, 0x20000)
            cpu.reg_write(SP, 0x80000)
            cpu.emu_start(BASE+0xc4cd, STOP, count=2000)
            if reg(IP) != STOP:
                raise ValueError((i, mode))
            result = reg(DI)-0x40000 if reg(AX)&255 else 0
            if result and reg(DX) != 0x50000:
                raise ValueError('Unexpected template')
            digest.update(struct.pack('<I', result))
        hashes.append(digest.hexdigest())
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n', encoding='utf-8')
