"""C77. Load the original in-game panel and follow actual callbacks of E559."""
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class GameMenuTable(unittest.TestCase):
    def test_menu(self):
        from unicorn import UC_HOOK_CODE
        from unicorn.x86_const import UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EIP
        from verify_campaign_marks import BASE, STOP, INNER_MZ, machine, read_le_objects

        game = Path(os.environ['NORTHWIND_GAME'])
        raw = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
        records = [raw[p:p+30] for p in range(0x3e98, 0x4168, 30)]
        for timer in (300, -1):
            cpu = machine(game)
            cpu.mem_write(0, raw)
            # Raw LE:3 contains LE:1 offsets. Relocate indirect calls to the emulated code base.
            cpu.mem_write(0x3e93, struct.pack("<I", BASE + struct.unpack_from("<I", raw, 0x3e93)[0]))
            cpu.mem_write(0x1cad, struct.pack('<i', timer))
            cpu.mem_write(0x50003, b'\x09')
            cpu.reg_write(UC_X86_REG_ESI, 0x50000)
            cpu.mem_write(BASE + 0x14e51, b'\xc3')

            def run(entry):
                cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                cpu.mem_write(0x80000, struct.pack('<I', STOP))
                cpu.emu_start(BASE+entry, STOP, count=10000)
                self.assertEqual(cpu.reg_read(UC_X86_REG_EIP), STOP)

            run(0x11150)
            expected = [r for r in records if timer != -1 or r[2] not in (20, 21, 22)]
            self.assertEqual(cpu.mem_read(0, 2), b'\x2f\x00')
            self.assertEqual(cpu.mem_read(0xdce, 4), struct.pack('<I', 0x7f2 + 30*len(expected)))
            self.assertEqual(cpu.mem_read(0x7f2, 30*len(expected)), b''.join(expected))
            targets = [struct.unpack_from('<I', r, 12)[0] for r in expected]
            for index, target in enumerate(targets):
                cpu.mem_write(0x7f2 + index*30 + 12, struct.pack("<I", BASE + target))
            calls = []
            for pc in set(targets):
                cpu.mem_write(BASE+pc, b'\xc3')
                cpu.hook_add(UC_HOOK_CODE, lambda uc, a, *_: calls.append(a-BASE),
                             begin=BASE+pc, end=BASE+pc)
            run(0xe559)
            self.assertEqual(calls, targets)
