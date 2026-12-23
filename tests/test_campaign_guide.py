"""G79 tests: campaign guide freshness, hero/map coverage, and sabotage detection."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import campaign_guide_audit as audit  # noqa: E402


class CampaignGuideTest(unittest.TestCase):
    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)

    def test_covers_all_three_heroes_and_key_objects(self) -> None:
        text = audit.OUT_DOC.read_text(encoding="utf-8")
        for tok in ("### Олег", "### Игорь", "### Эйрик", "не доказано", "(18,18)", "(32,38)", "110C8/11148"):
            self.assertIn(tok, text)
        m1 = audit._map_story_objects(1)
        self.assertTrue(any(o["tf"] == "ARMY__03.DAT" and o["ti"] == 3 and (o["x"], o["y"]) == (13, 29) for o in m1))
        m10 = audit._map_story_objects(10)
        exits = {(o["x"], o["y"]) for o in m10 if o["tf"] == "ARMY__00.DAT" and o["ti"] == 24}
        self.assertEqual(exits, {(18, 18), (32, 38)})

    def test_sabotage_detects_changed_object_coords(self) -> None:
        orig = audit._map_story_objects

        def fake(m: int):
            rows = orig(m)
            if m == 10:
                return []
            return rows

        with mock.patch.object(audit, "_map_story_objects", side_effect=fake):
            tampered = audit.render_report()
        self.assertNotEqual(tampered, audit.OUT_DOC.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
