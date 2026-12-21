import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import campaign_walk_report as a


class CampaignWalkReportTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(a.FIXTURE.read_text())

    def test_diagnostic_matches_episode_and_document(self):
        self.assertEqual(a.validate(self.data), 30)
        self.assertEqual(a.DOC.read_text(), a.render(self.data))

    def test_incomplete_or_duplicated_border_is_rejected(self):
        bad = copy.deepcopy(self.data)
        bad['rows'].pop()
        with self.assertRaises(ValueError): a.validate(bad)
        bad = copy.deepcopy(self.data)
        bad['rows'][1] = copy.deepcopy(bad['rows'][0])
        with self.assertRaises(ValueError): a.validate(bad)

    def test_test_mode_and_incorrect_hero_expectations_are_rejected(self):
        bad = copy.deepcopy(self.data)
        bad['starts'][0]['ordinary'] = False
        with self.assertRaises(ValueError): a.validate(bad)
        bad = copy.deepcopy(self.data)
        bad['starts'][1]['expectedMap'] = 1
        with self.assertRaises(ValueError): a.validate(bad)
