"""C77. DEE4 exact capacity, header size and trailing bytes."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class WidgetBlocks(unittest.TestCase):
    def test_copy(self):
        import widget_block_audit as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        self.assertEqual(audit.check(game), (64, 48))
        original = audit.machine
        for site, old, new, error in [
            (0xdef7, 0x72, 0x76, 'Initializer mismatch at 6AA0, room=120'),
            (0xdf05, 9, 8, 'Block mismatch at 6AA0'),
            (0xdf0f, 3, 0, 'Block mismatch at 6AC2'),
        ]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1), bytes([old]))
                cpu.mem_write(audit.BASE+site, bytes([new]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                with self.assertRaisesRegex(ValueError, error):
                    audit.check(game)
