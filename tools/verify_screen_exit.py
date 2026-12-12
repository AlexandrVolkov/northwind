"""C33. Run both exit paths and a VGA DAC with independent read/write cursors."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE, UC_HOOK_INTR, UC_HOOK_INSN
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX,
                               UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI,
                               UC_X86_REG_ESP, UC_X86_REG_EIP, UC_X86_INS_IN, UC_X86_INS_OUT)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine, run


def exits(game, entry):
    cpu = machine(game)
    trace = bytearray()

    def record(*values):
        trace.extend(struct.pack('<' + 'I' * len(values), *values))

    def call(cpu, address, size, data):
        record(address - BASE)
        if address == BASE + 0x11460:
            record(cpu.reg_read(UC_X86_REG_EAX) & 255)

    for service in (0x3c61, 0x14201, 0xfec6, 0x371b, 0x11460):
        a = BASE + service
        cpu.mem_write(a, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, call, begin=a, end=a)

    def interrupt(cpu, number, data):
        reg = cpu.reg_read
        ax = reg(UC_X86_REG_EAX) & 65535
        record(number, ax)
        if number == 0x31:
            record((reg(UC_X86_REG_ESI) & 65535) << 16 | (reg(UC_X86_REG_EDI) & 65535))
            trace.extend(cpu.mem_read(0x6a6, 4))
        elif ax == 0x3d02:
            record(reg(UC_X86_REG_EDX))
            cpu.reg_write(UC_X86_REG_EAX, i + 5)
        elif ax == 0x4000:
            record(reg(UC_X86_REG_EBX), reg(UC_X86_REG_EDX), reg(UC_X86_REG_ECX))
            trace.extend(cpu.mem_read(reg(UC_X86_REG_EDX), reg(UC_X86_REG_ECX)))
        elif ax == 0x3e00:
            record(reg(UC_X86_REG_EBX))
        else:
            raise ValueError(ax)

    cpu.hook_add(UC_HOOK_INTR, interrupt)
    for i in range(300):
        handle = (0, i, i << 16, i * 0x9876543 & 0xffffffff)[i % 4]
        cpu.mem_write(0x6a6, struct.pack('<I', handle))
        cpu.mem_write(0x908d, bytes((i+j) & 255 for j in range(63)))
        run(cpu, entry, i + 1, 0, 0)
        trace.extend(cpu.mem_read(0x6a6, 4))
        record(cpu.reg_read(UC_X86_REG_EAX))
    return hashlib.sha256(trace).hexdigest()


def fade(game):
    cpu = machine(game)
    digest = hashlib.sha256()
    read = write = retrace = 0

    def inp(cpu, port, size, data):
        nonlocal read, retrace
        if port == 0x3da:
            retrace ^= 8
            return retrace
        assert port == 0x3c9
        read += 1
        return dac[read-1]

    def out(cpu, port, size, value, data):
        nonlocal read, write
        if port == 0x3c7:
            read = value * 3
        elif port == 0x3c8:
            write = value * 3
        elif port == 0x3c9:
            dac[write] = value
            write += 1
            if write == 768:
                digest.update(dac)
        else:
            assert port == 0x3c6 and value == 255

    cpu.hook_add(UC_HOOK_INSN, inp, None, 1, 0, UC_X86_INS_IN)
    cpu.hook_add(UC_HOOK_INSN, out, None, 1, 0, UC_X86_INS_OUT)
    a = BASE + 0x14cfa
    cpu.mem_write(a, b'\xc3')
    cpu.hook_add(UC_HOOK_CODE, lambda *_: digest.update(b'!'), begin=a, end=a)
    cpu.mem_write(0x686, struct.pack('<I', 0x40000))
    for i in range(300):
        dac = bytearray((j*13+i) & 63 for j in range(768))
        cpu.mem_write(0x40000, bytes((j*17+i) & 255 for j in range(768)))
        cpu.mem_write(0x80000, struct.pack('<I', STOP))
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE + 0x3c61, STOP, count=800000)
        assert cpu.reg_read(UC_X86_REG_EIP) == STOP and cpu.reg_read(UC_X86_REG_ESP) == 0x80004
    return digest.hexdigest()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    hashes = {f'{entry:X}': exits(args.game, entry) for entry in (0x32bb, 0x32db)}
    hashes['3C61'] = fade(args.game)
    args.fixture.write_text(json.dumps(dict(source_sha256=EXE_SHA256, count=300, hashes=hashes), indent=2) + '\n')
