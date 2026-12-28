from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from peace_world_report import summarize


class PeaceWorldReportTests(unittest.TestCase):
    def test_pair_and_completeness(self):
        def leg(calm):
            tag = f"map=1 seed=1 profile=0 calm={calm} level=1"
            return (
                f"C155 start {tag} seconds=60 peace=1800\n"
                f"C155 sample {tag} tick=1 slot=3 relation=0 them=300 player=100\n"
                f"C155 relation {tag} tick=546 time=30 slot=3 before=1 after=2 them=300 player=100\n"
                f"C155 end {tag} ticks=1093/1093 elapsed=60.03350451761794 outcome= contacts=1 arrivals=0\n"
            )

        log = leg(False) + leg(True) + "C# remake-peace-world: PASS (2184 checks)\n"
        rows = summarize(log)
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r["complete"] for r in rows))
        self.assertEqual(rows[0]["wars"], [dict(slot=3, time=30, them=300, player=100)])
        measured = summarize(
            log.replace(
                "them=300 player=100\n",
                "them=300 player=100 native=4000 gate=3000 guests=220 player_native=3500\n",
                1,
            )
        )
        self.assertEqual(
            measured[0]["native_samples"],
            [
                dict(
                    slot=3,
                    time=1 / (1193182 / 65536),
                    strength=4000,
                    gate=3000,
                    guests=220,
                    player_strength=3500,
                )
            ],
        )
        for bad in (
            leg(False) + "C# remake-peace-world: PASS (1092 checks)\n",
            log.replace("ticks=1093/1093", "ticks=1092/1093"),
            log.replace("elapsed=60.03350451761794", "elapsed=1"),
            log.replace("PASS", "FAIL"),
            log + "ERROR: broken\n",
        ):
            with self.assertRaises(ValueError):
                summarize(bad)

    def test_attempts_use_policy_strength_and_timer(self):
        def leg(calm):
            tag = f"map=1 seed=1 profile=0 calm={calm} level=1"
            return (
                f"C155 start {tag} seconds=5400 peace=1800\n"
                f"C155 sample {tag} tick=1 slot=3 relation=1 them=200 player=100\n"
                f"C155 attempt {tag} update=1820 time=100 sender=3 other=0 held=True war=False since=1 them=200 player=100\n"
                f"C155 attempt {tag} update=36413 time=2000 sender=3 other=0 held=True war=False since=1 them=120 player=100\n"
                f"C155 end {tag} ticks=98316/98316 elapsed={98316/(1193182/65536)} outcome= contacts=1 arrivals=0\n"
            )

        # Derive the actual number of steps from the PIT rate, not the rounded 18.2 display value.
        import math

        ticks = math.ceil(5400 * (1193182 / 65536))
        log = leg(False) + leg(True) + "C# remake-peace-world: PASS (1 checks)\n"
        log = log.replace("98316/98316", f"{ticks}/{ticks}").replace(
            str(98316 / (1193182 / 65536)), str(ticks / (1193182 / 65536))
        )
        rows = summarize(log)
        self.assertEqual(rows[0]["eligible_attempt"], {"1.0": None, "1.1": None, "1.5": None, "2.0": None})
        self.assertEqual(rows[1]["eligible_attempt"], {"1.0": 2000, "1.1": 2000, "1.5": None, "2.0": None})
        self.assertEqual(rows[1]["premature_allowed_attempts"], [])
        early = summarize(log.replace("held=True", "held=False"))
        self.assertEqual(early[0]["premature_allowed_attempts"], [])
        self.assertEqual([event["time"] for event in early[1]["premature_allowed_attempts"]], [100])
