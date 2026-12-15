import hashlib
import json
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from campaign_missions import scenario
from game_strings import episode_bytes


class CampaignMissions(unittest.TestCase):
    def test_grid_and_sources(self):
        data = ROOT/'data'
        saved = json.loads((data/'campaign_missions.json').read_bytes())
        epi = episode_bytes(json.loads((data/'original_episodes.json').read_bytes())['episodes']['GAME.EPI'])
        self.assertEqual(hashlib.sha256(epi).hexdigest(), saved['sha256']['GAME.EPI'])
        cells = saved['episode']['cells']
        self.assertEqual(len(cells), 12)
        self.assertEqual([c['id'] for c in cells], list(epi[358:370]))
        self.assertEqual(len(saved['scenarios']), 10)
        for cell in cells:
            self.assertEqual(cell['offset'], 358+4*cell['y']+cell['x'])
            self.assertEqual(cell['scenario'], f"SCENA_{cell['id']:02}.SCN")
        for name, mission in saved['scenarios'].items():
            raw = (ROOT/'assets/imported/campaign/scena'/name).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), saved['sha256'][name])
            self.assertEqual(scenario(raw), mission)
            for i, p in enumerate(mission['participants']):
                self.assertEqual(p['offset'], 20+i*114)
                for key, delta in saved['scn_offsets']['relative']['stocks'].items():
                    self.assertEqual(p['stocks'][key], struct.unpack_from('<I', raw, p['offset']+delta)[0])
        self.assertEqual([s['number'] for s in saved['shared']['ambient']['sounds']], [3,1,0,4,5,2])
