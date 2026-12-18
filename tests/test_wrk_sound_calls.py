"""C80. Execute every WRK sound call from the last EAX load to its return."""
import os
from pathlib import Path
import re
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class WrkSounds(unittest.TestCase):
    def test_sites(self):
        from analyze_executable import analyze
        from verify_occupancy import OccupancyOracle
        from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX,
            UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_ESP, UC_X86_REG_EIP)

        class Sound(OccupancyOracle):
            def guard(self, cpu, address, size, data):
                if address == self.CODE+0x1416b:
                    events.append(tuple(cpu.reg_read(r) for r in
                        (UC_X86_REG_ESI, UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX)))

        game = Path(os.environ['NORTHWIND_GAME'])
        report, code = analyze(game)
        obj = Sound(code, report['fs_assignments'])
        cpu = obj.cpu
        cpu.mem_write(obj.CODE+0x1416b, b'\xc3')
        cpu.mem_write(0x1c49, struct.pack('<I', obj.DAT))
        for army in range(6):
            cpu.mem_write(0x6db+army*86, struct.pack('<I', 0x30000+army*4096))
        rows = re.findall(r'^\| (ARMY__\d\d\.WRK) \| ([0-9A-F]+) \| (A\w+) \| [^|]+ \| ([^|]+?) \|',
                          (ROOT/'docs/sound-events.md').read_text(), re.M)
        self.assertEqual(len(rows), 46)
        for module, site, handler, value in rows:
            raw = (game/module).read_bytes()
            pc = int(site, 16)
            slot = {'A444': 0x129, 'A416': 0x31, 'A47E': 0x35}[handler]
            self.assertEqual(raw[pc:pc+6], b'\x64\x67\xff\x16'+struct.pack('<H', slot))
            army = int(module[6:8])
            cpu.mem_write(obj.WRK, raw)
            dynamic = handler == 'A416' and pc in (0x2d3a, 0x2dd1)
            mask = int.from_bytes(raw[pc-4:pc], 'little') if handler == 'A444' else 0
            if handler == 'A444':
                from sound_events import WRK
                self.assertIn(f'BX={mask:04X}', WRK[army][pc])
            load = pc-10 if mask else pc-6 if dynamic or raw[pc-1] == 0x53 else pc-5
            if not dynamic and raw[load] != 0xb8:
                load = pc-7  # MOV ESI,EDI between the number and CALL
            for i in range(12):
                events = []
                tick = (0, 1, 16)[i%3]
                hp = (60, 59, 61, 128)[i//3]
                rng = 255 if i in (2, 6, 8) else 0
                number = (i%3)*7 if dynamic else int(value)
                record = bytearray(64)
                effect = handler == 'A47E'
                record[int(effect)] = army
                record[25] = hp
                struct.pack_into('<I', record, 7 if effect else 4, 65)
                struct.pack_into('<I', record, 12 if effect else 8, 129)
                cpu.mem_write(obj.POOL, bytes(record))
                cpu.mem_write(obj.DAT+69, bytes([80]))
                cpu.mem_write(obj.DAT+163, struct.pack('<I', number))
                cpu.mem_write(0x19ea, bytes([tick, 255]))
                cpu.mem_write(0x297e+255, bytes([rng]))
                cpu.reg_write(UC_X86_REG_ESI, obj.POOL)
                cpu.reg_write(UC_X86_REG_EDI, obj.POOL if effect else obj.DAT)
                cpu.reg_write(UC_X86_REG_ESP, obj.STACK+0xf00)
                cpu.emu_start(obj.WRK+load, obj.WRK+pc+6, count=100)
                tag = (module, site, i)
                self.assertEqual(cpu.reg_read(UC_X86_REG_EIP), obj.WRK+pc+6, tag)
                draw = handler == 'A444' and 60 <= hp < 128 and not tick & mask
                self.assertEqual(cpu.mem_read(0x19eb, 1)[0], 0 if draw else 255, tag)
                play = effect or (number and (handler == 'A416' or (draw and not rng & (mask >> 8))))
                expected = [(0x30000+army*4096, number, 0x100, 2, 4)] if play else []
                self.assertEqual(events, expected, tag)
