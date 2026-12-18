"""C77. Check the LE:3 scroll export, label references and the native 1CFEF dispatcher."""
import argparse
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX,
                               UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EIP)
from analyze_executable import INNER_MZ, read_le_objects
from verify_campaign_marks import BASE, machine, run
from victory_source import extract

ROOT = Path(__file__).resolve().parents[1]
TABLE = 0xdddc
LABELS = (0xec8f, 0xec98, 0xeca1, 0xecaa, 0xecb0, 0xecaa, 0xecb0, 0xecec, 0xecbb, 0xecda)


def check(game):
    exe = (game/'NORWIND.EXE').read_bytes()
    export = json.loads((ROOT/'data/original_victory_scroll.json').read_bytes())
    if extract(exe) != export:
        raise ValueError('Victory scroll export differs from NORWIND.EXE')
    rows = export['records']
    if len(rows) != 22 or export['terminator_le3'] != TABLE + 36 * len(rows):
        raise ValueError('Unexpected scroll layout')
    cpu = machine(game)
    data = read_le_objects(exe, INNER_MZ)[1][2]['payload']
    cpu.mem_write(0, data)
    calls = []
    regs = (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX)

    def capture(uc, address, size, user):
        if address == BASE + 0x1b258:
            calls.append(('draw', uc.reg_read(UC_X86_REG_ESI), *map(uc.reg_read, regs[2:])))
            for reg, value in zip(regs, (11, 22, 33, 44)):
                uc.reg_write(reg, value)
        else:
            calls.append(('restore', *map(uc.reg_read, regs)))

    for entry in (0x186f7, 0x1b258):
        cpu.mem_write(BASE + entry, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, capture, begin=BASE + entry, end=BASE + entry)

    def records():
        return list(struct.iter_unpack('<9I', cpu.mem_read(TABLE, 36 * len(rows))))

    for r in rows:
        cpu.mem_write(r['le3'], b'\xff' * 8)
        cpu.mem_write(r['le3'] + 28, b'\xff' * 4)
    run(cpu, 0x1cfef, 0, 0, 0)
    if bytes(cpu.mem_read(TABLE, 36 * len(rows))) != data[TABLE:export['terminator_le3']]:
        raise ValueError('1D006 failed to reset coordinates or draw state')

    for previous in (False, True):
        calls.clear()
        run(cpu, 0x1cfef, 2, 0, 0)
        expected = []
        for r in rows:
            if previous:
                expected.append(('restore', 11, 22, 33, 44))
            expected.append(('draw', r['text_le3'], r['initial_x'], r['initial_y']))
        if calls != expected or any(r[5:] != (11, 22, 33, 44) for r in records()):
            raise ValueError('1D029 draw order or saved registers differ')

    cpu.mem_write(0xa0ab, b'\xfe')
    cpu.mem_write(0x9fc7, b'\x00')
    cpu.mem_write(0x1c35, bytes(2))
    for tick in range(1, 6381):
        cpu.mem_write(0x19e4, bytes([(254 + tick) & 255]))
        run(cpu, 0x1cfef, 1, 0, 0)
        offset = tick // 5
        if any(y != initial - offset for _, y, _, initial, *_ in struct.iter_unpack(
                '<IiIi5I', cpu.mem_read(TABLE, 36 * len(rows)))):
            raise ValueError(f'Unexpected position at tick {tick}')
        if tuple(cpu.mem_read(0x9fc7, 2)) != (offset >= 1276, tick % 5 == 0):
            raise ValueError(f'Unexpected flags at tick {tick}')
        if tick in (3999, 4000):
            cpu.emu_start(BASE + 0x1cfa1, BASE + 0x1cfdb, count=2)
            if cpu.reg_read(UC_X86_REG_EIP) != BASE + (0x1cfaa if tick == 3999 else 0x1cfb6):
                raise ValueError('Unexpected keyboard wait boundary')

    # Capture native string concatenations including the FF,00 suffix after each value.
    labels = []
    def append(uc, address, size, user):
        labels.append((uc.reg_read(UC_X86_REG_EAX), uc.reg_read(UC_X86_REG_EBX)))
    cpu.hook_add(UC_HOOK_CODE, append, begin=BASE + 0x1d108, end=BASE + 0x1d108)
    cpu.mem_write(0xb1c0, struct.pack('<I', 0x90000))
    run(cpu, 0x1cccd, 0, 0, 0)
    buffers = [rows[i]['text_le3'] for i in (10, 11, 12, 14, 15, 17, 18, 19, 20, 21)]
    if labels != [(b, p) for b, label in zip(buffers, LABELS) for p in (label, 0xec8d)]:
        raise ValueError(f'Unexpected append destinations {labels}')
    print('22 records, 44 draws, 22 restores, 6380 ticks, 20 label/suffix references')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    check(parser.parse_args().game)
