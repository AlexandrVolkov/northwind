from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from campaign_random import passed, classify, orders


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

    def test_early_outcome(self):
        log = (
            "C143 start map=1 seed=1 ticks=10000\n"
            "C143 end map=1 seed=1 tick=8704 compared=1000 outcome=Поражение orders=0:move 1 (2, 3) 1;25:attack 1 2 False\n"
            "C# campaign-random: PASS (1 checks)\nexit=0\n"
        )
        self.assertEqual(classify(log, 1, 1, 10000), "EARLY")
        self.assertEqual(list(orders(log)), ["move/accepted", "attack/rejected"])
        for value in ("Поражение", "PASS", "compared=1000"):
            self.assertEqual(classify(log.replace(value, ""), 1, 1, 10000), "REVIEW")
        self.assertEqual(classify(log.replace("exit=0", "exit=124"), 1, 1, 10000), "TIMEOUT")
        short = (
            log.replace("8704 compared=1000", "3328 compared=0")
            .replace("exit=0", "C143 incomplete continuation 0/1000\nexit=1")
            .replace("PASS", "FAIL")
        )
        self.assertEqual(classify(short, 1, 1, 10000), "SHORT")
        self.assertEqual(classify(short.replace("3328", "5500"), 1, 1, 10000), "REVIEW")

    def test_order_cadence(self):
        from campaign_random import audit

        log = (
            "C143 start map=1 seed=1 ticks=51\n"
            "C143 end map=1 seed=1 tick=51 compared=26 outcome= orders=0:move 1;25:empty;50:attack False\n"
            "C# campaign-random: PASS (1 checks)\nexit=0\n"
        )
        self.assertEqual(
            audit(log, 1, 1, 51), ("PASS", {"move/accepted": 1, "empty/issued": 1, "attack/rejected": 1})
        )
        for broken in (
            log + log,
            log.replace("25:empty;", ""),
            log.replace("50:", "25:"),
            log.replace("empty", ""),
        ):
            self.assertEqual(audit(broken, 1, 1, 51), ("REVIEW", {}))

    def test_economy_order_results(self):
        log = (
            "C143 end map=1 seed=5 tick=125 compared=63 outcome= orders="
            "0:farm (20, 10) True;25:wait mine;50:build-mine (29, 5) True;"
            "75:wait worker;100:mine 50 99 False\n"
        )
        self.assertEqual(
            list(orders(log)),
            ["farm/accepted", "wait/issued", "build-mine/accepted", "wait/issued", "mine/rejected"],
        )

    def test_economy_sequence(self):
        from campaign_random_report import economy_sequence

        log = (
            "C143 end map=1 seed=5 tick=100 compared=50 outcome= orders="
            "0:farm (19, 20) True;25:build-mine (29, 5) True;50:hire True;75:mine 100 101 True"
        )
        self.assertTrue(economy_sequence(log))
        for broken in (
            log.replace("101 True", "101 False"),
            log.replace("build-mine", "mill"),
            log.replace("hire", "cancel"),
            log.replace("farm", "move"),
        ):
            self.assertFalse(economy_sequence(broken))

    def test_trace_matches_end_and_save_window(self):
        from campaign_random import audit

        log = (
            "C143 start map=3 seed=18 ticks=50\n"
            "C143 progress map=3 seed=18 completed=0 compared=0\n"
            "C143 order tick=0 empty\n"
            "C143 order tick=25 wait mine\n"
            "C143 progress map=3 seed=18 completed=30 compared=5\n"
            "C143 end map=3 seed=18 tick=50 compared=25 outcome= orders=0:empty;25:wait mine\n"
            "C# campaign-random: PASS (1 checks)\nexit=0\n"
        )
        self.assertEqual(audit(log, 3, 18, 50)[0], "PASS")
        for before, after in (
            ("wait mine\nC143 progress", "wait worker\nC143 progress"),
            ("completed=30", "completed=0"),
            ("compared=5", "compared=4"),
            ("C143 order tick=0 empty\n", ""),
        ):
            self.assertEqual(audit(log.replace(before, after), 3, 18, 50)[0], "REVIEW")
