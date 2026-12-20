"""C101. Native episode loader resolves army slot indices and all source files."""
import json,os,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'),'needs original GAME directory')
class ScenarioEpisodeLoad(unittest.TestCase):
    def test_episode(self):
        import scenario_episode_load as audit
        game=Path(os.environ['NORTHWIND_GAME'])
        expected=json.loads((ROOT/'tests/fixtures/scenario-episode-load.json').read_text())
        self.assertEqual(audit.generate(game),expected)
        selected=[expected['rows'][2],expected['rows'][13]]
        for change in [(0x33b5,2,1),(0x34bb,0x41,0x40),(0x3598,2,3),
                (0x35a2,0xab,0xac),(0x35df,16,15),(0x3692,0,1),(0x14cdd,16,15)]:
            with self.subTest(site=change[0]):self.assertNotEqual(audit.generate(game,change,[r['case'] for r in selected])['rows'],selected)
