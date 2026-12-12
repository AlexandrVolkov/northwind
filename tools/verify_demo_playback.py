"""Replay DEMO1.DEM via 11486 and 115F4, with DOS reads from memory."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_INTR
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX,
                               UC_X86_REG_EDX, UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_EFLAGS)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine
from analyze_executable import read_le_objects, INNER_MZ


def generate(game):
    cpu = machine(game)
    segment = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    if segment[0x416a:0x4177] != b'demo1   .dem\0':
        raise ValueError('Unknown DEM filename')
    cpu.mem_write(0x416a, segment[0x416a:0x4177])
    cpu.mem_write(0x18e6, struct.pack('<II', 4096, 4096))
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    position = 0

    def interrupt(uc, number, _):
        nonlocal position
        ah = (uc.reg_read(UC_X86_REG_EAX)>>8)&255
        address = uc.reg_read(UC_X86_REG_EDX)
        if number != 0x21:
            raise ValueError(number)
        if ah == 0x3d and address == 0x416a:
            position = 0
            result = 5
        elif ah == 0x3f and uc.reg_read(UC_X86_REG_EBX) == 5:
            block = source[position:position+uc.reg_read(UC_X86_REG_ECX)]
            result = len(block)
            if result:
                uc.mem_write(address, block)
            position += result
        else:
            raise ValueError(ah)
        uc.reg_write(UC_X86_REG_EAX, result)
        uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS)&~1)

    cpu.hook_add(UC_HOOK_INTR, interrupt)

    def call(entry):
        cpu.reg_write(UC_X86_REG_ESP, 0x8000)
        cpu.emu_start(BASE+entry, STOP, count=256)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x8004:
            raise ValueError('Unexpected playback return')

    def trace(ticks, key, digest):
        cpu.mem_write(0x4177, bytes(13))
        cpu.mem_write(0x1932, bytes(48))
        cpu.mem_write(0x1c35, struct.pack('<H', key))
        cpu.mem_write(0x1ec6, b'\0')
        call(0x11486)
        for _ in range(ticks):
            call(0x115f4)
            digest.update(struct.pack('<I', position))
            for a, n in [(0x417b, 8), (0x1932, 12), (0x194b, 1), (0x194d, 24), (0x1ec6, 1)]:
                digest.update(cpu.mem_read(a, n))

    source = (game/'DEMO1.DEM').read_bytes()
    ticks = sum(n or 256 for n in source[7::7]) + 4
    digest = hashlib.sha256()
    trace(ticks, 0, digest)
    result = dict(source_sha256=EXE_SHA256, demo_sha256=hashlib.sha256(source).hexdigest(),
                  ticks=ticks, demo=digest.hexdigest())
    digest = hashlib.sha256()
    for i in range(300):
        source = bytes([i%256]) + struct.pack('<HHHB', i%4, i*3, i*5, i%5)
        source += struct.pack('<HHHB', 3, 65535, 16, 2)[:i%8]
        trace(260 if i%5 == 0 else 9, i%2, digest)
    result['synthetic'] = digest.hexdigest()
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
