"""C89. Perturb immediate operands in private Unicorn instances only."""
import importlib
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))

CHANGES = {
    'ambient_classes': (0x14886, 7, 3),
    'ambient_weights': (0x149b1, 14, 13),
    'demo_playback': (0x11623, 6, 5),
    'demo_recording': (0x11512, 3, 2),
    'worker_motion': (0x93c2, 5, 4),
    'object_cycle': (0x42da, 2, 3),
    'worker_cycle': (0x85d8, 5, 4),
    'route_contact': (0x811e, 32, 33),
    'pool_allocator': (0xa83c, 128, 64),
    'population_pool': (0xd42d, 5, 4),
}


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class NativeMutations(unittest.TestCase):
    def test_immediate_operands(self):
        game = Path(os.environ['NORTHWIND_GAME'])
        for name, (site, old, new) in CHANGES.items():
            with self.subTest(name=name):
                mod = importlib.import_module('verify_'+name)
                saved = ROOT/'tests/fixtures'/(name.replace('_', '-')+'.json')
                expected = json.loads(saved.read_bytes())
                self.assertEqual(mod.generate(game), expected)
                create = mod.machine

                def changed(path):
                    cpu = create(path)
                    address = mod.BASE + site
                    self.assertEqual(cpu.mem_read(address, 1)[0], old)
                    cpu.mem_write(address, bytes([new]))
                    return cpu

                with patch.object(mod, 'machine', changed):
                    self.assertNotEqual(mod.generate(game), expected)
