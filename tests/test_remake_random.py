from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from campaign_random import audit


class RemakeRandomTests(unittest.TestCase):
    def test_separate_horizon_and_orders(self):
        orders = ";".join(f"{t}:tribute {t == 0}" for t in range(0, 20000, 25))
        log = (
            "C150 start map=7 seed=2 ticks=20000\n"
            "C150 replay map=7 seed=2 ticks=20000 events=1234\n"
            f"C150 end map=7 seed=2 tick=20000 compared=2000 outcome= orders={orders}\n"
            "C# remake-random: PASS (1 checks)\nexit=0\n"
        )
        status, calls = audit(log, 7, 2, 20000, True)
        self.assertEqual(status, "PASS")
        self.assertEqual(calls, {"tribute/accepted": 1, "tribute/rejected": 799})
        self.assertEqual(audit(log, 7, 2, 20000)[0], "REVIEW")
        for error in ("ERROR: mismatch", "CHECK FAILED: refund"):
            self.assertEqual(audit(log + error + "\nexit=0\n", 7, 2, 20000, True)[0], "REVIEW")
        for old, new in [
            ("compared=2000", "compared=1000"),
            ("25:tribute", "26:tribute"),
            ("remake-random", "campaign-random"),
            ("events=1234", "events=0"),
            ("seed=2", "seed=3"),
        ]:
            self.assertEqual(audit(log.replace(old, new), 7, 2, 20000, True)[0], "REVIEW")
