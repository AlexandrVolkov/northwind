"""C101. FC63 uses the real map loader and one live save/map DOS context."""
import json,os,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'),'needs original GAME directory')
class ScenarioSaveRead(unittest.TestCase):
    def test_readback(self):
        import scenario_save_read as audit
        game=Path(os.environ['NORTHWIND_GAME'])
        expected=json.loads((ROOT/'tests/fixtures/scenario-save-read.json').read_text())
        self.assertEqual(audit.generate(game),expected)
        selected=[expected[1],expected[26]]
        for change in [(0xfcdb,5,4),(0xfd34,9,8),(0xfd60,0x85,0x84),
                (0xfdc6,0xec,0xeb),(0xfde4,0x40,0x48),(0xfe49,16,15),
                (0xfe57,0,1),(0xf988,8,9)]:
            with self.subTest(site=change[0]):self.assertNotEqual(audit.generate(game,change,[r['case'] for r in selected]),selected)
