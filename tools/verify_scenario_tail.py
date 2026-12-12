"""C38: find which participant fields depend on bytes after the 1 KiB SCN read."""
import argparse
import hashlib
from pathlib import Path
import struct

from unicorn import UC_HOOK_INTR
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_EBP, UC_X86_REG_ESP, UC_X86_REG_EFLAGS, UC_X86_REG_EIP)
from verify_campaign_marks import BASE, machine


def verify(game):
    cpu = machine(game)
    buffer = 0x30000
    cpu.mem_write(0x696, struct.pack('<I', buffer))
    reads = []

    def service(uc, number, _):
        ax = uc.reg_read(UC_X86_REG_EAX)&0xffff
        if number == 0x31 and ax == 0x501:
            uc.reg_write(UC_X86_REG_EBX, 5)
            uc.reg_write(UC_X86_REG_ECX, 0)
        elif number == 0x21 and ax>>8 == 0x3f:
            size = uc.reg_read(UC_X86_REG_ECX)
            dest = uc.reg_read(UC_X86_REG_EDX)
            if uc.reg_read(UC_X86_REG_EBX) == 5:
                reads.append((dest, size))
                chunk = scn[:size]
                uc.mem_write(dest, chunk)
                uc.reg_write(UC_X86_REG_EAX, len(chunk))
            else:
                # Palette and object files occupy separate allocations.
                uc.reg_write(UC_X86_REG_EAX, 0)
        elif number == 0x21 and ax>>8 in (0x3d, 0x3e):
            uc.reg_write(UC_X86_REG_EAX, 6 if ax>>8 == 0x3d else 0)
        else:
            raise ValueError((number, ax))
        uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS)&~1)

    cpu.hook_add(UC_HOOK_INTR, service)
    for number in [*range(1, 11), 21, 22]:
        scn = (game/f'SCENA_{number:02}.SCN').read_bytes()
        if number == 5 and scn[1024:] != b'\0\0'+b'\xff'*20:
            raise ValueError('Unexpected ninth record')
        for i in range(300 if number == 5 else 1):
            reads.clear()
            prior = hashlib.shake_256(str(i).encode()).digest(22)
            cpu.mem_write(buffer+1024, prior)
            cpu.mem_write(0x97a, bytes(16*245))
            for reg, value in [(UC_X86_REG_EBP, 0x8000), (UC_X86_REG_ESP, 0x7ff7), (UC_X86_REG_EBX, 5)]:
                cpu.reg_write(reg, value)
            cpu.emu_start(BASE+0x2e2f, BASE+0x3015, count=12000)
            if cpu.reg_read(UC_X86_REG_EIP) != BASE+0x3015 or reads != [(buffer, 1024)]:
                raise ValueError((number, reads))
            table = bytes(cpu.mem_read(0x97a, 16*245))
            if i == 0:
                baseline = table
            elif table[:8*245+0xdf] != baseline[:8*245+0xdf] or table[9*245:] != baseline[9*245:]:
                raise ValueError('Buffer tail affected unrelated fields')
            for slot in range(scn[0]):
                at = 0x97a+slot*245
                record = scn[20+slot*114:20+(slot+1)*114]
                expected = record[74:114] if slot < 8 else record[74:92]+prior
                if cpu.mem_read(at+0xcd, 40) != expected or cpu.mem_read(at+0xa4, 20) != record[37:57]:
                    raise ValueError((number, slot, i))
    print('PASS: 311 scenario loads. Only slot 8, offsets DF..F4, copied the 22 prior bytes.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    verify(parser.parse_args().game)
