from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from campaign_random import passed


class CampaignRandomTests(unittest.TestCase):
    def test_reject_incomplete_runs(self):
        log = (
            "C143 start map=1 seed=7 ticks=10000\n"
            "C143 end map=1 seed=7 tick=10000 compared=1000 outcome= orders=move\n"
            "C# campaign-random: PASS (1 checks)\nexit=0\n"
        )
        self.assertTrue(passed(log, 1, 7, 10000))
        for before, after in (
            ("compared=1000", "compared=999"),
            ("tick=10000", "tick=9900"),
            ("exit=0", "exit=124"),
            ("PASS", "FAIL"),
            ("seed=7", "seed=8"),
        ):
            self.assertFalse(passed(log.replace(before, after), 1, 7, 10000))
