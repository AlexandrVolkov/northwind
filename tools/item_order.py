"""C98. Use an item through 55E0 or 5679 until its callback."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX
from point_order import relocate_tools
from verify_campaign_marks import BASE, machine, run


def generate(game, hover=False):
    from unicorn.x86_const import UC_X86_REG_ECX, UC_X86_REG_EDI, UC_X86_REG_ESI
    cpu = machine(game)
    shift, data = relocate_tools(cpu, game)
    w = cpu.mem_write
    def put(at, value):
        w(at, struct.pack('<I', value))

    if hover:
        for mode in (12, 13):
            pos = 20+4*mode
            put(shift+pos, BASE+struct.unpack_from('<I', data, pos)[0])
        for pos, addr in [(0x18da,0x50100), (0x18d6,0x50200), (0x18d2,0x50300),
                          (0x18ce,0x50400), (0x18ee,0x50500), (0x18fe,0x50600),
                          (0x6ce,0x41000), (0x194d,16), (0x1951,16)]:
            put(pos, addr)
        w(0x42345+25, bytes([1]))
        w(0x42345+32, bytes([1]))
        w(0x1ca8, bytes([1]))
        w(0x1971, bytes([255]))
    callback = BASE + 0x4f000
    sounds, calls = [], []
    for site, log in [(BASE+0xa4a9, sounds), (callback, calls)]:
        if site == callback:
            w(site, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, lambda uc, _, size, out: out.append(uc.reg_read(UC_X86_REG_EAX)),
                     user_data=log, begin=site, end=site)
    # Sound 4, one variant. A4A9 saves EDI and 1416B restores ECX.
    w(0x191e, struct.pack('<I', 0x60000))
    w(0x60000, struct.pack('<H', 5))
    w(0x60012, struct.pack('<I', 60))
    w(0x60040, struct.pack('<HI', 1, 16))
    w(0x60050, struct.pack('<I', 32))
    digest = hashlib.sha256()
    cases = 0
    for mode, owner, slot, flags, event, key in itertools.product(
            (12, 13), (0, 3, 7), (0, 19, 20), (-1, 0, 8, 255),
            (0, 1, 8, 9, 16, 25), (0, 1, 257)):
        w(shift+0x9091, bytes([owner != 0]))
        w(shift+0x70a6, bytes(32))
        item = 37 + owner
        entry = shift + 0x4191 + 25*item
        w(entry, b'\xa5'*25)
        w(entry+4, struct.pack('<I', callback))
        w(shift+0x4190, bytes([item]))
        w(shift+2, struct.pack('<BBBIIB', mode, 7, event, 0 if flags < 0 else 0x42345,
                               0x56789, flags & 255))
        w(shift+18, bytes([mode]))
        w(0x1946, bytes(4))
        w(0x1965, bytes(4))
        w(0x1955, struct.pack('<II', 0x12345, 0xfff))
        w(0x1972, bytes([owner]))
        w(0x19c2, bytes(1))
        w(0x1a1b, b'\x42')
        w(0x1c89, bytes([owner != 0]))
        w(0x1c35, struct.pack('<H', key))
        w(0x6aa, struct.pack('<I', 0x30000))
        inventory = 0x97a + 245*owner + 0xcd
        w(inventory, bytes(21))
        w(inventory+slot, bytes([item]))
        cpu.reg_write(UC_X86_REG_ECX, 0xabcd)
        cpu.reg_write(UC_X86_REG_EDI, 0x30123)
        audio_before = len(sounds)
        before = len(calls)
        if hover:
            w(0x194b, bytes([event >> 3]))
            w(0x50100, bytes([255 if flags == -1 else 0]))
            put(0x50200, 0 if flags == 0 else 0x12345)
            put(0x41040, (0x8000 if flags == 8 else 0) | (4, 0x10000, 0)[slot % 3])
            run(cpu, 0x486d, 0, 0, 0)
        else:
            run(cpu, 0x55e0 if mode == 12 else 0x5679, 0, 0, 0)
        mixed = len(sounds) > audio_before and owner != 0
        assert cpu.mem_read(shift+0x70a6, 1)[0] == int(mixed)
        if len(calls) > before:
            assert cpu.reg_read(UC_X86_REG_ESI) == entry
            assert (calls[-1] >> 8) & 255 == 3
        for at, size in [(shift+2,12), (shift+18,1), (0x1946,4), (0x1965,4),
                         (0x19c2,1), (0x1a1b,1), (entry+15,10)]:
            digest.update(cpu.mem_read(at, size))
        cases += 1
    assert all(sound == 4 for sound in sounds)
    return dict(cases=cases, calls=len(calls), sounds=len(sounds), sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--hover', action='store_true')
    args = parser.parse_args()
    print(json.dumps(generate(args.game, args.hover), indent=2))
