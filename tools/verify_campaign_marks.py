"""C32: compare complete widget records, including untouched bytes, under Unicorn."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EIP
from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects

BASE, STOP, LIST, SUMMARY, ARMY = 0x100000, 0x150000, 0x40000, 0x50000, 0x60000
SIZE = 0x58


def machine(game):
    exe = (game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unexpected NORWIND.EXE')
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    cpu.mem_map(0, 0x160000)
    cpu.mem_write(BASE, read_le_objects(exe, INNER_MZ)[1][0]['payload'])
    return cpu


def run(cpu, entry, eax, ebx, esi):
    cpu.mem_write(0x80000, struct.pack('<I', STOP))
    for reg, value in [(UC_X86_REG_ESP, 0x80000), (UC_X86_REG_EAX, eax),
                       (UC_X86_REG_EBX, ebx), (UC_X86_REG_ESI, esi)]:
        cpu.reg_write(reg, value)
    cpu.emu_start(BASE + entry, STOP, count=5000)
    if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
        raise ValueError(f'Bad return from {entry:X}')


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0xb1bc, struct.pack('<II', LIST, SUMMARY))
    results = {}
    for entry in (0x1a553, 0x1a60a, 0x1a69b):
        digest = hashlib.sha256()
        for i in range(300):
            seed = entry + i
            def next_byte():
                nonlocal seed
                seed = (1664525 * seed + 1013904223) & 0xffffffff
                return seed >> 24
            army = bytes(next_byte() for _ in range(0x108))
            player = army[0] if i % 2 else army[0] ^ 1
            cpu.mem_write(ARMY, army)
            cpu.mem_write(0x1972, bytes([player]))
            cpu.mem_write(0x1f31, struct.pack('<II', i % 129, (i * 13) % 257))
            count = (0, 1, 7, 255)[i % 4]
            dest = LIST + 1 + count * SIZE
            cpu.mem_write(LIST, bytes([count]))
            cpu.mem_write(dest, b'\xa5' * SIZE)
            cpu.mem_write(SUMMARY, b'\x5a' * SIZE)
            run(cpu, entry, ARMY, ARMY + 0x84, 0)
            digest.update(cpu.mem_read(LIST, 1))
            digest.update(cpu.mem_read(dest, SIZE))
            digest.update(cpu.mem_read(SUMMARY, SIZE))
        results[f'{entry:X}'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, count=300, hashes=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2) + '\n')
