"""C99. Identify the leader via the actual DAT tables, then run loss checks."""
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class MissionLeader(unittest.TestCase):
    def test_all_templates(self):
        from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EIP
        from verify_campaign_marks import BASE, STOP, machine

        game = Path(os.environ['NORTHWIND_GAME'])
        cpu = machine(game)
        write = cpu.mem_write

        def put(p, n):
            write(p, struct.pack('<I', n))

        def read(p):
            return int.from_bytes(cpu.mem_read(p, 4), 'little')

        templates = []
        for army in range(6):
            dat = (game/f'ARMY__{army:02}.DAT').read_bytes()
            size = int.from_bytes(dat[:2], 'little')
            self.assertEqual(size % 171, 0)
            address = 0x50000 + army*0x2000
            write(address, dat[2:2+size])
            put(0x6ce + 86*army, address)
            templates.extend((army, kind) for kind in range(size//171))
        self.assertEqual(len(templates), 123)
        put(0x6aa, 0x60000)
        write(BASE+0xa320, b'\xc3')
        write(BASE+0xedd5, b'\xc3')

        def run(entry, end=STOP):
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            put(0x80000, STOP)
            cpu.emu_start(BASE+entry, end, count=20000)
            self.assertEqual(cpu.reg_read(UC_X86_REG_EIP), end)

        def load(chain, player=0):
            part = 0x97a + 245*player
            write(0x1972, bytes([player]))
            put(part+9, 64*(len(chain)+1))
            put(part+14, 64)
            for i, (army, kind) in enumerate(chain):
                address = 0x60040 + 64*i
                write(address, bytes(64))
                write(address, bytes([army]))
                write(address+3, bytes([player]))
                write(address+14, bytes([kind]))
                put(address+16, 64)
                write(address+25, b'\x01')
            put(0x1974, 0xdeadbeef)
            write(0x1ec6, b'\0')
            put(0x1cad, 0xffffffff)
            run(0x10b75)
            return read(0x1974)

        matches = [t for t in templates if load([t])]
        self.assertEqual(matches, [(2, 20)])
        hero = matches[0]
        others = [t for t in templates if t != hero]
        for owner in range(7):
            for chain in ([], others, [hero], others+[hero], [hero]+others+[hero]):
                selected = load(chain, owner)
                expected = 0x60040+64*chain.index(hero) if hero in chain else 0
                self.assertEqual(selected, expected)
                if selected:
                    for index in range(len(chain)):
                        if 0x60040 + 64*index != selected:
                            write(0x60040 + 64*index + 25, b'\0')
                    run(0x10b75)
                    self.assertEqual(read(0x1974), selected)
                for inventory in range(36):
                    write(0x97a+owner*245+0xcd, bytes([inventory])*20)
                    run(0x44c0, BASE+0x4543)
                    self.assertEqual(cpu.mem_read(0x1ec6, 1)[0], 0 if expected else 2)
                    write(0x1ec6, b'\0')
                if selected:
                    write(selected+25, b'\0')
                    run(0x44c0, BASE+0x4543)
                    self.assertEqual(read(0x1974), 0)
                    self.assertEqual(cpu.mem_read(0x1ec6, 1)[0], 0)
                    run(0x44c0, BASE+0x4543)
                    self.assertEqual(cpu.mem_read(0x1ec6, 1)[0], 2)
