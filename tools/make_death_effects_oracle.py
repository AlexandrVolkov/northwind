#!/usr/bin/env python3
"""B14. The effects of the deaths through the real 9727 and 96CD of NORWIND.EXE with a real creator (tests/fixtures/death-effects.json).

The harness of tools/verify_missing_pool_effects.py (G57) gives the CPU, the tables of the effects and the services 9727, 9E41, 9E55; here the creator is a dead object with its frame, owner, heading, flags and
point, fs:[0], fs:[4] hold the size of the map, fs:[10h] counts the steps. FS:A1 answers "nothing, the class 0", FS:35 is recorded. The digest of a case covers every live slot after every step."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EDI, UC_X86_REG_EFLAGS, UC_X86_REG_ESI

from verify_missing_pool_effects import CODE_BASE, FS_BASE, G48_FIXTURE, POOL_BASE, POOL_RECORDS, REC_SIZE, ROOT, STACK_BASE, MissingEffectsOracle

FIXTURE = ROOT / 'tests/fixtures/death-effects.json'
LIMIT = 4096
PARENT = STACK_BASE + 0x100


def table(game):
    """(army << 8 | type) -> the row of the DAT, for every type of the six armies the scripts may ask for."""
    rows = {}
    for army in range(6):
        dat = (game / f'ARMY__0{army}.DAT').read_bytes()
        at = 2 + struct.unpack_from('<H', dat, 0)[0]
        for kind in range(48):
            row = at + 7 * kind
            if row + 7 > len(dat) or struct.unpack_from('<I', dat, row + 2)[0] > 0xffff or dat[row + 6] > 6:
                break
            rows[army << 8 | kind] = (row, struct.unpack_from('<I', dat, row + 2)[0], dat[row + 6])
    return rows


class Oracle(MissingEffectsOracle):
    def __init__(self, game):
        super().__init__(game)
        self.rows = table(game)
        self.sounds = []

    def _on_stub(self, uc, address, size, user_data):
        slot = self.stub_addr_to_slot.get(address, -1)
        if slot == 0x35:
            self.sounds.append(uc.reg_read(UC_X86_REG_EAX))
        elif slot == 0xA1:
            uc.reg_write(UC_X86_REG_EAX, uc.reg_read(UC_X86_REG_EAX) & ~0xff)
            uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) | 0x40)
        else:
            raise AssertionError(f'FS:{slot:X} is not expected')

    def case(self, army, kind, parent, steps, seeds, tick):
        self._reset_world(army, kind, 0, 0, self.rows)
        self.sounds.clear()
        self.uc.mem_write(0x18E6, struct.pack('<II', LIMIT, LIMIT))
        self.uc.mem_write(0x19EB, bytes(seeds))
        self.uc.mem_write(FS_BASE, struct.pack('<II', LIMIT, LIMIT))
        self.uc.mem_write(FS_BASE + 0x10, bytes([tick & 0xff]))
        self.uc.mem_write(PARENT, parent)
        x, y = struct.unpack_from('<II', parent, 4)
        for reg, value in ((UC_X86_REG_EAX, army), (UC_X86_REG_EBX, kind), (UC_X86_REG_ECX, x), (UC_X86_REG_EDX, y), (UC_X86_REG_ESI, 0), (UC_X86_REG_EDI, 0)):
            self.uc.reg_write(reg, value)
        self._call(CODE_BASE + 0x9727, (PARENT, 0, 0))
        digest = hashlib.sha256()
        most = 0
        for step in range(steps):
            live = self.state(digest)
            most = max(most, live)
            digest.update(b''.join(struct.pack('<I', s) for s in self.sounds) + b'.')
            heard = len(self.sounds)
            self.heard = getattr(self, 'heard', 0) + heard
            self.sounds.clear()
            self.uc.mem_write(FS_BASE + 0x10, bytes([(tick + step) & 0xff]))
            self._call(CODE_BASE + 0x96CD, (), max_insns=500000)
        self.state(digest)
        return digest.hexdigest(), most

    def state(self, digest):
        pool = bytes(self.uc.mem_read(POOL_BASE, POOL_RECORDS * REC_SIZE))
        live = 0
        for i in range(POOL_RECORDS):
            r = pool[i * REC_SIZE:(i + 1) * REC_SIZE]
            if r[0] == 0xff:
                continue
            live += 1
            digest.update(bytes([i]) + fields(r))
        return live


def fields(r):
    """What the scripts have written; a reused slot keeps the old bytes elsewhere."""
    if r[0] == 0x14:   # the lightning
        return r[0:2] + r[3:6] + r[7:16] + r[0x11:0x12] + r[0x16:0x18]
    if r[0] == 3 and r[1] == 0:   # the blood
        return r[0:2] + r[3:6] + r[7:16] + r[0x11:0x12] + r[0x16:0x18]
    if r[0] == 5:   # the storm
        return r[0:2] + r[5:6] + r[7:16] + r[0x11:0x12] + r[0x16:0x17]
    return r[0:6] + r[7:16] + r[0x11:0x12] + r[0x18:0x1c]


def generate(game):
    rng = random.Random(14)
    oracle = Oracle(game)
    cases = []
    storm = [(3, t, 200) for t in (6, 9, 10, 11, 12)] * 4
    corpses = [(1, 1, 2500), (2, 1, 2500), (3, 15, 2500), (5, 0, 2500), (3, 1, 1010)] * 3
    for army, kind, steps in storm + corpses:
        parent = bytearray(0x40)
        parent[0] = army
        struct.pack_into('<H', parent, 1, rng.randrange(0x300))
        parent[3] = rng.randrange(8)
        at = rng.choice([(512, 512), (40, 3000), (4000, 60), (rng.randrange(LIMIT), rng.randrange(LIMIT))])
        struct.pack_into('<II', parent, 4, *at)
        parent[0x17] = rng.choice([0, 1, 9, 0x11, 0x19, 0x1b])
        parent[0x25] = rng.randrange(64)
        seeds = [rng.randrange(256), rng.randrange(256)]
        tick = 2 * rng.randrange(128)
        digest, most = oracle.case(army, kind, bytes(parent), steps, seeds, tick)
        cases.append({'army': army, 'type': kind, 'parent': bytes(parent).hex(), 'steps': steps, 'random': seeds, 'tick': tick, 'most': most, 'sha256': digest})
    return {'source': 'NORWIND.EXE LE:1 9727 and 96CD with ARMY__01, 02, 03, 05.WRK (tools/make_death_effects_oracle.py)', 'cases': cases}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    data = generate(args.game)
    if args.write:
        FIXTURE.write_text(json.dumps(data, indent=1) + '\n')
    elif json.loads(FIXTURE.read_text()) != data:
        raise SystemExit('the fixture differs')
    print(len(data['cases']), [(c['army'], c['type'], c['most']) for c in data['cases'][:25]])
