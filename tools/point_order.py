"""C98. Replay pairs of placement events at LE:1 500D, 520B and 5580."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESI
from analyze_executable import INNER_MZ, read_le_objects
from le3_references import references
from verify_campaign_marks import BASE, machine, run


def relocate_tools(cpu, game):
    raw = (game/'NORWIND.EXE').read_bytes()
    le, objects = read_le_objects(raw, INNER_MZ)
    shift = objects[2]['preferred_base']-objects[1]['preferred_base']
    w = cpu.mem_write

    def put(at, value):
        w(at, struct.pack('<I', value))

    for target, sites in references(raw, le, objects).items():
        for site in sites:
            if 0x486d <= site < 0x5716 or 0xdee4 <= site < 0xdf2a or 0xedd5 <= site < 0xf072 or \
                    0x124d8 <= site < 0x125ce or 0x14133 <= site < 0x14200:
                put(BASE+site, shift+target)
    return shift, objects[2]['payload']


def generate(game):
    cpu = machine(game)
    w = cpu.mem_write
    shift, data = relocate_tools(cpu, game)
    w(shift+0x1d1, data[0x1d1:0x206])
    w(shift+0xdce, struct.pack('<I', shift+0xdce))  # full widget queue, DEE4 exits without initialization
    widgets = []

    def observe(uc, address, size, user):
        widgets.append(uc.reg_read(UC_X86_REG_ESI)-shift)

    cpu.hook_add(UC_HOOK_CODE, observe, begin=BASE+0xdee4, end=BASE+0xdee4)

    w(BASE+0xa4a9, b'\xc3')
    sounds = []
    cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: sounds.append(uc.reg_read(UC_X86_REG_EAX)),
                 begin=BASE+0xa4a9, end=BASE+0xa4a9)
    digest = hashlib.sha256()
    events = 0
    for tool, flags, grouped, x, valid, buttons, key in itertools.product(
            (3, 5, 10), (0, 128, 256), (0, 1), (0, 0x12345), (0, 1), (0, 1, 8, 9, 16, 25), (0, 1, 257)):
        w(shift+2, bytes([tool, 7]))
        w(shift+18, b'\x02')
        w(shift+0x4f0, bytes(8))
        w(0x1946, bytes(4))
        w(0x1965, struct.pack('<II', 0, 0x40000))
        w(0x2849, struct.pack('<I', 0x41000))
        w(0x41040, struct.pack('<I', flags))
        w(0x40000, b'\xfe'*64)
        w(0x19c0, b'\x58\x00\x00')
        w(0x1a1b, b'\x42')
        w(0x1c89, bytes([grouped]))
        for bx, by, ok, event, scan in [(x, -3, valid, buttons, key), (71, 83, 1, 9, 0)]:
            if cpu.mem_read(shift+2, 1)[0] != tool:
                break
            w(shift+0x4f8, struct.pack('<ii', bx, by))
            w(shift+4, bytes([event]))
            w(0x27f4, bytes([ok]))
            w(0x1c35, struct.pack('<H', scan))
            run(cpu, {3: 0x500d, 5: 0x520b, 10: 0x5580}[tool], 0, 0, 0)
            for at, size in [(shift+2,3), (shift+18,1), (shift+0x4f0,16), (0x1946,4), (0x1965,4),
                             (0x19c0,3), (0x1a1b,1), (0x40000,64)]:
                digest.update(cpu.mem_read(at, size))
            events += 1
    assert all(sound == 6 for sound in sounds)
    assert all(widget == 0x1d1 for widget in widgets)
    return dict(widgets=len(widgets), events=events, sounds=len(sounds), sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(generate(parser.parse_args().game), indent=2))
