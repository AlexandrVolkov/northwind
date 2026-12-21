import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class CaptureCursorTests(unittest.TestCase):
    def test_numeric_cursor_contract(self):
        f = json.loads((ROOT / 'tests/fixtures/capture-cursor.json').read_text())
        self.assertEqual(len(f['cases']), 18)
        self.assertEqual({c['frames_raw'] for c in f['cases']}, {0x2c0023, 0x36002d, 0x11223344})
        for c in f['cases']:
            if c['buttons'] & 1:
                valid = c['target'] and bool(c['kind'] & 0x10) and c['kind'] & 3 != 2
                self.assertEqual(c['frames_raw'], 0x2c0023 if valid else 0x36002d)
                self.assertEqual(c['hotspot_raw'], 0xf000f)
            else:
                self.assertEqual(c['frames_raw'], 0x11223344)
                self.assertEqual(c['hotspot_raw'], 0x55667788)

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_native_and_sabotage(self):
        import verify_capture_cursor as a
        from verify_order_capture import CaptureOracle
        game = Path(os.environ['NORTHWIND_GAME'])
        fixture = json.loads((ROOT / 'tests/fixtures/capture-cursor.json').read_text())
        self.assertEqual(a.generate(game), fixture)
        for change in [(0x52b9, 0x2d, 0x2e), (0x52bb, 0x36, 0x35),
                       (0x52f4, 0x23, 0x24), (0x52f6, 0x2c, 0x2b),
                       (0x52c3, 0x0f, 0x0e), (0x52fe, 0x0f, 0x0e),
                       (0x52e5, 2, 3), (0x52db, 0x10, 8)]:
            with self.subTest(offset=hex(change[0])):
                oracle = CaptureOracle(game, change)
                differences = sum(hashlib.sha256(oracle.execute(c)).hexdigest()[:10] != c['sha256_prefix'] for c in fixture['cases'])
                self.assertGreater(differences, 0)
