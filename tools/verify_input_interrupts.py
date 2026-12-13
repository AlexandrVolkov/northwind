"""C42: real IRQ handlers through IRETD, with port and previous-vector boundaries."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE, UC_HOOK_INSN, UC_HOOK_INTR
from unicorn.x86_const import (UC_X86_INS_IN, UC_X86_INS_OUT, UC_X86_REG_EAX, UC_X86_REG_EDX,
                               UC_X86_REG_EIP, UC_X86_REG_ESP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    hashes = {}

    def event(code, value):
        digest.update(struct.pack('<II', code, value))

    def read(uc, port, size, _):
        event(port, scan)
        return scan

    def write(uc, port, size, value, _):
        event(port, value)

    def interrupt(uc, number, _):
        if number == 1:
            event(1, 0)
        elif number == 0x21:
            event(uc.reg_read(UC_X86_REG_EAX), uc.reg_read(UC_X86_REG_EDX))
        else:
            raise ValueError((number, hex(uc.reg_read(UC_X86_REG_EIP))))

    def chain(uc, *_):
        event(0x1c42, 0)
        uc.reg_write(UC_X86_REG_ESP, uc.reg_read(UC_X86_REG_ESP)+4)
        uc.reg_write(UC_X86_REG_EIP, BASE+0x41e4)

    cpu.hook_add(UC_HOOK_INSN, read, None, 1, 0, UC_X86_INS_IN)
    cpu.hook_add(UC_HOOK_INSN, write, None, 1, 0, UC_X86_INS_OUT)
    cpu.hook_add(UC_HOOK_INTR, interrupt)
    cpu.hook_add(UC_HOOK_CODE, chain, begin=BASE+0x41de, end=BASE+0x41de)

    def run(start, stop):
        cpu.reg_write(UC_X86_REG_ESP, 0x8000)
        cpu.emu_start(BASE+start, BASE+stop if stop else STOP, count=100)
        if cpu.reg_read(UC_X86_REG_EIP) != (BASE+stop if stop else STOP):
            raise ValueError(start)

    digest = hashlib.sha256()
    for enabled in (0, 1):
        cpu.mem_write(0x1c34, bytes([enabled])+bytes(13))
        for scan in [0xe0, 0x48, 0x20, 0xe0, 0xc8, 0xa0, 1, 2, 0x81, 0x82, *range(256)]:
            run(0x40ee, 0x4179)
            digest.update(cpu.mem_read(0x1c34, 14))
    for key in (0, 1):
        cpu.reg_write(UC_X86_REG_EAX, key)
        cpu.reg_write(UC_X86_REG_ESP, 0x7ff8)
        cpu.mem_write(0x7ff8, bytes(8))
        cpu.emu_start(BASE+0x413f, BASE+(0x414c if key else 0x4179), count=100)
    hashes['40EE'] = digest.hexdigest()

    digest = hashlib.sha256()
    for tick in range(256):
        cpu.mem_write(0x19e4, bytes([tick]))
        run(0x41c6, 0x41ea)
        digest.update(cpu.mem_read(0x19e4, 1))
    hashes['41C6'] = digest.hexdigest()

    digest = hashlib.sha256()
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    for start, pointer in [(0x417a, 0x1c3b), (0x41eb, 0x1c42)]:
        for target in (0, 1, 0xabcdef01):
            cpu.mem_write(pointer, struct.pack('<IH', target, 0))
            run(start, None)
    hashes['restore'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
