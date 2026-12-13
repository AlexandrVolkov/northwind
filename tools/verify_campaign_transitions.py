"""C46: follow 3221 to the slot reload or main menu. Record service order across both callers."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_ESI, UC_X86_REG_EIP, UC_X86_REG_ESP)
from verify_campaign_marks import BASE, EXE_SHA256, machine

SERVICES = (0x3c61, 0x14201, 0xfec6, 0x371b, 0x37a8, 0x15450, 0x11460, 0x2cda,
            0x1cc4e, 0x1cc71, 0x1cc83, 0x3df2, 0x1894d, 0x1cbf7, 0x193a9, 0x6c66,
            0x19cd5, 0x19983, 0x1cca6, 0x18da5, 0x1a0dd, 0x1a0c2, 0x3db5, 0x114e8,
            0x1a10e, 0x3d67, 0x3d40, 0x1a0f2, 0x199a4, 0x186c6, 0x3eea, 0x18b2c, 0x14bb1)


def generate(game):
    cpu = machine(game)
    hashes = {}

    def service(uc, address, *_):
        nonlocal polls
        target = address-BASE
        arg = 0
        if target in (0x1cc83, 0x1cbf7):
            arg = uc.reg_read(UC_X86_REG_EAX)
        elif target in (0x1a0c2, 0x11460):
            arg = uc.reg_read(UC_X86_REG_EAX) & 255
        elif target in (0x6c66, 0x186c6):
            arg = uc.reg_read(UC_X86_REG_ESI)
        digest.update(struct.pack('<II', target, arg))
        digest.update(uc.mem_read(0x19ee, 4))
        if target == 0x114e8:
            polls += 1
            key = 0x39 if polls % 2 else 0
            if polls == 1+i%5:
                if i%4 < 2:
                    key = (1, 0x1c)[i%4]
                else:
                    uc.mem_write(0x9fcd, bytes([i%4-1]))
            uc.mem_write(0x1c35, struct.pack('<H', key))
        elif target in (0x30fa, 0x18c7f):
            uc.emu_stop()

    for addr in (*SERVICES, 0x30fa, 0x18c7f):
        if addr in SERVICES:
            cpu.mem_write(BASE+addr, b'\xf8\xc3' if addr in (0x1894d, 0x1a0dd) else b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, service, begin=BASE+addr, end=BASE+addr)
    for state in (4, 5, 255):
        digest = hashlib.sha256()
        for i in range(64):
            polls = 0
            cpu.mem_write(0x8000, struct.pack('<I', BASE+0x11f))
            cpu.mem_write(0x1ec6, bytes([state]))
            cpu.mem_write(0xa06e, b'\x01')
            cpu.mem_write(0x1972, bytes([i%16]))
            cpu.mem_write(0x9fcd, bytes([0, i%3]))
            cpu.mem_write(0xa0a7, b'\0')
            cpu.mem_write(0x90c9, struct.pack('<H', 0x3030+i))
            cpu.mem_write(0x2c2, bytes(2))
            cpu.mem_write(0x19ee, struct.pack('<I', 0x30000+i))
            cpu.mem_write(0xa087, struct.pack('<I', 0x50000+i))
            cpu.mem_write(0x9fa1, struct.pack('<I', 0x40000+i))
            cpu.reg_write(UC_X86_REG_ESP, 0x8000)
            cpu.emu_start(BASE+0x3221, BASE+0x3303, count=4000)
            ip = cpu.reg_read(UC_X86_REG_EIP)-BASE
            if ip not in (0x18c7f, 0x30fa):
                raise ValueError((state, i, hex(ip), polls))
            for address, count in [(0x1ec6, 1), (0x2c2, 2), (0x9fcd, 2), (0xa0a7, 1), (0x9fa1, 4)]:
                digest.update(cpu.mem_read(address, count))
        hashes[str(state)] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
