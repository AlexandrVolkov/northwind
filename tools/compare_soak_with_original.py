#!/usr/bin/env python3
"""The object pass 42BB of the original over a state of the port: where does a unit of the skirmish leave the path of the original?

The soak writes the state after an update and the records of the units after each of the following updates:
  SOAK_MAP=5 SOAK_AI=original SOAK_TICKS=23400 SOAK_DUMP=23100:250 SOAK_DUMP_FILE=/tmp/m5.json godot --headless --path . tests/TestRunner.tscn -- campaign-soak
  python3 tools/compare_soak_with_original.py --game GAME --dump /tmp/m5.json [--near 87,77,20]
Here the same state is put into the memory of NORWIND.EXE (pool, planes, routes, participants, DAT and WRK), and the scripts of the units, the buildings (the towers shoot), the pits and the things on the ground run natively in the order of the pool, with the effects.

Every object gets the places [19EB], [19EC] of the random streams the port had before the same turn, and the bytes it draws are counted: the first object that draws another number shows where the streams part.
Not run (the units may differ because of it, look at the first difference): the AI (it writes orders between the passes; they are taken over from the port), the messages between the peoples (F5CE: the first contact, the war), the camp of the horde, the generators of birds and the fog;
the service 813E is a stub; CFAC, 9727 and 96CD (twice per object update) run natively over the effect pool [6B2], which is compared too. A difference is a lead, not a verdict."""
import argparse
import json
from pathlib import Path
import re
import struct

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UcError
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_ESI as SI, UC_X86_REG_EDI as DI, UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP, UC_X86_REG_EFLAGS as FL, UC_X86_REG_GDTR as GDTR,
                               UC_X86_REG_CS as CS, UC_X86_REG_DS as DS, UC_X86_REG_ES as ES, UC_X86_REG_SS as SS, UC_X86_REG_FS as FSR)
from campaign_initial_memory_audit import extract_le3_fixups
from fs_initialization_audit import extract_le1_fixups, load_verified_exe

CODE, FS, DATA, PLANES, MAP, SEG, ROUTES, ARMIES, POOL, STACK, GDT, STOP = 0x100000, 0x180000, 0x1a0000, 0x200000, 0x240000, 0x260000, 0x280000, 0x300000, 0x400000, 0x7e0000, 0x7f0000, 0x7ff000
WIND = 0x1c8e                       # FS:[0C]: the wind (+0, +4; +8 the direction) that carries the smoke and turns the flags over the buildings
BLOCKS = 0x2a0000                   # the AI blocks of the participants [6BA]: DA7F asks for the strength +19F1
TREES, TREE_SIZE = 0x2c0000, 0x4000   # the trees of the settlements (the row of the army +15h + 4 · owner): A716 picks the research of the laboratory from them
EFFECTS, EFFECTS_SIZE = 0x2f0000, 0x8000   # the effect pool [6B2]: 963 records of 22h bytes, free slots start with FFh (LE:1 9727/96CD)
FOG = 0x250000                      # [18DA] fog map for --ai (G134): 1 byte per cell, bit n = participant n has not seen cell
POOL_SIZE = 0x3e0000
OFF_POOL = 0x40000000               # a reference of the port to an object that stands outside its pool: this plus the number (Skirmish.OffPoolBase)
STRIDE = 0x200                      # the records keep their order in the pool, not their size
ROOM = 8                            # places behind the chain of every owner for what A758 makes during the comparison
# Not run: the camp of the horde (11943 founds buildings) and the two generators of birds (A758 of a new object, which the dump cannot hold).
SKIPPED = {('ARMY__00.DAT', 0), ('ARMY__05.DAT', 1), ('ARMY__03.DAT', 28)}
BUILDINGS = {(f'ARMY__0{army}.DAT', template) for army in (1, 2) for template in range(40)}   # every building: the castles, the works, the towers (they shoot: FS:9D = CA7C), the camps
PIT = ('ARMY__02.DAT', 19)
BUILDINGS |= {PIT}   # the pit of a worker, also one he makes on the way (A758)
BUILDINGS |= {('ARMY__03.DAT', k) for k in (1, 9, 10, 11, 29, 30, 33)}   # the jugs and the chests
BUILDINGS |= {('ARMY__00.DAT', k) for k in range(2, 30) if k not in (23, 24)} | {('ARMY__03.DAT', k) for k in (24, 25, 26)}   # the items on the ground and the manuscripts (fs:[8], FS:157 = D2D1)
FIELDS = [(4, 8, 'the place'), (0xe, 1, 'the template'), (0x14, 1, 'the state +14'), (0x15, 1, 'the phase +15'), (0x19, 1, 'the health'), (0x24, 1, 'the phase of the walk +24'), (0x25, 1, 'the heading +25'),
          (0x2c, 1, 'the rest of the step +2C'), (0x2d, 1, 'the motion +2D')]
