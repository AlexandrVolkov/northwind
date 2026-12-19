"""C77. Mutation checks for sound diagnostic formatting."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class SoundText(unittest.TestCase):
    def test_workspace(self):
        import sound_text_audit as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        self.assertEqual(audit.check(game), (32, 315, 8))
        original = audit.machine
        for site, before, after, error in [
            (0x12f36, 16, 10, 'Setup labels'),
            (0x13b71, 45, 43, 'Number workspace'),
            (0x13bd1, 33, 34, 'Setup labels'),
            (0x13b14, 255, 254, 'Setup labels'),
            (0x13ac4, 0x18, 0x16, "Combined labels"),
            (0x155af, 0x28, 0x27, "Cleared rows"),
            (0x155c2, 1, 0, "Dirty row"),
        ]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                with self.assertRaisesRegex(ValueError, error):
                    audit.check(game)
