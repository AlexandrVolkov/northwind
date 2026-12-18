import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class AllMaps(unittest.TestCase):
    def test_outputs_and_segment_boundaries(self):
        maps = json.loads((ROOT/'tests/fixtures/all-maps.json').read_bytes())
        assets = ROOT/'assets/imported'
        catalog = json.loads((assets/'catalog.json').read_bytes())['scenarios']
        self.assertEqual(len(maps), 12)
        self.assertEqual(len(catalog), 12)
        for scenario in catalog:
            row = maps[str(int(scenario['file'][6:8]))]
            self.assertEqual(row['scenario'], scenario['file'])
            self.assertEqual(row['segment'], scenario['segment_file'])
            self.assertEqual(row['trailer']['offset'], 21+1033*scenario['tile_count'])
            self.assertEqual(row['trailer']['length'], scenario['segment_unknown_tail_bytes'])
            self.assertEqual(row['trailer']['outside_tile_range'], [4092, 4093, 4094])
            expected = set(maps['1']['files'])
            if row['scenario'] != 'SCENA_01.SCN':
                expected -= {'observed_castle.png', 'observed_militia.png'}
            self.assertEqual(set(row['files']), expected)
        for name, digest in maps['1']['files'].items():
            self.assertEqual(hashlib.sha256((assets/name).read_bytes()).hexdigest(), digest)
