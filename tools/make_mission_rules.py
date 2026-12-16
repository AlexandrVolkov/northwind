"""C99. Exercise 44C0 and 9C6C in sequence with the episode participant count."""
import argparse
import json
import struct
from pathlib import Path

from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, machine


def generate(game):
    cpu = machine(game)
    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
    write = cpu.mem_write
    read = cpu.mem_read
    for pc in (0xa320, 0xedd5, 0xdee4):
        write(BASE + pc, b'\xc3')
    count = json.loads(Path('data/campaign_missions.json').read_text())['episode']['participants']
    assert count == (game / 'GAME.EPI').read_bytes()[5]
    write(0x1cb5, bytes(range(count)) + b'\xff')
    rows = []
    for i in range(840):
        player = i % count
        hp = (None, 0, 1, 127, 128, 255)[i // count % 6]
        timer = (-1, 0, 1, 2, 1024)[i // (count*6) % 5]
        state = int(i % 13 == 0)
        block = i // 210 % 2
        active = i // 420
        lost = (i * 37) % (1 << count) & ~(1 << ((player + 3) % count))
        for j in range(count):
            write(0x1ccb + 22*j, bytes([255 if lost >> j & 1 else 65]))
        write(0x1972, bytes([player]))
        write(0x1974, struct.pack('<I', 0 if hp is None else 0x40000))
        write(0x40019, bytes([hp or 0]))
        write(0x1cad, struct.pack('<ii', timer, 777))
        write(0x1ec6, bytes([state]))
        write(0x19ea, bytes([block]))
        write(0x1c4e, bytes([active]))
        result = [[player, hp, timer, state, block, active, lost]]
        for start, end in ((0x44c0, 0x4543), (0x9c6c, 0x9ce6)):
            cpu.emu_start(BASE + start, BASE + end, count=1000)
            assert cpu.reg_read(UC_X86_REG_EIP) == BASE + end
            result.append([read(0x1972, 1)[0], any(read(0x1974, 4)),
                           struct.unpack('<i', read(0x1cad, 4))[0], read(0x1ec6, 1)[0],
                           sum(1 << j for j in range(count) if read(0x1ccb + 22*j, 1)[0] == 255)])
        rows.append(result)
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), separators=(',', ':')) + '\n')
