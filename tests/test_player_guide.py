"""G148 tests: verify docs/player-guide.md length (<=150 lines), plain-language body, hotkeys, symbols, and sources."""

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

FORBIDDEN_IN_BODY: list[tuple[str, re.Pattern[str]]] = [
    ("hex 0x address", re.compile(r"\b0x[0-9A-Fa-f]+\b")),
    ("hex suffix address", re.compile(r"\b[0-9A-Fa-f]{2,}h\b")),
    ("segment reference", re.compile(r"\b(?:LE:[123]|DS:|FS:|L3\[)")),
    ("record offset", re.compile(r"\+[0-9A-Fa-f]{2}\b")),
    ("source/data filename", re.compile(r"\b[\w-]+\.(?:cs|md|json|sav|tscn|py|exe|wrk|dat|epi|spr|fx)\b", re.IGNORECASE)),
    ("task/PR identifier", re.compile(r"(?:\b[GCB]\d{1,3}\b|#\d{2,4}\b)")),
]


def split_body_and_sources(text: str) -> tuple[str, str]:
    marker = "\n## Источники\n"
    idx = text.find(marker)
    if idx == -1:
        raise ValueError("Missing '## Источники' section in docs/player-guide.md")
    return text[:idx], text[idx + 1 :]


def find_body_violations(body: str) -> list[str]:
    hits: list[str] = []
    for label, pat in FORBIDDEN_IN_BODY:
        for m in pat.finditer(body):
            hits.append(f"{label}: {m.group(0)!r}")
    return hits


def find_constant_columns(text: str) -> list[str]:
    errs: list[str] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if lines[i].startswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*:?---", lines[i + 1]):
            headers = [c.strip() for c in lines[i].strip("|").split("|")]
            rows: list[list[str]] = []
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                rows.append([c.strip() for c in lines[j].strip("|").split("|")])
                j += 1
            if len(rows) >= 2:
                for ci, cname in enumerate(headers):
                    vals = {r[ci] for r in rows if ci < len(r)}
                    if len(vals) <= 1:
                        errs.append(f"Constant column {cname!r}: {next(iter(vals))!r}")
            i = j
        else:
            i += 1
    return errs


class PlayerGuideTest(unittest.TestCase):
    def test_length_and_required_sections(self) -> None:
        text = GUIDE.read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 150, f"player-guide.md has {len(lines)} lines (>150)")

        for heading in (
            "## Как начать кампанию",
            "## Управление и горячие клавиши",
            "## Отряды, захват и предметы",
            "## Отшельники и их предложения",
            "## Проходы и переход между картами",
            "## Сохранения и туман войны",
            "## Известные ошибки порта",
            "## Как отличить ошибку порта от поведения оригинала",
            "## Как сообщить о расхождении",
            "## Источники",
        ):
            self.assertIn(heading, text)

        self.assertEqual(find_constant_columns(text), [])

    def test_plain_language_body_has_no_addresses_filenames_or_task_ids(self) -> None:
        text = GUIDE.read_text(encoding="utf-8")
        body, sources = split_body_and_sources(text)
        self.assertEqual(find_body_violations(body), [])

        links = re.findall(r"\(([a-z0-9_-]+\.md)\)", sources)
        self.assertGreaterEqual(len(links), 10)
        for required in ("test-mode.md", "campaign-blockers.md", "playtest.md", "debt-register.md"):
            self.assertIn(required, links)
        for target in links:
            self.assertTrue((ROOT / "docs" / target).exists(), f"Missing linked doc: docs/{target}")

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

    def test_sabotage_detects_unknown_key_and_leaked_technical_tokens(self) -> None:
        main_cs = SKIRMISH_MAIN.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\bKey\.F12\b", main_cs))
        self.assertNotIn("`F12`", GUIDE.read_text(encoding="utf-8"))

        # Sabotage plain-language validator with real hex address, filename, and task ID
        self.assertTrue(find_body_violations("Проверка перехода по адресу 0x103EC."))
        self.assertTrue(find_body_violations("Смотри SkirmishMain.cs в коде."))
        self.assertTrue(find_body_violations("Подробности в задаче G148 и #1022."))


if __name__ == "__main__":
    unittest.main()
