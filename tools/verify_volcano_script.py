"""C61. Follow all three ARMY__04 effects from initialization through retirement."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_EDI as DI,
                               UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP,
                               UC_X86_REG_EFLAGS as FLAGS)
from verify_campaign_marks import STOP, machine

WRK, RECORD = 0x20000, 0x30000


def generate(game):
    cpu = machine(game)
    w, reg = cpu.mem_write, cpu.reg_read
    wrk = (game/'ARMY__04.WRK').read_bytes()
    dat = (game/'ARMY__04.DAT').read_bytes()
    w(WRK, wrk)
    effects = 2+int.from_bytes(dat[:2], 'little')

    def service(uc, address, *_):
        slot = address-0x7000
        digest.update(struct.pack('<H', slot))
        if slot == 0x109:
            cpu.reg_write(AX, seed)
        elif slot == 0xad:
            digest.update(bytes([reg(AX)&255, reg(BX)&255]))
        elif slot == 0xa5:
            cpu.reg_write(FLAGS, 2 | (64 if step >= 1+seed%23 else 0))
        elif slot == 0xa9:
            digest.update(struct.pack('<H', reg(AX)&65535))
            cpu.reg_write(AX, seed%4)

    for slot in (0x109, 0xad, 0xa5, 0xa9):
        w(slot, struct.pack('<I', 0x7000+slot))
        w(0x7000+slot, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, service, begin=0x7000+slot, end=0x7000+slot)
    hashes = {}
    for kind in range(3):
        address = struct.unpack_from('<I', dat, effects+kind*7+2)[0]
        digest = hashlib.sha256()
        for seed in range(32 if kind == 2 else 3):
            w(RECORD, bytes((seed*7+j)&255 for j in range(34)))
            for step in range(1000):
                w(16, bytes([(seed+step)&255]))
                w(0x80000, struct.pack('<I', STOP))
                for r, v in [(AX, (1 if step else [0, 2, 255][seed%3])<<8), (BX, 0),
                             (SI, RECORD), (DI, RECORD), (SP, 0x80000)]:
                    cpu.reg_write(r, v)
                cpu.emu_start(WRK+address, STOP, count=100)
                if reg(IP) != STOP:
                    raise ValueError((kind, seed, step))
                data = cpu.mem_read(RECORD, 34)
                digest.update(data)
                if data[0] == 255:
                    break
            else:
                raise ValueError('Effect failed to expire')
        hashes[f'{address:x}'] = digest.hexdigest()
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
