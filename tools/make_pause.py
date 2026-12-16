"""C100. Suspend 112E5 at 112F1, inject timer and keyboard ISR bodies, resume."""
import argparse
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESI, UC_X86_REG_ESP
from verify_campaign_marks import BASE, STOP, INNER_MZ, machine, read_le_objects


def generate(game):
    cpu = machine(game)
    raw = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    entry = struct.unpack_from('<I', raw, 0x40de)[0]
    assert entry == 0x112e5
    write = cpu.mem_write
    read = cpu.mem_read

    def run(pc, end, count):
        cpu.emu_start(BASE+pc, end, count=count)
        return cpu.reg_read(UC_X86_REG_EIP)

    rows = []
    for flags in (0, 1, 3, 9, 17):
        for held in (0, 0x1e):
            for delay in (1, 2, 254, 255, 256, 257, 513):
                for key in (1, 0x39, 0x1e, 0xe04b):
                    write(0x40d2, raw[0x40d2:0x40f0])
                    write(0x40d5, bytes([flags]))
                    write(0x1c35, struct.pack('<H', held)+bytes(12))
                    write(0x19e4, bytes(7))
                    write(0x1c4d, bytes(2))
                    write(0x908e, b'\xfd')
                    write(0x80000, struct.pack('<I', STOP))
                    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                    cpu.reg_write(UC_X86_REG_ESI, 0x40d2)
                    pc = run(entry, STOP, 64)
                    paused = pc != STOP
                    if paused:
                        if pc not in (BASE+0x112f1, BASE+0x112f9):
                            raise ValueError(hex(pc))
                        # Finish at the CMP boundary before injecting IRQs.
                        if pc == BASE+0x112f9:
                            assert run(0x112f9, BASE+0x112f1, 1) == BASE+0x112f1
                        for _ in range(delay):
                            assert run(0x41ce, BASE+0x41d4, 1) == BASE+0x41d4
                        for scan in ([0xe0, key & 255] if key > 255 else [key]):
                            cpu.reg_write(UC_X86_REG_EAX, scan)
                            assert run(0x4101, BASE+0x4173, 100) == BASE+0x4173
                        assert run(0x112f1, STOP, 16) == STOP
                    assert cpu.reg_read(UC_X86_REG_ESP) == 0x80004
                    assert run(0xa10b, BASE+0xa1d0, 80) == BASE+0xa1d0
                    rows.append([flags, held, delay, key, paused, *struct.unpack('<HH', read(0x1c35, 4)),
                                 read(0x19e4, 1)[0], read(0x1c4e, 1)[0]])
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), separators=(',', ':'))+'\n')
