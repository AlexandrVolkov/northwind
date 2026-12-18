"""C64. Exercise ARMY__00 6FE and 735 with separate source and destination records."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EDI as DI,
    UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP)
from verify_campaign_marks import STOP, machine


def generate(game):
    cpu = machine(game)
    w = cpu.mem_write
    w(0x20000, (game/'ARMY__00.WRK').read_bytes())
    w(0x109, struct.pack('<I', 0x7000))
    w(0x7000, b'\xc3')

    def random_byte(*_):
        digest.update(b'R')
        cpu.reg_write(AX, seed)

    cpu.hook_add(UC_HOOK_CODE, random_byte, begin=0x7000, end=0x7000)
    hashes = {}
    for entry in (0x6fe, 0x735):
        digest = hashlib.sha256()
        for seed in range(256):
            w(0x30000, bytes([seed])*34)
            w(0x40000, bytes([255-seed])*34)
            for step in range(18):
                ah = (seed if seed != 1 else 0) if not step else 1
                if step == 17:  # frame FFFFh, delay either one or zero, zero cycles left
                    w(0x30003, b'\xff\xff')
                    w(0x30016, bytes([seed&1, 0]))
                w(0x80000, struct.pack('<I', STOP))
                for r, v in [(AX, ah<<8), (DI, 0x40000 if step else 0x30000),
                             (SI, 0x30000 if step else 0x40000), (SP, 0x80000)]:
                    cpu.reg_write(r, v)
                cpu.emu_start(0x20000+entry, STOP, count=40)
                if cpu.reg_read(IP) != STOP:
                    raise ValueError((entry, seed, step))
                for addr in (0x30000, 0x40000):
                    digest.update(cpu.mem_read(addr, 34))
        hashes[f'{entry:x}'] = digest.hexdigest()
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n', encoding='utf-8')
