"""C63. Compare ARMY__02 records, service arguments and branches at WRK boundaries."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX,
    UC_X86_REG_ECX as CX, UC_X86_REG_EDX as DX, UC_X86_REG_EDI as DI,
    UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP,
    UC_X86_REG_EFLAGS as FLAGS)
from verify_campaign_marks import STOP, machine

WRK, RECORD, PART, TEMPLATE = 0x20000, 0x30000, 0x40000, 0x50000


def generate(game):
    cpu = machine(game)
    w, reg, put = cpu.mem_write, cpu.reg_read, cpu.reg_write
    w(WRK, (game/'ARMY__02.WRK').read_bytes())

    def service(uc, address, *_):
        slot = address - 0x7000
        if slot == 0x59:
            kind = reg(AX) & 255
            log.extend(struct.pack('<III', reg(AX), reg(CX), reg(DX)))
            put(AX, [0, first, second][kind])
            put(CX, 11)
            put(DX, 22)
        elif slot == 0x6d:
            put(CX, PART)
            put(DI, TEMPLATE)
        elif slot == 0x4d:
            log.extend(b'N'+struct.pack('<I', reg(AX)&255))
        elif slot == 0x109:
            put(AX, 77)
        elif slot == 0x19:
            log.extend(b'E'+struct.pack('<BHII', reg(AX)&255, reg(BX)&65535, reg(CX), reg(DX)))
        else:
            log.extend({0x1d:b'D', 0xdd:b'V', 0xe1:b'U', 0x1bb:b'B', 0xd1:b'Y'}[slot])

    for slot in (0x59, 0x6d, 0x4d, 0x109, 0x19, 0x1d, 0xdd, 0xe1, 0x1bb, 0xd1):
        w(slot, struct.pack('<I', 0x7000+slot))
        w(0x7000+slot, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, service, begin=0x7000+slot, end=0x7000+slot)
    for slot in (0xbd, 0x41):
        w(slot, struct.pack('<I', STOP))

    hashes = {}
    for entry in (0x524, 0x5b3, 0x756, 0x79d, 0x7f5, 0x986, 0xa75, 0x9ed):
        digest = hashlib.sha256()
        for i in range(512):
            log = bytearray()
            r = bytearray((i+j*7)&255 for j in range(80))
            r[0x14], r[0x17], r[0x2e], r[0x31] = i&255, i&1, i&2, (i>>2)&3
            r[0x19] = [0, 1, 127, 128][(i>>4)&3]
            if entry == 0x7f5:
                r[0x31] = i>>8
            w(RECORD, bytes(r))
            first, second = [0, 3, 0x100000, 0x200000][i&3], (i>>2)&3
            w(PART+0x2c, struct.pack('<I', (i-10)&0xffffffff))
            w(TEMPLATE+0x46, bytes([180]))
            w(TEMPLATE+0x78, struct.pack('<I', 46))
            ah = {0x7f5:7, 0x9ed:i>>6, 0x5b3:4}.get(entry, 1)
            w(0x80000, struct.pack('<I', STOP))
            for register, value in [(AX, ah<<8 | (i&255)), (BX, 64+(i>>6)%2), (CX, 123), (DX, 456),
                                    (SI, RECORD), (DI, RECORD), (SP, 0x80000)]:
                put(register, value)
            # The unit dispatcher consumes a table following the CALL.
            end = 0x70e1 if entry == 0x9ed and ah == 1 else STOP
            cpu.emu_start(WRK+entry, end, count=120)
            if reg(IP) != end:
                raise ValueError((entry, i))
            if end != STOP:
                log.extend(b'U')
            digest.update(cpu.mem_read(RECORD, 80))
            digest.update(cpu.mem_read(PART+0x2c, 4))
            digest.update(log)
            if entry in (0x5b3, 0x986, 0xa75):
                digest.update(bytes([(reg(FLAGS)>>6)&1]))
        hashes[f'{entry:x}'] = digest.hexdigest()
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n', encoding='utf-8')
