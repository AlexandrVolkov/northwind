"""C77. LE:3 intro line records, observed on the initialization and drawing paths."""
import json
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class IntroTable(unittest.TestCase):
    def test_lines(self):
        from unicorn import UC_HOOK_CODE
        from unicorn.x86_const import (UC_X86_REG_EBP, UC_X86_REG_ECX, UC_X86_REG_EDX,
                                      UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EIP)
        from verify_campaign_marks import BASE, INNER_MZ, machine, read_le_objects

        game = Path(os.environ['NORTHWIND_GAME'])
        cpu = machine(game)
        raw = read_le_objects((game / 'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
        cpu.mem_write(0, raw)
        expected = json.loads((ROOT/'assets/imported/interface/interface.json').read_bytes())['intro_text']
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE + 0x1b129, BASE + 0x1b127, count=1024)
        self.assertEqual(cpu.reg_read(UC_X86_REG_EIP), BASE + 0x1b127)
        self.assertEqual(cpu.reg_read(UC_X86_REG_EBP), 0xd03e)
        rows = []
        addresses = []

        def line(uc, *_):
            p = uc.reg_read(UC_X86_REG_ESI)
            addresses.append((uc.reg_read(UC_X86_REG_EBP), p))
            rows.append(dict(x=uc.reg_read(UC_X86_REG_ECX), y=uc.reg_read(UC_X86_REG_EDX),
                             text=raw[p:raw.index(255, p)].decode('cp866')))

        cpu.hook_add(UC_HOOK_CODE, line, begin=BASE+0x1b258, end=BASE+0x1b258)
        cpu.mem_write(BASE + 0x1b273, b'\xc3')
        cpu.emu_start(BASE + 0x1b14c, BASE + 0x1b18c, count=2048)
        self.assertEqual(cpu.reg_read(UC_X86_REG_EIP), BASE + 0x1b18c)
        self.assertEqual(rows, expected['lines'])
        self.assertEqual(len(rows), 44)
        string = 0xd062
        for i, (address, p) in enumerate(addresses):
            self.assertEqual(address, 0xca0e+36*i)
            self.assertEqual(p, string)
            self.assertEqual(struct.unpack_from('<I', raw, address+16)[0], p)
            string = raw.index(255, p)+1
        self.assertEqual(string, 0xd949)
