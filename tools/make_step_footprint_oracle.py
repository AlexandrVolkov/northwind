#!/usr/bin/env python3
"""The step of a walking unit on the live occupancy planes: 70B0 with everything it calls run natively (7FA7, 7C63, 73F5, 802C, BB26, 43B0, 43B7, 4409, 4442, 9B0D, 9653, 8120), several units on one map, update by update.
Stubs: 813E (fog), D895 (the search for an enemy), 9727 (the dust). The event "stop" is 9A8E (the end of a step before a death, a capture or the leaving of the map).
The event "bleed" is the whole turn 90E9 of a unit with the health 1 whose random byte 9E41 takes the last point (912E): it still makes its step in this update and lies down in the next one (90EF, 95D3, A4DF).
The fixture holds, for every update, the records of the units and every cell of the planes that is not empty; tests/StepFootprintChecks.cs repeats it with the units of the skirmish."""
import argparse
import json
from pathlib import Path
import random
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP, UC_X86_REG_EFLAGS as FL
from analyze_executable import read_le_objects, INNER_MZ
from verify_campaign_marks import machine, BASE, STOP

POOL, TEMPLATES, STACK, ROUTES, PLANES, MAP, SEG = 0x20000, 0x30000, 0x3f000, 0x40000, 0x60000, 0x90000, 0xa0000
SIDE, ORIGIN = 96, 40            # the map of the case and the cell of its point (0, 0)
MILITIA, KNIGHT, CATAPULT, CASTLE = 0, 18, 16, 2


def unit(template, x, y, goal=None, owner=0, heading=4, size=None, f14=0, route=None, phase=None):
    """route: the directions of a route the unit already has (the last with the end bit 8), phase: the bytes +24..+26 of the walk it is in."""
    one = dict(template=template, owner=owner, cell=[x, y], goal=goal, heading=heading, size=size, f14=f14)
    if route: one.update(route=route, phase=phase)
    return one


def cases():
    def wall(cells): return [[x, y] for x, y in cells]
    m = MILITIA
    out = [
        dict(name='one walker', units=[unit(m, 0, 0, [5, 3])]),
        dict(name='a follower, the leader first', units=[unit(m, 1, 0, [7, 0], heading=2), unit(m, 0, 0, [6, 0], heading=2)]),
        dict(name='a follower, the follower first', units=[unit(m, 0, 0, [6, 0], heading=2), unit(m, 1, 0, [7, 0], heading=2)]),
        dict(name='head-on in the open', units=[unit(m, 0, 0, [6, 0], heading=2), unit(m, 6, 0, [0, 0], heading=6)]),
        dict(name='head-on, an odd gap', units=[unit(m, 0, 0, [7, 0], heading=2), unit(m, 7, 0, [0, 0], heading=6)]),
        dict(name='head-on in a corridor', walls=wall([(x, y) for x in range(-2, 9) for y in (-1, 1)] + [(-2, 0), (8, 0)]), units=[unit(m, 0, 0, [6, 0], heading=2), unit(m, 6, 0, [0, 0], heading=6)]),
        dict(name='two into one cell', units=[unit(m, 0, 0, [2, 2], heading=3), unit(m, 4, 0, [2, 2], heading=5)]),
        dict(name='crossing diagonals', units=[unit(m, 0, 0, [4, 4], heading=3), unit(m, 4, 0, [0, 4], heading=5), unit(m, 2, 4, [2, -2], heading=0)]),
        dict(name='a resting unit in the way', units=[unit(m, 0, 0, [6, 0], heading=2), unit(m, 3, 0)]),
        dict(name='a commanded unit in the way', units=[unit(m, 0, 0, [6, 0], heading=2), unit(m, 3, 0, f14=0x40)]),
        dict(name='the cell of a turning walker', units=[unit(m, 1, 0, [1, 6], heading=0), unit(m, 0, 0, [6, 0], heading=2)]),
        dict(name='a catapult meets an enemy walker', war=True, units=[unit(CATAPULT, 0, 0, [8, 0], heading=2), unit(m, 2, 3, [2, -3], owner=2, heading=0)]),
        dict(name='a catapult meets a walker who comes at it', war=True, units=[unit(CATAPULT, 0, 0, [8, 0], heading=2), unit(m, 7, 0, [0, 0], owner=2, heading=6)]),
        dict(name='enemies of one weight', war=True, units=[unit(m, 0, 0, [7, 0], heading=2), unit(KNIGHT, 7, 0, [0, 0], owner=2, heading=6)]),
        dict(name='two by two', units=[unit(m, 0, 0, [6, 2], heading=2, size=[2, 2]), unit(m, 7, 0, [0, 1], heading=6, size=[2, 2]), unit(m, 3, 4, [3, -3], heading=0)]),
    ]
    # Map 6, update 56000 of the soak with the original AI: three swordsmen wait for each other's cell. The control has the third at rest without a route: 7C63 calls him an obstacle, and the others go round.
    # The order of the pool matters: 7C63 takes a waiting unit for an obstacle only in the phase 2 (7E41), and in the order a, c, b everyone meets his neighbour in the phase 1 for ever; in the order a, b, c the ring comes apart at once.
    a, b, c = unit(m, 0, 0, [2, 10], route=[1, 3, 3, 8], phase=[2, 0x09, 8]), unit(m, 1, -1, [1, 9], route=[4, 4, 4, 8], phase=[2, 0x24, 4]), unit(m, 1, 0, [1, 11], route=[6, 5, 8], phase=[1, 0x36, 4])
    out.append(dict(name='a ring of three', units=[a, c, b], ticks=300))
    out.append(dict(name='the ring with one at rest', units=[a, unit(m, 1, 0, heading=6), b], ticks=300))
    out.append(dict(name='the ring in another order', units=[a, b, c], ticks=300))
    for at in (1, 2, 3, 4, 5, 6, 8, 10):
        out.append(dict(name=f'9A8E at the update {at}', stop=[at, 0], ticks=30, units=[unit(m, 0, 0, [5, 5], heading=3), unit(m, 2, 0, [0, 2], heading=5)]))
    for seed in range(12):
        rng = random.Random(0x7fa7 + seed); taken = set(); units = []
        while len(units) < 9:
            at, goal = [(rng.randrange(-4, 5), rng.randrange(-4, 5)) for _ in range(2)]
            if at in taken or at == goal: continue
            taken.add(at); rest = len(units) == 8
            units.append(unit(rng.choice([m, KNIGHT, CATAPULT] if seed % 3 == 0 else [m, KNIGHT]), *at, None if rest else list(goal), owner=rng.choice([0, 2]), heading=rng.randrange(8)))
        out.append(dict(name=f'a crowd {seed}', war=seed % 2 == 0, units=units, ticks=140))
    # 7FF0..800F: a unit without a route on the cell of its goal spends a search of the update ([1C61], five for all) before 73F5 finds nothing, and its walk ends blocked; the walker after the five waits an update.
    here = [unit(m, x, 0, [x, 0], heading=2) for x in range(5)]
    out.append(dict(name='on the cell of the goal', units=here[:1] + [unit(m, 0, 3, [6, 3], heading=2)], ticks=60))
    out.append(dict(name='five on the cells of their goals spend the searches', units=here + [unit(m, 0, 3, [6, 3], heading=2)], ticks=60))
    for at in (4, 7):
        out.append(dict(name=f'the last point of health at the update {at}', bleed=[at, 0], ticks=at + 5, units=[unit(m, 0, 0, [5, 5], heading=3), unit(m, 2, 0, [0, 6], heading=4)]))
    return out


