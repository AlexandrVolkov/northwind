"""Record raw INT 33h samples with 11460, 114E8 and 11636..116B9."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_INTR
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX,
                               UC_X86_REG_EDX, UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_EFLAGS)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    output = bytearray()
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    cpu.mem_write(0x18e6, struct.pack('<II', 4096, 4096))

    def interrupt(uc, number, _):
        ax = uc.reg_read(UC_X86_REG_EAX) & 0xffff
        if number == 0x33 and ax == 3:
            for reg, value in zip((UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX), sample):
                uc.reg_write(reg, value)
            return
        if number != 0x21:
            raise ValueError(number)
        ah = ax >> 8
        if ah == 0x3c:
            output.clear()
            result = 5
        elif ax == 0x3d01:
            result = 5
        elif ax == 0x4202:
            result = len(output)
        elif ah == 0x40:
            result = uc.reg_read(UC_X86_REG_ECX)
            output.extend(uc.mem_read(uc.reg_read(UC_X86_REG_EDX), result))
        elif ah == 0x3e:
            result = 0
        else:
            raise ValueError(hex(ax))
        uc.reg_write(UC_X86_REG_EAX, result)
        uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~1)

    cpu.hook_add(UC_HOOK_INTR, interrupt)

    def run(entry):
        cpu.reg_write(UC_X86_REG_ESP, 0x8000)
        cpu.emu_start(BASE+entry, STOP, count=256)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP:
            raise ValueError(hex(entry))

    timer = bytearray()
    for delta in range(256):
        cpu.mem_write(0x1c4d, bytes([254]))
        cpu.mem_write(0x19e4, bytes([(254+delta)&255]))
        cpu.emu_start(BASE+0x11506, BASE+0x11515, count=4)
        ip = cpu.reg_read(UC_X86_REG_EIP)
        if ip not in (BASE+0x11506, BASE+0x11515):
            raise ValueError(hex(ip))
        timer.append(int(ip == BASE+0x11515))

    def record(samples):
        nonlocal sample
        cpu.mem_write(0x1c4d, b'\xfe')
        cpu.reg_write(UC_X86_REG_EAX, 2)
        run(0x11460)
        for tick, sample in enumerate(samples):
            cpu.mem_write(0x19e4, bytes([(1+3*tick)&255]))
            run(0x114e8)
        cpu.reg_write(UC_X86_REG_EAX, 0)
        run(0x11460)
        return bytes(output)

    sample = None
    synthetic = [(1, 10, 20)]*513 + [(1, 11, 20), (1, 11, 21), (2, 11, 21)]*3
    result = record(synthetic)
    raw = (game/'DEMO1.DEM').read_bytes()
    samples = []
    for pos in range(1, len(raw), 7):
        delay = raw[pos+6] if pos+6 < len(raw) else 1
        samples.extend([struct.unpack_from('<HHH', raw, pos)]*(delay or 256))
    if record(samples) != raw:
        raise ValueError('DEMO1.DEM did not round-trip')
    return dict(source_sha256=EXE_SHA256, ticks=len(samples), demo_sha256=hashlib.sha256(raw).hexdigest(),
                synthetic=hashlib.sha256(result).hexdigest(), timer=hashlib.sha256(timer).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