MORE = [(0xf, 1, 'the frame state +0F'), (0x17, 2, 'the flags +17'), (0x22, 2, 'the point +22'), (0x30, 5, 'the counters +30, the load +31, the tree or the mine +32, the work +34')]   # --more, with the target +1C
BUILDING_FIELDS = [(0xf, 1, 'the work +0F'), (0x14, 2, 'the state +14'), (0x16, 1, 'the counter +16'), (0x17, 2, 'the flags +17'), (0x19, 2, 'the condition +19'), (0x20, 8, 'the work +20')]


class World:
    def __init__(self, game, dump):
        self.dump = dump; width, height = dump['width'], dump['height']
        raw, le, objects = load_verified_exe(game); bases = {1: CODE, 2: 0, 3: DATA}; code, data = bytearray(objects[0]['payload']), bytearray(objects[2]['payload'])
        for f in extract_le1_fixups(raw, le, objects, 0, len(code)): struct.pack_into('<I', code, f.site, bases[f.target_obj] + f.target_off)
        for site, target, offset in extract_le3_fixups(raw, le, objects): struct.pack_into('<I', data, site, bases[target] + offset)
        self.cpu = cpu = Uc(UC_ARCH_X86, UC_MODE_32); cpu.mem_map(0, 0x800000)
        self.write(0, objects[1]['payload']); self.write(DATA, data); self.write(CODE, code)
        flat = struct.pack('<HHBBBB', 65535, 0, 0, 0x93, 0xcf, 0)
        self.write(GDT + 8, struct.pack('<HHBBBB', 65535, FS & 65535, FS >> 16 & 255, 0x93, 0x40, FS >> 24) + flat + flat[:5] + b'\x9b' + flat[6:])
        cpu.reg_write(GDTR, (0, GDT, 31, 0))
        for segment in (DS, ES, SS): cpu.reg_write(segment, 0x10)
        cpu.reg_write(CS, 0x18); cpu.reg_write(FSR, 8)
        # The services of the scripts: mov dword ptr fs:[slot], procedure (2480 and the code after it).
        services = {struct.unpack('<H', m[1])[0]: struct.unpack('<I', m[2])[0] for m in re.finditer(rb'\x64\x67\xc7\x06(..)(....)', code, re.S)}
        if services.get(0xdd) != CODE + 0x90e9 or services.get(0xe1) != CODE + 0x8227: raise ValueError('The table of the services was not found')
        for slot, procedure in services.items(): self.store(FS + slot, procedure)
        self._byte_813e = bytes(code[0x813e:0x813f])
        self.write(CODE + 0x813e, b'\xc3')   # the fog; 9727 (G91) and CFAC (a felled tree, a crater) run natively
        self.write(EFFECTS, b'\xff' * EFFECTS_SIZE); self.store(0x6b2, EFFECTS); self.store(0x19e0, EFFECTS); self.write(0x1c4e, b'\x01')
        for entry in (0xa7ea, 0xa802): self.write(CODE + entry, b'\x90\x90')   # A758 puts the new object at the end of the chain: the slack between the records and the length of the chain are of this tool
        self.write(DATA + 0x9091, b'\0')   # no sound
        self.store(0x6aa, POOL); self.store(0x6b6, ROUTES); count = len(dump['hostile']); self.write(0x6c6, bytes([count, 6, count])); self.write(FS + 0x142, bytes([count])); self.store(FS + 8, POOL); self.store(FS, dump['height'] << 5); self.store(FS + 4, dump['width'] << 5); self.write(ROUTES, bytes.fromhex(dump['routes'])[:0x2000 * count])
        self.write(0x18ce, struct.pack('<8I', *(PLANES + 4 * width * height * k for k in range(3)), 0, width, height, width * 32, height * 32))
        properties = bytes.fromhex(dump['properties']); self.store(0x18ee, MAP); self.store(0x18fe, SEG); self.store(0x1902, len(properties) // 8)
        self.write(MAP, struct.pack(f'<{width * height}I', *dump['cells'])); self.write(SEG, properties)
        for army, name in enumerate(dump['armies']):   # +0 of a record is the place of its file in the list of the scenario, not the number of the file
            at = ARMIES + army * 0x20000; raw_dat = (game / name).read_bytes(); templates_bytes = struct.unpack_from('<H', raw_dat, 0)[0]
            self.write(at, raw_dat[2:]); self.write(at + 0x8000, (game / name).with_suffix('.WRK').read_bytes())
            table = 0x6ca + 0x56 * army; self.store(table + 4, at); self.store(table + 9, at + 0x8000); self.store(table + 0xd, at + templates_bytes); self.store(table + 0x51, at); self.write(table + 0x55, bytes([templates_bytes // 0xab]))
        units = [dict(u, record=bytes.fromhex(u['record'])) for u in dump['units']]
        self.units = units = sorted(units, key=lambda u: (u['record'][3], u['pool'] if u['pool'] >= 0 else 1 << 30))
        self.places = {u['pool']: u['id'] for u in units if u['pool'] >= 0}; self.of = {u['id']: u for u in units}
        self.at = {u['id']: STRIDE * (k + 1 + ROOM * u['record'][3]) for k, u in enumerate(units)}; owners = {}
        for u in units:
            r = bytearray(u['record'].ljust(STRIDE, b'\0')); target = struct.unpack_from('<I', r, 0x1c)[0] if len(u['record']) >= 0x20 else 0
            struct.pack_into('<I', r, 0x10, STRIDE)
            if target: struct.pack_into('<I', r, 0x1c, self.at.get(target, 0))
            job = struct.unpack_from('<I', r, 0x32)[0]   # 86B6 keeps the mine of an ore worker in +32 (a feller has the cell of his tree there)
            if not u['structure'] and job in self.at: struct.pack_into('<I', r, 0x32, self.at[job])
            self.write(POOL + self.at[u['id']], bytes(r)); owners.setdefault(r[3], []).append(self.at[u['id']])
        for slot, record in dump.get('effects', {}).items():   # what flies and burns (a dump of 25.12 or older has none)
            r, place = self.referred(bytearray.fromhex(record)), EFFECTS + 0x22 * int(slot)
            self.write(place, bytes(r)); self.store(0x19e0, max(self.r32(0x19e0), place + 0x22))
        self.store(0x6ba, BLOCKS)
        for k, block in enumerate(dump.get('blocks', [])): self.write(BLOCKS + 0x1a35 * k, bytes.fromhex(block)[:0x1a35])
        for k, tree in enumerate(dump.get('trees', [])):
            assert len(tree) <= 2 * TREE_SIZE, f'the tree of the owner {k} is too long'
            self.write(TREES + TREE_SIZE * k, bytes.fromhex(tree) or b'\xff\xff')
            for army in range(len(dump['armies'])): self.store(0x6df + 0x56 * army + 4 * k, TREES + TREE_SIZE * k)
        for k in range(count):
            part = 0x97a + 0xf5 * k; own = owners.get(k); self.write(part, bytes.fromhex(dump['participants'][k])[:0xf5]); self.store(part + 0x12, dump['hostile'][k])
            if own: self.store(part + 5, POOL + own[0]);   # A7B1 takes +05 as an address (+09 and +0E are offsets from [6AA])
            if own: self.store(part + 9, own[-1] + STRIDE); self.store(part + 0xe, own[0])
        # What stands on the planes without a record in the dump is a building nobody can move.
        other = STRIDE * (len(units) + 1 + ROOM * count); self.write(POOL + other, next(u['record'] for u in units if u['structure']))
        self.write(PLANES, struct.pack(f'<{len(dump["planes"])}I', *(self.at.get(v, other) if v else 0 for v in dump['planes'])))
        cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(), begin=STOP, end=STOP)
        def voice(uc, *_):   # A45B..A463: the voice asks for the low byte of ESI - [1C49]; the records stand elsewhere here, so the place is that of the dump
            u = self.of[self.turn]; uc.reg_write(AX, ((u['pool'] if u['pool'] >= 0 else u['id']) - u['record'][0xe] * 0xab) & 0xffffffff)
        cpu.hook_add(UC_HOOK_CODE, voice, begin=CODE + 0xa463, end=CODE + 0xa463)
        self.parted = []; self.made = []; self.late = []; self.unknown = []; self.stores = None; self.pool = None; self.gone = set(); self.turn = 0   # 98CC and 98DB take the object of this turn out of the pool: here it only gets no more turns
        for entry in (0x98cc, 0x98db): self.write(CODE + entry, b'\xc3'); cpu.hook_add(UC_HOOK_CODE, lambda *_: self.gone.add(self.turn), begin=CODE + entry, end=CODE + entry)
        self.script = lambda u: struct.unpack('<I', self.read(ARMIES + u['record'][0] * 0x20000 + u['record'][0xe] * 0xab + 0x3b, 4))[0]; self.draws = {}
        name = lambda u: (dump['armies'][u['record'][0]], u['record'][0xe])
        self.ends = {k: own[-1] + STRIDE for k, own in owners.items() if k < count}
        falling = {t[0] for t in (dump.get('frames') or [{}])[0].get('turns', [])}   # the dead that still fall (95D3) have their turns too
        self.moving = [u for u in units if (u['alive'] or u['id'] in falling) and name(u) not in SKIPPED and (not u['structure'] or (dump['armies'][u['record'][0]], u['record'][0xe]) in BUILDINGS)]

    def write(self, at, data): self.cpu.mem_write(at, bytes(data))
    def store(self, at, value): self.write(at, struct.pack('<I', value & 0xffffffff))
    def read(self, at, count): return bytes(self.cpu.mem_read(at, count))
    def r32(self, at): return struct.unpack('<I', self.read(at, 4))[0]
    def record(self, one): return self.read(POOL + self.at[one], 0x36)

    def adopt(self, records, places):
        """What A758 has put behind the end of a chain (+9 of the participant) in this turn: it gets the number the port gave the same object (army, template, owner and place) and its turn in the pass.
        A758 takes the first place of the chain that is long enough; the port keeps the real lengths, so its place (PLACES of the frame) says whether the object stands before its maker and waits for the next pass."""
        for owner, end in self.ends.items():
            now = struct.unpack('<I', self.read(0x97a + 0xf5 * owner + 9, 4))[0]
            while end < now:
                r = self.read(POOL + end, 0x36); size = struct.unpack_from('<I', r, 0x10)[0]
                one = next((int(i) for i, v in records.items() if int(i) not in self.at and (b := bytes.fromhex(v))[0] == r[0] and b[3:12] == r[3:12] and b[0xe] == r[0xe]), None)
                if one is None: self.unknown.append((owner, r[0xe], r[4:12].hex())); one = -end
                u = {'id': one, 'pool': -1, 'alive': True, 'structure': bool(self.read(ARMIES + r[0] * 0x20000 + r[0xe] * 0xab + 0x40, 1)[0] & 8), 'record': r[:size]}; self.at[one] = end; self.of[one] = u; self.made.append(u)
                end += size; maker = self.of[self.turn]; u['pool'] = places.get(str(one), 1 << 30); self.places[u['pool']] = one
                if maker['record'][3] == owner and u['pool'] < maker['pool']: self.late.append(u)
                else: self.moving.insert(max(k for k, m in enumerate(self.moving) if m['record'][3] <= owner) + 1, u)
            self.ends[owner] = end

    def step(self, counter, turns=(), records=(), places={}, steps=(), run_effects=True):
        """4306..4399 for every object of the pool that has a script here."""
        self.write(0x1c61, b'\x05'); self.write(0x19ea, bytes([counter])); self.write(FS + 0x10, bytes([counter]))
        seeds = {t[0]: bytes(t[1:3]) for t in turns}; self.draws = {}
        for u in self.moving:
            p = POOL + self.at[u['id']]; r = self.read(p, 0x40)
            if u['id'] in self.gone: continue
            self.turn = u['id']
            template = ARMIES + r[0] * 0x20000 + r[0xe] * 0xab; script = ARMIES + r[0] * 0x20000 + 0x8000 + struct.unpack('<I', self.read(template + 0x3b, 4))[0]
            self.store(0x1c49, template); self.write(0x273f, self.read(template + 3, 2)); self.store(0x19c3, script); self.store(STACK, STOP)
            for register, value in ((SP, STACK), (FL, 2), (SI, p), (DI, template), (AX, 0x100)): self.cpu.reg_write(register, value)
            seed = seeds.get(u['id'])
            if seed: self.write(0x19eb, seed)
            try: self.cpu.emu_start(script, STOP, count=3000000)
            except UcError as error: raise RuntimeError(f'{u["id"]:X}: {error} at {self.cpu.reg_read(IP):X}')
            if self.cpu.reg_read(IP) != STOP: raise RuntimeError(f'{u["id"]:X} did not return, at {self.cpu.reg_read(IP):X}')
            if seed: self.draws[u['id']] = tuple((a - b) & 255 for a, b in zip(self.read(0x19eb, 2), seed))
            self.adopt(records, places)
            self.write(p + 0x1a, self.read(p + 0x19, 1))
            target = struct.unpack('<I', self.read(p + 0x1c, 4))[0]   # 4353..436E: a target that is taken off (200h) or whose health is below 0 is forgotten
            if target and target < POOL_SIZE and (struct.unpack('<H', self.read(POOL + target + 0x17, 2))[0] & 0x200 or self.read(POOL + target + 0x19, 1)[0] & 0x80): self.store(p + 0x1c, 0)
            if counter & 7 == 0: self.write(p + 0x17, struct.pack('<H', struct.unpack('<H', self.read(p + 0x17, 2))[0] & 0xfdd8))
        for u in self.late: self.moving.insert(next(k for k, m in enumerate(self.moving) if m['record'][3] == u['record'][3] and m['pool'] > u['pool']), u)
        self.late = []
        if run_effects: self.step_effects(steps)

    def hear(self, peoples):
        """What the messages between the peoples (F5CE) and the purchases of the AI change after the pass: the enemies +12 and the contacts +B9 of every participant, the stores +18 of all but the player (his are compared)."""
        for owner, state in enumerate(peoples):
            at = 0x97a + 0xf5 * owner; self.store(at + 0x12, state['hostile']); self.write(at + 0xb9, state['contacts'])
            if owner != self.dump.get('player', 0): self.write(at + 0x18, bytes.fromhex(state['stores']))

    def referred(self, effect, unknown=0):
        """An effect of the port with its references in the places of this tool: the flag over a building (ARMY__02 1Ch), its spark and the fire that eats an object keep the place of the object in the pool in +12 or +18 (the fires of the port its number)."""
        for army, types, o in ((1, (0x1d,), 0x12), (2, (7, 0x1c, 0x1d), 0x12), (0, (0x13, 0x14, 0x15), 0x18)):
            place = struct.unpack_from('<I', effect, o)[0]
            if effect[1] == army and effect[0] in types and place: struct.pack_into('<I', effect, o, self.at.get(place if army == 0 and place in self.of else self.places.get(place, place - OFF_POOL), unknown))
        return effect

    def pool_difference(self, number, effects):
        """The first record of the effect pool that is not the port's: (update, slot, original, port). Not compared: the bytes a script never writes (9727 leaves there what the last effect of the slot had, the port FFh or 0),
        for the smoke (0Bh and 12h of the army 0) and the flags also what grows out of them: the owner +2 and the fractions of the place."""
        own = self.read(EFFECTS, EFFECTS_SIZE // 0x22 * 0x22)
        for slot in range(len(own) // 0x22):
            mine, port = own[0x22 * slot:0x22 * slot + 0x22], bytearray.fromhex(effects.get(str(slot), 'ff' * 0x22))
            if mine[0] == port[0] == 0xff: continue
            port = self.referred(port, 0xffffffff); skip = {b'\x0b\0': (*range(6, 0x12), *range(0x18, 0x20)), b'\x12\0': (2, *range(6, 0x12)), b'\x1c\2': (6, 0xb, 0x10, 0x17), b'\x1d\2': (6, 0xb, 0x10, 0x17)}.get(bytes(port[:2]), ())
            if any(a != b and k not in skip and not (b in (0, 0xff) and k in (2, 6, 0xb, *range(0x10, 0x22))) for k, (a, b) in enumerate(zip(mine, port))): return number, slot, mine.hex(), bytes(port).hex()
        return None

    def step_effects(self, steps=()):
        """G91: run LE:1 96CD twice per object update (one per world step, like 31B8 / 110A9). Every step starts with the random indices and the wind of the port (what runs between them, the AI, the craters and the wind, is not run here)."""
        for k in range(2):
            if k < len(steps): self.write(0x19eb, bytes(v & 255 for v in steps[k][:2])); self.write(WIND, struct.pack('<2iB', *steps[k][2:5]))
            self.store(STACK, STOP)
            self.cpu.reg_write(SP, STACK); self.cpu.reg_write(FL, 2)
            try: self.cpu.emu_start(CODE + 0x96cd, STOP, count=2000000)
            except UcError as error: raise RuntimeError(f'96CD: {error} at {self.cpu.reg_read(IP):X}')
            if self.cpu.reg_read(IP) != STOP: raise RuntimeError(f'96CD did not return, at {self.cpu.reg_read(IP):X}')

    def prepare_ai(self):
        """G134 (--ai only): remap object pool references inside AI blocks [6BA], map real fog [18DA] + 813E, and set [1CAD]/[19ED]."""
        remapped = 0
        for k, block in enumerate(self.dump.get('blocks', [])):
            if not block: continue
            raw = bytearray.fromhex(block)[:0x1a35]
            if not any(raw): continue
            for i in range(20):
                off = 0x1ab + i * 0x15
                if raw[off] in (4, 9):
                    ref = struct.unpack_from('<I', raw, off + 8)[0]
                    if ref: struct.pack_into('<I', raw, off + 8, self.at.get(ref, 0)); remapped += 1
                off2 = 0x4f3 + i * 0x15
                if raw[off2] in (3, 5):
                    ref = struct.unpack_from('<I', raw, off2 + 8)[0]
                    if ref: struct.pack_into('<I', raw, off2 + 8, self.at.get(ref, 0)); remapped += 1
            for i in range(min(raw[0x9df], 50)):
                off = 0x9e0 + i * 0x52
                ref = struct.unpack_from('<I', raw, off + 0x0f)[0]
                if ref: struct.pack_into('<I', raw, off + 0x0f, self.at.get(ref, 0)); remapped += 1
            self.write(BLOCKS + 0x1a35 * k, raw)
        width, height = self.dump['width'], self.dump['height']
        self.store(0x18da, FOG)
        self.write(CODE + 0x813e, self._byte_813e)
        self.cpu.ctl_remove_cache(CODE + 0x813e, CODE + 0x8140)
        if self.dump.get('fog'):
            self.write(FOG, bytes.fromhex(self.dump['fog'])[:width * height])
        else:
            self.write(FOG, b'\xff' * (width * height))
            for u in self.units:
                if not u['alive']: continue
                p = POOL + self.at[u['id']]; r = self.read(p, 0x36)
                template = ARMIES + r[0] * 0x20000 + r[0xe] * 0xab
                self.store(0x1c49, template); self.store(STACK, STOP)
                for reg, val in ((SP, STACK), (FL, 2), (SI, p), (DI, template)): self.cpu.reg_write(reg, val)
                self.cpu.emu_start(CODE + 0x813e, STOP, count=200000)
        self.store(0x1cad, self.dump.get('timer_1cad', 0xffffffff))
        if 'rng3' in self.dump: self.write(0x19ed, bytes([self.dump['rng3'] & 0xff]))
        return remapped

    def step_ai(self, counter, steps=()):
        """G116/G134 (--ai only): interleave 96CD, 11B4E RNG (+10,+10), [19E9] phase, and native LE:1 1E7EA twice per update."""
        has_blocks = any(any(bytes.fromhex(b)) for b in self.dump.get('blocks', []))
        for half in range(2):
            if half < len(steps):
                self.write(0x19eb, bytes(v & 255 for v in steps[half][:2])); self.write(WIND, struct.pack('<2iB', *steps[half][2:5]))
                if len(steps[half]) >= 6: self.write(0x19ed, bytes([steps[half][5] & 255]))
            self.store(STACK, STOP)
            self.cpu.reg_write(SP, STACK); self.cpu.reg_write(FL, 2)
            try: self.cpu.emu_start(CODE + 0x96cd, STOP, count=2000000)
            except UcError as error: raise RuntimeError(f'96CD.{half}: {error} at {self.cpu.reg_read(IP):X}')
            if self.cpu.reg_read(IP) != STOP: raise RuntimeError(f'96CD.{half} did not return, at {self.cpu.reg_read(IP):X}')
            if not has_blocks: continue
            r0, r1 = self.read(0x19eb, 2)
            self.write(0x19eb, bytes([(r0 + 10) & 255, (r1 + 10) & 255]))   # 11B4E craters consume (10, 10) before 1E7EA
            self.write(0x19e9, bytes([(2 * (counter - 1) + half) & 0xff]))   # Skirmish.Tick19E9(half)
            self.store(STACK, STOP)
            self.cpu.reg_write(SP, STACK); self.cpu.reg_write(FL, 2)
            try: self.cpu.emu_start(CODE + 0x1e7ea, STOP, count=2000000)
            except UcError as error: raise RuntimeError(f'1E7EA.{half}: {error} at {self.cpu.reg_read(IP):X}')
            if self.cpu.reg_read(IP) != STOP: raise RuntimeError(f'1E7EA.{half} did not return, at {self.cpu.reg_read(IP):X}')


def compare(world, near=None, more=False, run_ai=False):
    """({id: (update, field, original, port)}: the first difference of every unit, the updates run, the units compared, {reason: how many times the record of the port was taken over}).

    Two things come from outside the pass and are taken over from the port, not counted as differences: the random turn of a resting unit (the stream of the run stands elsewhere) and an order (the bit 40h of +14, written by the AI)."""
    if run_ai: world.prepare_ai()
    first = {}; done = 0; seen = set(); taken = {'random turn': 0, 'order': 0}; orders = {}; units = [u for u in world.moving]
    if near: units = [u for u in units if all(abs((struct.unpack_from('<I', u['record'], o)[0] >> 5) - c) <= near[2] for o, c in ((4, near[0]), (8, near[1])))]
    for number, frame in enumerate(world.dump['frames']):
        turns = frame.get('turns', []); drawn = {a[0]: tuple((n - o) & 255 for n, o in zip(b[1:], a[1:])) for a, b in zip(turns, turns[1:])}
        known = len(world.made)
        try:
            world.step(frame['counter'], turns, frame['records'], frame.get('places', {}), frame.get('steps', ()), run_effects=not run_ai)
            if run_ai: world.step_ai(frame['counter'], frame.get('steps', ()))
        except RuntimeError as error: print('The original stopped at the update', number, error); break
        done += 1; units += world.made[known:]
        if 'stores' in frame and world.stores is None and (own := world.read(0x97a + 0xf5 * world.dump.get('player', 0) + 0x18, 12)) != bytes.fromhex(frame['stores'])[:12]: world.stores = (number, own.hex(), frame['stores'])   # not the free people: they grow outside the pass
        if 'effects' in frame and world.pool is None: world.pool = world.pool_difference(number, frame['effects'])
        world.hear(frame.get('peoples', []))
        for u in units:
            port = frame['records'].get(str(u['id'])); pit = (world.dump['armies'][u['record'][0]], u['record'][0xe]) == PIT
            if pit: seen.add(u['id'])
            if pit and u['id'] not in first:   # when it is gone, its picture and the cells it holds on the three planes
                mine = [] if u['id'] in world.gone else [k for k, v in enumerate(struct.unpack(f'<{len(world.dump["planes"])}I', world.read(PLANES, 4 * len(world.dump['planes'])))) if v == world.at[u['id']]]
                if (port is None) != (u['id'] in world.gone): first[u['id']] = (number, 'the end', u['id'] in world.gone, port is None)
                elif mine != frame['pits'].get(str(u['id']), []): first[u['id']] = (number, 'the cells', mine, frame['pits'].get(str(u['id'])))
                elif port is not None and world.record(u['id'])[1:3] != bytes.fromhex(port)[1:3]: first[u['id']] = (number, 'the picture', world.record(u['id'])[1:3].hex(), port[2:6])
            if port is None or u['id'] in first: continue
            seen.add(u['id']); port = bytes.fromhex(port); own = world.record(u['id']); at = POOL + world.at[u['id']]
            if not run_ai and len(port) >= 0x16 and u['structure'] and (port[0x14] & 0x40 and not own[0x14] & 0x40 or port[0x15] & 0x40 and not own[0x15] & 0x40) and own[4:12] == port[4:12]:
                taken['order'] += 1; orders.setdefault(u['id'], []).append((number, port[0x14:0x16].hex())); new = bytearray(own)
                new[0x14:0x16] = port[0x14:0x16]; new[0x22:min(0x24, len(port))] = port[0x22:0x24]
                world.write(at, new); own = bytes(new)
            if not run_ai and len(port) > 0x2d and not u['structure'] and port[0x14] & 0x40 and not own[0x14] & 0x40 and own[4:12] == port[4:12]:
                taken['order'] += 1; orders.setdefault(u['id'], []).append((number, port[0x14:0x16].hex())); new = bytearray(own); target = struct.unpack_from('<I', port, 0x1c)[0]
                new[0x14:0x16] = port[0x14:0x16]; new[0x22:0x24] = port[0x22:0x24]; struct.pack_into('<I', new, 0x1c, world.at.get(target, 0))
                if len(port) >= 0x34 and struct.unpack_from('<I', port, 0x32)[0] not in world.at: new[0x32:0x34] = port[0x32:0x34]
                world.write(at, new); own = bytes(new)
            if len(port) > 0x2d and not u['structure'] and own[0x25] != port[0x25] and own[0x2d] == port[0x2d] == 0 and own[0x14:0x16] == port[0x14:0x16]:
                taken['random turn'] += 1; world.write(at + 1, port[1:3]); world.write(at + 0x25, port[0x25:0x26]); own = world.record(u['id'])
            if u['id'] in drawn and u['id'] in world.draws and drawn[u['id']] != world.draws[u['id']]: world.parted.append((number, u['id'], world.draws[u['id']], drawn[u['id']]))
            if more and not u['structure'] and len(port) >= 0x35:
                target, mine = (struct.unpack_from('<I', port, o)[0] for o in (0x1c, 0x32)); target = world.at.get(target, 0 if target == 0 else None)
                if target is not None and struct.pack('<I', target) != own[0x1c:0x20]: first[u['id']] = (number, 'the target +1C', own[0x1c:0x20].hex(), struct.pack('<I', target).hex()); continue
                if mine in world.at: port = port[:0x32] + struct.pack('<I', world.at[mine])[:4] + port[0x36:] if len(port) >= 0x36 else port
            for offset, size, name in BUILDING_FIELDS if u['structure'] else FIELDS + (MORE if more else []):
                size = min(size, len(port) - offset, len(u['record']) - offset)
                if size > 0 and own[offset:offset + size] != port[offset:offset + size]: first[u['id']] = (number, name, own[offset:offset + size].hex(), port[offset:offset + size].hex()); break
    return first, done, [u for u in units if u['id'] in seen], taken, orders


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--dump', type=Path, required=True)
    parser.add_argument('--near', help='X,Y,RADIUS: only the units that stand there at the start')
    parser.add_argument('--more', action='store_true', help='compare the rest of the unit records too: +0F, +17, +1C, +22, +30..+34')
    parser.add_argument('--ai', action='store_true', help='G116: run native LE:1 1E7EA twice per object update instead of taking orders from the port')
    args = parser.parse_args()
    world = World(args.game, json.loads(args.dump.read_text()))
    first, done, units, taken, orders = compare(world, tuple(map(int, args.near.split(','))) if args.near else None, args.more, args.ai)
    print(f'{done} updates, {len(units)} units, {len(units) - len(first)} the same all the time; taken over from the port: {taken}')
    for one, (number, name, original, port) in sorted(first.items(), key=lambda p: p[1][0]):
        r = next(u for u in units if u['id'] == one)['record']; print(f'  {one:X} ({world.dump["armies"][r[0]][:8]}, template {r[0xe]}, participant {r[3]}): update {number}, {name}: original {original}, port {port}')
    if world.made or world.unknown: print(f'  made on the way: {[hex(u["id"]) for u in world.made]}, of them unknown to the port: {world.unknown}; the stores of the player: {world.stores or "the same"}')
    if 'effects' in world.dump['frames'][0]: print('  the pool of the effects:', 'the same' if world.pool is None else 'update {}, slot {}:\n    original {}\n    port     {}'.format(*world.pool))
    kinds = {}
    for number, one, original, port in world.parted: kinds.setdefault(next((world.dump['armies'][u['record'][0]][:8], u['record'][0xe]) for u in units if u['id'] == one), []).append((number, one, original, port))
    for kind, cases in sorted(kinds.items()): print(f'  random bytes of {kind[0]}, template {kind[1]}: {len(cases)} turns differ; first: ' + ', '.join(f'{n}: {i:X} original {o} port {q}' for n, i, o, q in cases[:4]))
    order = [t[0] for t in world.dump['frames'][0].get('turns', [])]; own = [u['id'] for u in world.moving]; both = set(order) & set(own)
    if order: print('  the order of the pass:', 'the same' if [i for i in order if i in both] == [i for i in own if i in both] else 'DIFFERENT', f'({len(both)} objects)')
    for one, given in orders.items():   # an order the port gives again and again is a lead too: the original may not consume it that way
        r = next(u for u in units if u['id'] == one)['record']; print(f'  orders of {one:X} ({world.dump["armies"][r[0]][:8]}, template {r[0xe]}, participant {r[3]}): {len(given)}, ' + ' '.join(f'{n}:{v}' for n, v in given[:8]))
