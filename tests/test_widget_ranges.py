import json
from pathlib import Path
import unittest


class WidgetRanges(unittest.TestCase):
    def test_exported_ranges(self):
        data = Path(__file__).resolve().parents[1] / 'data'

        def read(path):
            return json.loads((data / path).read_text(encoding='utf8'))

        regions = read('reverse_engineering/annotations.json')['regions']
        ranges = {(r['module'], r['start']): r['end'] for r in regions}
        inventory = read('inventory_widgets.json')
        book = read('manuscript_widgets.json')
        self.assertEqual(inventory['source_sha256'], book['exe'])
        for item in inventory['widgets'].values():
            raw = bytes.fromhex(item['raw_hex'])
            start = item['offset']
            self.assertEqual(ranges['LE:3', start], start + len(raw))
            self.assertEqual(int.from_bytes(raw[12:16], 'little'), item['handler'])
        for key, start, count in [('page', 0x46da, 4), ('controller', 0x475b, 1)]:
            raw = bytes.fromhex(book[key])
            self.assertEqual(int.from_bytes(raw[:4], 'little'), 30 * count)
            self.assertEqual(len(raw), 9 + 30 * count)
            self.assertEqual(ranges['LE:3', start], start + len(raw))

    def test_menu_boundaries(self):
        data = Path(__file__).resolve().parents[1] / 'data'
        menu = json.loads((data / 'original_menu_widgets.json').read_bytes())
        regions = json.loads((data / 'reverse_engineering/annotations.json').read_bytes())['regions']
        ends = {r['start']: r['end'] for r in regions if r['id'].startswith('cx-c77-')}
        pos = menu['first_record_le3']
        for widget in menu['widgets']:
            self.assertEqual(pos, widget['le3'])
            self.assertEqual(ends[pos], pos + widget['length'])
            pos = ends[pos]
        self.assertEqual(pos, menu['terminator_le3'])
        self.assertEqual(ends[pos], pos + 4)
