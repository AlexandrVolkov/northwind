import hashlib
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0, 'tools')
from campaign_episode import decode


class EpisodeTests(unittest.TestCase):
    def test_all_bundled_episodes_match_catalog(self):
        root = Path(__file__).resolve().parents[1]
        catalog = json.loads((root/'data/original_episodes.json').read_bytes())['episodes']
        self.assertEqual(set(catalog), {'GAME.EPI', 'DEMO.EPI', 'DEMO2.EPI'})
        for name, entry in catalog.items():
            with self.subTest(name=name):
                path = root/'assets/imported/campaign'/(name.lower().replace('.', '_')+'.json')
                episode = json.loads(path.read_bytes())
                raw = bytes.fromhex(episode['raw_hex'])
                self.assertEqual(hashlib.sha256(raw).hexdigest(), entry['source_sha256'])
                self.assertEqual(decode(raw), episode)
                self.assertEqual(episode['maps'], entry['area_ids'])
                self.assertEqual(episode['tail'], entry['preload_ids'])
                self.assertEqual(episode['participants'], [
                    {'name': p['name'], 'place': p['start_area']} for p in entry['people'][:3]])

    def test_layout(self):
        data = bytearray(b'\xff' * 0x180)
        data[0:6] = bytes([4, 3, 1, 2, 5, 7])
        data[6:6 + 4] = bytes([0x8e, 0xab, 0xa5, 0xa3]); data[6 + 0x14:6 + 0x16] = bytes([0, 1])
        data[0x166:0x166 + 12] = bytes(range(1, 13)); del data[0x166 + 12 + 3:]
        result = decode(bytes(data))
        self.assertEqual((result['columns'], result['rows'], result['start'], result['armies']), (4, 3, [1, 2], 5))
        self.assertEqual(result['participants'][0], {'name': 'Олег', 'place': [0, 1]})
        self.assertEqual(result['maps'], [[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12]])
        self.assertEqual(len(result['tail']), 3)


if __name__ == '__main__':
    unittest.main()
