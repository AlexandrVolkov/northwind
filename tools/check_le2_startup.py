"""C78. Check the LE startup stack with a synthetic DOS version reply."""
import argparse
import hashlib
from pathlib import Path
import struct

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP
from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects


def check(exe):
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unexpected EXE')
    le, objects = read_le_objects(exe, INNER_MZ)
    cs, ip, ss, sp = struct.unpack_from('<4I', exe, le + 0x18)
    code, data = [o['payload'] for o in objects[:2]]
    if (cs, ip, ss, sp) != (1, 0x1cc, 2, len(data)) or any(data[0x3000:]):
        raise ValueError('Invalid segment layout')
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    base = 0x10000
    cpu.mem_map(0, 0x40000)
    cpu.mem_write(0, data)
    cpu.mem_write(base, code)
    cpu.reg_write(UC_X86_REG_ESP, sp)
    cpu.emu_start(base + ip, base + 0x26b, count=32)
    if cpu.reg_read(UC_X86_REG_EIP) != base + 0x26b:
        raise ValueError('Expected DOS version request')
    for address in [0x2af4, 0x2ae0]:
        if int.from_bytes(cpu.mem_read(address, 4), 'little') != sp:
            raise ValueError('Initial stack pointer not saved')
    # Exercise the DX signature path without invoking INT 21h or loading ES.
    cpu.reg_write(UC_X86_REG_EAX, 0x44580006)
    cpu.emu_start(base + 0x26d, base + 0x292, count=24)
    if cpu.reg_read(UC_X86_REG_EIP) != base + 0x292 or cpu.reg_read(UC_X86_REG_ESP) != sp - 4:
        raise ValueError('Unexpected stack depth')
    if int.from_bytes(cpu.mem_read(sp - 4, 4), 'little') != 0x22:  # BL = 52h (262), minus 30h (28A).
        raise ValueError('Unexpected PUSH value')
    return sp


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    args = parser.parse_args()
    print('LE:2 ESP = %04X' % check((args.game / 'NORWIND.EXE').read_bytes()))
