import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class KeyIndex(unittest.TestCase):
    def test_command_references(self):
        keys = json.loads((ROOT/'data/keys.json').read_bytes())
        templates = json.loads((ROOT/'assets/imported/templates.json').read_bytes())['armies']
        expected = {(name, t['template_index'], c['slot']): (c['tooltip_offset'], c['hotkey_scan_code'])
                    for name, army in templates.items() for t in army['templates']
                    for c in t['commands'] if c['present']}
        actual = {}
        for cmd in keys['commands']:
            for template, slot in cmd['uses']:
                key = cmd['source'], template, slot
                self.assertNotIn(key, actual)
                actual[key] = cmd['offset'], cmd['scan']
        self.assertEqual(actual, expected)
        self.assertEqual([t['offset_le3'] for t in keys['tables']], [0xb7be, 0xb866, 0xb76a, 0xb812])
        self.assertEqual([len(t['values']) for t in keys['tables']], [84]*4)
