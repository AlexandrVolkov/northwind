"""C62. Direct entry at the two unselected WRK tower branches."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_ESI as SI,
                              UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP, UC_X86_REG_EFLAGS as FLAGS)
from verify_campaign_marks import STOP, machine


def generate(game):
    hashes = {}
    for army, table, entry in [(1, 0x71e, 0x77f), (2, 0xd03, 0xd64)]:
        cpu = machine(game)
        wrk = (game/f'ARMY__{army:02}.WRK').read_bytes()
        targets = [table+x for x in struct.unpack_from('<6I', wrk, table)]
        if entry in targets or wrk[table-6:table] != bytes.fromhex('6467ff164100'):
            raise ValueError(targets)
        cpu.mem_write(0x20000, wrk)
        digest = hashlib.sha256()
        for i in range(1024):
            r = bytearray(64)
            r[15], r[20], r[23], r[24] = (i>>7)&2, i&255, i*5&255, (i//2)&255
            cpu.mem_write(0x30000, bytes(r))
            cpu.mem_write(0x80000, struct.pack('<I', STOP))
            for reg, val in [(AX, 0xabcdef01), (BX, i>>3), (SI, 0x30000), (SP, 0x80000)]:
                cpu.reg_write(reg, val)
            cpu.emu_start(0x20000+entry, STOP, count=30)
            if cpu.reg_read(IP) != STOP:
                raise ValueError(entry)
            digest.update(cpu.mem_read(0x30000, 64))
            digest.update(struct.pack('<IB', cpu.reg_read(AX), cpu.reg_read(FLAGS)>>6&1))
        hashes[f'{entry:x}'] = digest.hexdigest()
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