def generate(game, sabotage=None):
    data = read_le_objects((game / 'NORWIND.EXE').read_bytes(), INNER_MZ)[1][1]['payload']
    dat = json.loads((Path(__file__).parent.parent / 'assets/imported/templates.json').read_text())['armies']['ARMY__02.DAT']['templates']
    all_cases = cases()
    for case in all_cases:
        cpu = machine(game); w = cpu.mem_write
        def store(p, v): w(p, struct.pack('<I', v))
        def u32(p): return struct.unpack('<I', cpu.mem_read(p, 4))[0]
        for entry in (0x813e, 0xd895, 0x9727): w(BASE + entry, b'\xc3')
        if sabotage == 'claim': w(BASE + 0x8114, b'\x90' * 5)
        if sabotage == 'clear': w(BASE + 0x9b65, b'\x90' * 5)
        cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(), begin=STOP, end=STOP)
        w(0x297e, data[0x297e:0x2a7e]); w(0x19ea, b'\x01'); w(BASE + 0xa416, b'\xc3')
        w(0x19c7, data[0x19c7:0x19e0]); store(0x6aa, POOL); store(0x6b6, ROUTES); w(ROUTES, b'\xff' * 0x8000)
        w(0x18ce, struct.pack('<6I', *(PLANES + 4 * SIDE * SIDE * k for k in range(3)), 0, SIDE, SIDE))
        store(0x18ee, MAP); store(0x18fe, SEG)
        if case.get('war'): store(0x98c, 1 << 2); store(0x98c + 0xf5 * 2, 1)
        def call(entry, esi, eax=0, ebx=0):
            store(STACK, STOP)
            for r, v in ((SP, STACK), (FL, 2), (SI, esi), (AX, eax), (BX, ebx)): cpu.reg_write(r, v)
            cpu.emu_start(BASE + entry, STOP, count=20000000)
            if cpu.reg_read(IP) != STOP or cpu.reg_read(SP) != STACK + 4: raise ValueError(f'{entry:X} did not return')
        # every unit has an army of its own (the records differ in the footprint), so the template table row is the number of the unit
        everyone = case['units'] + [unit(CASTLE, *cell, size=[1, 1]) for cell in case.get('walls', [])]
        if len(everyone) > 60: raise ValueError('too many objects')
        for i, one in enumerate(everyone):
            raw = bytearray.fromhex(dat[one['template']]['raw_record_hex'])
            if one['size']: raw[3:5] = bytes(one['size'])
            w(TEMPLATES + i * 0xab, bytes(raw)); store(0x6ce, TEMPLATES)
            r = bytearray(64); r[3] = one['owner']; r[0xe] = i; r[0x19] = 40; r[0x25] = one['heading']; r[0x28:0x2c] = b'\xff' * 4; r[0x14] = one['f14']
            struct.pack_into('<II', r, 4, *((ORIGIN + c) * 32 + 16 for c in one['cell']))
            if one['goal']: r[0x2d] = 0x22; r[0x22:0x24] = bytes(ORIGIN + c for c in one['goal'])
            if one.get('route'):   # one block of 40h bytes of the participant per route, two directions in a byte
                block = 0x2000 * one['owner'] + 64 * i; steps = one['route'] + [0] * (len(one['route']) % 2)
                w(ROUTES + block, bytes(a | b << 4 for a, b in zip(steps[::2], steps[1::2]))); struct.pack_into('<I', r, 0x28, 2 * block); r[0x24:0x27] = bytes(one['phase'])
            w(POOL + 64 * (i + 1), bytes(r)); call(0x6885, POOL + 64 * (i + 1)); w(0x273f, bytes(raw[3:5])); call(0x43b0, POOL + 64 * (i + 1), 64 * (i + 1))
        frames = []; walking = {i for i, one in enumerate(case['units']) if one['goal']}
        for tick in range(case.get('ticks', 140)):
            w(0x1c61, b'\x05')
            for i, one in enumerate(case['units']):
                p = POOL + 64 * (i + 1); store(0x1c49, TEMPLATES + i * 0xab); w(0x273f, bytes(cpu.mem_read(TEMPLATES + i * 0xab + 3, 2)))   # 432A, 4333 of the pass 42BB
                if case.get('stop') == [tick, i]:
                    call(0x9a8e, p); w(p + 0x2d, b'\0'); walking.discard(i)
                elif 'bleed' in case and i == case['bleed'][1] and tick >= case['bleed'][0]:
                    if tick == case['bleed'][0]:
                        w(p + 0x19, b'\x01'); w(p + 0x1a, b'\x01'); case['random'] = next(k for k in range(256) if data[0x297e + k] & 0x1f == 0); w(0x19eb, bytes([case['random'], 0])); walking.discard(i)
                    call(0x90e9, p); w(p + 0x1a, bytes(cpu.mem_read(p + 0x19, 1)))
                elif i in walking:
                    call(0x70b0, p, (ORIGIN + one['goal'][0]) | (ORIGIN + one['goal'][1]) << 8)
                    if cpu.reg_read(BX) & 0xc0: w(p + 0x2d, b'\0'); w(p + 0x24, b'\0'); walking.discard(i)
            units = []
            for i in range(len(case['units'])):
                r = bytes(cpu.mem_read(POOL + 64 * (i + 1), 64)); x, y = struct.unpack_from('<II', r, 4)
                units.append(f"{x - ORIGIN * 32},{y - ORIGIN * 32},{r[0x24]:02x}{r[0x25]:02x}{r[0x26]:02x}{r[0x27]:02x}{r[0x2c]:02x},{r[0x17]:02x}{r[0x19]:02x}," + ('-' if r[0x28:0x2c] == b'\xff' * 4 else f'{r[0x28] & 0x7f:02x}'))
            planes = struct.unpack(f'<{3 * SIDE * SIDE}I', cpu.mem_read(PLANES, 12 * SIDE * SIDE))
            if any(planes[SIDE * SIDE:]): raise ValueError('A write outside the plane of the units')
            cells = [f'{k % SIDE - ORIGIN},{k // SIDE - ORIGIN}={v // 64 - 1}' for k, v in enumerate(planes) if v and v // 64 <= len(case['units'])]
            frames.append(' '.join(units) + ' | ' + ' '.join(cells))
            if not walking and tick > 5 and 'bleed' not in case: break
        case['frames'] = frames
    return dict(format_version=1, side=SIDE, origin=ORIGIN, cases=all_cases)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    result = generate(args.game)
    for change in ('claim', 'clear'):
        if [c['frames'] for c in generate(args.game, change)['cases']] == [c['frames'] for c in result['cases']]: raise ValueError(f'The broken original ({change}) gives the same frames')
    args.fixture.write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')).replace('},{"name"', '},\n{"name"') + '\n', encoding='utf-8')
    print(len(result['cases']), 'cases', sum(len(c['frames']) for c in result['cases']), 'updates')
