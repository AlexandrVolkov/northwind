"""C94. Carry sprite damage and banked output through consecutive terrain redraws."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_INTR, UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EDX, UC_X86_REG_ECX, UC_X86_REG_EDI, UC_X86_REG_EAX
from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EIP
from verify_campaign_marks import BASE, STOP, machine
from make_sprite_oracle import sprite, BACKGROUND


def generate(game):
    cpu = machine(game)
    w = cpu.mem_write
    def put(addr, value):
        w(addr, struct.pack('<I', value))
    def execute(addr):
        put(0x80000, STOP)
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE + addr, STOP, count=500000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
            raise ValueError(f'Bad return {addr:X}')

    frame, visible, obj = 0x10000, 0x60000, 0x62040
    for addr, value in ((0x68e, frame), (0x64c, visible), (0x68a, 0xffffffff),
                        (0x6aa, 0x62000), (0x6b2, 0x63000), (0x19e0, 0x63000),
                        (0x6ca, 0x68000), (0x6ce, 0x69000), (0x97b, 0x6a000),
                        (0x97a+14, 64), (0x18de, 32), (0x18ee, 0x70000),
                        (0x18fe, 0x71000), (0x18f2, 0x72000)):
        put(addr, value)
    w(0x6c6, b'\x01')
    w(0x68000, bytes([1,0,0,0,0])+sprite(1))
    w(0x69001, bytes([9,7]))
    w(0x6a000, bytes(range(256)))
    put(obj+16, 49)
    w(obj+32, bytes([1]))
    for i in range(1024):
        put(0x70000+4*i, 0xab000000 | ((i*5+i//32)%8))
    w(0x72000, bytes((i*13+i//1024*17)&255 for i in range(8192)))
    w(frame, BACKGROUND)
    vram = bytearray([0x55]) * (5*65536)
    bank = None
    def flush():
        if bank is not None:
            vram[bank*65536:(bank+1)*65536] = cpu.mem_read(0xa0000, 65536)
    def switch(uc, interrupt, _):
        nonlocal bank
        if interrupt != 0x10 or uc.reg_read(UC_X86_REG_EAX) != 0x4f05:
            raise ValueError('Unexpected video service')
        flush()
        bank = uc.reg_read(UC_X86_REG_EDX)
        if bank >= 5:
            raise ValueError('Unexpected VESA bank')
        banks.append(bank)
        w(0xa0000, bytes(vram[bank*65536:(bank+1)*65536]))
    def transfer(uc, *_):
        rectangles.append([uc.reg_read(reg) for reg in (UC_X86_REG_EDI, UC_X86_REG_ECX, UC_X86_REG_EDX)])
    cpu.hook_add(UC_HOOK_INTR, switch)
    cpu.hook_add(UC_HOOK_CODE, transfer, begin=BASE+0x3e77, end=BASE+0x3e77)
    rows = []
    for tick in range(64):
        banks, rectangles = [], []
        mode = 9 if tick % 13 == 7 else 0
        camera = (tick//16, 2*(tick//16))
        x, y = (tick*47)%455-3, (tick*79)%453-2
        active = tick % 9 != 5
        if tick%16 == 0:
            w(0x33c, bytes([255])*784)
        if tick%11 == 0:
            w(visible, bytes([255])*1200)
        put(0x1906, camera[0])
        put(0x190a, camera[1])
        put(0x190e, camera[0]*32)
        put(0x1912, camera[1]*32)
        w(2, bytes([mode]))
        put(0x97a+9, 64+49*active)
        put(obj+4, x+camera[0]*32 & 0xffffffff)
        put(obj+8, y+camera[1]*32 & 0xffffffff)
        # D12C needs an in-map centre, even for a partially visible frame.
        if x+camera[0]*32 < 0 or y+camera[1]*32 < 0:
            put(0x97a+9, 64)
            active = False
        for entry in (0x3f79, 0x390e, 0x1d616, 0x3f79, 0x3df2):
            execute(entry)
        flush()
        if any(cpu.mem_read(visible, 1200)):
            raise ValueError('Unconsumed tile')
        digest = lambda b: hashlib.sha256(b).hexdigest()
        rows.append([[mode, *camera, x, y, int(active)], rectangles, banks,
                     digest(cpu.mem_read(frame, 307200)), digest(vram[:307200]),
                     digest(cpu.mem_read(0x33c, 784))])
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    rows = generate(args.game)
    args.fixture.write_text(json.dumps(rows, separators=(',', ':'))+'\n')
    print(len(rows), sum(len(row[1]) for row in rows), sum(len(row[2]) for row in rows))
