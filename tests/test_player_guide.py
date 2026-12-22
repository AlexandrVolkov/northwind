"""G66/G72 tests: verify docs/player-guide.md hotkeys, #968/#969 updates, links, and required sections."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs" / "player-guide.md"
SKIRMISH_MAIN = ROOT / "scripts" / "SkirmishMain.cs"
MENUS = ROOT / "scripts" / "OriginalMenus.cs"


class PlayerGuideTest(unittest.TestCase):
    def test_required_sections_and_links_exist(self) -> None:
        text = GUIDE.read_text(encoding="utf-8")
        for heading in (
            "## Как начать кампанию",
            "## Что уже работает в обычном режиме",
            "## Клавиши и мышь в бою",
            "## Чем тестовый режим отличается от обычного",
            "## Известные упрощения и блокеры",
            "## Как сообщить о несовпадении",
            "## Что сделать Claude",
        ):
            self.assertIn(heading, text)
        for target in (
            "campaign-blockers.md",
            "test-mode.md",
            "campaign-route.md",
            "campaign-exit.md",
            "campaign-map-roles.md",
            "recruits-no-militia.md",
            "b07-story-packs.md",
        ):
            self.assertIn(f"({target})", text)
            self.assertTrue((ROOT / "docs" / target).exists())

    def test_reflects_968_969_status(self) -> None:
        text = GUIDE.read_text(encoding="utf-8")
        main_cs = SKIRMISH_MAIN.read_text(encoding="utf-8")
        self.assertIn("LocalVictory = false", main_cs)
        self.assertIn("SmokeCircle", main_cs)
        self.assertIn("#968", text)
        self.assertIn("#969", text)
        self.assertIn("B18", text)
        self.assertIn("#970", text)

    def test_documented_hotkeys_exist_in_code(self) -> None:
        guide = GUIDE.read_text(encoding="utf-8")
        main_cs = SKIRMISH_MAIN.read_text(encoding="utf-8")
        menus_cs = MENUS.read_text(encoding="utf-8")

        expected_keys = {
            "`F1`": "Key.F1",
            "`F2`": "Key.F2",
            "`F4`": "Key.F4",
            "`F5`": "Key.F5",
            "`F8`": "Key.F8",
            "`F9`": "Key.F9",
            "`F10`": "Key.F10",
            "`Space`": "Key.Space",
            "`End`": "Key.End",
            "`Home`": "Key.Home",
            "`T`": "Key.T",
            "`F`": "Key.F",
            "`C`": "Key.C",
            "`R`": "Key.R",
            "`M`": "Key.M",
            "`X`": "Key.X",
            "`Esc`": "Key.Escape",
            "`Ctrl+A`": "Key.A",
        }
        for doc_tok, cs_tok in expected_keys.items():
            self.assertIn(doc_tok, guide, f"missing {doc_tok} in player-guide.md")
            self.assertIn(cs_tok, main_cs, f"missing {cs_tok} in SkirmishMain.cs")
        for wasd in ("Key.W", "Key.A", "Key.S", "Key.D"):
            self.assertIn(wasd, main_cs)
        self.assertIn("Key.Enter", menus_cs)
        self.assertIn("Key.Backspace", menus_cs)

    def test_sabotage_detects_unknown_documented_key(self) -> None:
        main_cs = SKIRMISH_MAIN.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\bKey\.F12\b", main_cs))
        self.assertNotIn("`F12`", GUIDE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
