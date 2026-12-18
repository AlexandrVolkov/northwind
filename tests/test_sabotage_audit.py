"""The generated audit must account for every verifier in the current checkout."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
import sabotage_audit as audit


class SabotageAudit(unittest.TestCase):
    def test_inventory(self):
        rows = list(audit.inventory())
        self.assertEqual({row[0] for row in rows}, set((ROOT/'tools').glob('verify_*.py')))
        self.assertEqual([p.name for p, _, state in rows if state == 'открыто'], [])
        self.assertEqual(audit.render()+'\n', (ROOT/'docs/sabotage-audit.md').read_text())
