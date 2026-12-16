"""C77. Read each LE:3 item through 1262F and compare the exported fields."""
import json
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class ItemTable(unittest.TestCase):
    def test_row_addresses_and_export(self):
        from unicorn.x86_const import UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDI, UC_X86_REG_EDX
        from verify_campaign_marks import BASE, INNER_MZ, machine, read_le_objects

        game = Path(os.environ['NORTHWIND_GAME'])
        cpu = machine(game)
        raw = read_le_objects((game / 'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
        cpu.mem_write(0, raw)
        rows = json.loads((ROOT / 'data/original_items.json').read_bytes())['items']
        self.assertEqual(len(rows), 36)
        for code, row in enumerate(rows):
            slot = code % 20
            cpu.mem_write(0x97a + 0xcd + slot, bytes([code]))
            cpu.reg_write(UC_X86_REG_ECX, 0x97a)
            cpu.reg_write(UC_X86_REG_EDX, slot)
            cpu.reg_write(UC_X86_REG_EDI, 0x50000)
            cpu.emu_start(BASE + 0x1262f, BASE + 0x1264f, count=16)
            p = cpu.reg_read(UC_X86_REG_EBX)
            self.assertEqual(p, 0x4191 + code * 25)
            icon, handler, name, kind = struct.unpack_from('<IIIB', raw, p)
            self.assertEqual(cpu.mem_read(0x50015, 2), struct.pack('<H', icon & 65535))
            self.assertEqual(row, dict(code=code, icon=icon, handler=f'{handler:X}', **{
                'name': raw[name:name+40].split(b'\xff')[0].decode('cp866') if name else '',
                'class': kind, 'parameter': raw[p+16], 'static_hex': raw[p+12:p+25].hex()}))
