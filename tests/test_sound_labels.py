"""C85. Check the labels consumed by 13AFA and the string passed to 6C66."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class SoundLabels(unittest.TestCase):
    def test_output_buffer(self):
        from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESP, UC_X86_REG_EIP
        from verify_campaign_marks import BASE, INNER_MZ, read_le_objects, machine
        from game_strings import encode_field

        game = Path(os.environ['NORTHWIND_GAME'])
        cpu = machine(game)
        cpu.mem_write(0, read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload'])
        records = json.loads((ROOT/'data/strings.json').read_bytes())['strings']
        labels = {r['offset']: encode_field(r) for r in records if r['source'] == 'LE:3'}
        for start, pointer in [(0x12f30, 0x6a49), (0x12f45, 0x6a50), (0x12f5a, 0x6a5d), (0x12f6f, 0x6a69)]:
            for number in (0, 5, 0xab, 0x220, 0x7fff, -1, -32768):
                cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                cpu.reg_write(UC_X86_REG_EAX, number & 65535)
                cpu.mem_write(0x6a86, bytes(32))
                cpu.emu_start(BASE+start, BASE+0x13b15, count=1024)
                self.assertEqual(cpu.reg_read(UC_X86_REG_EIP), BASE+0x13b15)
                expected = labels[pointer]+f'{number:X}'.encode()+b'\xff'
                self.assertEqual(cpu.mem_read(0x6a86, len(expected)), expected)
