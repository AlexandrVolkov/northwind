"""C77. LE:3 33F, variable-length records and DF7E capacity in 5969."""
import argparse
from pathlib import Path
import struct

from analyze_executable import INNER_MZ, read_le_objects
from verify_campaign_marks import BASE, machine, run


def check(game):
    cpu = machine(game)
    exe = (game/'NORWIND.EXE').read_bytes()
    data = read_le_objects(exe, INNER_MZ)[1][2]['payload']
    widget = data[0x33f:0x35d]
    if (widget[:2] != bytes([0x82, 0x2e]) or struct.unpack_from('<I', widget, 12)[0] != 0xe65a
            or cpu.mem_read(BASE+0xe65a, 1) != b'\xc3'):
        raise ValueError('Unexpected order template')
    w = cpu.mem_write
    w(0x33f, widget)
    w(0x1969, struct.pack('<I', 0x30000))
    # Keep the flat DS table separate from the high end of the LE:3 queue.
    start, limit = 0x40000, 0xdce
    checks = copies = rejected = 0
    for army in range(6):
        for owner in range(16):
            w(0x30000, bytes([army, 0, 0, owner]))
            slot = 0x6df+86*army+4*owner
            w(slot, struct.pack('<I', start))
            for room in (0, 29, 30, 90, 120):
                pos = start
                selected = []
                for i, (tag, delta, pairs) in enumerate([
                    (0x80, 5, 0), (0x81, 7, 1), (0x80, 0, 3),
                    (0x80, 0xffffffff, 255), (0, 8, 2), (0x80, 4, owner),
                ]):
                    raw = bytearray(16+2*pairs)
                    raw[0], raw[1], raw[15] = tag, i, pairs
                    struct.pack_into('<I', raw, 3, delta)
                    w(pos, bytes(raw))
                    if i in (0, 3, 5):
                        selected.append((pos+3+delta) & 0xffffffff)
                    pos += len(raw)
                w(pos, b'\x80\xff')
                first = limit-room
                expected = bytearray([0xa5])*(room+32)
                struct.pack_into('<I', expected, room+1, first)
                w(first-1, bytes(expected))
                at = 1
                for j, ref in enumerate(selected):
                    fits = at+30 <= room+1
                    if fits:
                        expected[at:at+30] = widget
                        struct.pack_into('<I', expected, room+1, first-1+at+30)
                        copies += 1
                    else:
                        rejected += 1
                    # Even if DF7E returned early, 59B0 and 59B3 still write.
                    struct.pack_into('<I', expected, at+18, ref)
                    struct.pack_into('<I', expected, at+8, 40+20*j)
                    if fits:
                        at += 30
                run(cpu, 0x5969, 0, 0, 0)
                if cpu.mem_read(first-1, len(expected)) != expected or cpu.mem_read(0, 2) != b'.\0':
                    raise ValueError(f'Order queue mismatch: army={army}, owner={owner}, room={room}')
                checks += 1
            w(slot, bytes(4))
    return checks, copies, rejected


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(check(parser.parse_args().game))
