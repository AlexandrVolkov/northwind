"""data/original_wrk_init.json: the random bytes of AH = 0 of the WRK scripts (tools/wrk_init_random.py)."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class WrkInit(unittest.TestCase):
    def test_table(self):
        armies = json.loads((ROOT / 'data/original_wrk_init.json').read_text(encoding='utf-8'))['armies']
        self.assertEqual(armies['ARMY__02.DAT']['random']['10f1'], 1)   # the leader: +2E = 9E41
        self.assertEqual(armies['ARMY__02.DAT']['random']['fe'], 0)     # the castle writes the record only
        self.assertEqual(armies['ARMY__00.DAT']['random']['52'], 0)     # the switch returns at once
        self.assertIn('0', armies['ARMY__00.DAT']['other'])             # the camp branches (OriginalObjectScripts.CampInit)
        self.assertTrue(all(n in (0, 1) for a in armies.values() for n in a['random'].values()))

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_against_wrk(self):
        from wrk_init_random import classify
        armies = json.loads((ROOT / 'data/original_wrk_init.json').read_text(encoding='utf-8'))['armies']
        self.assertEqual(classify(Path(os.environ['NORTHWIND_GAME'])), armies)


if __name__ == '__main__':
    unittest.main()
