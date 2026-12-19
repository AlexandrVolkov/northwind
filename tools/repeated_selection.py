"""C98. Exercise two left clicks with repeated idle polls, keeping the map state."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_ECX, UC_X86_REG_EDX
from analyze_executable import INNER_MZ, read_le_objects
from verify_campaign_marks import BASE, machine, run


def check(game):
    cpu = machine(game)
    w = cpu.mem_write

    def put(at, *values):
        w(at, struct.pack(f'<{len(values)}I', *values))

    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    put(20, BASE+struct.unpack_from('<I', data, 20)[0])
    for address in (0x4e, 0x147):
        size, callback = struct.unpack_from('<II', data, address)
        w(address, data[address:address+9+size])
        put(address+4, BASE+callback)
    w(0x16e, data[0x16e:0x18c])
    for entry in (0x1df08, 0xd182, 0xa4a9):
        w(BASE+entry, b'\xc3')
    events = []

    def trace(uc, addr, size, user):
        events.append(addr-BASE)

    for pc in (0x4965, 0x6a73, 0x6acd, 0x200b5, 0xb616, 0xa4a9, 0xd182):
        cpu.hook_add(UC_HOOK_CODE, trace, begin=BASE+pc, end=BASE+pc)
    put(0x6aa, 0x40000)
    put(0x6ce, 0x50000)
    put(0x18ce, 0x30000, 0x30400, 0x30800, 0x32000)
    put(0x18de, 16, 16, 512, 512)
    put(0x18ee, 0x33000)
    put(0x18fe, 0x34000)
    put(0xed20, 0x60000)
    w(0x1ca8, b'\x01')
    for index in range(4):
        obj = 0x40040+64*index
        put(0x30000+4*(16*4+3+index), 64*(index+1))
        w(obj+14, bytes([int(index == 2), 1]))
        w(obj+25, b'\x40')
        w(obj+32, b'\x01')
        w(0x50045+171*index, b'\x64')
    digest = hashlib.sha256()
    counts = Counter()
    for owner in (0, 1):
        for index in range(3):
            for gap in (0, 1, 2, 4, 8, 16, 32):
                for held in (1, 2, 3):
                    w(0, bytes(20))
                    put(0x193a, 0)
                    put(0x1969, 0)
                    put(0x1946, 0)
                    put(0x1965, 0)
                    put(0xdce, 0x7f2)
                    w(0x1c86, bytes(4))
                    for j in range(4):
                        w(0x40043+64*j, bytes([owner]))
                    events.clear()
                    sequence = [(0, 1)]*held+[(0, 0)]*(gap+1)+[(index, 1)]*held+[(index, 0)]
                    for tick, (cell, button) in enumerate(sequence):
                        w(0x19e4, bytes([(253+tick) & 255]))
                        cpu.reg_write(UC_X86_REG_ECX, 16+32*(3+cell)+10)
                        cpu.reg_write(UC_X86_REG_EDX, 16+32*4+10)
                        run(cpu, 0x11538, 0, button, 0)
                        run(cpu, 0x486d, 0, 0, 0)
                        for at, size in [(3, 11), (0x1946, 4), (0x1965, 8), (0x1c86, 1)]:
                            digest.update(cpu.mem_read(at, size))
                        selected = 0 if tick < held else 0x40040
                        if tick == len(sequence)-1:
                            selected += index*64
                        if cpu.mem_read(0x1969, 4) != struct.pack('<I', selected):
                            raise ValueError(f'Selection {owner} {index} {gap} {held} {tick}')
                    calls = [0x6a73]+([0xd182] if owner == 0 else [])+[0xa4a9]
                    if [pc for pc in events if pc != 0x4965] != calls*2 or events.count(0x4965) != len(sequence):
                        raise ValueError(f'Unexpected selection calls {events}')
                    if any(cpu.mem_read(0x40040, 256)[27::64]) or cpu.mem_read(0x609df, 1)[0]:
                        raise ValueError('Unexpected group')
                    counts['sequences'] += 1
                    counts['polls'] += len(sequence)
    return dict(counts, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(check(parser.parse_args().game), indent=2))
