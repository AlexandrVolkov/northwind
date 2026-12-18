"""C94. Check persistent damage and the mode-9 terrain gate."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


class SpriteRefresh(unittest.TestCase):
    @unittest.skipUnless(os.getenv('NORTHWIND_GAME'), 'Requires NORWIND.EXE')
    def test_mode_gate(self):
        import make_refresh_oracle as oracle
        game = Path(os.environ['NORTHWIND_GAME'])
        rows = json.loads((ROOT/'tests/fixtures/sprite-refresh.json').read_bytes())
        self.assertEqual(oracle.generate(game), rows)
        machine = oracle.machine

        def wrong_mode(path):
            cpu = machine(path)
            address = oracle.BASE + 0x3914
            self.assertEqual(cpu.mem_read(address, 1), bytes([9]))
            cpu.mem_write(address, bytes([8]))
            return cpu

        with patch.object(oracle, 'machine', wrong_mode):
            altered = oracle.generate(game)
        self.assertEqual(rows[:7], altered[:7])
        # At tick 33 the previous frame contained no unit to erase.
        for field in (3, 4):
            affected = [i for i, row in enumerate(rows) if row[field] != altered[i][field]]
            self.assertEqual(affected, [7, 20, 46, 59])

    @unittest.skipUnless(os.getenv('NORTHWIND_GAME'), 'Requires all SPR files')
    def test_sprite_offsets(self):
        import make_sprite_offsets as oracle
        from verify_campaign_marks import BASE
        game = Path(os.environ['NORTHWIND_GAME'])
        rows = json.loads((ROOT/'tests/fixtures/sprite-offsets.json').read_bytes())
        self.assertEqual(oracle.generate(game), rows)
        machine = oracle.machine

        def short_offsets(path):
            cpu = machine(path)
            address = BASE + 0x1e14c
            self.assertEqual(cpu.mem_read(address, 1), bytes([255]))
            cpu.mem_write(address, bytes([0]))
            return cpu

        with patch.object(oracle, 'machine', short_offsets):
            altered = oracle.generate(game)
        self.assertEqual([key for key in rows if rows[key] == altered[key]], ['ARMY__05.SPR'])

    @unittest.skipUnless(os.getenv('NORTHWIND_GAME'), 'Requires NORWIND.EXE')
    def test_palette_lookup(self):
        import make_sprite_literals as oracle
        from verify_campaign_marks import BASE
        game = Path(os.environ['NORTHWIND_GAME'])
        rows = json.loads((ROOT/'tests/fixtures/sprite-literals.json').read_bytes())
        self.assertEqual(oracle.generate(game), rows)
        machine = oracle.machine

        def skip_lookup(path):
            cpu = machine(path)
            address = BASE + 0x1e243
            self.assertEqual(cpu.mem_read(address, 3), bytes.fromhex('8a0403'))
            cpu.mem_write(address, bytes.fromhex('909090'))
            return cpu

        with patch.object(oracle, 'machine', skip_lookup):
            with self.assertRaises(ValueError) as failure:
                oracle.generate(game)
        self.assertEqual(failure.exception.args, ((0x1e153, 90, 0, 0),))

    @unittest.skipUnless(os.getenv('NORTHWIND_GAME'), 'Requires NORWIND.EXE')
    def test_sorted_capacity(self):
        import make_sprite_oracle as oracle
        game = Path(os.environ['NORTHWIND_GAME'])
        rows = json.loads((ROOT/'tests/fixtures/sprite-dense.json').read_bytes())
        self.assertEqual(oracle.generate(game, dense=True), rows)
        machine = oracle.machine

        def smaller_list(path):
            cpu = machine(path)
            address = oracle.BASE + 0x1d1d8
            self.assertEqual(cpu.mem_read(address, 4), bytes.fromhex('fa010000'))
            cpu.mem_write(address, bytes.fromhex('f9010000'))
            return cpu

        with patch.object(oracle, 'machine', smaller_list):
            altered = oracle.generate(game, dense=True)
        self.assertEqual(rows[0], altered[0])
        for original, changed in zip(rows[1:], altered[1:], strict=True):
            self.assertEqual((original[1], changed[1]), (506, 505))
            self.assertNotEqual(original[2], changed[2])
            self.assertNotEqual(original[3], changed[3])
