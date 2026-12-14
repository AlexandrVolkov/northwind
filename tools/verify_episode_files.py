"""Run the EPI reader and every in-grid place selection on the three shipped episodes."""
import argparse
import hashlib
import json
from pathlib import Path

from unicorn import UC_HOOK_INTR
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_EFLAGS, UC_X86_REG_EIP, UC_X86_REG_ESI)

from verify_campaign_marks import BASE, EXE_SHA256, machine


def generate(game):
    cpu = machine(game)
    episodes = {}

    def dos(uc, number, _):
        ah = uc.reg_read(UC_X86_REG_EAX) >> 8 & 255
        address = uc.reg_read(UC_X86_REG_EDX)
        if number != 0x21:
            raise ValueError(number)
        if ah == 0x3d:
            if bytes(uc.mem_read(address, len(name)+1)) != name.encode('ascii')+b'\0':
                raise ValueError('Unexpected episode name')
            result = 5
        elif ah == 0x3f:
            data = raw[:uc.reg_read(UC_X86_REG_ECX)]
            uc.mem_write(address, data)
            result = len(data)
        elif ah == 0x3e:
            result = 0
        else:
            raise ValueError(ah)
        uc.reg_write(UC_X86_REG_EAX, result)
        uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~1)

    cpu.hook_add(UC_HOOK_INTR, dos)

    def run(start, end):
        cpu.emu_start(BASE+start, BASE+end, count=100)
        if cpu.reg_read(UC_X86_REG_EIP) != BASE+end:
            raise ValueError(hex(start))

    for name in ('GAME.EPI', 'DEMO.EPI', 'DEMO2.EPI'):
        raw = (game/name).read_bytes()
        cpu.mem_write(0x180, name.encode('ascii')+b'\0')
        cpu.mem_write(0x1cc5, b'\xa5'*512)
        run(0x3396, 0x33e2)
        digest = hashlib.sha256(cpu.mem_read(0x1cc5, 512))
        digest.update(cpu.mem_read(0x6c9, 1))
        armies = cpu.mem_read(0x6c7, 1)
        digest.update(armies)
        digest.update(cpu.mem_read(cpu.reg_read(UC_X86_REG_ESI), armies[0]))
        for y in range(raw[1]):
            for x in range(raw[0]):
                cpu.mem_write(0x1f00, bytes([x, y]))
                run(0x3321, 0x334d)
                digest.update(cpu.mem_read(0x1cc7, 2))
                digest.update(cpu.mem_read(0x1ec5, 1))
        episodes[name] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, episodes=episodes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
