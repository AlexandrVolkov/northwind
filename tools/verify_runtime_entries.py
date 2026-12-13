"""C42: Watcom stubs and early game initialization in LE:1."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE, UC_HOOK_INTR, UC_HOOK_MEM_READ
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_EBP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    hashes = {}
    digest = hashlib.sha256()

    def add(*values):
        digest.update(struct.pack(f'<{len(values)}I', *values))

    def trap(uc, number, _):
        nonlocal traps
        add(number)
        traps += 1
        if traps == 3:
            uc.emu_stop()

    traps = 0
    cpu.hook_add(UC_HOOK_INTR, trap)
    cpu.emu_start(BASE, STOP, count=12)
    if traps != 3:
        raise ValueError('INT3 loop')
    hashes['0'] = digest.hexdigest()

    def run(start, stop=STOP, stack=0x8000):
        cpu.reg_write(UC_X86_REG_ESP, stack)
        cpu.emu_start(BASE+start, stop, count=100)
        if cpu.reg_read(UC_X86_REG_EIP) != stop:
            raise ValueError(hex(start))
        add(cpu.reg_read(UC_X86_REG_EAX))

    def service(uc, address, *_):
        addr = address-BASE
        if addr == 0x14c:
            add(addr, struct.unpack('<I', uc.mem_read(uc.reg_read(UC_X86_REG_ESP)+4, 4))[0])
        elif addr in (0x5aa, 0x55a):
            if addr == 0x55a and uc.reg_read(UC_X86_REG_EBP) != 0:
                raise ValueError('EBP')
            value = uc.reg_read(UC_X86_REG_EAX)
            add(addr, value)
            uc.reg_write(UC_X86_REG_EAX, value ^ addr)
        elif addr in (0x20000, 0x20001):
            value = uc.reg_read(UC_X86_REG_EDX)
            slot = 0x2d3c+(addr-0x20000)*4
            add(slot, value)
            uc.reg_write(UC_X86_REG_EDX, value ^ slot)
        else:
            add(addr, 0)
            uc.reg_write(UC_X86_REG_EAX, 0xaabb1234 if addr == fail else 0)

    calls = [0x26f8, 0x285e, 0x6b14, 0x3aab, 0x3c08]
    for addr in [0x14c, 0x40c4, 0x418a, *calls, 0x5aa, 0x55a, 0x20000, 0x20001]:
        cpu.mem_write(BASE+addr, b'\xc2\x04\0' if addr == 0x14c else b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, service, begin=BASE+addr, end=BASE+addr)
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    digest = hashlib.sha256()
    for fail in [0, *calls]:
        run(0x10)
    hashes['10'] = digest.hexdigest()
    cpu.mem_write(0x2d3c, struct.pack('<II', BASE+0x20000, BASE+0x20001))
    for entry in (0x451, 0x126b):
        digest = hashlib.sha256()
        for i in range(64):
            cpu.reg_write(UC_X86_REG_EAX, i*65537)
            cpu.reg_write(UC_X86_REG_EBP, 123)
            run(entry, BASE+0x482)
        hashes[f'{entry:X}'] = digest.hexdigest()

    digest = hashlib.sha256()
    cpu.hook_add(UC_HOOK_MEM_READ, lambda uc, kind, addr, size, *_: add(addr, size),
                 begin=0x240, end=0x241)
    cpu.reg_write(UC_X86_REG_EAX, 0)
    run(0x497)
    hashes['497'] = digest.hexdigest()
    for entry in (0xae4, 0xafd):
        digest = hashlib.sha256()
        for i in range(256):
            cpu.mem_write(0x3014, bytes([i]))
            cpu.reg_write(UC_X86_REG_EBX, 0x3000)
            cpu.reg_write(UC_X86_REG_ECX, 104 if i%2 else 105)
            cpu.reg_write(UC_X86_REG_EAX, 0xffffffff-i)
            cpu.reg_write(UC_X86_REG_EDX, i)
            run(entry, stack=0x7ff4)
            digest.update(cpu.mem_read(0x3014, 1))
        hashes[f'{entry:X}'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
