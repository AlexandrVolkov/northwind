"""Verify C77 data boundaries independently of the generated coverage report."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class ScrollDispatch(unittest.TestCase):
    def test_boundaries(self):
        data = json.loads((ROOT / 'data/original_victory_scroll.json').read_bytes())
        regions = json.loads((ROOT / 'data/reverse_engineering/annotations.json').read_bytes())
        spans = {r['start']: r['end'] for r in regions['regions']
                 if r['module'] == 'LE:3' and r['id'].startswith('cx-c77-victory-')}
        self.assertEqual(len(spans), 54)
        for row in data['records']:
            self.assertEqual(spans[row['le3']], row['le3'] + 36)
            start = row['text_le3']
            self.assertEqual(spans[start], start + len(row['text'].encode('cp866')) + 1)
        self.assertEqual(spans[data['terminator_le3']], 0xe118)

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_dispatch(self):
        import victory_scroll_audit as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        audit.check(game)
        machine = audit.machine

        def faster(path):
            cpu = machine(path)
            address = audit.BASE + 0x1d0a9
            self.assertEqual(cpu.mem_read(address, 1), b'\x05')
            cpu.mem_write(address, b'\x04')
            return cpu

        with patch.object(audit, 'machine', faster):
            with self.assertRaisesRegex(ValueError, '^Unexpected position at tick 4$'):
                audit.check(game)
