"""C42: entry paths for line preview, builder arguments and neighbour probe."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_ESP, UC_X86_REG_EIP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine
from analyze_executable import INNER_MZ, read_le_objects


def generate(game):
    cpu = machine(game)
    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][1]['payload']
    for start, end in [(0x19c7, 0x19d7), (0x287e, 0x297e)]:
        cpu.mem_write(start, data[start:end])
    hashes = {}

    def words(addr, *values):
        cpu.mem_write(addr, struct.pack(f'<{len(values)}I', *values))

    def capture(uc, *_):
        nonlocal visits
        visits += 1
        digest.update(uc.mem_read(0x2841, 8))
        if visits == 32:
            uc.emu_stop()

    cpu.mem_write(BASE+0xaea8, b'\xc3')
    cpu.hook_add(UC_HOOK_CODE, capture, begin=BASE+0xaea8, end=BASE+0xaea8)
    digest = hashlib.sha256()
    words(0x8000, STOP)
    words(0x2849, 0x4000)
    for i in range(256):
        visits = 0
        x, y = 512+(i%15-7)*32, 512+(i//15-7)*32
        words(0x4f0, 512, 512, x, y)
        cpu.mem_write(0x4003, bytes([1+i%2, 1+i//2%2]))
        cpu.mem_write(0x4078, bytes([i//4%2]))
        for reg, value in [(UC_X86_REG_ESP, 0x8000), (UC_X86_REG_EDI, 0x4000),
                           (UC_X86_REG_ECX, x), (UC_X86_REG_EDX, y)]:
            cpu.reg_write(reg, value)
        cpu.emu_start(BASE+0x1d6e3, STOP, count=10000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP and visits != 32:
            raise ValueError(('preview', i))
        digest.update(bytes([visits]))
        digest.update(cpu.mem_read(0x4f8, 8))
        digest.update(cpu.mem_read(0x50d, 1))
    hashes['1D6E3'] = digest.hexdigest()

    digest = hashlib.sha256()
    words(0x1c49, 0x4000)
    words(0x8000, 0x5000)
    for i in range(256):
        army, index = i%3, i%9
        words(0x500, 0, 0)
        words(0x4040, 8 if i%5 == 0 else 0)
        words(0x6ce+86*army, 0x6000)
        cpu.mem_write(0x3000, bytes([army]))
        cpu.mem_write(0x3032, bytes([i, 255-i]))
        cpu.mem_write(0x5007+i, bytes([index]))
        cpu.mem_write(0x6003+171*index, bytes([i%4, i//4%4]))
        for reg, val in [(UC_X86_REG_ESI, 0x3000), (UC_X86_REG_ESP, 0x8000),
                         (UC_X86_REG_EDX, i), (UC_X86_REG_EAX, 0xdef01234)]:
            cpu.reg_write(reg, val)
        stop = 0xb030 if i%5 == 0 else 0xb069
        cpu.emu_start(BASE+0xafdb, BASE+stop, count=100)
        if cpu.reg_read(UC_X86_REG_EIP) != BASE+stop:
            raise ValueError(('build', i))
        digest.update(struct.pack('<II', stop, cpu.reg_read(UC_X86_REG_EDX)))
        digest.update(cpu.mem_read(0x500, 8))
        if stop == 0xb069:
            digest.update(cpu.mem_read(cpu.reg_read(UC_X86_REG_ESP), 20))
    hashes['AFDB'] = digest.hexdigest()

    digest = hashlib.sha256()
    words(0x8000, STOP)
    cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(), begin=STOP, end=STOP)
    words(0x18de, 32)
    words(0x18ee, 0x30000)
    words(0x2794, 0x40000)
    cpu.mem_write(0x2748, bytes([30, 31]))
    for i in range(512):
        cpu.mem_write(0x274e, bytes([i//8%8*5, i//64*5]))
        cpu.reg_write(UC_X86_REG_EAX, i%8)
        cpu.reg_write(UC_X86_REG_ESP, 0x8000)
        cpu.emu_start(BASE+0x7b20, BASE+0x7b79, count=100)
        ip = cpu.reg_read(UC_X86_REG_EIP)
        if ip not in (STOP, BASE+0x7b79):
            raise ValueError(('probe', i, hex(ip)))
        digest.update(bytes([ip != STOP]))
        if ip != STOP:
            digest.update(struct.pack('<II', cpu.reg_read(UC_X86_REG_EDI), cpu.reg_read(UC_X86_REG_EBX)))
    hashes['7B20'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes, offsets=list(data[0x19c7:0x19d7]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
