"""C77. Verify complete DEE4 blocks up to dispatch to the initializer."""
import argparse
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_EIP, UC_X86_REG_ESP
from analyze_executable import INNER_MZ, read_le_objects
from verify_campaign_marks import BASE, machine
from widget_queue_audit import FIRST, LIMIT, CAPACITY

# LE:3 offset, setup sites, mode, initializer, callbacks in queue order.
BLOCKS = (
    (0x04e, (0x6aa0,), 0x29, 0x5716, (0x5af6, 0xe65a, 0x6142, 0x63cb)),
    (0x147, (0x6ac2, 0x6aff), 0x2b, 0x5787, (0x5b55,)),
    (0x18c, (0x25bd, 0x9e36), 0x64, 0xe65a, (0x11150, 0xebd8)),
    (0x1d1, (0x539c,), 0x2c, 0x58ca, (0x5c2e,)),
    (0x216, (0x65d4,), 0x29, 0x64ad, (0x658a,)),
    (0x37b, (0x6b09,), 0x32, 0x59c8, (0x5df6, 0xe65a, 0x612b, 0x5f0a, 0x5fc5, 0x6057)),
    (0x44b, (0x5eeb, 0x6137), 0x33, 0x59de, (0x5e1c,)),
    (0x490, (0x9c8a,), 0x34, 0xe65a, (0x66bb,)),
    (0x3b27, (0xec2d,), 1, 0xe65b, (0xe636,)),
    (0x3b5d, (0xec51,), 2, 0xe717, (0xe636,)),
    (0x3b94, (0xf83c,), 3, 0xe81a, (0xe636,)),
    (0x3bcc, (0xecf1, 0xf84e), 5, 0xe9f0, (0xeca3,)),
)


def check(game):
    cpu = machine(game)
    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    calls = []

    def dispatch(uc, address, *_):
        calls.append((address-BASE, uc.reg_read(UC_X86_REG_ESI), uc.reg_read(UC_X86_REG_EDI)))

    for init in {block[3] for block in BLOCKS}:
        cpu.mem_write(BASE+init, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, dispatch, begin=BASE+init, end=BASE+init)

    accepted = rejected = 0
    original = bytes((i*17+3) & 255 for i in range(CAPACITY))
    for src, sites, mode, init, callbacks in BLOCKS:
        size = 30*len(callbacks)
        if struct.unpack_from('<IIB', data, src) != (size, init, mode):
            raise ValueError(f'Unexpected header at {src:X}')
        rows = data[src+9:src+9+size]
        if tuple(struct.unpack_from('<I', rows, i+12)[0] for i in range(0, size, 30)) != callbacks:
            raise ValueError(f'Callback mismatch at {src:X}')
        cpu.mem_write(src, struct.pack('<IIB', size, BASE+init, mode)+rows)
        for site in sites:
            end = site+10
            if cpu.mem_read(BASE+site, 10) != struct.pack('<BIBi', 0xbe, src, 0xe8, 0xdee4-end):
                raise ValueError(f'Unexpected setup at {site:X}')
            for room in (CAPACITY, CAPACITY-30, size+1, size, size-1, 1, 0):
                calls.clear()
                dest = LIMIT-room
                initial = b'\x7e'+original+struct.pack('<I', dest)+b'\x19\x27\x55'
                cpu.mem_write(FIRST-1, initial)
                cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                cpu.emu_start(BASE+site, BASE+end, count=300)
                if cpu.reg_read(UC_X86_REG_EIP) != BASE+end or cpu.reg_read(UC_X86_REG_ESP) != 0x80000:
                    raise ValueError(f'Unexpected return at {site:X}')
                expected = bytearray(initial)
                if room >= size:
                    offset = dest-FIRST+1
                    expected[offset:offset+size] = rows
                    struct.pack_into('<I', expected, CAPACITY+1, dest+size)
                    expected[-2] = mode
                    accepted += 1
                else:
                    rejected += 1
                if calls != ([(init, src, dest)] if room >= size else []):
                    raise ValueError(f'Initializer mismatch at {site:X}, room={room}')
                if cpu.mem_read(FIRST-1, len(initial)) != expected:
                    raise ValueError(f'Block mismatch at {site:X}, room={room}')
    return accepted, rejected


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(check(parser.parse_args().game))
