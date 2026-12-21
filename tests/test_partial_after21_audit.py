import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import partial_after21_audit as a


class PartialAfter21AuditTests(unittest.TestCase):
    def test_live_byte_accounting_and_limitations(self):
        data = a.collect()
        self.assertEqual(data['partial_bytes'], sum(r['partial'] for r in data['totals']))
        for row in data['regions']:
            self.assertGreater(row['end'], row['start'])
            self.assertTrue(row['partial_claims'])
            for key in row['partial_claims']: self.assertTrue(data['limitations'][key]['text'])

    def test_snapshot_and_doc_match(self):
        data = json.loads(a.FIXTURE.read_text())
        self.assertEqual(a.DOC.read_text(), a.render(data))

    def test_stale_coverage_rejected(self):
        coverage = json.loads((ROOT / 'docs/assembly-coverage.json').read_text())
        wrong = copy.deepcopy(coverage); wrong['annotation_sha256'] = '0' * 64
        with self.assertRaises(ValueError): a.collect(coverage=wrong)
