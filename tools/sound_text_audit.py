"""C77. Audit audio setup labels and signed number workspace in NORWIND.EXE."""
import argparse
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_ESI, UC_X86_REG_EDX, UC_X86_REG_ECX
from analyze_executable import INNER_MZ, read_le_objects
from music_source import checked_fixup
from verify_campaign_marks import BASE, machine, run

TEXT, DIGITS = 0x6a86, 0x6b86
LABELS = (0x6a49, 0x6a50, 0x6a5d, 0x6a69)
FIELDS = (0x90ae, 0x90b0, 0x90b2, 0x90c7)


def check(game):
    cpu = machine(game)
    raw = (game/'NORWIND.EXE').read_bytes()
    le, objects = read_le_objects(raw, INNER_MZ)
    data = objects[2]['payload']
    shift = objects[2]['preferred_base'] - objects[1]['preferred_base']
    w = cpu.mem_write

    def relocate(site, offset):
        checked_fixup(raw, le, site, 3, offset)
        w(BASE+site, struct.pack('<I', shift+offset))

    for i in range(4):
        relocate(0x12f2c+21*i, FIELDS[i])
        relocate(0x12f31+21*i, LABELS[i])
    for site in (0x13b04, 0x13b1b):
        relocate(site, TEXT)
    for site in (0x13bb8, 0x13bc1):
        relocate(site, DIGITS)
    relocate(0x13bc7, 0x6a76)
    for i in range(8):
        relocate(0x13bda+10*i, DIGITS+4*i)
    relocate(0x13c32, DIGITS+32)
    w(shift+LABELS[0], data[LABELS[0]:TEXT])
    for addr in (0x1553e, 0x6c66, 0x3df2):
        w(BASE+addr, b'\xc3')
    w(BASE+0x12f7d, b'\xc3')
    seen = []

    def draw(uc, addr, size, user):
        if (uc.reg_read(UC_X86_REG_ESI), uc.reg_read(UC_X86_REG_ECX),
                uc.reg_read(UC_X86_REG_EDX)) != (shift+TEXT, 0, 464):
            raise ValueError('Draw arguments')
        seen.append(bytes(uc.mem_read(shift+TEXT, 256)).split(b'\xff', 1)[0])

    cpu.hook_add(UC_HOOK_CODE, draw, begin=BASE+0x6c66, end=BASE+0x6c66)
    values = (0, 1, 15, 16, 0x220, 0x7fff, 0x8000, 0xffff)
    for start in range(len(values)):
        expected = []
        for i, field in enumerate(FIELDS):
            v = values[(start+i) % len(values)]
            w(shift+field, struct.pack("<H", v))
            number = format(v if v < 32768 else v-65536, "X").encode()
            expected.append(data[LABELS[i]:].split(b"\xff", 1)[0]+number)
        seen.clear()
        run(cpu, 0x12f29, 0, 0, 0)
        if seen != expected:
            raise ValueError("Setup labels")
    count = 0
    for width in (1, 2, 3):
        bits = 8 << (width-1)
        limit = 1 << (bits-1)
        for value in (0, 1, 15, 16, limit-1, -limit, -1):
            for radix in range(2, 17):
                n = abs(value)
                digits = bytearray(33)
                for i in reversed(range(33)):
                    n, digits[i] = divmod(n, radix)
                number = bytes(b'0123456789ABCDEF'[d] for d in digits).lstrip(b'0') or b'0'
                suffix = b'-'*(value < 0)+number+b'\xff'
                prefix = b'X'*(256-len(suffix))
                w(0x40000, prefix+b'\xff')
                w(shift+TEXT, b'\xaa'*290)
                seen.clear()
                run(cpu, 0x13afa, value & 0xffffffff, width*256+radix, 0x40000)
                if seen != [prefix+suffix[:-1]] or cpu.mem_read(shift+TEXT, 290) != prefix+suffix+digits+b'\xaa':
                    raise ValueError(f'Number workspace {width} {value} {radix}')
                count += 1
    return 32, count


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(check(parser.parse_args().game))
