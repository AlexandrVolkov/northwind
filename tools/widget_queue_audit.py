"""C77. Direct DF7E callers with fixed LE:3 widget addresses."""
import argparse
from pathlib import Path
import struct

from unicorn.x86_const import (UC_X86_REG_EDI, UC_X86_REG_EIP, UC_X86_REG_ESI,
                               UC_X86_REG_ESP, UC_X86_REG_EFLAGS)
from analyze_executable import INNER_MZ, read_le_objects
from verify_campaign_marks import BASE, machine

# Start of register setup, source, callback, insert before existing records.
SITES = (
    (0x4c07, 0x2be, 0x65df, True), (0x5544, 0x35d, 0x5da5, False),
    (0x5858, 0x16e, 0x616f, False), (0x5912, 0x1f8, 0x6294, False),
    (0x64db, 0x23d, 0xe65a, False), (0x6520, 0x25b, 0xe65a, False),
    (0x6538, 0x279, 0x6423, False), (0xbea7, 0xcf, 0x63f7, False),
    (0xbebc, 0xed, 0x640b, False), (0xbed8, 0x10b, 0x643c, False),
    (0xbee8, 0x129, 0x645b, False), (0xf6c1, 0x3cde, 0xf7a1, True),
)
FIRST, LIMIT = 0x7f2, 0xdce
CAPACITY = LIMIT-FIRST


def check(game):
    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    cpu = machine(game)
    original = bytes((i*71+5) & 255 for i in range(CAPACITY))
    inserted = refused = 0
    for entry, source, handler, front in SITES:
        row = data[source:source+30]
        if struct.unpack_from('<I', row, 12)[0] != handler:
            raise ValueError(f'Callback mismatch at {source:X}')
        cpu.mem_write(source, row)
        end = entry+12
        if cpu.mem_read(BASE+end-5, 5) != struct.pack('<Bi', 0xe8, 0xdf7e-end):
            raise ValueError(f'Expected DF7E at {end-5:X}')
        # Aligned records, all four byte remainders and every capacity shortfall.
        lengths = sorted(set(range(0, CAPACITY+1, 30)) | set(range(8)) |
                         set(range(CAPACITY-33, CAPACITY+1)))
        for used in lengths:
            initial = b'\xa5'+original+struct.pack('<I', FIRST+used)+b'\x5a'
            cpu.mem_write(FIRST-1, initial)
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.reg_write(UC_X86_REG_EFLAGS, 2)
            cpu.emu_start(BASE+entry, BASE+end, count=1000)
            if (cpu.reg_read(UC_X86_REG_EIP) != BASE+end or
                    cpu.reg_read(UC_X86_REG_ESP) != 0x80000 or
                    cpu.reg_read(UC_X86_REG_ESI) != source or
                    cpu.reg_read(UC_X86_REG_EFLAGS) & 0x400):
                raise ValueError(f'Bad return at {entry:X}, used={used}')
            expected = initial
            dest = FIRST+used
            if used+30 <= CAPACITY:
                pos = 0 if front else used
                dest = FIRST+pos
                changed = original[:pos]+row+original[pos:used]+original[used+30:]
                expected = b'\xa5'+changed+struct.pack('<I', FIRST+used+30)+b'\x5a'
                inserted += 1
            else:
                refused += 1
            if (cpu.mem_read(FIRST-1, len(initial)) != expected or
                    cpu.reg_read(UC_X86_REG_EDI) != dest):
                raise ValueError(f'Queue mismatch at {entry:X}, used={used}')
    return inserted, refused


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(check(parser.parse_args().game))
