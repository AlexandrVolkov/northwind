"""C98. Attack diplomacy, queue slots, deadline and war fields."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class AttackDiplomacy(unittest.TestCase):
    def test_orders(self):
        import json
        import attack_diplomacy as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/attack-diplomacy.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [(0xedec,8,7), (0xee12,10,9), (0xee1a,1,2),
                                    (0xee27,5,4), (0xf00c,117,116), (0xf024,196,195),
                                    (0xf042,2,3), (0xf046,2,3)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu
            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game), expected)

    def test_reactions(self):
        import json
        import attack_diplomacy as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/attack-reactions.json').read_text())
        self.assertEqual(audit.generate(game, True), expected)
        original = audit.machine
        for site, before, after in [(0xef77,117,116), (0xef82,12,10), (0xef9e,0,1),
                                    (0xefb0,1,0), (0xefc4,245,244)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu
            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game, True), expected)
