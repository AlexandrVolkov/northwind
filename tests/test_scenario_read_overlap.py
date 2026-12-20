"""C101. Native file read supersedes an earlier instruction write."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'),'needs original GAME directory')
class ScenarioReadOverlap(unittest.TestCase):
    def test_loader(self):
        import scenario_read_overlap as audit
        expected=json.loads((ROOT/'tests/fixtures/scenario-read-overlap.json').read_text())
        self.assertEqual(audit.generate(Path(os.environ['NORTHWIND_GAME'])),expected)
