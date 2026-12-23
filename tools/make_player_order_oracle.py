#!/usr/bin/env python3
"""The orders of the buttons (46F7: 4749..4759, 478D: 485D..4864, 6234: 6243..624C) in the middle of a walk: the real script of the leader (ARMY__02.WRK, template 20: 90E9, 89F1, 8227 with the handlers
82C3, 8273, 839F), the tail 434D..4384 of the object cycle, the motion 9210 and the route search 73F5 on open ground, tick by tick: tests/fixtures/player-orders.json.
usage: make_player_order_oracle.py --game DIR [--write | --check]"""
import argparse
import json
from pathlib import Path
import re
import struct

from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_INVALID
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EFLAGS
from analyze_executable import INNER_MZ, read_le_objects
from verify_campaign_marks import BASE, STOP, machine

FIXTURE = Path(__file__).resolve().parent.parent / 'tests' / 'fixtures' / 'player-orders.json'
WRK, WRK0, DAT, DAT0, POOL, ROUTES, EFFECTS = 0x200000, 0x210000, 0x220000, 0x230000, 0x240000, 0x250000, 0x260000
PLANES, MAP, SEG, TOP = 0x270000, 0x2a0000, 0x2c0000, 0x300000
SIZE, HERO, FOE = 128, 0x100, 0x200
# The services the script and the motion ask for that do not touch the record: the fog, the sound, the effects of the steps.
STUBS = {0x813e: 'fog', 0x9727: 'effect', 0x1416b: 'sound'}

# (name, start, foe, [(tick, order, x, y)]); the order: 40h «Стоять», 48h «Идти», 50h «Атаковать» (the foe, or a second one)
SCENARIOS = [
    ('stop-attack', (40, 40), (70, 60), [(0, 0x50), (100, 0x40), (190, 0x50)]),
    ('attack-move', (40, 40), (70, 60), [(0, 0x50), (77, 0x48, 44, 36)]),
    ('move-move', (40, 40), (90, 90), [(0, 0x48, 50, 43), (45, 0x48, 38, 45)]),
    ('move-attack', (40, 40), (70, 60), [(0, 0x48, 36, 48), (60, 0x50)]),
    ('move-stop-move', (40, 40), (90, 90), [(0, 0x48, 48, 40), (50, 0x40), (101, 0x48, 48, 40)]),
    ('stop-move-attack', (40, 40), (70, 60), [(0, 0x50), (60, 0x40), (100, 0x48, 45, 48), (160, 0x50)]),
    ('attack-move-dead', (40, 40), (70, 60), [(0, 0x50), (50, 0x48, 40, 50), (80, 0)]),   # the foe dies on the way (+19 = FFh): the tail 4353..436E drops the reference
]
TICKS = 250


