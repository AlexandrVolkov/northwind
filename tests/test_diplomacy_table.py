"""C77. Shared strings and overlapping records must survive annotation sync."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class DiplomacyTable(unittest.TestCase):
    def test_layout(self):
        source = json.loads((ROOT/'data/diplomacy_windows.json').read_bytes())
        ledger = json.loads((ROOT/'data/reverse_engineering/annotations.json').read_bytes())
        ends = {r['start']: r['end'] for r in ledger['regions']
                if r['module'] == 'LE:3' and r['id'].startswith('cx-c77-dip-')}
        self.assertEqual(len(ends), 145 + 136 + 7)
        self.assertEqual(len(source['types']), 145)
        for i, row in enumerate(source['types']):
            base = 0xefb + 19 * i
            self.assertEqual(ends[base], base + 19)
            variants = row['variants']
            if variants:
                start = pos = variants[0]['offset']
                for v in variants:
                    self.assertEqual(v['offset'], pos)
                    pos += len(v['text'].encode('cp866')) + 1
                self.assertEqual(ends[start-1], pos)
        self.assertEqual(ends[0x3c97], 0x3cb3 + 2)

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_selector(self):
        from diplomacy_table_audit import check
        self.assertEqual(check(Path(os.environ['NORTHWIND_GAME'])), 139 * 256)
