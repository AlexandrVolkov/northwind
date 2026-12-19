"""C99. ARMY__02.WRK 116E through FS:1AF, timer cancellation and 44C0."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, machine, run


def prepare(game, wrk_bytes=None):
    cpu = machine(game)
    w = cpu.mem_write
    wrk = 0x90000
    w(wrk, wrk_bytes if wrk_bytes is not None else (game/'ARMY__02.WRK').read_bytes())
    loader = BASE+0x2ca5
    if cpu.mem_read(loader, 10) != bytes.fromhex('6467c706af01548a0000'):
        raise ValueError('Unexpected FS:1AF binding')
    w(loader+6, struct.pack('<I', BASE+0x8a54))
    cpu.emu_start(loader, loader+10, count=1)
    return cpu, wrk


def generate(game, wrk_bytes=None):
    cpu, wrk = prepare(game, wrk_bytes)
    w = cpu.mem_write
    drops = []
    def observe(uc, *_):
        drops.append(struct.pack('<BH', (uc.reg_read(UC_X86_REG_EAX) >> 8) & 255,
                                 uc.reg_read(UC_X86_REG_ECX) & 65535))
    cpu.hook_add(UC_HOOK_CODE, observe, begin=BASE+0x12588, end=BASE+0x12588)
    for at in (0xedd5, 0xa320):
        w(BASE+at, b'\xc3')
    w(0x6c6, bytes([4]))
    w(0x1972, bytes([1]))
    digest = hashlib.sha256()
    events = defeats = 0
    for owner, hp, flags, timer, order, lost, block in itertools.product(
            (0, 1, 3), (0, 1, 128, 255), (0, 128), (-1, 0, 1, 300),
            ((1,), (1, 0), (3, 1, 2, 0)), (0, 5, 13), (0, 1)):
        w(0x40003, struct.pack('<BII', owner, 0x2345, 0x7ff))
        w(0x40017, struct.pack('<HB', flags, hp))
        w(0x1974, struct.pack('<I', 0x40000 if owner == 1 else 0x41000))
        w(0x41019, bytes([1]))
        w(0x1cad, struct.pack('<i', timer))
        w(0x1cb5, bytes(order)+bytes([255]))
        for p in range(4):
            w(0x1ccb+22*p, bytes([255 if lost & (1 << p) else p]))
        w(0x19ea, bytes([block]))
        w(0x1ec6, bytes(1))
        before = len(drops)
        run(cpu, wrk+0x116e-BASE, 0, 0, 0x40000)
        digest.update(drops[-1] if len(drops) != before else bytes(3))
        for step in range(3):
            if step:
                cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                cpu.emu_start(BASE+0x44c0, BASE+0x4543, count=2000)
                assert cpu.reg_read(UC_X86_REG_EIP) == BASE+0x4543
            for at, size in [(0x1974,4), (0x1cad,4), (0x1ec6,1)]:
                digest.update(cpu.mem_read(at, size))
            digest.update(bytes(cpu.mem_read(0x1ccb+22*p, 1)[0] for p in range(4)))
            events += 1
        defeats += cpu.mem_read(0x1ec6, 1)[0] == 2
    return dict(events=events, drops=len(drops), defeats=defeats, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(generate(parser.parse_args().game), indent=2))
