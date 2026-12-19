"""C77. Execute 59DE with the original LE:3 row and info records."""
import argparse
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EDI
from analyze_executable import INNER_MZ, read_le_objects
from verify_campaign_marks import BASE, machine, run
from verify_group_panel import port_template

SOURCE = Path(__file__).resolve().parents[1]/'scripts/OriginalGroupPanel.cs'
QUEUE, POOL, HEADER = 0x7f2, 0x30000, 0x40000


def check(game, entry=0x59de):
    cpu = machine(game)
    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    row = port_template(SOURCE)
    info = bytearray(port_template(SOURCE, 'InfoTemplate'))
    if row != data[0x472:0x490] or info != data[0x2a0:0x2be]:
        raise ValueError('Unexpected group templates')
    if data[0x297:0x2a0] != struct.pack('<IIB', 30, 0x5960, 0x2c):
        raise ValueError('Unexpected group header')
    info[26:28] = b'\xff\xff'
    w = cpu.mem_write

    def put(address, value):
        w(address, struct.pack('<I', value))

    # The flat test DS contains the two templates and the queue. Relocate the
    # indirect initializer only in the emulator. The final sound is stubbed.
    w(0x297, data[0x297:0x2be])
    put(0x29b, BASE+0x5960)
    w(0x472, row)
    nested = entry in (0x5eeb, 0x6137)
    if nested:
        w(0x44b, data[0x44b:0x472])
        put(0x44f, BASE+0x59de)
    w(BASE+0xa4a9, b'\xc3')
    put(0x6aa, POOL)
    for army in range(3):
        start = 0x50000+army*0x1000
        put(0x6ce+army*86, start)
        for template in range(4):
            w(start+171*template+5, struct.pack('<H', 0x8100+army*256+template))

    total = 0
    for viewer in (0, 1, 3, 7):
        for count in range(13):
            w(0x1972, bytes([viewer]))
            w(0x1c87, b'\x07')
            kinds = [((i+viewer)%3, i%4) for i in range(count)]
            records = [(army, kind, 7, 1+i) for i, (army, kind) in enumerate(kinds)]
            records += [(a, k, 7, 127) for a, k in reversed(kinds)]
            records += [(2, 3, 8, 1), (1, 2, 7, 0), (0, 1, 7, 128), (2, 1, 7, 255)]
            offset = 64
            for i, (army, kind, group, hp) in enumerate(records):
                record = bytearray(49+i%4)
                record[0], record[14], record[27], record[25] = army, kind, group, hp
                struct.pack_into('<I', record, 16, len(record))
                w(POOL+offset, bytes(record))
                offset += len(record)
            put(0xdce, QUEUE)
            w(0xdd3, b'\xa5')
            w(HEADER, b'\xa5'*30)
            cpu.reg_write(UC_X86_REG_EDI, HEADER)
            expected = bytearray()
            top = 224-27*count
            for i, (army, kind) in enumerate(kinds):
                item = bytearray(row)
                item[2], item[20] = kind, army
                struct.pack_into('<i', item, 8, top+50*i)
                struct.pack_into('<H', item, 21, 0x8100+army*256+kind)
                expected.extend(item)
            if count:
                expected.extend(info)
            fields = struct.pack('<IhB', 2*count, top, count) if count else b'\xa5'*7
            if nested:
                header = bytearray(data[0x454:0x472])
                if count:
                    header[22:29] = fields
                expected = header+expected
            w(QUEUE-1, b'\xa5'*(len(expected)+2))
            # Viewer 0 overlaps the tail of the longest queue in this flat
            # memory model. The input chain is consumed before those writes.
            put(0x988+245*viewer, 64)
            put(0x983+245*viewer, offset)
            run(cpu, entry, 0, 0, 0)
            if cpu.mem_read(QUEUE-1, len(expected)+2) != b'\xa5'+expected+b'\xa5':
                raise ValueError(f'Queue mismatch for viewer {viewer}, kinds {count}')
            if (cpu.mem_read(0xdce, 4) != struct.pack('<I', QUEUE+len(expected)) or
                    cpu.mem_read(0xdd3, 1)[0] != (0x2c if count else (0x33 if nested else 0xa5))):
                raise ValueError('Queue end or mode mismatch')
            if not nested and cpu.mem_read(HEADER+22, 7) != fields:
                raise ValueError('Member count or position mismatch')
            total += len(expected)//30
    return total


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    game = parser.parse_args().game
    for entry in (0x59de, 0x5eeb, 0x6137):
        print(f'{entry:X}', check(game, entry), 'records')
