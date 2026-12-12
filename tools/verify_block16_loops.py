"""C27: replay complete runs of masked and direct 4x4 blocks with controlled sources."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EDI, UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine
from analyze_executable import INNER_MZ, read_le_objects

FRAME = 0x40000
SOURCE = 0x60000


def generate(game):
    cpu = machine(game)
    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    cpu.mem_write(0x9b69, b''.join(struct.pack('<I', BASE+x) for x in struct.unpack_from('<256I', data, 0x9b69)))
    cpu.mem_write(SOURCE, b'\xc3')
    cpu.mem_write(0x9f69, struct.pack('<3I', SOURCE, SOURCE, STOP))

    def supply(cpu, address, size, data):
        nonlocal state, calls
        state = (state*1664525+1013904223) & 0xffffffff
        calls += 1
        cpu.reg_write(UC_X86_REG_EAX, state)

    cpu.hook_add(UC_HOOK_CODE, supply, begin=SOURCE, end=SOURCE)
    cpu.hook_add(UC_HOOK_CODE, lambda cpu, *_: cpu.emu_stop(), begin=BASE+0x16a86, end=BASE+0x16a86)
    hashes = {}
    for entry in (0x176be, 0x1774f):
        digest = hashlib.sha256()
        for i in range(300):
            columns, rows = 1+i%6, 1+(i//6)%5
            stride = 4*columns + (i//3)%9
            first = i % columns
            maximum = columns*rows-first
            budget = (1, maximum, maximum+1, 1+i%maximum)[i%4]
            state, calls = entry+i, 0
            cpu.mem_write(0x9b4d, struct.pack('<III', stride, stride*3-4, stride*4-columns*4))
            cpu.mem_write(0x9b5d, struct.pack('<III', columns, columns-first, rows))
            cpu.mem_write(0x9b1e, struct.pack('<I', budget))
            cpu.mem_write(FRAME, b'\xa5'*640)
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.reg_write(UC_X86_REG_EDI, FRAME+4*first)
            cpu.emu_start(BASE+entry, STOP, count=10000)
            end = cpu.reg_read(UC_X86_REG_EIP)
            if end not in (BASE+0x16a86, STOP) or cpu.reg_read(UC_X86_REG_ESP) != 0x80000:
                raise ValueError(f'Invalid loop exit {end:X}')
            digest.update(cpu.mem_read(FRAME, 640))
            digest.update(struct.pack('<III', calls, cpu.reg_read(UC_X86_REG_EDI)-FRAME,
                                      1 if end == BASE+0x16a86 else 2))
            digest.update(cpu.mem_read(0x9b1e, 4))
            digest.update(cpu.mem_read(0x9b61, 8))
        hashes[f'{entry:X}'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, count=300, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
