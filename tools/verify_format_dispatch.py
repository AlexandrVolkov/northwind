"""C41: whole D1E dispatch, including the runtime float error from D17."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_EIP, UC_X86_REG_ESP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine
from analyze_executable import INNER_MZ, read_le_objects


def generate(game):
    cpu = machine(game)
    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][1]['payload']
    target, = struct.unpack_from('<I', data, 0x2d50)
    if target != 0x1535:
        raise ValueError('Unexpected floating point handler')
    cpu.mem_write(0x2d50, struct.pack('<I', BASE+target))
    for at in (0x14ab, 0x1547):
        cpu.mem_write(at, bytes(cpu.mem_read(BASE+at, 37)))
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    cpu.mem_write(0x2100, b'N\0\0\0')
    cpu.mem_write(0x2200, b'AaBbCc\0\0')
    cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(), begin=BASE+0x45f, end=BASE+0x45f)
    hashes = {}
    for spec in 'cdiuoxXfFeEgGsSpP%?':
        digest = hashlib.sha256()
        for i in range(512):
            desc = bytearray(28)
            flags = i%256
            desc[20:23] = bytes([flags, ord(spec), 42 if i>=256 else 32])
            struct.pack_into('<iiI', desc, 4, i%21, i%11-1, 0xaabbccdd)
            arg = (0, 0x80000000, 0xffffffff, 0x12345678, 0x10000, 0x8001, 1)[i%7]
            segment = 0xabcd
            if spec in 'sS':
                arg, segment = (0 if i%3 == 0 else 0x2200), 0
            cpu.mem_write(0x2000, bytes(40))
            cpu.mem_write(0x3000, bytes(desc))
            cpu.mem_write(0x4000, struct.pack('<I', 0x4100))
            cpu.mem_write(0x4100, struct.pack('<II', arg, segment))
            for reg, value in [(UC_X86_REG_EAX, 0x2000), (UC_X86_REG_EBX, 0x3000),
                               (UC_X86_REG_ECX, 0x2100), (UC_X86_REG_EDX, 0x4000),
                               (UC_X86_REG_ESP, 0x8000)]:
                cpu.reg_write(reg, value)
            try:
                cpu.emu_start(BASE+0xd1e, STOP, count=10000)
            except Exception as exc:
                raise ValueError((spec, i, hex(cpu.reg_read(UC_X86_REG_EIP)))) from exc
            ip = cpu.reg_read(UC_X86_REG_EIP)
            if ip == BASE+0x45f:
                if (cpu.reg_read(UC_X86_REG_EAX), cpu.reg_read(UC_X86_REG_EDX)) != (0x128, 1):
                    raise ValueError('Bad error arguments')
            elif ip != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x8004:
                raise ValueError((spec, i, hex(ip)))
            digest.update(cpu.mem_read(0x2000, 40))
            digest.update(cpu.mem_read(0x3000, 28))
            digest.update(cpu.mem_read(0x4000, 4))
            digest.update(struct.pack('<IB', cpu.reg_read(UC_X86_REG_EAX), ip != STOP))
        hashes[spec] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
