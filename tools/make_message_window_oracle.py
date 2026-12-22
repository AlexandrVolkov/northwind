"""Short scenarios of the messages and the windows of the diplomacy on the machine code of NORWIND.EXE (rule 26.11 (2)).

The image is relocated (tools/relocated_image.py): DS (LE:2) and LE:3 are different memory, as in the game. Every scenario fills the records of the
participants (names, portraits, relations, queues) and runs passes of the mission loop: the poll, E559, F5CE, E08B. Everything runs as it is — F629, F5F2,
F7A1, F7D0, F862, F8C9, E636, E65B, E717, E81A, E9F0, EAD8, EBD8, EC38..ED93, DEE4, DF2A, DF7E, E5AB, E571, E5E6, E5F6, EE49, EE69, 1EAD8, 7012, 704F,
7069, 9E69, 111C5, A320, 21A3D — but EDD5 (the caller's), 1416B (the sound) and the drawing. The pointer aims at a widget of the queue every fourth pass and clicks.
tests/MessageWindowChecks.cs replays the same inputs through OriginalMessageWindow.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP,
    UC_X86_REG_EIP as IP, UC_X86_REG_EFLAGS as FLAGS)
from analyze_executable import EXE_SHA256
from relocated_image import relocated

CODE, DS, L3, STATS, LINE, FONT, STACK, STOP, SCREEN = 0x100000, 0x200000, 0x300000, 0x40a000, 0x500000, 0x600000, 0x700000, 0x710000, 0x800000
SCENARIOS, PASSES = 48, 480
DRAW = (0x1e133, 0x1e153, 0x1df08, 0x1df3c, 0x1e098, 0x1e0de, 0x1df7b, 0x3eea, 0x3f32, 0x1d7af, 0xb3b6, 0x6d4a, 0x6def)
ENTRIES = (0xe65b, 0xe717, 0xe81a, 0xe9f0, 0xe646, 0xea0e, 0xec44, 0xec8e, 0xec6d, 0xece4, 0xed0d, 0xed3e, 0xed70, 0xed9f, 0xecb3, 0xf5f2, 0xf69d, 0xedd5, 0xa320)
TYPES = (0x0e, 0x91, 0x21, 0x22, 0x03, 0x05, 0x00, 0x06, 0x25, 0x35, 0x64, 0x8d, 0x0c, 0x92, 0x5f, 0x1d)

OFFERS = (0x05, 0x00, 0x06, 0x0a, 0x0c, 0x10, 0x11, 0x59)   # +10h = a relation: what E81A shows as already sent
SILENT = (0x33, 0x34, 0x4a, 0x4b, 0x57, 0x58)   # no text (+0 = 0): exchanged by the computer's participants, never sent to the player


class Random:
    """x = x * 1103515245 + 12345 (32 bits), the bits 16..30: the same generator in the C# test."""
    def __init__(self, seed):
        self.x = seed

    def __call__(self, n):
        self.x = (self.x * 1103515245 + 12345) & 0xffffffff
        return ((self.x >> 16) & 0x7fff) % n


