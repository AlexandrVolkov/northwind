import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from campaign_roles import SCENARIOS, export, export_map, table


class CampaignRolesTests(unittest.TestCase):
    def test_all_maps(self):
        data = json.loads((ROOT/'data/campaign_roles.json').read_bytes())
        self.assertEqual(data, export())
        self.assertEqual(table(data), (ROOT/'docs/campaign-participants.md').read_text(encoding='utf-8'))
        self.assertEqual([m['map'] for m in data['scenarios']], [*range(1, 11), 21, 22])
        for m in data['scenarios']:
            raw = (SCENARIOS/f"SCENA_{m['map']:02}.SCN").read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), m['sha256'])
            count = raw[0]
            self.assertEqual(len(m['participants']), count)
            for i, p in enumerate(m['participants']):
                start = 15 + raw[1] + 114*i
                r = raw[start:start+114]
                self.assertEqual((p['slot'], p['army'], p['character']), (i, r[1], r[19]))
                self.assertEqual(p['dat'], f'ARMY__{raw[15+r[1]]:02}.DAT')
                self.assertEqual(p['war_mask'], int.from_bytes(r[15:19], 'little'))
                self.assertEqual(p['enemies'], [j for j in range(count) if r[15+j//8] & (1 << (j%8))])
                relations = list(r[58:74])
                relations[count-1] = 1
                self.assertEqual(p['relations'], relations)

    def test_invalid_role(self):
        with tempfile.TemporaryDirectory() as directory:
            name = 'SCENA_01.SCN'
            for offset in (1, 19):
                raw = bytearray((SCENARIOS/name).read_bytes())
                raw[20+offset] = 255
                (Path(directory)/name).write_bytes(raw)
                with self.assertRaisesRegex(ValueError, 'army or character'):
                    export_map(1, Path(directory))
