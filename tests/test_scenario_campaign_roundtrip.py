"""C101. Actual snapshot/writer output is read back through real episode/map services."""
import json,os,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'),'needs original GAME directory')
class ScenarioCampaignRoundTrip(unittest.TestCase):
    def test_roundtrip(self):
        import scenario_campaign_roundtrip as audit
        game=Path(os.environ['NORTHWIND_GAME'])
        expected=json.loads((ROOT/'tests/fixtures/scenario-campaign-roundtrip.json').read_text())
        self.assertEqual(audit.generate(game),expected)
        selected=[expected[1],expected[-2]]
        for change in [(0x10cc4,1,2),(0x10d52,0x4b,0x4f),(0xfae8,0x50,0x4f),
                (0xfbf3,16,15),(0xfc1b,0,1),(0xfcdb,5,4),(0xfdc6,0xec,0xeb),(0xf988,8,9)]:
            with self.subTest(site=change[0]):self.assertNotEqual(audit.generate(game,change,[r['case'] for r in selected]),selected)
