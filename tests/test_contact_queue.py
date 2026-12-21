import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class ContactQueueTests(unittest.TestCase):
    def test_fixture_coverage(self):
        f = json.loads((ROOT / 'tests/fixtures/contact-queue.json').read_text())
        self.assertEqual(len(f['cases']), 384)
        self.assertEqual({r['case']['pattern'] for r in f['cases']}, set(range(8)))
        self.assertEqual({r['case']['clock'] for r in f['cases']}, {0, 1000, 0xffffff00, 0xffffffff})
        self.assertEqual(f['message3_ttl'], 512)
        self.assertTrue(all(len(r['frames']) == 3 for r in f['cases']))

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_native_and_sabotage(self):
        import verify_contact_queue as a
        game = Path(os.environ['NORTHWIND_GAME'])
        f = json.loads((ROOT / 'tests/fixtures/contact-queue.json').read_text())
        self.assertEqual(a.generate(game), f)
        for change in [(0xedda, 0x75, 0x74), (0xedec, 8, 7), (0xeee3, 0x77, 0x73), (0xf261, 1, 2)]:
            with self.subTest(offset=hex(change[0])):
                changed = a.generate(game, change)
                self.assertTrue(any(x['frames'] != y['frames'] for x,y in zip(f['cases'], changed['cases'])))
