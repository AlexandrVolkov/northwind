"""C101. Real initialization callees, LE fixups and a separate FS descriptor."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'),'needs original GAME directory')
class ScenarioInitialize(unittest.TestCase):
    def test_empty(self):
        import scenario_initialize as audit
        game=Path(os.environ['NORTHWIND_GAME'])
        expected=json.loads((ROOT/'tests/fixtures/scenario-initialize.json').read_text())
        self.assertEqual(audit.generate(game),expected)
        for change in [(0x2480,0xfc,0xfd),(0x2488,0x80,0x81),(0x24b3,0xc3,0xc2),
                (0x24c6,0x10,0x11),(0x24ed,0xff,0xfe),(0xdece,0xf2,0xf3),
                (0x6eb8,0x48,0x47),(0x2643,0x42,0x43)]:
            with self.subTest(site=change[0]):self.assertNotEqual(audit.generate(game,change),expected)
