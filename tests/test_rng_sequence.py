import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SequenceTests(unittest.TestCase):
    def test_c93_indices(self):
        frames = json.loads((ROOT/'tests/fixtures/rng-sequence.json').read_text())
        reference = json.loads((ROOT/'tests/fixtures/world-step-settlement.json').read_text())['frames']
        table = json.loads((ROOT/'data/original_terrain.json').read_text())['random_values']
        self.assertEqual(len(frames), 256)
        counts = [0, 0, 0]
        for calls, frame in zip(frames, reference, strict=True):
            for module, pc, target, index, value in calls:
                self.assertEqual(module, 'LE:1')
                self.assertEqual(target, {0x911f:0x9e41, 0x9192:0x9e55}[pc])
                stream = (target-0x9e41)//20
                self.assertEqual(index, counts[stream] & 255)
                self.assertEqual(value, table[index])
                counts[stream] += 1
            self.assertEqual(bytes(counts[:2]), bytes.fromhex(frame[1])[-2:])
        self.assertEqual(counts, [252,4,0])
