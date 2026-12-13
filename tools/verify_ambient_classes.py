"""Compare LE:1 14877..148DB (part of 14838, the start of a mission): the ambient index of every SEG2 record (high nibble of byte 1) is rewritten from its terrain class (byte 0 & 7):
0->3, 1->1, 2->0, 3->4, 4->5, 5->2, 6->6, 7->7 (the six looped MAP_1.FX channels 148ED..14956 are sounds 3, 1, 0, 4, 5, 2 and 141E0 stores the sound number in voice +1Bh,
so a channel is weighted by the bin of its sound). Runs the real code under Unicorn on the SEG2 of the 12 shipped maps and a synthetic table of all 256 values of bytes 0 and 1."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def run(cpu, table):
    count = len(table)//8
    cpu.mem_write(0x18fe, struct.pack('<I', 0x40000))
    cpu.mem_write(0x1902, struct.pack('<I', count))
    cpu.mem_write(0x40000, table)
    cpu.reg_write(UC_X86_REG_ESP, 0x8000)
    cpu.emu_start(BASE+0x14877, BASE+0x148dd, count=40*count+100)
    if cpu.reg_read(UC_X86_REG_EIP) != BASE+0x148dd:
        raise ValueError('did not reach 148DD')
    return bytes(cpu.mem_read(0x40000, len(table)))


def synthetic():
    return b''.join(struct.pack('<BB6s', a, b, bytes([a ^ b, 1, 2, 3, 4, 5])) for a in range(256) for b in range(0, 256, 17))


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    hashes = {}
    for number in [*range(1, 11), 21, 22, 0]:
        if number == 0: table = synthetic()
        else:
            raw = (game/f'MAP_{number}.MAP').read_bytes()
            seg = (game/Path(raw[4:17].split(b'\0')[0].decode('ascii')).name.upper()).read_bytes()
            count, = struct.unpack_from('<I', seg, 4)
            table = seg[21+count:21+9*count]
        hashes[str(number)] = hashlib.sha256(run(cpu, table)).hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
