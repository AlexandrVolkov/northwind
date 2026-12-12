"""Exhaustive AL and AF/CF combinations for the optional translator flag checks."""
import hashlib
import json
from pathlib import Path
import struct

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_EFLAGS, UC_X86_REG_ESP


def generate():
    hashes = {}
    for op, code in {
        'aaa': '37', 'aas': '3f', 'daa': '27', 'das': '2f',
        'adc': '10d8', 'sbb': '18d8', 'inc': 'fec0', 'dec': 'fec8', 'neg': 'f6d8',
        'pushfd': '9c 58', 'pushf': '66 9c 66 58', 'popfd': '53 9d', 'popf': '66 53 66 9d',
    }.items():
        cpu = Uc(UC_ARCH_X86, UC_MODE_32)
        cpu.mem_map(0x1000, 0x2000)
        raw = bytes.fromhex(code)
        cpu.mem_write(0x1000, raw)
        digest = hashlib.sha256()
        for i in range(1024):
            flags = 2 | ((i*73)&0xec4) | ((i>>8)&1) | ((i>>5)&16)
            b = (2 | ((i*29)&0xed5)) if op.startswith('pop') else i*53
            cpu.reg_write(UC_X86_REG_EFLAGS, flags)
            cpu.reg_write(UC_X86_REG_EAX, 0x56780000 | i)
            cpu.reg_write(UC_X86_REG_EBX, b)
            cpu.reg_write(UC_X86_REG_ESP, 0x2800)
            cpu.emu_start(0x1000, 0x1000+len(raw), count=4)
            if cpu.reg_read(UC_X86_REG_ESP) != 0x2800:
                raise ValueError(op)
            # Only architecturally defined flags after decimal adjustments.
            mask = 0x611 if op in ('aaa', 'aas') else 0x6d5 if op in ('daa', 'das') else 0xed5
            digest.update(struct.pack('<II', cpu.reg_read(UC_X86_REG_EAX), cpu.reg_read(UC_X86_REG_EFLAGS)&mask))
        hashes[op] = digest.hexdigest()
    return hashes


if __name__ == '__main__':
    target = Path(__file__).resolve().parents[1]/'tests/fixtures/extended-flags.json'
    target.write_text(json.dumps(generate(), indent=2)+'\n')
