import sys
import unittest
sys.path.insert(0, 'tools')
from campaign_episode import decode


class EpisodeTests(unittest.TestCase):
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
