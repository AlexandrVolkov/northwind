import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import map_events_audit as a


class MapEventAuditTests(unittest.TestCase):
    def test_snapshot_document_and_map_coverage(self):
        data = json.loads(a.FIXTURE.read_text())
        self.assertEqual([m['map'] for m in data['maps']], [1,2,3,4,5,6,7,8,9,10,21,22])
        self.assertEqual(a.DOC.read_text(), a.render(data))
        self.assertEqual(sum(m['special_objects'] for m in data['maps']), 275)

    def test_live_accounting_and_separate_exit_loader(self):
        data = a.collect()
        self.assertTrue(data['exit_loader_corrected'])
        for m in data['maps']:
            self.assertEqual(sum(g['count'] for g in m['groups']), len(m['instances']))
            self.assertEqual(m['special_objects'], len(m['instances']))
            self.assertLessEqual(m['special_objects'], m['all_objects'])
            for g in m['groups']:
                self.assertLessEqual(g['loaded'], g['count'])
                self.assertTrue(g['annotation'])
                self.assertTrue(g['implementation'])
        m = next(m for m in data['maps'] if m['map'] == 10)
        exits = [o for o in m['instances'] if o['army'] == 'ARMY__00.DAT' and o['template'] == 24]
        self.assertEqual(len(exits), 2)
        self.assertTrue(all('InitializeRockfalls/Exits' in o['loaders'] for o in exits))

    def test_oracle_sources_are_real_manifest_instances(self):
        data = json.loads(a.FIXTURE.read_text())
        oracle = json.loads((ROOT/'tests/fixtures/map-events-oracle.json').read_text())
        for s in oracle['sources']:
            m = next(m for m in data['maps'] if m['map'] == s['map'])
            matches = [o for o in m['instances'] if o['slot'] == s['slot'] and o['record_index'] == s['object_index']]
            self.assertEqual(len(matches), 1)
            self.assertEqual(matches[0]['record_sha256'], s['record_sha256'])
