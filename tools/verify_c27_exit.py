"""Trace Watcom termination at DOS service boundaries and the 5F5 finalizer."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_INTR, UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX,
                               UC_X86_REG_EDX, UC_X86_REG_EIP, UC_X86_REG_ESP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine
from analyze_executable import read_le_objects, INNER_MZ


def generate(game):
    cpu = machine(game)
    if cpu.mem_read(BASE+0x656, 8) != b"\xeb\x06WVIDEO":
        raise ValueError("Unexpected debugger signature or jump")
    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][1]['payload']
    cpu.mem_write(0x128, data[0x128:0x14c])
    target, = struct.unpack_from('<I', data, 0x2d50)
    if target != 0x1535:
        raise ValueError('Unexpected float handler')
    cpu.mem_write(0x2d50, struct.pack('<I', BASE+target))
    cpu.mem_write(0x242, bytes(cpu.mem_read(BASE+0x242, 4)))
    cpu.mem_write(BASE+0x5f5, b'\xc3')
    trace = bytearray()
    read = cpu.reg_read

    def interrupt(uc, number, _):
        ax = read(UC_X86_REG_EAX) & 0xffff
        dx = read(UC_X86_REG_EDX)
        if number == 3:
            pointer, selector = struct.unpack('<II', uc.mem_read(read(UC_X86_REG_ESP), 8))
            trace.extend(struct.pack('<BII', 3, pointer, selector))
        elif number != 0x21:
            raise ValueError(number)
        elif ax == 0x3d01:
            trace.extend(b'=' + uc.mem_read(dx, 4))
            uc.reg_write(UC_X86_REG_EAX, handle)
        elif ax >> 8 == 0x40:
            n = read(UC_X86_REG_ECX)
            trace.extend(struct.pack('<BHH', 0x40, read(UC_X86_REG_EBX)&65535, n))
            if n:
                trace.extend(uc.mem_read(dx, n))
            uc.reg_write(UC_X86_REG_EAX, n)
        elif ax >> 8 == 0x4c:
            trace.extend(struct.pack('<BB', 0x4c, ax&255))
            uc.emu_stop()
        else:
            raise ValueError(hex(ax))

    def finalize(uc, address, size, _):
        trace.extend(struct.pack('<BBB', 0xff, read(UC_X86_REG_EAX), read(UC_X86_REG_EDX)))

    cpu.hook_add(UC_HOOK_INTR, interrupt)
    cpu.hook_add(UC_HOOK_CODE, finalize, begin=BASE+0x5f5, end=BASE+0x5f5)
    hashes = {}
    for entry in (0x482, 0x45f, 0x4a1, 0x4a6, 0xd17):
        digest = hashlib.sha256()
        for i in range(600):
            trace.clear()
            handle = i+3
            cpu.mem_write(0x5000, bytes([i%255+1])*(i%129)+b'\0ignored')
            cpu.mem_write(0x2d34, bytes([i%2]))
            cpu.mem_write(0x8000, struct.pack('<I', STOP))
            for reg, val in [(UC_X86_REG_EAX, i if entry == 0x482 else 0x5000),
                             (UC_X86_REG_EDX, i), (UC_X86_REG_ESP, 0x8000)]:
                cpu.reg_write(reg, val)
            cpu.emu_start(BASE+entry, STOP, count=1500)
            if read(UC_X86_REG_EIP) == STOP:
                if read(UC_X86_REG_ESP) != 0x8004:
                    raise ValueError('Bad return stack')
                trace.extend(struct.pack('<BI', 0xc3, read(UC_X86_REG_EAX)))
            elif read(UC_X86_REG_EIP) != BASE+0x497:
                raise ValueError('Unexpected stop')
            digest.update(trace)
        hashes[f'{entry:X}'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
