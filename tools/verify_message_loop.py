"""C42: 1C3F6 message modal. Check service order, coordinates, input and exit."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EDI,
                               UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EIP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    digest = hashlib.sha256()

    def capture():
        digest.update(cpu.mem_read(0x1939, 20))
        digest.update(cpu.mem_read(0x1c34, 6))

    def call(uc, address, *_):
        nonlocal frame
        service = address-BASE
        digest.update(struct.pack('<I', service))
        if service == 0x156c5:
            digest.update(struct.pack('<I', uc.reg_read(UC_X86_REG_ESI)))
            uc.reg_write(UC_X86_REG_ECX, i*7)
        elif service == 0x18ec5:
            digest.update(struct.pack('<IB', uc.reg_read(UC_X86_REG_EDI), uc.reg_read(UC_X86_REG_EAX) & 255))
            capture()
        elif service == 0x6c66:
            digest.update(struct.pack('<III', *(uc.reg_read(r) for r in
                          (UC_X86_REG_ESI, UC_X86_REG_ECX, UC_X86_REG_EDX))))
        elif service == 0x114e8:
            frame += 1
            uc.mem_write(0x194b, b'\x01')
            uc.mem_write(0x1c37, b'\x03\x04')
            if frame == 1+i%5:
                if i%3 != 0:
                    uc.mem_write(0x193a, struct.pack('<I', 1 << (i%32)))
                if i%3 != 1:
                    uc.mem_write(0x1c35, struct.pack('<H', 1 << (i%16)))

    for address in (0x156c5, 0x18ec5, 0x3db5, 0x114e8, 0x6c66, 0x3d67, 0x3df2, 0x3d40):
        cpu.mem_write(BASE+address, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, call, begin=BASE+address, end=BASE+address)
    for i in range(128):
        frame = 0
        cpu.mem_write(0x1939, b'\xa5'*20)
        cpu.mem_write(0x1c34, b'\xa5'*6)
        cpu.reg_write(UC_X86_REG_EAX, 0xdc3a+i)
        cpu.reg_write(UC_X86_REG_ESP, 0x8000)
        cpu.emu_start(BASE+0x1c3f6, STOP, count=1000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x8004:
            raise ValueError(i)
        capture()
    return dict(source_sha256=EXE_SHA256, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
