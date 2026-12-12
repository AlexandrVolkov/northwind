"""Run original mixer table builders, then the body of the stereo IRQ."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_INSN
from unicorn.x86_const import (UC_X86_INS_OUT, UC_X86_REG_EAX, UC_X86_REG_ECX,
                               UC_X86_REG_EIP, UC_X86_REG_ESP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0x8000+0x40000, struct.pack('<I', STOP))
    cpu.reg_write(UC_X86_REG_ESP, 0x48000)
    cpu.emu_start(BASE+0x13e7d, STOP, count=500)
    if cpu.reg_read(UC_X86_REG_EIP) != STOP:
        raise ValueError('Distance table')
    cpu.mem_write(0x7023, struct.pack('<II', 0x30000, 0x20000))
    cpu.reg_write(UC_X86_REG_EAX, 0x30000)
    cpu.emu_start(BASE+0x13e07, BASE+0x13e53, count=8000000)
    if cpu.reg_read(UC_X86_REG_EIP) != BASE+0x13e53:
        raise ValueError('Mix tables')
    cpu.mem_write(0x7003, struct.pack('<8I', *(BASE+a for a in
        (0x1433d, 0x143de, 0x1446a, 0x144da, 0x1459f, 0x14609, 0x1467c, 0x146f4))))
    cpu.mem_write(0x1906, struct.pack('<II', 33, 33))
    cpu.mem_write(0x50000, bytes(range(256))*4)

    def ack(uc, port, size, value, _):
        if (port, size, value) != (32, 1, 32):
            raise ValueError('Unexpected IRQ acknowledgement')
        digest.update(bytes([value]))

    cpu.hook_add(UC_HOOK_INSN, ack, None, 1, 0, UC_X86_INS_OUT)
    hashes = []
    for group in range(5):
        digest = hashlib.sha256()
        for i in range(300):
            frames = 1+i%47
            half = 2*frames
            cpu.mem_write(0x7035, struct.pack('<III', half, frames, 0x40000))
            cpu.mem_write(0x40000, b'\x55'*256)
            cpu.mem_write(0x7085, bytes([0, i%2]))
            cpu.mem_write(0x7092, bytes(8))
            cpu.mem_write(0x9098, bytes([i//2%2]))
            cpu.mem_write(0x6bcf, bytes((i+n*13)%129 for n in range(32)))
            channels = bytearray(255*32)
            for j, slot in enumerate([0, 117, 254][:3 if group in (2, 4) else 1]):
                count = (1, frames, frames+1, 2*frames)[(i//3+j)%4]
                source = 0x50000+i+j*128
                x, y = 24+(i+7*j)%33, 24+(i//3+3*j)%33
                mode = group if group < 2 else j%2
                if group == 3:
                    mode = 2
                    fmt = i%4
                    shift = (fmt&1)+(fmt>>1)
                    count <<= shift
                    y = shift | (fmt<<8)
                    # These routines use the first pointer plus one, even if swapped.
                    cpu.mem_write(0x9098, bytes([(i//4)%2]))
                elif group == 4:
                    mode = 3
                    struct.pack_into('<I', channels, 32*slot+27, (i+3*j)%16)
                struct.pack_into('<BBIIIIIIB', channels, 32*slot, 1, (i//4+j)%4,
                                 count+(8 if group == 3 else 5), source+1, count, source, x, y, 0x80|mode)
            cpu.mem_write(0x70a6, bytes(channels))
            for delta in (i%3-1, 1, 0):
                cpu.reg_write(UC_X86_REG_ECX, half+delta)
                cpu.reg_write(UC_X86_REG_ESP, 0x48000)
                cpu.emu_start(BASE+0x14279, BASE+0x1431c, count=50000)
                if cpu.reg_read(UC_X86_REG_EIP) != BASE+0x1431c or cpu.reg_read(UC_X86_REG_ESP) != 0x48000:
                    raise ValueError((group, i, delta))
                for address, size in [(0x7085, 2), (0x7092, 8), (0x40000, 256), (0x70a6, len(channels))]:
                    digest.update(cpu.mem_read(address, size))
        hashes.append(digest.hexdigest())
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
