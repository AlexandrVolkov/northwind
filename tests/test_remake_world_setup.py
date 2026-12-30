"""The headless campaign must keep every live policy command of the remake overlay."""

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RemakeWorldSetupTests(unittest.TestCase):
    def test_overlay_policy_is_not_silently_omitted(self):
        overlay = (ROOT / "remake/RemakeOverlay.cs").read_text()
        policy = overlay.split("game.Battle.SetCheats(CheatSettings.Chosen);", 1)[1].split(
            "TickOrders();", 1
        )[0]
        expected = {"SetCheats"} | set(re.findall(r"game\.Battle\.(\w+)\(", policy))
        # C167 puts campaign-only activation in a partial, outside the older inline policy.
        legends = (ROOT / "remake/Legends.cs").read_text()
        self.assertIn("TickLegends();", overlay)
        self.assertIn("battle.Map.MapNumber != 1 || battle.Survival", legends)
        expected |= set(re.findall(r"battle\.(\w+)\(", legends))
        helper = (ROOT / "tests/RemakeWorldSetup.cs").read_text()
        self.assertEqual(set(re.findall(r"b\.(\w+)\(", helper)), expected)
        self.assertIn("if (b.Map.MapNumber == 1 && !b.Survival) b.TryTakeLegends();", helper)
        literals = dict(re.findall(r"game\.Battle\.(\w+)\((true|false)?\)", policy))
        copied = dict(re.findall(r"b\.(\w+)\((true|false)?\)", helper))
        self.assertEqual({name: copied.get(name) for name in literals}, literals)
        random = (ROOT / "tests/CampaignRandomChecks.cs").read_text()
        self.assertIn("if (remake) { ApplyRemakeWorldPolicy(b);", random)
        self.assertLess(random.index("ApplyRemakeWorldPolicy(b)"), random.index("WorldImage.Write(b)"))
        peace = (ROOT / "tests/RemakePeaceWorldChecks.cs").read_text()
        self.assertLess(peace.index("ApplyRemakeWorldPolicy(b)"), peace.index("b.SetLongPeace(calm)"))
