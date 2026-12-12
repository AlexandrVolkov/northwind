"""C38: resolve participant and UI offsets, then exercise original save/load copies."""
import argparse
import hashlib
from pathlib import Path
import struct

from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_EIP)
from analyze_executable import INNER_MZ, read_le_objects
from music_source import checked_fixup
from verify_campaign_marks import BASE, EXE_SHA256, machine

TABLE, STRIDE, CAPACITY = 0x97a, 0xf5, 16
SIZE = STRIDE*CAPACITY


def verify(game):
    exe = (game/'NORWIND.EXE').read_bytes()
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown executable')
    le, objects = read_le_objects(exe, INNER_MZ)
    cpu = machine(game)
    # Model a flat DS with object 2 at offset zero and object 3 at its relative base.
    bases = {k: objects[k-1]['preferred_base']-objects[1]['preferred_base'] for k in (2, 3)}
    for obj, sites in {
        2: {0x2e47: 0x6c6, 0x2e4e: 0x1971, 0x4241: 0x18ca, 0x4248: 0x18cc,
            0x4255: 0x18ce, 0xe682: TABLE, 0xef53: TABLE, 0xfae3: TABLE,
            0xfdb3: TABLE, 0xfdb9: 0x696},
        3: {0xdeca: 0xdce, 0xdece: 0x7f2, 0xded4: 0xdd3, 0xe09c: 0xdd2,
            0xe662: 0xdd4, 0xef41: 0xdd7}
    }.items():
        for source, target in sites.items():
            checked_fixup(exe, le, source, obj, target)
            cpu.mem_write(BASE+source, struct.pack('<I', bases[obj]+target))

    def execute(start, stop):
        cpu.emu_start(BASE+start, BASE+stop, count=6000)
        if cpu.reg_read(UC_X86_REG_EIP) != BASE+stop:
            raise ValueError(f'Unexpected stop from {start:X}')

    for number in [*range(1, 11), 21, 22]:
        scn = (game/f'SCENA_{number:02}.SCN').read_bytes()
        cpu.mem_write(0x40000, scn[:1024])
        cpu.reg_write(UC_X86_REG_EDX, 0x40000)
        execute(0x2e42, 0x2e61)
        count = 9 if number == 5 else 8
        if (cpu.mem_read(0x6c6, 1)[0], cpu.mem_read(0x1971, 1)[0],
            cpu.reg_read(UC_X86_REG_EAX)) != (count, count-1, count):
            raise ValueError(f'Unexpected participant count for {number}')

    cpu.mem_write(0x696, struct.pack('<I', 0x40000))
    for i in range(300):
        old = hashlib.shake_256(f'live:{i}'.encode()).digest(SIZE)
        saved = hashlib.shake_256(f'save:{i}'.encode()).digest(SIZE)
        cpu.mem_write(TABLE-1, b'!'+old+b'after')
        cpu.mem_write(0x40000, saved)
        cpu.mem_write(bases[3]+0xdce, bytes([255])*6)
        execute(0xdec8, 0xded9)
        if cpu.mem_read(bases[3]+0xdce, 6) != struct.pack('<IBB', bases[3]+0x7f2, 255, 0):
            raise ValueError('Unrelocated UI reset')
        cpu.reg_write(UC_X86_REG_EDX, 0x50000)
        execute(0xfadf, 0xfaee)
        if cpu.mem_read(0x5004d, SIZE) != old or cpu.reg_read(UC_X86_REG_ESI) != TABLE+SIZE:
            raise ValueError('Save snapshot mismatch')
        execute(0xfdb2, 0xfdd0)
        expected = b''.join(old[p:p+9]+saved[p+9:p+STRIDE] for p in range(0, SIZE, STRIDE))
        if (cpu.mem_read(TABLE-1, SIZE+6) != b'!'+expected+b'after' or
                cpu.reg_read(UC_X86_REG_EDI) != TABLE+SIZE or cpu.reg_read(UC_X86_REG_ECX)):
            raise ValueError(f'Load mismatch at {i}')
    print('PASS: 16 fixups, 12 SCN headers, 300 UI resets, snapshots and reloads of 16 x F5')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    verify(parser.parse_args().game)
