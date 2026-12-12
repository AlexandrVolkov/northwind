"""C33: execute original save rows, hero selection, player labels and name entry."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_EFLAGS
from verify_campaign_marks import BASE, EXE_SHA256, machine, run

W = 0x4000
ENTRIES = (0x1b5fe, 0x1b85d, 0x1bbb9, 0x1bde1)


def generate(game):
    cpu = machine(game)
    rng = random.Random(0xc33)
    cases = []
    log = bytearray()
    names = [(game / 'GAME.EPI').read_bytes()[6+22*j:26+22*j] for j in range(3)]

    def service(cpu, address, size, data):
        target = address - BASE
        if target == 0x18659:
            flags = cpu.reg_read(UC_X86_REG_EFLAGS)
            cpu.reg_write(UC_X86_REG_EFLAGS, flags | 64 if key < 0 else flags & ~64)
            cpu.reg_write(UC_X86_REG_EAX, key & 255)
            return
        if target == 0x156c5:
            cpu.reg_write(UC_X86_REG_ECX, width)
            return
        value = cpu.reg_read(UC_X86_REG_ESI)
        if target == 0x1c3f6:
            value = cpu.reg_read(UC_X86_REG_EAX)
        if target == 0x1c3d8:
            value = W
        if target == 0x186f7:
            value = W if cpu.reg_read(UC_X86_REG_ECX) == 150 else 0
        log.extend(struct.pack('<II', target, value))

    for target in (0x18659, 0x156c5, 0x186f7, 0x1c3c0, 0x1c3d8, 0x1c3f6, 0x6c66):
        cpu.mem_write(BASE + target, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, service, begin=BASE + target, end=BASE + target)
    for entry in ENTRIES:
        for i in range(300):
            m = bytearray(65536)
            row = rng.randrange(8 if entry in ENTRIES[:2] else 3)
            mode = rng.choice([0, 1, 1, 1, 2]) if entry != 0x1bde1 else (2 if i % 13 == 0 else 1)
            key = rng.choice([-1, 1, 1, 1, 2, 255, 128, 225])
            width = rng.choice([0, 137, 138, 139])
            struct.pack_into('<4IBIIBB', m, W, 156, 173, 150, 25, rng.choice([0, 2, 14]), entry,
                             row, rng.randrange(256), i % 2)
            struct.pack_into('<II', m, 0x194d, rng.choice([156, 157, 250, 306, 200]), 180)
            m[0x194b] = rng.choice([0, 1, 1])
            m[0x19e4] = i & 255
            m[0x1972] = rng.choice([row, 255])
            m[0x1c35:0x1c3b] = b'Q' * 6
            m[0x910b] = 7
            m[0xa0a7] = 1
            m[0xb50f] = i % 2
            m[0x9fce] = 0 if entry != 0x1b85d or i % 11 else 255
            slot = 0xa0ac + (row * 0x182 if entry == 0x1b5fe else 0)
            m[slot + 33] = m[0x9fcf] = rng.choice([1, 2, 2, 3, 4])
            m[slot] = i % 3
            struct.pack_into('<II', m, slot+1, 0xffffffff if i % 2 else 0, i*0x2800)
            m[slot+9:slot+13] = bytes([0, 1, 2, 255])
            m[slot+25:slot+33] = b'ABCD.SAV'
            m[slot+34:slot+210] = b'\xff' * 176
            struct.pack_into('<II', m, 0x9fa1, 0x5000, 1)
            m[0x5008:0x50b8] = b'\xff' * 176
            m[0xb527:0xb563] = b'\xff' * 60
            for j, name in enumerate(names):
                m[0x5008+22*j:0x501c+22*j] = name
                if j != i % 5:
                    m[slot+34+22*j:slot+54+22*j] = name
                m[0xb517+j] = rng.choice([255, j])
                struct.pack_into('<I', m, 0xb667+4*j, 0xb695+13*j)
            m[0xb751] = i % 2
            m[0xb756:0xb758] = b' _'
            m[0xb50e] = active = row if entry == 0x1bde1 and i % 9 else rng.choice([0, 1, 2, 255])
            if active < 3:
                word = rng.choice([b'', b'X', b'Y'*18, *(n.split(b'\xff')[0] for n in names)])
                m[0xb514] = len(word)
                start = 0xb527+active*20
                m[start:start+len(word)] = word
            # Store only generated input parameters. The three names come from GAME.EPI.
            patches = []
            for a, b in ((0x194b,0x1955),(0x1972,0x1973),(0x19e4,0x19e5),(0x1c35,0x1c3b),
                         (W,W+27),(0x910b,0x910c),(0x9fa1,0x9fa9),(0x9fce,0x9fd0),(0xa0a7,0xa0a8),
                         (slot,slot+34),(0xb50e,0xb51a),(0xb667,0xb673),(0xb751,0xb758)):
                patches.append([a, m[a:b].hex()])
            cpu.mem_write(0, bytes(m))
            cpu.reg_write(UC_X86_REG_EDI, W)
            log.clear()
            run(cpu, entry, mode, 0, 0)
            digest = hashlib.sha256(cpu.mem_read(0, 65536) + log).hexdigest()
            cases.append([entry, mode, key, width, slot, i % 5, word.hex() if active < 3 else '', patches, digest])
    return dict(source_sha256=EXE_SHA256, cases=cases)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), separators=(',', ':')) + '\n')
