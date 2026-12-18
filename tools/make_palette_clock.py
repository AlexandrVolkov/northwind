"""C77/C102. Compare the DAC writes of the six LE:3 palette animation tables."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_INSN
from unicorn.x86_const import UC_X86_INS_OUT, UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, INNER_MZ, machine, read_le_objects


def generate(game):
    cpu = machine(game)
    raw = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    cpu.mem_write(0, raw)
    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
    trace = bytearray()

    def output(uc, port, size, value, data):
        if port not in (0x3c8, 0x3c9) or size != 1:
            raise ValueError((port, size))
        trace.extend(struct.pack('<cHB', b'O', port, value))

    cpu.hook_add(UC_HOOK_INSN, output, None, 1, 0, UC_X86_INS_OUT)
    rows = []
    for tick in range(513):
        trace.clear()
        cpu.mem_write(0x19e4, bytes([tick & 255]))
        cpu.emu_start(BASE + 0x9c33, BASE + 0x9c56, count=4096)
        if cpu.reg_read(UC_X86_REG_EIP) != BASE + 0x9c56 or cpu.reg_read(UC_X86_REG_ESP) != 0x80000:
            raise ValueError(tick)
        trace.extend(cpu.mem_read(0x52d, 0x79a-0x52d))
        rows.append(hashlib.sha256(trace).hexdigest())
    return dict(tables=raw[0x52d:0x79a].hex(), frames=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2) + '\n')
