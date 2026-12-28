from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from peace_world import audit_leg, publish
from peace_world_report import summarize


class PeaceWorldRunnerTests(unittest.TestCase):
    def leg(self, calm=False, meet=1):
        tag = f"map=1 seed=2 profile=0 calm={calm} level=1"
        return (
            f"C155 start {tag} seconds=3 peace=1800 meet={meet}\n"
            f"C155 sample {tag} tick=1 slot=3 relation=0 them=60 player=240\n"
            f"C155 end {tag} ticks=55/55 elapsed={55/(1193182/65536)} outcome= contacts=1 arrivals=0 actions=0\n"
            "C# remake-peace-world: PASS (1 checks)\nexit=0\n"
        )

    def test_clean_leg_and_pair(self):
        leg = self.leg()
        self.assertEqual(audit_leg(leg, 1, 2, 0, False, 3, 1), "PASS")
        with self.assertRaises(ValueError):
            summarize(leg)
        self.assertEqual(len(summarize(leg + self.leg(True))), 2)
        with self.assertRaisesRegex(ValueError, "identities"):
            summarize(
                "C155 identity " + "a" * 64 + "\n" + leg + "C155 identity " + "b" * 64 + "\n" + self.leg(True)
            )
        self.assertEqual(summarize(leg + self.leg(True))[0]["actions"], 0)
        for before, after in (
            ("exit=0", "exit=124"),
            ("seed=2", "seed=3"),
            ("meet=1", "meet=2"),
            ("ticks=55/55", "ticks=54/55"),
            ("PASS", "FAIL"),
        ):
            self.assertNotEqual(audit_leg(leg.replace(before, after), 1, 2, 0, False, 3, 1), "PASS")
        with self.assertRaisesRegex(ValueError, "pair"):
            summarize(leg + self.leg(True, 2))

    def test_retry_keeps_completed_result(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "case.log"
            good = self.leg()
            path.write_text(good)
            attempt = path.with_suffix(".running")
            attempt.write_text("partial\nexit=124\n")
            publish(attempt, path, "TIMEOUT")
            self.assertEqual(path.read_text(), good)
            self.assertEqual(len(list(Path(folder).glob("*.failure-*.log"))), 1)
            attempt.write_text(good)
            publish(attempt, path, "PASS")
            self.assertFalse(attempt.exists())
            self.assertEqual(path.read_text(), good)

    def test_allowed_war_before_peace_deadline_requires_review(self):
        tag = "map=1 seed=2 profile=0 calm=True level=1"
        event = f"C155 attempt {tag} update=27 time=1.5 sender=3 other=0 held=False war=False since=1 them=300 player=100\n"
        log = self.leg(True).replace("C155 end", event + "C155 end")
        self.assertEqual(audit_leg(log, 1, 2, 0, True, 3, 1), "REVIEW")
        for safe in (
            log.replace("held=False", "held=True"),
            log.replace("sender=3 other=0", "sender=0 other=3"),
            log.replace("war=False", "war=True"),
        ):
            self.assertEqual(audit_leg(safe, 1, 2, 0, True, 3, 1), "PASS")

    def test_visit_requires_recorded_entry(self):
        def visit_leg(calm):
            tag = f"map=1 seed=2 profile=0 calm={calm} level=1"
            return (
                self.leg(calm)
                .replace("meet=1", "meet=1 visit=2")
                .replace(
                    f"C155 end {tag}", f"C155 entered {tag} tick=46 time=2.5 unit=50 slot=3\nC155 end {tag}"
                )
                .replace("actions=0", "actions=0 entered=True")
            )

        left, right = visit_leg(False), visit_leg(True)
        self.assertEqual(audit_leg(left, 1, 2, 0, False, 3, 1, 2), "PASS")
        self.assertEqual(summarize(left + right)[0]["entry_times"], [2.5])
        for before, after in (
            ("entered=True", "entered=False"),
            ("time=2.5", "time=1"),
            ("time=2.5", "time=4"),
            ("visit=2", "visit=-1"),
            ("C155 entered", "C155 missing"),
        ):
            with self.assertRaises(ValueError):
                summarize(left.replace(before, after) + right)
        with self.assertRaisesRegex(ValueError, "pair"):
            summarize(left + right.replace("visit=2", "visit=1"))