def generate(game):
    code, ds2, le3 = relocated(game)
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    for base, size in ((CODE, 0x30000), (DS, 0x40000), (L3, 0x20000), (0x400000, 0x40000), (LINE, 0x1000), (FONT, 0x20000), (STACK, 0x20000), (SCREEN, 0x60000)):
        cpu.mem_map(base, size)
    cpu.mem_write(CODE, code)
    w, read, reg, setreg = cpu.mem_write, cpu.mem_read, cpu.reg_read, cpu.reg_write
    font = bytearray((Path(game) / 'FONT_01.FNT').read_bytes())
    for k in range(256):   # a glyph is its top, width, height and pixels: without the height 6CD6 draws nothing and still measures
        font[struct.unpack_from('<H', font, 2 * k)[0] + 2] = 0
    w(FONT, bytes(font))
    log = bytearray()

    def put(addr, *words):
        w(addr, struct.pack('<' + 'I' * len(words), *[v & 0xffffffff for v in words]))

    def u32(addr):
        return struct.unpack('<I', read(addr, 4))[0]

    def run(entry):
        put(STACK + 0x8000, STOP)
        setreg(SP, STACK + 0x8000)
        setreg(FLAGS, 2)
        cpu.emu_start(CODE + entry, STOP, count=2000000)
        if reg(IP) != STOP or reg(SP) != STACK + 0x8004:
            raise ValueError((hex(entry), hex(reg(IP))))

    def edd5(uc, addr, size, _):
        log.extend(b'S' + bytes([reg(AX) & 255, reg(AX) >> 8 & 255, reg(BX) & 255]))
        setreg(AX, reg(AX) & 0xffffff00)

    def sound(uc, addr, size, _):
        log.extend(b'A' + struct.pack('<I', reg(AX)))

    w(CODE + 0xedd5, b'\xc3')
    cpu.hook_add(UC_HOOK_CODE, edd5, begin=CODE + 0xedd5, end=CODE + 0xedd5)
    w(CODE + 0x1416b, b'\xc3')
    cpu.hook_add(UC_HOOK_CODE, sound, begin=CODE + 0x1416b, end=CODE + 0x1416b)
    for a in DRAW:
        w(CODE + a, b'\xc3')
    hashes, seen = [], {}
    for a in ENTRIES:   # what the scenarios reach: the branches behind a click
        cpu.hook_add(UC_HOOK_CODE, lambda uc, addr, size, _: seen.__setitem__(addr - CODE, seen.get(addr - CODE, 0) + 1), begin=CODE + a, end=CODE + a)
    for s in range(SCENARIOS):
        rnd = Random(s * 7919 + 1)
        w(DS, ds2)
        w(L3, le3)
        w(STATS, bytes(16 * 0x1a35))
        player, count = s % 3, 8 + s % 2
        put(DS + 0x696, LINE)
        put(DS + 0x6ba, STATS)
        put(DS + 0x68e, SCREEN)      # 6CD6 draws the glyphs: its answer (the longest line, the height of the lines) is the rectangle of the text
        put(DS + 0x19f6, STACK + 0x10000)
        put(DS + 0x19ee, FONT)
        w(DS + 0x1972, bytes([player]))
        w(DS + 0x6c6, bytes([count]))
        w(DS + 0x19ed, b'\0')
        put(L3 + 0x3cda, 0)
        w(L3 + 0, b'\0\0')
        w(L3 + 0x7f2, bytes(read(L3 + 0x1b3, 30)))
        put(L3 + 0xdce, L3 + 0x7f2 + 30)
        for p in range(16):
            record = bytearray(0xf5)
            for k in range(8):
                record[0x34 + 14 * k] = 0xff
            name = bytes([0x80 + rnd(0x20)] + [0xa0 + rnd(0x10) for _ in range(rnd(9))]) + b'\xff'
            record[0xa4:0xa4 + len(name)] = name
            record[0xb8] = rnd(32)
            for q in range(16):
                record[0xb9 + q] = 1 + rnd(3) if rnd(4) else 0
            w(DS + 0x97a + 0xf5 * p, bytes(record))
            put(STATS + 0x1a35 * p + 0x19f1, 0x7cf + rnd(3))
            w(STATS + 0x1a35 * p + 5, bytes([rnd(2)]))
        for a, n in ((0x1932, 0x37),):
            w(DS + a, bytes(n))
        digest = hashlib.sha256()
        point, step = (0, 0), 0
        width, height, view = 40 + rnd(60), 40 + rnd(60), (0, 0)
        for p in range(PASSES):
            # a message for one of the queues
            if rnd(12) == 0:
                # a people the player has no relation with never writes: E81A would offer it the types of the relation 0, and six of them have no text
                owner, slot = rnd(count) if rnd(3) else player, rnd(8)   # the queue of the sender; +9 = the addressee
                other = player if owner != player else rnd(count)
                kind = TYPES[rnd(len(TYPES))] if rnd(2) else rnd(0x99)
                kind = OFFERS[rnd(len(OFFERS))] if owner == player and rnd(2) else kind
                kind = 0x0e if kind in SILENT else kind
                if owner == player or read(DS + 0x97a + 0xf5 * player + 0xb9 + owner, 1)[0]:
                    w(DS + 0x97a + 0xf5 * owner + 0x34 + 14 * slot, struct.pack('<BIIBI', kind, step, step + 512, other, rnd(8) << 16 | rnd(64) | rnd(64) << 8))
            if rnd(40) == 0:
                w(DS + 0x97a + 0xf5 * rnd(count) + 0x34 + 14 * rnd(8), b'\xff')
            if rnd(30) == 0:
                put(STATS + 0x1a35 * rnd(count) + 0x19f1, 0x7cf + rnd(3))
            if p % 4 == 0:
                widgets = (u32(L3 + 0xdce) - L3 - 0x7f2) // 30
                k = rnd(widgets) if rnd(2) else widgets - 1 - rnd(min(widgets, 4))
                at = L3 + 0x7f2 + 30 * k
                x, y = struct.unpack('<ii', read(at + 4, 8))
                if read(at, 1)[0] & 0x3f == 5:
                    x, y = x + 16, y + 16
                point = (max(0, min(x + 2 + rnd(6), 639)), max(0, min(y + 2 + rnd(6), 479))) if rnd(4) else (rnd(640), rnd(480))
                press = 2 if rnd(15) == 0 else 0 if rnd(3) == 0 else 1
            buttons = press if p % 4 in (1, 2) else 0
            key = (1, 0x3a)[rnd(2)] if rnd(50) == 0 else 0
            flags, updates, running = rnd(4), (step >> 1) & 255, p % 2 == 0
            w(DS + 0x19e9, bytes([step & 255, updates]))
            put(DS + 0x1ca9, step)
            w(DS + 0x19e7, bytes([flags]))
            w(DS + 0x1c4e, bytes([running]))
            w(DS + 0x1c35, struct.pack('<H', key))
            put(DS + 0x1906, *view)
            put(DS + 0x190e, view[0] * 32, view[1] * 32)
            put(DS + 0x18de, width, height)
            # the poll (OriginalDefeatInput.Poll)
            previous = struct.unpack('<H', read(DS + 0x193a, 2))[0]
            changed = buttons != previous
            if changed:
                put(DS + 0x193a, buttons)
            w(DS + 0x194b, bytes([previous & 255 if changed else 0]))
            put(DS + 0x194d, *point)
            put(DS + 0x1946, 0)
            put(DS + 0x1965, 0)
            log.clear()
            for entry in (0xe559, 0xf5ce, 0xe08b):
                run(entry)
            view = struct.unpack('<II', read(DS + 0x1906, 8))
            end = u32(L3 + 0xdce)
            queue = bytearray(read(L3 + 0x7f2, end - L3 - 0x7f2))
            for at in range(0, len(queue), 30):
                handler, text = struct.unpack_from('<I2xI', queue, at + 12)
                struct.pack_into('<I', queue, at + 12, handler - CODE)
                if queue[at] & 0x3f in (2, 9):
                    struct.pack_into('<I', queue, at + 18, text - DS if text < L3 else text)   # a name of a participant: the offset in DS
            digest.update(bytes(log) + read(L3, 2) + read(L3 + 0xdd3, 3) + bytes(queue) + read(L3 + 0x3cd1, 13) + read(DS + 0x1946, 4)
                          + struct.pack('<II', *view) + read(DS + 0x19ed, 1))
            for q in range(count):
                digest.update(read(DS + 0x97a + 0xf5 * q + 0x34, 0x71))
            step += running
        hashes.append(digest.hexdigest())
    print('reached:', ' '.join(f'{a:X}×{seen.get(a, 0)}' for a in ENTRIES))
    return dict(source_sha256=EXE_SHA256, scenarios=SCENARIOS, passes=PASSES, hashes=hashes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=Path('tests/fixtures/message-window.json'))
    args = parser.parse_args()
    args.output.write_text(json.dumps(generate(args.game), indent=1) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
