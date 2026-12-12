"""Replay the Watcom startup copies in flat memory, before runtime initialization."""
import argparse
import hashlib
import json
from pathlib import Path

from unicorn.x86_const import UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    hashes = []
    for group in range(6):
        digest = hashlib.sha256()
        for i in range(300):
            tail = [b'', b' '*127, b' x  ', b'\t ', b'\xff'*127, bytes([i%255+1])* (i%112)][group]
            tail = b' ' * (i%16 if group == 5 else 0) + tail
            env = b'PATH=.\0' + b'No87=x\0'*(i%4) + b'no87X=\0NO87\0'
            path = b'C:\\GAME\\' + bytes([1+i%255])*(i%64)
            cpu.mem_write(0x80, bytes([len(tail)]) + tail + b'\r')
            cpu.mem_write(0x6000, env + b'\0\x01\0' + path + b'\0')
            cpu.mem_write(0x2de0, b'\xcc'*256)
            cpu.reg_write(UC_X86_REG_ESI, 0x6000)
            cpu.reg_write(UC_X86_REG_EDI, 0x81)
            cpu.reg_write(UC_X86_REG_ESP, 0x8000)
            cpu.emu_start(BASE+0x37d, BASE+0x451, count=5000)
            if cpu.reg_read(UC_X86_REG_EIP) != BASE+0x451 or cpu.reg_read(UC_X86_REG_ESP) != 0x8000:
                raise ValueError(f'Bad runtime state {group}/{i}')
            for address, size in [(0x2b0c, 2), (0x2adc, 4), (0x2ae4, 8), (0x2af0, 4), (0x2de0, 256)]:
                digest.update(cpu.mem_read(address, size))
        hashes.append(digest.hexdigest())
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
