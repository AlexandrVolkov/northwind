#!/usr/bin/env python3
"""The chest of a hermit with the thing he asks for (the maps 1, 7, 9) under NORWIND.EXE: what a unit beside it does without an order, at war, and by the order of the two clicks (docs/quest-chests.md).

The scenes come from the port (SOAK_HIT = chest, chest-war, chest-order):
  SOAK_MAP=1 SOAK_AI=original SOAK_HIT=chest SOAK_TICKS=840 SOAK_DUMP=300:520 SOAK_DUMP_FILE=DIR/1-chest.json godot --headless --path . tests/TestRunner.tscn -- campaign-soak
(the run ends with an error about the image of the world: the dump holds a closure; the file is whole)
  python3 tools/make_quest_chest_oracle.py --game GAME --dumps DIR [--fixture tests/fixtures/quest-chests.json | --check tests/fixtures/quest-chests.json] [--sabotage]
From the state after the update 300 the machine code runs the object pass 42BB alone; nothing of the port is taken over but the random turn of a resting unit, the random bytes and the messages between the peoples.
EDD5 (the messages, the war among them) is counted natively. --sabotage: 8ABF no longer forgets a beaten target; the scene of the order must change."""
import argparse
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX

from compare_soak_with_original import CODE, POOL, World, compare

SCENES = [(m, how) for m in (1, 7, 9) for how in ('chest', 'chest-war', 'chest-order')]


def run(game, path, sabotage=False):
    dump = json.loads(path.read_text()); world = World(game, dump); player = dump.get('player', 0); rows = []; last = None; said = []
    chest = next(u for u in world.units if u['record'][0] == 3 and u['record'][0xe] in (9, 10, 11)); item = chest['record'][0x31]
    if sabotage: world.write(CODE + 0x8ad7, b'\xeb\x1a')   # jg 8AF3 -> jmp 8AF3
    world.cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: said.append(uc.reg_read(UC_X86_REG_EAX) & 255), begin=CODE + 0xedd5, end=CODE + 0xedd5)
    step = world.step
    def watched(*args, **named):
        nonlocal last
        step(*args, **named); r = world.record(chest['id'])
        row = 'gone' if chest['id'] in world.gone else f'{r[0x14]},{r[0x19]},{r[0x31]}'
        if row != last: rows.append(f'{len(watched.frames)}:{row}'); last = row
        watched.frames.append(world.read(0x97a + 0xf5 * player + 0xcd, 20))
    watched.frames = []; world.step = watched; frames = dump['frames']; x, y = (struct.unpack_from('<I', chest['record'], o)[0] >> 5 for o in (4, 8))
    first, done, units, taken, _ = compare(world, (x, y, 4), True)
    got = next((k for k, bag in enumerate(watched.frames) if item in bag), None)
    return {'item': item, 'updates': done, 'chest': rows, 'taken': got, 'messages': {f'{t:02X}': said.count(t) for t in sorted(set(said))}, 'units': len(units), 'differ': len(first)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--game', type=Path, required=True); parser.add_argument('--dumps', type=Path, required=True)
    parser.add_argument('--fixture', type=Path); parser.add_argument('--check', type=Path); parser.add_argument('--sabotage', action='store_true')
    args = parser.parse_args(); scenes = []
    for map_number, how in SCENES:
        scenes.append({'map': map_number, 'how': how, **run(args.game, args.dumps / f'{map_number}-{how}.json', args.sabotage)}); print(json.dumps(scenes[-1]))
    text = json.dumps({'source': 'tools/make_quest_chest_oracle.py: NORWIND.EXE in Unicorn', 'row': 'update:state +14,health +19,item +31', 'scenes': scenes}, indent=1) + '\n'
    if args.fixture and not args.sabotage: args.fixture.write_text(text)
    if args.check:
        same = args.check.read_text() == text; print('the same as the fixture' if same else 'DIFFERENT from the fixture')
        if same == args.sabotage: raise SystemExit(1)
