"""F0B6 of F09C reached through the real EDD5: the three words of the vassal's block come from the address the loop of EDD5 left in ECX."""
import os
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
CODE, DS, L3, STATS, STACK = 0x100000, 0x200000, 0x300000, 0x400000, 0x500000


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class VassalTribute(unittest.TestCase):
    def reads(self, busy):
        from relocated_image import relocated
        from unicorn import UC_ARCH_X86, UC_HOOK_MEM_READ, UC_MODE_32, Uc
        from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_EIP, UC_X86_REG_ESP
        code, ds, le3 = relocated(Path(os.environ['NORTHWIND_GAME']))
        cpu = Uc(UC_ARCH_X86, UC_MODE_32)
        for base, size in ((0, 0x1000), (CODE, 0x30000), (DS, 0x40000), (L3, 0x20000), (STATS, 0x20000), (STACK, 0x10000)):
            cpu.mem_map(base, size)
        for base, data in ((CODE, code), (DS, ds), (L3, le3)):
            cpu.mem_write(base, bytes(data))
        cpu.mem_write(0, bytes(range(256)))
        cpu.mem_write(DS + 0x6ba, struct.pack('<I', STATS))
        for k in range(8):   # the queue of the lord (participant 0): the first `busy` places are taken by other messages
            cpu.mem_write(DS + 0x9ae + 14 * k, bytes([2 if k < busy else 0xff]) + bytes(8) + b'\x05')
        seen = []
        cpu.hook_add(UC_HOOK_MEM_READ, lambda uc, access, at, size, value, _: seen.append((at, size)), begin=0, end=0xfff)
        cpu.reg_write(UC_X86_REG_ESP, STACK + 0x8000)
        cpu.reg_write(UC_X86_REG_EAX, 0x0301)
        cpu.reg_write(UC_X86_REG_EBX, 0)
        cpu.emu_start(CODE + 0xedd5, CODE + 0xf0d1, count=5000)
        self.assertEqual(cpu.reg_read(UC_X86_REG_EIP), CODE + 0xf0d1)
        words = struct.unpack('<3I', cpu.mem_read(STATS + 3 * 0x1a35 + 0x1a28, 12))
        return seen, words

    def test_the_words_come_from_the_interrupt_vectors(self):
        for busy in range(8):
            seen, words = self.reads(busy)
            left = 8 - busy
            self.assertEqual(seen, [(left + 0x20, 4), (left + 0x18, 4), (left + 0x1c, 4)])
            self.assertEqual(words, tuple(struct.unpack('<I', bytes(range(at, at + 4)))[0] for at, _ in seen))


if __name__ == '__main__':
    unittest.main()
