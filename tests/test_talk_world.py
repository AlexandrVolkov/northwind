import json
from pathlib import Path
import unittest


class TalkWorldTests(unittest.TestCase):
    def setUp(self):
        ref = Path(__file__).parent / "fixtures" / "talk-world.json"
        self.row = json.loads(ref.read_text())["rows"][0]
        self.changes = dict(self.row["diplomacy"])

    def test_contact(self):
        self.assertEqual(self.row["orders"], [[10, "message", 3, 3], [50, "message", 6, 3]])
        for speaker, other in [(0, 3), (3, 0)]:
            self.assertEqual(bytes.fromhex(self.changes[1][speaker][1])[other], 0)
            self.assertEqual(bytes.fromhex(self.changes[10][speaker][1])[other], 1)
            self.assertTrue(
                all(bytes.fromhex(p[speaker][1])[other] == 1 for t, p in self.changes.items() if t >= 10)
            )

    def test_offer_expires(self):
        times = []
        for tick, parties in self.changes.items():
            for index, raw in parties[0][2]:
                msg = bytes.fromhex(raw)
                if msg[0] == 6:
                    self.assertEqual((index, msg[9]), (1, 3))
                    self.assertEqual(int.from_bytes(msg[1:5], "little"), 98)
                    self.assertEqual(int.from_bytes(msg[5:9], "little"), 1122)
                    times.append(tick)
        self.assertEqual(times[0], 50)
        self.assertEqual(next(t for t in self.changes if t > times[-1]), 569)
        self.assertGreaterEqual(self.row["updates"] - 569, 1500)
