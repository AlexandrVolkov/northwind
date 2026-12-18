"""Sweep every literal through all horizontal branches of both sprite blitters."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_ECX, UC_X86_REG_EDX
from verify_campaign_marks import machine, run


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0x68e, struct.pack('<I', 0x90000))
    cpu.mem_write(0x60000, bytes((i+57) & 255 for i in range(256)))
    rows = []
    for entry in (0x1e153, 0x1e325):
        for left in (90, -1, 415, -12, 426):
            for fill in (0, 255):
                for shift in (0, 16):
                    frame = bytearray([fill])*307200
                    runs = bytearray()
                    for y in range(8):
                        runs.extend([1, 160])
                        for x in range(32):
                            index = (32*y+x+shift) & 255
                            runs.append(index)
                            if 0 <= left+x+1 < 448:
                                frame[(y+116)*640+16+left+x+1] = (index+(57 if entry == 0x1e153 else 0)) & 255
                        runs.append(1)
                    cpu.mem_write(0x90000, bytes([fill])*307200)
                    cpu.mem_write(0x50000, bytes(runs))
                    cpu.reg_write(UC_X86_REG_ECX, 0x60000)
                    cpu.reg_write(UC_X86_REG_EDX, 0x822)
                    run(cpu, entry, left, 100, 0x50000)
                    actual = cpu.mem_read(0x90000, len(frame))
                    if actual != frame:
                        raise ValueError((entry, left, fill, shift))
                    rows.append([entry, left, fill, shift, hashlib.sha256(actual).hexdigest()])
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(generate(args.game), separators=(',', ':')))
