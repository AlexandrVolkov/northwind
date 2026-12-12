from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from campaign_index import render


class CampaignIndexTests(unittest.TestCase):
    def test_bundled_scenarios(self):
        text = render()
        self.assertEqual(text, (ROOT/'docs/campaign-index.md').read_text(encoding='utf-8'))
        self.assertEqual(text.count('### SCENA_'), 12)
        self.assertEqual(text.count('| SCENA_10.SCN |'), 3)
        self.assertIn('| 3,1 | SCENA_10.SCN | 3,0 | 2,1 | 3,2 | — |', text)
        self.assertIn('| 6 | Дракон |', text)
        self.assertIn('Александр (0, 2), вне сетки', text)
