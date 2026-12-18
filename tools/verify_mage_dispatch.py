"""C60. Enter before DD/E1 and stop on the return from the real 8227 over each inline table."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_ESI as SI,
                              UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP, UC_X86_REG_EFLAGS as FLAGS)
from verify_campaign_marks import BASE, machine

TABLES = [0x61, 0x6ed, 0xd25, 0x11fd, 0x162e, 0x1a08, 0x1cd8, 0x1ed3, 0x2077, 0x2433, 0x2676, 0x2bfc]
WRK, OBJ = 0x20000, 0x30000


def generate(game):
    cpu = machine(game)
    wrk = (game/'ARMY__03.WRK').read_bytes()
    w, reg = cpu.mem_write, cpu.reg_read
    w(WRK, wrk)
    w(0xe1, struct.pack('<I', BASE+0x8227))
    slots = [0xdd, 0xe9, 0xed, 0xf1, 0x105, 0x183, 0x177, 0x15f, 0x173]

    def service(uc, address, *_):
        slot = address-0x7000
        digest.update(struct.pack('<HII', slot, reg(AX), reg(BX)))
        cpu.reg_write(AX, 0x12345678)
        cpu.reg_write(FLAGS, 2 | ((i & 1) << 6))

    for slot in slots:
        w(slot, struct.pack('<I', 0x7000+slot))
        w(0x7000+slot, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, service, begin=0x7000+slot, end=0x7000+slot)
    # 705 is both the continuation of 6ED and the handler of states 3..5.
    # Stop only after 8227 has removed the return address from the stack.
    def resume(uc, address, *_):
        if reg(SP) == 0x80000:
            uc.emu_stop()

    for table in TABLES:
        cpu.hook_add(UC_HOOK_CODE, resume, begin=WRK+table+24, end=WRK+table+24)
    hashes = {}
    for table in TABLES:
        digest = hashlib.sha256()
        digest.update(wrk[table:table+24])
        for i in range(96):
            state = (i//2)%6 | (i%8 << 3) | ((i//12 & 1) << 6)
            r = bytearray(64)
            r[0x14], r[0x15], r[0x30] = state, 7+i, 0xab
            r[0x19] = 0 if i >= 84 else 80
            r[0x17] = 128 if 72 <= i < 84 else 0
            w(OBJ, bytes(r))
            w(0x50e, bytes(4))
            for regid, v in [(AX, 0x100), (BX, 0), (SI, OBJ), (SP, 0x80000), (FLAGS, 2)]:
                cpu.reg_write(regid, v)
            end = WRK+table+24
            cpu.emu_start(WRK+table-12, 0x150000, count=256)
            if reg(IP) != end or reg(SP) != 0x80000:
                raise ValueError((table, i, reg(IP)))
            digest.update(cpu.mem_read(OBJ, 64))
            digest.update(cpu.mem_read(0x50e, 4))
            digest.update(struct.pack('<IB', reg(AX), reg(FLAGS)>>6&1))
        hashes[f'{table:x}'] = digest.hexdigest()
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
