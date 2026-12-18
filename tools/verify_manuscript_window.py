"""C57. 11EFF, DEE4 and E559 passes with the original LE:3 manuscript blocks."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_ESI as SI,
                               UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP)
from analyze_executable import read_le_objects, INNER_MZ
from verify_campaign_marks import BASE, STOP, machine, EXE_SHA256

QUEUE, END = 0x7f2, 0xdce


def generate(game):
    cpu = machine(game)
    ds = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    w, read, reg = cpu.mem_write, cpu.mem_read, cpu.reg_read
    w(0x4191, ds[0x4191:0x4782])
    w(BASE+0x677f, b'\xc3')
    log = []

    def put(p, v):
        w(p, struct.pack('<I', v))

    def indirect(uc, addr, size, _):
        target = int.from_bytes(read(reg(SI)+(4 if addr == BASE+0xdf1e else 12), 4), 'little')
        sp = reg(SP)-4
        put(sp, addr+size)
        cpu.reg_write(SP, sp)
        cpu.reg_write(IP, BASE+target)

    for a in (0xdf1e, 0xe561):
        cpu.hook_add(UC_HOOK_CODE, indirect, begin=BASE+a, end=BASE+a)
    cpu.hook_add(UC_HOOK_CODE, lambda *_: log.append(1), begin=BASE+0x677f, end=BASE+0x677f)

    def run(entry):
        put(0x80000, STOP)
        cpu.reg_write(SP, 0x80000)
        cpu.emu_start(BASE+entry, STOP, count=20000)
        if reg(IP) != STOP:
            raise ValueError(entry)
        end = int.from_bytes(read(END, 4), 'little')
        digest.update(read(0, 20)+read(0x33c, 0x310)+read(QUEUE, end-QUEUE))
        digest.update(bytes([read(p, 1)[0] for p in (0xdd3, 0x19c2, 0x1a1b)])+bytes([len(log)]))

    hashes = []
    for mask in range(8):
        log.clear()
        digest = hashlib.sha256()
        w(0, bytes(20))
        w(0x33c, bytes(0x310))
        w(0x19c2, b'\x01')
        w(0x1c89, bytes([mask&1]))
        w(0x1a1b, b'\x05')
        for j, key in enumerate((1, 0x14, 0x15, 0x16, 0x17, 0x2d, 0x30)):
            p = QUEUE+30*j
            w(p, bytes([10, key])+bytes(28))
            put(p+12, 0xe65a)
        put(END, p+30)
        cpu.reg_write(SI, 0x4191+25*(23+mask if mask else 4))
        cpu.reg_write(AX, 0x300)
        run(0x11eff)
        for i in range(210):
            w(0x19e7, bytes([0 if i == 0 or mask == 0 else 2]))
            put(0x1951, 409 if i == 1 else 410 if i < 104 else 71 if i == 104 else 70)
            w(0x194b, bytes([2 if i == 209 and mask&1 else 0]))
            w(0x1c35, struct.pack('<H', int(i == 209 and not mask&1)))
            run(0xe559)
        hashes.append(digest.hexdigest())
    return dict(exe=EXE_SHA256, controller=ds[0x475b:0x4782].hex(), page=ds[0x46da:0x475b].hex(),
                items=[list(ds[0x4191+25*i+j] for j in (1, 21)) for i in (4, *range(24, 31))]), hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--widgets', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    widgets, hashes = generate(args.game)
    args.widgets.write_text(json.dumps(widgets, indent=2)+'\n')
    args.fixture.write_text(json.dumps(hashes, indent=2)+'\n')
