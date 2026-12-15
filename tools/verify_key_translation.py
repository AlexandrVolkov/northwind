"""C86. Run 18659 through RET for two layouts and full-word modifiers."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EFLAGS, UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, STOP, machine
from analyze_executable import read_le_objects, INNER_MZ


def generate(game, change=None):
    cpu = machine(game)
    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    cpu.mem_write(0xb75a, data[0xb75a:0xb8ba])
    if change:
        pos, expected, value = change
        if cpu.mem_read(BASE+pos, 1)[0] != expected:
            raise ValueError('Unexpected operand')
        cpu.mem_write(BASE+pos, bytes([value]))
    digest = hashlib.sha256()
    cases = 0
    for layout in range(2):
        cpu.mem_write(0xb752, struct.pack('<I', layout))
        for modifier in (0, 0x2a, 0x36, 0xe02a, 0xe036, 0xffff):
            for scan in (*range(256), 0x100, 0xe01c, 0xffff):
                cpu.mem_write(0x1c37, struct.pack('<HH', scan, modifier))
                cpu.mem_write(0x80000, struct.pack('<I', STOP))
                cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                cpu.emu_start(BASE+0x18659, STOP, count=30)
                if cpu.reg_read(UC_X86_REG_EIP) != STOP:
                    raise ValueError('Key translation did not return')
                digest.update(bytes([cpu.reg_read(UC_X86_REG_EAX), (cpu.reg_read(UC_X86_REG_EFLAGS)>>6)&1]))
                cases += 1
    return dict(cases=cases, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    result = generate(args.game)
    for change in [(0x1866f, 42, 41), (0x18679, 54, 53), (0x1868c, 83, 82)]:
        if generate(args.game, change) == result:
            raise ValueError(f'Undetected change {change}')
    args.fixture.write_text(json.dumps(result, indent=2)+'\n')
