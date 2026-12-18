"""C102. Check the actual top-level targets and saved return addresses in C93."""
import argparse
import json
import struct
from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_ESP
from make_world_step_oracle import BASE, STUBS, generate


def capture(game):
    frames = []
    expected = {}

    def enter(cpu, pc, size, data):
        sp = cpu.reg_read(UC_X86_REG_ESP)
        if sp != 0x7fffc:
            return
        site = int.from_bytes(cpu.mem_read(sp, 4), 'little') - BASE - 5
        if expected.get(site) != pc-BASE:
            raise ValueError((hex(site), hex(pc-BASE)))
        frames[-1]['calls'].append(f'{site:X}>{pc-BASE:X}')

    def end(cpu, pc, size, data):
        frames[-1]['step'] = cpu.mem_read(0x1c4e, 1)[0]
        frames[-1]['objects'] = int(cpu.mem_read(0x10, 1)[0] != frames[-1].pop('old'))

    def palette(cpu, pc, size, data):
        sp = cpu.reg_read(UC_X86_REG_ESP)
        caller = int.from_bytes(cpu.mem_read(sp, 4), 'little') - BASE - 5
        frames[-1]['palette'].append(f'{caller:X}>{pc-BASE:X}')

    def observe(cpu, i):
        if i == 0:
            for target in (0xc06e, 0xc0a4):
                cpu.hook_add(UC_HOOK_CODE, palette, begin=BASE+target, end=BASE+target)
            for site in range(0x319f, 0x3221, 5):
                op, delta = struct.unpack('<Bi', cpu.mem_read(BASE+site, 5))
                if op != 0xe8:
                    raise ValueError(hex(site))
                expected[site] = site + 5 + delta
            for target in set(expected.values()):
                cpu.hook_add(UC_HOOK_CODE, enter, begin=BASE+target, end=BASE+target)
            cpu.hook_add(UC_HOOK_CODE, end, begin=BASE+0x321c, end=BASE+0x321c)
        frames.append(dict(calls=[], palette=[], old=cpu.mem_read(0x10, 1)[0]))

    generate(game, settlement=True, observe=observe)
    order = [f'{site:X}>{target:X}' for site, target in expected.items()]
    for i, row in enumerate(frames):
        if row.pop('palette') != ['9C33>C06E', '9C3D>C0A4', '9C47>C0A4', '9C51>C0A4']:
            raise ValueError(i)
        if row.pop('calls') != order or 'objects' not in row:
            raise ValueError(i)
    return dict(order=order, stubbed=[f'{t:X}' for t in sorted(set(expected.values()) & set(STUBS))],
                checked=len(frames), frames=frames[:50])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(capture(args.game), indent=2) + '\n')
