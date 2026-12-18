"""C94. Execute AE57 and 1D616 including AEA8. Optional native AF07 with a controlled WRK hook."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_EFLAGS
from analyze_executable import INNER_MZ, read_le_objects
from make_sprite_oracle import BACKGROUND, FRAME
from music_source import checked_fixup
from verify_campaign_marks import BASE, STOP, machine, run


def generate(game, native=False):
    exe = (game/'NORWIND.EXE').read_bytes()
    le, objects = read_le_objects(exe, INNER_MZ)
    cpu = machine(game)
    w = cpu.mem_write
    def put(a, x):
        w(a, struct.pack('<I', x))
    # Move the dirty map only. The raw offsets for the line endpoints belong to LE:3.
    for offset, segment, value in [(0x3f59, 2, 0x33c), (0x1d6d6, 3, 0x4f0),
                                   (0x1d6ca, 3, 0x4f8), (0x1d6be, 2, 0x2841)]:
        checked_fixup(exe, le, offset, segment, value)
    put(BASE+0x3f59, 0x70000)
    for start, end in ((0x19c7, 0x19d7), (0x27f5, 0x2841), (0x287e, 0x297e)):
        w(start, objects[1]['payload'][start:end])
    for addr, value in ((0x68e, FRAME), (0x6aa, 0x30000), (0x6b2, 0x40000), (0x19e0, 0x40000),
                        (0x190e, 128), (0x1912, 128), (0x2849, 0x55000), (0x1969, 0x30000)):
        put(addr, value)
    w(0x6c6, bytes([1]))
    if native:
        for addr, value in ((0x6ce, 0x55000), (0x6d3, 0x58000), (0x18de, 32), (0x18e2, 32),
                            (0x18ce, 0x60000), (0x18ee, 0x64000), (0x18fe, 0x66000), (0x18da, 0x67000)):
            put(addr, value)
        w(0x5504e, bytes([255]))  # B1EC: unlimited distance
        w(0x55058, bytes([1]))
        w(0x66008, bytes([1]))
        # WRK AH=4 returns NZ for permission. AF07 and AD5F execute in full.
        w(0x58000, bytes.fromhex('803d1000080000c3'))
    else:
        w(BASE+0xaf07, bytes.fromhex('803d1000080000c3'))

    def validate(uc, *_):
        if native:
            allowed = bool(uc.reg_read(UC_X86_REG_EFLAGS) & 64)
        else:
            allowed = not (policy == 1 or (policy == 2 and len(points) == 1))
            w(0x80010, bytes([not allowed]))
        points.append([*struct.unpack('<II', uc.mem_read(0x2841, 8)), int(allowed)])

    boundary = BASE + (0xaecd if native else 0xaf07)
    cpu.hook_add(UC_HOOK_CODE, validate, begin=boundary, end=boundary)
    result = []
    for width, height, line in ((1,1,0), (2,3,0), (5,2,0), (1,1,1), (1,1,2)):
        for x, y in ((0,0), (167,95), (447,447), (450,169)):
            for policy in range(5 if native else 3):
                for layer in range(3):
                    points = []
                    if native:
                        cell = (4 + (y >> 5))*32 + 4 + (x >> 5)
                        w(0x60000, bytes(3*4096))
                        w(0x64000, bytes(4096))
                        w(0x67000, bytes(1024))
                        w(0x80010, bytes([policy != 4]))
                        if policy == 0:
                            put(0x64000 + cell*4, 1)
                        elif policy == 1:
                            put(0x60000 + layer*4096 + cell*4, 64)
                        elif policy == 2:
                            w(0x67000 + cell, bytes([1]))
                    w(2, bytes([(3,5,10)[layer]]))
                    w(FRAME, BACKGROUND)
                    w(0x70000, bytes(784))
                    w(0x55003, bytes([width, height]))
                    w(0x55077, bytes([layer, int(line == 2)]))
                    put(0x1932, x)
                    put(0x1936, y)
                    put(0x4f0, 160 if line else 0)
                    put(0x4f4, 192 if line else 0)
                    run(cpu, 0xae57, 0, 0, 0)
                    put(0x80000, STOP)
                    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                    cpu.emu_start(BASE+0x1d616, STOP, count=500000)
                    if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
                        raise ValueError((width, height, x, y, line, policy, layer))
                    spec = [width,height,line,x,y,layer] + ([policy] if native else [])
                    result.append([spec, points, cpu.mem_read(0x27f4,1)[0],
                                   hashlib.sha256(cpu.mem_read(FRAME, len(BACKGROUND))).hexdigest(),
                                   hashlib.sha256(cpu.mem_read(0x70000, 784)).hexdigest()])
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    parser.add_argument('--native', action='store_true')
    args = parser.parse_args()
    rows = generate(args.game, args.native)
    args.fixture.write_text(json.dumps(rows, separators=(',', ':'))+'\n')
    print(len(rows), sum(len(row[1]) for row in rows))
