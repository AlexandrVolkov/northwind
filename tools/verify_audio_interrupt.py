"""C42: 14223 interrupt wrapper, reentry, half switch, stack restoration and 13849 release."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE, UC_HOOK_INSN
from unicorn.x86_const import (UC_X86_INS_OUT, UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EIP,
                               UC_X86_REG_ESI, UC_X86_REG_ESP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    hashes = {}

    def event(code, value=0):
        digest.update(struct.pack('<II', code, value))

    def hook(uc, address, *_):
        nonlocal polls
        offset = address-BASE
        if offset == 0x1422c:
            event(0x702b)
            uc.reg_write(UC_X86_REG_ESP, uc.reg_read(UC_X86_REG_ESP)+4)
            uc.reg_write(UC_X86_REG_EIP, BASE+0x14232)
        elif offset in (0x1426d, 0x1431c):
            # Flat SS already in use. Unicorn rejects reloading a null stack selector.
            uc.reg_write(UC_X86_REG_EIP, BASE+(0x1426f if offset == 0x1426d else 0x14322))
        elif offset == 0x140fb:
            event(offset, uc.mem_read(0x7087, 1)[0])
            if uc.reg_read(UC_X86_REG_ESP) != 0x6dff:
                raise ValueError('private stack')
            uc.reg_write(UC_X86_REG_ECX, count)
        elif offset == 0x13865:
            polls += 1
            uc.mem_write(0x19e4, bytes([(tick+polls*step)%256]))
        else:
            event(offset, uc.reg_read(UC_X86_REG_EAX) if offset in (0x134e2, 0x139b9) else 0)

    for addr in (0x1422c, 0x1426d, 0x1431c, 0x13865, 0x140fb, 0x136d7, 0x14201, 0x134e2, 0x139b9, 0x14aa7):
        if addr not in (0x1422c, 0x1426d, 0x1431c, 0x13865):
            cpu.mem_write(BASE+addr, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, hook, begin=BASE+addr, end=BASE+addr)
    cpu.hook_add(UC_HOOK_INSN, lambda uc, port, size, value, _: event(port, value), None, 1, 0, UC_X86_INS_OUT)
    digest = hashlib.sha256()
    for i in range(64):
        count = 15+i%3
        active = i//3%3
        cpu.mem_write(0x7085, bytes([0, i%2, active]))
        cpu.mem_write(0x7035, struct.pack('<III', 16, 8, 0x40000))
        cpu.mem_write(0x40000, b'\x55'*32)
        cpu.reg_write(UC_X86_REG_ESP, 0x8000)
        stop = BASE+(0x1433c if active == 1 else 0x14335)
        cpu.emu_start(BASE+0x14223, stop, count=10000)
        if cpu.reg_read(UC_X86_REG_EIP) != stop or cpu.reg_read(UC_X86_REG_ESP) != 0x8000:
            raise ValueError(('irq', i))
        digest.update(cpu.mem_read(0x7085, 3))
        digest.update(cpu.mem_read(0x40000, 32))
    hashes['14223'] = digest.hexdigest()

    digest = hashlib.sha256()
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    for i in range(128):
        tick, step, polls = i*17%256, 1+i%9, 0
        cpu.mem_write(0x69e5, struct.pack('<I', 0x30000+i if i%4 else 0))
        cpu.mem_write(0x19e4, bytes([tick]))
        cpu.reg_write(UC_X86_REG_ESP, 0x8000)
        cpu.reg_write(UC_X86_REG_ESI, 0x7777)
        cpu.emu_start(BASE+0x13849, STOP, count=1000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESI) != 0x7777:
            raise ValueError(('release', i))
        digest.update(bytes([polls]))
    hashes['13849'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
