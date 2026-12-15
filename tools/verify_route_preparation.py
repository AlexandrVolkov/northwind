"""C81. Compare the entire synthetic data segment after LE:1 73F5..7497."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EIP
from verify_campaign_marks import machine, BASE


def generate(game, mutation=None):
    cpu = machine(game)
    if mutation:
        addr, old, new = mutation
        if cpu.mem_read(BASE+addr, 1)[0] != old:
            raise ValueError('Unexpected operand')
        cpu.mem_write(BASE+addr, bytes([new]))
    digest = hashlib.sha256()
    seed = bytes((i*37 + i//256) & 255 for i in range(65536))
    for i in range(512):
        ds = bytearray(seed)
        army, kind = i % 6, (i // 6) % 32
        struct.pack_into('<I', ds, 0x6ce+86*army, 0x5000+army*0x1600)
        struct.pack_into('<BxxBIIxBB', ds, 0x4000, army, (i//4)%16,
                         (i*0x100003f)&0xffffffff, (0xffffffff-i*0x2000021)&0xffffffff, i&255, kind)
        cpu.mem_write(0, bytes(ds))
        cpu.reg_write(UC_X86_REG_ESI, 0x4000)
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE+0x73f5, BASE+0x7497, count=100)
        if cpu.reg_read(UC_X86_REG_EIP) != BASE+0x7497:
            raise ValueError(i)
        digest.update(cpu.mem_read(0, len(ds)))
    return dict(count=512, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    baseline = generate(args.game)
    for change in [(0x73fc, 0x12, 0x13), (0x7415, 3, 1), (0x7477, 16, 15)]:
        if generate(args.game, change) == baseline:
            raise ValueError(f'Undetected mutation {change}')
    args.fixture.write_text(json.dumps(baseline, indent=2)+'\n')
