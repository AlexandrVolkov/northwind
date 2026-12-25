#!/usr/bin/env python3
"""Which way a new unit looks: the real A758 with the real scripts (AH = 0, FS:4D = AE3A) of ARMY__01, ARMY__02 and ARMY__03, and its callers A97D..A9D3 (the recruit: DAT[70] of the producer) and 894B..8960
(the crew of a machine: back at it), and the phantom of the discharge (ARMY__03.WRK 2EF3), in Unicorn. The fixture keeps the records."""
import argparse
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE, UcError
from unicorn.x86_const import UC_X86_REG_EAX as AX, UC_X86_REG_EBP as BP, UC_X86_REG_EBX as BX, UC_X86_REG_ECX as CX, UC_X86_REG_EDI as DI, UC_X86_REG_EDX as DX, UC_X86_REG_EFLAGS as FL, UC_X86_REG_EIP as IP, UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP

from compare_soak_with_original import ARMIES, CODE, FS, POOL, STACK, STOP, World

NAMES = ['ARMY__00.DAT', 'ARMY__01.DAT', 'ARMY__02.DAT', 'ARMY__03.DAT', 'ARMY__04.DAT', 'ARMY__05.DAT']
TOP = STACK + 0x800
# The templates whose script has FS:4D in its AH = 0 and which the port creates: the units of both armies and the phantoms.
UNITS = {1: (0, 1, 5, 7, 12, 15, 19), 2: (0, 1, 10, 16, 17, 18, 20, 21, 26, 27), 3: (3, 32)}
PRODUCERS = {1: (2, 3, 6, 14, 18), 2: (2, 3, 15, 22)}


class Facing(World):
    def __init__(self, game, change=None):
        building = bytearray(0x40); building[0], building[3], building[0xe] = 2, 0, 2
        super().__init__(game, {'width': 32, 'height': 32, 'cells': [0] * 1024, 'properties': '00' * 16, 'armies': NAMES, 'participants': ['00' * 0xf5] * 8, 'hostile': [0] * 8, 'planes': [0] * 3072, 'routes': '',
                                'units': [{'id': 1, 'pool': 0, 'alive': True, 'structure': True, 'record': building.hex()}]})
        if change: self.write(CODE + change[0], bytes([change[1]]))
        self.cpu.hook_add(UC_HOOK_CODE, self.free, begin=CODE + 0xac63, end=CODE + 0xac63)

    def free(self, uc, *_):
        """AC63: the place is free (ZF = 1)."""
        sp = uc.reg_read(SP); uc.reg_write(IP, struct.unpack('<I', self.read(sp, 4))[0]); uc.reg_write(SP, sp + 4); uc.reg_write(FL, 0x42)

    def template(self, army, index): return ARMIES + army * 0x20000 + index * 0xab

    def go(self, begin, end, owner=0, **registers):
        """The chain of the owner is empty: the new object gets its first place."""
        part = 0x97a + 0xf5 * owner; self.store(part + 5, POOL + 0x1000); self.store(part + 9, 0x1000); self.store(part + 0xe, 0x1000); self.write(POOL + 0x1000, bytes(0x100)); self.write(0x19eb, b'\0\0\0')
        for name, value in registers.items(): self.cpu.reg_write({'eax': AX, 'ebx': BX, 'ecx': CX, 'edx': DX, 'esi': SI, 'edi': DI, 'ebp': BP, 'esp': SP}[name], value & 0xffffffff)
        self.cpu.reg_write(FL, 2); self.cpu.emu_start(CODE + begin, end, count=100000)
        if self.cpu.reg_read(IP) != end: raise UcError(1)
        return self.read(POOL + 0x1000, 0x34).hex()

    def create(self, army, index, pushed):
        self.store(TOP, STOP); self.store(TOP + 4, pushed)
        return self.go(0xa758, STOP, eax=army, ebx=0x100 | index, ecx=0x130, edx=0x170, esi=0, edi=0, esp=TOP)

    def recruit(self, army, producer, index):
        r = bytearray(0x40); r[0], r[0xe], r[0x22] = army, producer, index; struct.pack_into('<II', r, 4, 0x100, 0x100); self.write(POOL + 0x8000, r)
        return self.go(0xa97d, CODE + 0xa9d3, esi=POOL + 0x8000, ebp=self.template(army, index), ecx=0x55, esp=TOP)

    def crew(self, army, index, layer, direction):
        r = bytearray(0x40); r[0] = 2; self.write(POOL + 0x8000, r)
        return self.go(0x894b, CODE + 0x8960, eax=index | army << 8, ebx=layer | direction << 8, ecx=0x130, edx=0x170, esi=POOL + 0x8000, esp=TOP)

    def discharge(self, direction):
        """ARMY__03.WRK 2EF3..2F03: the phantom of the discharge of a mage (AL = 3, AH = its army, BL the layer and BH the direction of 9064)."""
        r = bytearray(0x40); r[0] = 3; self.write(POOL + 0x8000, r); script = ARMIES + 3 * 0x20000 + 0x8000 - CODE
        return self.go(script + 0x2ef3, CODE + script + 0x2f09, eax=0x303, ebx=1 | direction << 8, ecx=0x130, edx=0x170, esi=POOL + 0x8000, esp=TOP)

    def story(self, index, owner):
        """The scripts of ARMY__01 which make the bewitched warrior (E91, FC4, 1020) push nothing: the walk 4306..434C runs them, and A85B reads its return address. The top of the stack at the call is recorded."""
        r = bytearray(0x40); r[0], r[3], r[0xd], r[0xe], r[0x32] = 1, 0, 1, index, 1; r[0x31] = 20; r[0x19] = 0 if index == 19 else 0xfb; struct.pack_into('<II', r, 4, 0x110, 0x110); self.write(POOL + 0x8000, r)
        self.write(FS + 0x10, b'\1'); tops = []
        def top(uc, *_): tops.append(struct.unpack('<I', self.read(uc.reg_read(SP) + 4, 4))[0] - CODE)
        hook = self.cpu.hook_add(UC_HOOK_CODE, top, begin=CODE + 0xa758, end=CODE + 0xa758)
        try: record = self.go(0x4306, CODE + 0x434c, owner, esi=POOL + 0x8000, eax=0, esp=TOP)
        finally: self.cpu.hook_del(hook)
        return tops, record


def generate(game, change=None):
    o = Facing(game, change)
    created = [{'army': a, 'template': t, 'pushed': p, 'record': o.create(a, t, p)} for a, ts in UNITS.items() for t in ts for p in (0, 1, 2, 3, 4, 5, 6, 7, 0xffffff86, 0x434c)]
    recruits = [{'army': a, 'producer': p, 'template': t, 'record': o.recruit(a, p, t)} for a, ps in PRODUCERS.items() for p in ps for t in UNITS[a]]
    crews = [{'army': a, 'template': 0, 'layer': n, 'direction': d, 'record': o.crew(a, 0, n, d)} for a in (1, 2) for n in (1, 2) for d in range(8)]
    stories = []
    for index, owner in ((19, 0), (20, 4), (21, 4)):
        tops, record = o.story(index, owner); stories.append({'template': index, 'owner': owner, 'tops': tops, 'record': record})
    return {'created': created, 'recruits': recruits, 'crews': crews, 'discharges': [{'direction': d, 'record': o.discharge(d)} for d in range(8)], 'stories': stories}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=0) + '\n', encoding='utf-8')
