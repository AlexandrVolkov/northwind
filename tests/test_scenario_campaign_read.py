"""C101. Native episode preparation feeds the real map loader and state reader."""
import json,os,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'),'needs original GAME directory')
class ScenarioCampaignRead(unittest.TestCase):
    def test_campaign_readback(self):
        import scenario_campaign_read as audit
        game=Path(os.environ['NORTHWIND_GAME'])
        expected=json.loads((ROOT/'tests/fixtures/scenario-campaign-read.json').read_text())
        self.assertEqual(audit.generate(game),expected)
        selected=[expected[1]]
        for change in [(0x3598,2,3),(0x35a2,0xab,0xac),(0x3692,0,1),(0x14cdd,16,15),
                (0xfcdb,5,4),(0xfdc6,0xec,0xeb),(0xfde4,0x40,0x48),(0xfe49,16,15)]:
            with self.subTest(site=change[0]):self.assertNotEqual(audit.generate(game,change,[r['case'] for r in selected]),selected)
