"""C101. Registration, trees, AI search and the real wind RNG in one initialization."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'),'needs original GAME directory')
class ScenarioObjectInitialize(unittest.TestCase):
    def test_objects(self):
        import scenario_object_initialize as audit
        game=Path(os.environ['NORTHWIND_GAME'])
        expected=json.loads((ROOT/'tests/fixtures/scenario-object-initialize.json').read_text())
        self.assertEqual(audit.generate(game),expected)
        for change in [(0xa6d0,0x80,0x40),(0xa6ed,0,1),(0x6897,0xab,0xaa),
                (0x2687,0x88,0x78),(0x2695,8,0),(0x1ecce,0x7e,0x74),
                (0x9e50,0xeb,0xec)]:
            with self.subTest(site=change[0]):self.assertNotEqual(audit.generate(game,change),expected)
