"""C49: execute the SCN field copies, last-slot contact, human selection and campaign checks."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_INTR
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_EDX,
                               UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_EFLAGS)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine
from campaign_roles import MAPS


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    cpu.mem_write(0x696, struct.pack('<I', 0x30000))
    # Stop character setup after it writes +16, before populating the AI workspace.
    for addr in (0x1e752, 0xa320, 0xedd5):
        cpu.mem_write(BASE+addr, b'\xc3')

    def dos(uc, number, _):
        ah = uc.reg_read(UC_X86_REG_EAX) >> 8 & 255
        if number != 0x21 or ah not in (0x3d, 0x3f, 0x3e):
            raise ValueError((number, ah))
        if ah == 0x3f:
            uc.mem_write(uc.reg_read(UC_X86_REG_EDX), data[:1024])
        uc.reg_write(UC_X86_REG_EAX, min(len(data), 1024) if ah == 0x3f else 5)
        uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~1)

    cpu.hook_add(UC_HOOK_INTR, dos)

    def run(start, end=STOP):
        cpu.reg_write(UC_X86_REG_ESP, 0x8000)
        cpu.emu_start(BASE+start, end, count=12000)
        if cpu.reg_read(UC_X86_REG_EIP) != end:
            raise ValueError(hex(start))

    hashes = {}
    for number in MAPS:
        digest = hashlib.sha256()
        data = (game/f'SCENA_{number:02}.SCN').read_bytes()
        count = data[0]
        cpu.mem_write(0x30000, data[:1024])
        cpu.reg_write(UC_X86_REG_EDX, 0x30000)
        run(0x2e42, BASE+0x2e5a)
        first = cpu.reg_read(UC_X86_REG_ESI)
        for k in range(count):
            row = 0x97a+245*k
            cpu.reg_write(UC_X86_REG_ESI, first+k*114)
            cpu.reg_write(UC_X86_REG_EDI, row)
            run(0x2eec, BASE+0x2f74)
            cpu.reg_write(UC_X86_REG_ESI, row)
            run(0x26d6, BASE+0x26e5)
        for player in range(count):
            cpu.mem_write(0x1972, bytes([player]))
            run(0x1e6c2)
            for k in range(count):
                row = 0x97a+245*k
                for offset, size in [(0, 1), (0x12, 5), (0xb9, 16)]:
                    digest.update(cpu.mem_read(row+offset, size))
        hashes[str(number)] = digest.hexdigest()

    digest = hashlib.sha256()
    cpu.mem_write(0x3e87, struct.pack('<I', 0x40000))
    cpu.mem_write(0x6c6, bytes([8]))
    cpu.mem_write(0x6c9, bytes([9]))
    for i in range(512):
        regions = bytearray(9*0x841)
        for r in range(6+i%3):
            regions[r*0x841] = 1
        regions[2*0x841] = 0 if i%11 == 0 else 1
        struct.pack_into('<I', regions, 2*0x841+1+0x17, 1999+i%2)
        player = i//17%3
        rec = 1+0x84
        regions[rec] = player if i%5 == 0 else 6
        regions[rec+1+player] = (i//3)%6
        regions[rec+0x59] = int(i%7 == 0)
        struct.pack_into('<I', regions, rec+0x17, 1999+(i//2)%2)
        cpu.mem_write(0x40000, bytes(regions))
        cpu.mem_write(0x1972, bytes([player]))
        cpu.mem_write(0x1ec6, b'\0')
        run(0x110c8)
        digest.update(cpu.mem_read(0x1ec6, 1))
    hashes['victory'] = digest.hexdigest()

    digest = hashlib.sha256()
    for i in range(64):
        cpu.mem_write(0x1972, b'\x01')
        cpu.mem_write(0x1974, struct.pack('<I', 0 if i%3 == 0 else 0x60000))
        cpu.mem_write(0x60019, bytes([1 if i%3 == 1 else 0 if i%7 == 0 else 255]))
        cpu.mem_write(0x19ea, bytes([i%2]))
        cpu.mem_write(0x1cad, struct.pack('<i', -1 if i%4 < 2 else 10))
        cpu.mem_write(0x1ec6, bytes([4 if i%5 == 0 else 0]))
        for _ in range(2):
            run(0x44c0, BASE+0x4543)
            digest.update(cpu.mem_read(0x1ec6, 1))
            digest.update(cpu.mem_read(0x1974, 4))
            digest.update(cpu.mem_read(0x1cad, 4))
    hashes['defeat'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
