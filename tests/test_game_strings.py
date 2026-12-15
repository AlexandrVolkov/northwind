import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from game_strings import episode_bytes, field, index, encode_field, terminated
from episode_source import parse_episode


class GameStrings(unittest.TestCase):
    def test_index(self):
        data = ROOT / 'data'
        result = index()
        saved = json.loads((data / 'strings.json').read_bytes())
        subset = [r for r in saved['strings'] if not r['source'].startswith('LE:') or
                  (r['source'] == 'LE:3' and 0xe118 <= r['offset'] <= 0xeb8d)]
        self.assertEqual(result['strings'], subset)
        episodes = json.loads((data / 'original_episodes.json').read_bytes())['episodes']
        for name, episode in episodes.items():
            raw = episode_bytes(episode)
            self.assertEqual(parse_episode(raw)['people'], episode['people'])
            for row in result['strings']:
                if row['source'] == name:
                    pos = row['offset']
                    self.assertEqual(raw[pos:pos+row['length']].decode('cp866'), row['text'])
            with self.assertRaises(ValueError):
                episode_bytes(dict(episode, width=0))

    def test_styles_are_byte_offsets(self):
        self.assertEqual(field(b'~\x00\x80~\xff'), dict(length=5, text='А',
            styles=[dict(offset=0, value=0), dict(offset=3, value=255)]))
        with self.assertRaises(ValueError):
            field(b'~')

    def test_lossless_fields(self):
        rows = json.loads((ROOT / 'data/strings.json').read_bytes())['strings']
        self.assertEqual(len(rows), len({(r['source'], r['offset']) for r in rows}))
        for row in rows:
            self.assertEqual(field(encode_field(row)), {k: row[k] for k in ('length', 'text', 'styles')})
        self.assertEqual(encode_field(field(b'~\xff~\x00\x80')), b'~\xff~\x00\x80')
        with self.assertRaises(ValueError):
            encode_field(dict(length=2, text='', styles=[dict(offset=1, value=1)]))

    def test_terminators_and_styles(self):
        self.assertEqual(list(terminated(b'X~\xffY\xffZ\xff', 0, 7, 255)),
                         [(0, b'X~\xffY'), (5, b'Z')])
        with self.assertRaises(ValueError):
            list(terminated(b'X~\xff', 0, 3, 255))
