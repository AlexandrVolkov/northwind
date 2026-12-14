"""C59. Boundary, sabotage and coverage checks without the game image."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from verify_le_data import SPANS, check


class LeDataTests(unittest.TestCase):
    def test_boundaries(self):
        code = bytearray(0x11be1)
        for p, data in SPANS.items():
            code[p:p+len(data)] = data
        for p, raw in [(1, 'ebfd'), (16, '68'), (0x1ca, 'c300eb78'), (0x461, 'ba4202000066b8013dcd21'),
                       (0x5a8, 'c30056'), (0x656, 'eb06'), (0x14aa, 'c3'), (0x14d0, '51'),
                       (0x14f4, '2e8a82ab140000'), (0x1546, 'c3'), (0x156c, '51'),
                       (0x1593, '2e8a9247150000'), (0x2472, 'c3'), (0x2480, 'fc'), (0x11bde, 'c30050')]:
            b = bytes.fromhex(raw)
            code[p:p+len(b)] = b
        check(code)
        for p in [*SPANS, 0x1cd, 0x657, 0x462, 0x14f7, 0x1596]:
            with self.subTest(address=hex(p)):
                code[p] ^= 1
                with self.assertRaises(ValueError):
                    check(code)
                code[p] ^= 1

    def test_spans(self):
        records = json.loads((ROOT/'data/reverse_engineering/annotations.json').read_text())['regions']
        spans = {(a['start'], a['end']) for a in records if a['id'].startswith('cx-c59-')
                 and a['module'] == 'LE:1' and a['classification'] == 'data' and a['status'] == 'ported'}
        self.assertEqual(spans, {(p, p+len(data)) for p, data in SPANS.items()})
        self.assertEqual(sum(b-a for a, b in spans), 229)
