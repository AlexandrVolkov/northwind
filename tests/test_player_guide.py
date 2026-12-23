"""G66/G72/G78 tests: verify docs/player-guide.md hotkeys, #970-#994 features, links, and required sections."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs" / "player-guide.md"
SKIRMISH_MAIN = ROOT / "scripts" / "SkirmishMain.cs"
SQUADS = ROOT / "scripts" / "SkirmishMainSquads.cs"
FOG = ROOT / "scripts" / "SkirmishFog.cs"
INV = ROOT / "scripts" / "SkirmishInventory.cs"
CMAP = ROOT / "scripts" / "SkirmishCampaignMap.cs"
BORDER = ROOT / "scripts" / "SkirmishBorder.cs"
MENUS = ROOT / "scripts" / "OriginalMenus.cs"


class PlayerGuideTest(unittest.TestCase):
    def test_required_sections_and_links_exist(self) -> None:
        text = GUIDE.read_text(encoding="utf-8")
        for heading in (
            "## Как начать кампанию",
            "## Что уже работает в обычном режиме",
            "## Отряды и флаги",
            "## Войско на соседнюю карту",
            "## Рукописи",
            "## Карта кампании по `Tab` / `M`",
            "## Туман войны и `F4`",
            "## Отладочная панель `F1` и все горячие клавиши",
            "## Как сообщить о расхождении",
        ):
            self.assertIn(heading, text)
        for target in ("test-mode.md", "campaign-blockers.md"):
            self.assertIn(f"({target})", text)
            self.assertTrue((ROOT / "docs" / target).exists())

    def test_feature_symbols_exist_in_code(self) -> None:
        main_cs = SKIRMISH_MAIN.read_text(encoding="utf-8")
        self.assertIn("StartCampaign", main_cs)
        self.assertIn("ClickFlag", SQUADS.read_text(encoding="utf-8"))
        self.assertIn("LeaveWorld", BORDER.read_text(encoding="utf-8"))
        self.assertIn("DrawManuscript", INV.read_text(encoding="utf-8"))
        self.assertIn("ToggleCampaignMap", CMAP.read_text(encoding="utf-8"))
        self.assertIn("ShowFog { get; set; } = true", FOG.read_text(encoding="utf-8"))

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
            "`Tab`": "Key.Tab",
            "`Enter`": "Key.Enter",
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
        self.assertIn("Key.Enter", menus_cs)

    def test_sabotage_detects_unknown_documented_key(self) -> None:
        main_cs = SKIRMISH_MAIN.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\bKey\.F12\b", main_cs))
        self.assertNotIn("`F12`", GUIDE.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