def scenario(game, start, foe, orders):
    cpu = machine(game)
    cpu.mem_map(WRK, TOP - WRK)
    w, read = cpu.mem_write, cpu.mem_read
    put = lambda at, *v: w(at, struct.pack(f'<{len(v)}I', *v))
    data = read_le_objects((game / 'NORWIND.EXE').read_bytes(), INNER_MZ)[1][1]['payload']
    w(0x1c0, data[0x1c0:])   # the data segment; FS is at 0 too, its table takes the first 1C0h bytes
    code = bytes(read(BASE, 0x4000))   # the loader fills the table: MOV FS:[slot], routine (64 67 C7 06)
    for m in re.finditer(rb'(?:\x64\x67|\x67\x64)\xc7\x06(..)(....)', code, re.S):
        slot, target = struct.unpack('<HI', m.group(1) + m.group(2)); put(slot, BASE + target)
    w(WRK, (game / 'ARMY__02.WRK').read_bytes()); w(WRK0, (game / 'ARMY__00.WRK').read_bytes())
    raw = (game / 'ARMY__02.DAT').read_bytes()[2:]; w(DAT, raw)
    put(0x6ce + 2 * 0x56, DAT); put(0x6d3 + 2 * 0x56, WRK); put(0x6d3, WRK0)
    leader = DAT + 20 * 171
    put(0x6aa, POOL); put(0x6b6, ROUTES); w(ROUTES, (b'\xff' + bytes(63)) * 256)
    put(0x6b2, EFFECTS); w(EFFECTS, (b'\xff' + bytes(33)) * 962); put(0x19e0, EFFECTS)
    put(0x18ce, PLANES, PLANES + 0x10000, PLANES + 0x20000, 0, SIZE, SIZE, SIZE * 32, SIZE * 32)
    put(0x18ee, MAP); put(0x18fe, SEG)
    w(0x6c6, bytes([4])); w(0x1972, b'\0'); w(0x1c61, bytes([200])); put(0x1cad, 0xffffffff)
    chain = lambda owner, first, end: put(0x97a + 0xf5 * owner + 9, end, ) or put(0x97a + 0xf5 * owner + 14, first)
    chain(0, HERO, HERO + 64); chain(1, FOE, FOE + 64)
    put(0x97a + 0x12, 2); put(0x97a + 0xf5 + 0x12, 1)

    def record(at, owner, template, cell, hp):
        r = bytearray(64); r[0], r[3], r[0x0d], r[0x0e], r[0x10] = 2, owner, 1, template, 64
        struct.pack_into('<II', r, 4, cell[0] * 32 + 16, cell[1] * 32 + 16); r[0x19] = r[0x1a] = hp; r[0x25] = 2; r[0x24] = 1; r[0x20] = 0xff; r[0x31] = 1
        r[0x28:0x2c] = b'\xff' * 4
        w(POOL + at, bytes(r)); put(PLANES + 0x10000 + 4 * (cell[1] * SIZE + cell[0]), at)
    record(HERO, 0, 20, start, 50); record(FOE, 1, 0, foe, 50)
    put(0x1974, POOL + HERO)
    for target in STUBS:
        w(BASE + target, b'\xc3')

    def invalid(uc, access, address, size, value, user):
        print(f'memory {address:X} at {uc.reg_read(UC_X86_REG_EIP) - BASE:X}', [hex(struct.unpack('<I', uc.mem_read(uc.reg_read(UC_X86_REG_ESP) + 4 * k, 4))[0] - BASE) for k in range(8)]); return False
    cpu.hook_add(UC_HOOK_MEM_INVALID, invalid)
    entry = WRK + struct.unpack_from('<I', raw, 20 * 171 + 0x3b)[0]
    ticks = []
    at = POOL + HERO
    for tick in range(TICKS):
        seeds = list(read(0x19eb, 2))   # the places of the streams 9E41 and 9E55 before the turn: the turns of the idle leader are random
        for order in orders:
            if order[0] != tick: continue
            code = order[1]
            if code == 0: w(POOL + FOE + 0x19, b'\xff'); continue
            if code == 0x48: w(at + 0x22, bytes(order[2:4]))
            if code == 0x50: put(at + 0x1c, FOE)
            state = read(at + 0x14, 1)[0]; w(at + 0x14, bytes([(state & 7) | code]))
        put(0x1c49, leader); put(0x80000, STOP); w(0x19ea, bytes([(tick + 1) & 0xff]))
        cpu.reg_write(UC_X86_REG_ESP, 0x80000); cpu.reg_write(UC_X86_REG_EFLAGS, 2)
        cpu.reg_write(UC_X86_REG_ESI, at); cpu.reg_write(UC_X86_REG_EAX, 0x100)
        cpu.emu_start(entry, STOP, count=3000000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP: raise ValueError(f'tick {tick}: stopped at {cpu.reg_read(UC_X86_REG_EIP) - BASE:X}')
        cpu.reg_write(UC_X86_REG_ESI, at); cpu.emu_start(BASE + 0x434d, BASE + 0x4384, count=100)   # the tail of the object cycle 42BB
        r = bytes(read(at, 64)); x, y = struct.unpack_from('<II', r, 4)
        ticks.append([x, y, r[0x14], r[0x15], r[0x2d], r[0x22], r[0x23], struct.unpack_from('<I', r, 0x1c)[0] == FOE, r[0x25], *seeds])
    return ticks


def generate(game):
    return {'note': 'The leader (ARMY__02:20) on open ground 128x128 under the original script, heading 2; per tick: X, Y, +14, +15, +2D, +22, +23, +1C = the foe, +25, and the indices 19EB, 19EC of the random streams before the tick.',
            'cases': [{'name': n, 'start': list(s), 'foe': list(f), 'orders': [list(o) for o in orders], 'ticks': scenario(game, s, f, orders)} for n, s, f, orders in SCENARIOS]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True); parser.add_argument('--write', action='store_true'); parser.add_argument('--check', action='store_true')
    args = parser.parse_args(); result = generate(args.game); text = json.dumps(result, separators=(',', ':'), ensure_ascii=False) + '\n'
    if args.write: FIXTURE.write_text(text)
    elif args.check and FIXTURE.read_text() != text: raise SystemExit('tests/fixtures/player-orders.json is stale')
    for case in result['cases']:
        last = None; print(case['name'])
        for i, t in enumerate(case['ticks']):
            key = t[2:]
            if key != last and (last is None or key[0] != last[0] or key[4:] != last[4:] or key[2] != last[2]): print(f'  {i}: ({t[0] / 32:.1f}, {t[1] / 32:.1f}) 14 {t[2]:02X} 15 {t[3]:02X} 2D {t[4]:02X} point {t[5]},{t[6]} foe {t[7]}')
            last = key


if __name__ == '__main__':
    main()
