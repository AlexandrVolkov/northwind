import json
import hashlib
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from hostile_world_report import summarize
from native_run import read_log


def leg(hostile, seconds=10, premature=False):
    rate = 18.2065
    total = math.ceil(rate * seconds)
    tag = dict(map=1, seed=1, profile=0, hostile=hostile, meet=-1, seconds=seconds)
    events = []

    def event(kind, tick, data):
        events.append(dict(kind=kind, **tag, tick=tick, time=tick / rate, data=data))

    event("start", 0, dict(rate=rate, map_level=1, top_ai=True, long_peace=True, peace=1800, slots=[3]))
    event("relation", 1, dict(slot=3, relation=1, since=1 / rate, deadline=1800 + 1 / rate))
    if premature:
        event("attempt", 2, dict(sender=3, other=0, held=False, at_war=False, since=1 / rate))
    event("sample", total, dict(slot=3, kind=1))
    event("end", total, dict(total=total, ticks=total, actions=0, outcome=""))
    return (
        "\n".join("C160 " + json.dumps(e) for e in events)
        + "\nC# remake-hostile-world: PASS (1 checks)\nexit=0\n"
    )


class HostileReportTests(unittest.TestCase):
    def test_real_natural_contact_leg_did_not_start_the_peace_clock(self):
        folder = Path(__file__).resolve().parent / "fixtures/hostile-world"
        proof = json.loads((folder / "first-natural.inputs.json").read_text())
        name, digest = next(iter(proof["logs"].items()))
        log = read_log(folder / name)
        self.assertEqual(hashlib.sha256(log.encode()).hexdigest(), digest)
        row = summarize(log, require_pairs=False)[0]
        self.assertTrue(row["complete"])
        self.assertEqual(row["ticks"], 98316)
        self.assertEqual(row["outcome"], "")
        self.assertEqual(
            row["findings"],
            [{"kind": "peace-clock-not-started", "slot": slot} for slot in (3, 4)],
        )
        for country in row["countries"]:
            self.assertIsNone(country["first_contact"])
            self.assertIsNone(country["first_war"])

    def test_real_first_pair_keeps_native_war_and_wave_evidence(self):
        folder = Path(__file__).resolve().parent / "fixtures/hostile-world"
        proof = json.loads((folder / "first-controlled.inputs.json").read_text())
        logs = []
        for name, digest in proof["logs"].items():
            log = read_log(folder / name)
            self.assertEqual(hashlib.sha256(log.encode()).hexdigest(), digest)
            logs.append(log)
        rows = summarize("\n".join(logs))
        for row, expected_war in zip(rows, (2877.1592563105996, 1920.9622936869737)):
            ilya = next(c for c in row["countries"] if c["slot"] == 3)
            self.assertEqual(ilya["first_war"], expected_war)
            self.assertGreaterEqual(ilya["first_war"], ilya["first_deadline"])
            self.assertEqual(ilya["first_player_wave_size"], 56)
            self.assertEqual(row["findings"], [])
            self.assertIn("предводитель погиб", row["outcome"])

    def test_complete_pair_and_gameplay_finding_are_separate(self):
        rows = summarize(leg(False, 2000) + leg(True, 2000))
        self.assertTrue(all(r["complete"] for r in rows))
        self.assertEqual(rows[0]["findings"], [])
        self.assertEqual(rows[1]["findings"], [{"kind": "war-not-observed-by-end", "slot": 3}])
        self.assertIsNone(rows[1]["countries"][0]["first_war"])

    def test_early_allowed_war_is_retained_as_a_finding(self):
        row = summarize(leg(True, premature=True), require_pairs=False)[0]
        self.assertEqual(row["findings"][0]["kind"], "premature-allowed-attempt")

    def test_unknown_neighbour_keeps_the_missing_clock_visible(self):
        for seconds in (10, 5400):
            lines = leg(True, seconds).splitlines()
            event = json.loads(lines[1][5:])
            event["data"].update(relation=0, since=0, deadline=0)
            lines[1] = "C160 " + json.dumps(event)
            row = summarize("\n".join(lines) + "\n", require_pairs=False)[0]
            expected = [{"kind": "peace-clock-not-started", "slot": 3}] if seconds == 5400 else []
            self.assertEqual(row["findings"], expected)
            self.assertIsNone(row["countries"][0]["first_deadline"])

    def test_actual_early_war_is_detected_without_a_filter_callback(self):
        lines = leg(True).splitlines()
        relation = json.loads(lines[1][5:])
        relation.update(tick=2, time=2 / 18.2065)
        relation["data"] = dict(slot=3, relation=2, since=0, deadline=0)
        lines.insert(2, "C160 " + json.dumps(relation))
        row = summarize("\n".join(lines) + "\n", require_pairs=False)[0]
        self.assertEqual(row["findings"][0]["kind"], "war-before-observed-deadline")

    def test_unpaired_duplicate_and_failed_process_are_rejected(self):
        for log in (leg(True), leg(True) + leg(True), leg(False) + leg(True).replace("exit=0", "exit=1")):
            with self.subTest(log=log[-50:]), self.assertRaises(ValueError):
                summarize(log)

    def test_clock_and_policy_corruption_are_rejected(self):
        bad_logs = [
            leg(True).replace('"top_ai": true', '"top_ai": false'),
            leg(True).replace('"peace": 1800', '"peace": 1'),
            leg(True).replace('"rate": 18.2065', '"rate": 10'),
            leg(True).replace('"ticks": 183', '"ticks": 182'),
        ]
        for log in bad_logs:
            with self.subTest(log=log[-80:]), self.assertRaises(ValueError):
                summarize(log, require_pairs=False)


if __name__ == "__main__":
    unittest.main()
