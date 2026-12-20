"""C101. Real-file whole-map loading; native calls are never replaced with returns."""
import json,os,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'),'needs original GAME directory')
class ScenarioFullLoad(unittest.TestCase):
    def test_full_load(self):
        import scenario_full_load as audit
        game=Path(os.environ['NORTHWIND_GAME'])
        expected=json.loads((ROOT/'tests/fixtures/scenario-full-load.json').read_text())
        self.assertEqual(audit.generate(game),expected)
        selected=[expected['rows'][1],expected['rows'][26]]
        for change in [(0x2daf,0x72,0x73),(0x2df6,0xc0,0xc9),(0x381a,25,24),
                (0x6897,0xab,0xaa),(0x3bfc,0x35,0x31),(0xdece,0xf2,0xf3),
                (0x2643,0x42,0x43),(0x9e50,0xeb,0xec)]:
            with self.subTest(site=change[0]):
                actual=audit.generate(game,change,[r['case'] for r in selected])
                self.assertNotEqual(actual['rows'],selected)
