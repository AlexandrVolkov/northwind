"""C42: VGA DAC model for the two complete palette cycles at 194B2 and 19518."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE, UC_HOOK_INSN
from unicorn.x86_const import (UC_X86_INS_IN, UC_X86_INS_OUT, UC_X86_REG_EIP,
                               UC_X86_REG_ESI, UC_X86_REG_ESP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    hashes = {}

    def service(uc, address, *_):
        digest.update(struct.pack('<I', address-BASE))

    for call in (0x14cfa, 0x3c39, 0x3df2):
        cpu.mem_write(BASE+call, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, service, begin=BASE+call, end=BASE+call)

    def read(uc, port, size, _):
        nonlocal retrace, src
        if port == 0x3da:
            retrace += 1
            return (8, 0, 0, 8)[(retrace-1)%4]
        if port != 0x3c9 or size != 1:
            raise ValueError(hex(port))
        src += 1
        return palette[src-1]

    def write(uc, port, size, value, _):
        nonlocal src, dst
        if port == 0x3c6 and value == 255:
            return
        if port == 0x3c7:
            src = value*3
        elif port == 0x3c8:
            dst = value*3
        elif port == 0x3c9:
            palette[dst] = value
            dst += 1
            if dst == 768:
                digest.update(palette)
        else:
            raise ValueError(hex(port))

    cpu.hook_add(UC_HOOK_INSN, read, None, 1, 0, UC_X86_INS_IN)
    cpu.hook_add(UC_HOOK_INSN, write, None, 1, 0, UC_X86_INS_OUT)
    for entry in (0x194b2, 0x19518):
        digest = hashlib.sha256()
        for seed in range(3):
            retrace = src = dst = 0
            palette = bytearray((j*37+seed*17)%64 for j in range(768))
            cpu.mem_write(0x30000, bytes((j*73+seed*41)%256 for j in range(768)))
            cpu.mem_write(0xb8ba, b'\x55')
            cpu.reg_write(UC_X86_REG_ESI, 0x30000)
            cpu.reg_write(UC_X86_REG_ESP, 0x8000)
            cpu.emu_start(BASE+entry, STOP, count=1000000)
            if (cpu.reg_read(UC_X86_REG_EIP), cpu.reg_read(UC_X86_REG_ESP), retrace) != (STOP, 0x8004, 256):
                raise ValueError((entry, retrace))
            digest.update(cpu.mem_read(0xb8ba, 1))
        hashes[f'{entry:X}'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
