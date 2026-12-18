"""C71. Execute 8585 to RET including 8AF4, 8C89, 123D3, 68BD and both WRK workers."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_ECX as CX,
    UC_X86_REG_EDX as DX, UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP,
    UC_X86_REG_EFLAGS as FLAGS)
from verify_campaign_marks import machine, BASE, STOP


def generate(game):
    cpu = machine(game)
    w, reg, put = cpu.mem_write, cpu.reg_read, cpu.reg_write
    def terrain(*_):
        log.extend(struct.pack('<IIH', reg(AX), reg(CX), reg(DX)&65535))

    def appearance(*_):
        log.extend(b'N'+struct.pack('<I', reg(AX)&255))

    w(BASE+0xcfac, b'\xc3')
    cpu.hook_add(UC_HOOK_CODE, terrain, begin=BASE+0xcfac, end=BASE+0xcfac)
    w(0x4d, struct.pack('<I', 0x7000))
    w(0x7000, b'\xc3')
    cpu.hook_add(UC_HOOK_CODE, appearance, begin=0x7000, end=0x7000)
    w(0x109, struct.pack('<I', 0x7010))
    w(0x7010, b'\xb8\x4d\x00\x00\x00\xc3')
    hashes = []
    for army, kind in [(1, 15), (2, 10)]:
        dat = (game/f'ARMY__0{army}.DAT').read_bytes()
        w(0x30000, dat[2:])
        w(0x40000, (game/f'ARMY__0{army}.WRK').read_bytes())
        cpu.ctl_flush_tb()
        w(0x6ca+86*army+4, struct.pack('<IBI', 0x30000, 0, 0x40000))
        p = 0x30000+kind*171
        w(0x1c49, struct.pack('<I', p))
        digest = hashlib.sha256()
        for i in range(4096):
            r = bytearray(80)
            r[0], r[14], r[20], r[37] = army, kind, 0x93, 17
            r[22], r[25], r[45], r[47] = i&255, int(i//256%4 != 1), i%16, i*17&255
            r[49], r[50], r[51] = (i>>4)&1, i%48, i%37
            r[52] = i&255 if i < 2048 else (i>>8&7)*32
            w(p+0x75, bytes([i*7&255]))
            w(0x1c9f, bytes([i&64]))
            w(0x20000, bytes(r))
            w(0x19c3, bytes(4))
            w(0x80000, struct.pack('<I', STOP))
            log = bytearray()
            put(SI, 0x20000)
            put(SP, 0x80000)
            cpu.emu_start(BASE+0x8585, STOP, count=250)
            if reg(IP) != STOP:
                raise ValueError(i)
            digest.update(cpu.mem_read(0x20000, 80)+cpu.mem_read(0x19c3, 4)+log)
            digest.update(bytes([reg(BX)&255, reg(FLAGS)>>6&1]))
        hashes.append(digest.hexdigest())
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n', encoding='utf-8')
