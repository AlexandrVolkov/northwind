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

    def test_report_requires_matching_replay(self):
        import sys

        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
        from talk_world_report import summarize

        log = (
            'C147 order 10 [10,"message",3,3] accepted=True\n'
            'C147 order 50 [50,"message",6,3] accepted=True\n'
            "C147 map=1 updates=2100 rng=2100 records=2100\n"
            "C# campaign-hour: PASS (171719 checks)\n"
        )
        report = summarize(self.row, log)
        self.assertIsNone(report["answer"])
        self.assertEqual(report["removed"], 569)
        self.assertEqual(report["after"], 1531)
        self.assertEqual(report["relations"], [1, 1])
        for before, after in (("rng=2100", "rng=2099"), ("PASS", "FAIL"), ("6,3", "6,4"), ("True", "False")):
            with self.assertRaises(ValueError):
                summarize(self.row, log.replace(before, after))

    def assert_sender(self, name, tick, ret, ax, bx, ebp):
        fixture = Path(__file__).parent / "fixtures" / f"talk-world-{name}.json"
        row = json.loads(fixture.read_text())["rows"][0]
        self.assertIn([tick, ret, ax, bx, ebp], row["edd5"])
        queue = dict(row["diplomacy"])[tick][bx & 255][2]
        msg = bytes.fromhex(dict(queue)[1])
        self.assertEqual((msg[0], msg[9]), (ax & 255, ax >> 8))
        self.assertEqual(int.from_bytes(msg[10:], "little"), ebp)

    def test_march_sender(self):
        self.assert_sender("march", 94, 0x23773, 5, 4, 0x1B0)

    def test_irvil_sender(self):
        self.assert_sender("irvil", 32, 0xEE45, 0x152, 0x706, 0xA6F)

    def test_common_enemy_and_followup(self):
        import sys

        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
        from talk_world_report import summarize

        fixture = Path(__file__).parent / "fixtures" / "talk-world-common.json"
        row = json.loads(fixture.read_text())["rows"][0]
        commands = "".join(
            f"C147 order {order[0]} {json.dumps(order)} accepted=True\n" for order in row["orders"]
        )
        log = commands + "C147 map=1 updates=2100 rng=2100 records=2100\nC# campaign-hour: PASS (171991 checks)\n"
        self.assertTrue(summarize(row, log)["common"])
        for bad in (log.replace("order 30", "order 31"), log + "ERROR: mismatch\n"):
            with self.assertRaises(ValueError):
                summarize(row, bad)
        with self.assertRaisesRegex(ValueError, "follow-up"):
            summarize(dict(row, updates=2068), log.replace("2100", "2068"))
        for _, parties in row["diplomacy"]:
            parties[3][0] = "00000000"
        with self.assertRaisesRegex(ValueError, "common enemy"):
            summarize(row, log)
