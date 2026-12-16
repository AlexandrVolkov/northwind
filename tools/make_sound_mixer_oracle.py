"""C97. Run the real FX selector and compare the complete 255-slot driver table."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct

from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX,
                               UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EIP)
from verify_campaign_marks import BASE, STOP, machine
from sound_source import BANKS, decode_bank

BANK = 0x200000


def generate(game):
    cpu = machine(game)
    size = max((game/name).stat().st_size for name in BANKS)
    cpu.mem_map(BANK, (size+4095)&~4095)
    cpu.mem_write(0x191e, struct.pack('<I', BANK))
    cpu.mem_write(0x297e, bytes(range(256)))
    cpu.mem_write(0x48000, struct.pack('<I', STOP))
    result = {}
    for name in BANKS:
        data = (game/name).read_bytes()
        sounds = decode_bank(data)
        cpu.mem_write(BANK, data)
        cpu.mem_write(0x70a6, bytes(255*32))
        cpu.mem_write(0x708e, bytes(4))
        digest = sha256()

        def event(entry, sound=0, random=0, enabled=True):
            cpu.mem_write(0x19ed, bytes([random]))
            cpu.mem_write(0x9091, bytes([enabled]))
            for reg, value in ((UC_X86_REG_EAX,sound), (UC_X86_REG_ESI,BANK), (UC_X86_REG_EBX,0x100),
                               (UC_X86_REG_ECX,31), (UC_X86_REG_EDX,45), (UC_X86_REG_ESP,0x48000)):
                cpu.reg_write(reg, value)
            cpu.emu_start(BASE+entry, STOP, count=10000)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x48004:
                raise ValueError((name, entry, sound))
            for p,n in ((0x19ed,1),(0x7087,1),(0x708e,4),(0x70a6,255*32)):
                digest.update(cpu.mem_read(p,n))

        event(0x1416b, 0, 255, False)
        event(0x1416b, len(sounds), 5)
        event(0xa4a9, 0, 7)
        event(0xa4a9, 1, 123)
        for index, variants in enumerate(sounds):
            for k in range(len(variants)):
                draw = (256*k+len(variants)-1)//len(variants)
                for _ in range(3):
                    event(0x1416b,index,draw)
        event(0x14201)
        cpu.mem_write(0x70a6, bytes([1])*8160)
        event(0x1416b,0,255)
        cpu.mem_write(0x70a6+254*32,bytes(1))
        event(0x1416b,0,255)
        result[name] = digest.hexdigest()
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--game', type=Path, required=True)
    p.add_argument('--fixture', type=Path, required=True)
    args = p.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game),indent=2)+'\n')
