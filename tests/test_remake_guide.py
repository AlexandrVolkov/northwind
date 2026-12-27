"""G160 tests: verify docs/remake-guide.md length, cleanliness, and bidirectional key coverage."""
from __future__ import annotations

import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parent.parent
GUIDE_PATH = ROOT / "docs" / "remake-guide.md"
SETTINGS_CS = ROOT / "remake" / "RemakeSettings.cs"
OVERLAY_CS = ROOT / "remake" / "RemakeOverlay.cs"
COMMANDS_CS = ROOT / "remake" / "RemakeCommands.cs"
SKIRMISH_MAIN_CS = ROOT / "scripts" / "SkirmishMain.cs"
UNIT_NUMBERS_JSON = ROOT / "data" / "unit_numbers.json"

KEY_ALIASES: dict[str, str] = {
    "Equal": "+",
    "Minus": "−",
    "Period": ".",
    "Escape": "Esc",
    "Space": "Space",
    "Backspace": "Backspace",
    "Tab": "Tab",
    "Pause": "Pause",
    "Shift": "Shift",
    "Ctrl": "Ctrl",
    "Alt": "Alt",
}


def extract_remake_code_keys() -> set[str]:
    """Parse every key actively handled by remake/ C# code."""
    keys: set[str] = set()

    # 1. KeySettings.All default keys in remake/RemakeSettings.cs
    settings_txt = SETTINGS_CS.read_text(encoding="utf-8")
    all_block = re.search(r"public static readonly Act\[\] All\s*=\s*\[(.*?)\];", settings_txt, re.S)
    assert all_block is not None, "Could not locate KeySettings.All in RemakeSettings.cs"
    for m in re.finditer(r"Key\.([A-Za-z0-9]+)", all_block.group(1)):
        raw = m.group(1)
        keys.add(KEY_ALIASES.get(raw, raw))

    # 2. Direct keys handled in remake/RemakeOverlay.cs
    overlay_txt = OVERLAY_CS.read_text(encoding="utf-8")
    if "Key.Key0" in overlay_txt and "ControlGroups.Count" in overlay_txt:
        for d in range(1, 10):
            keys.add(str(d))
    if "Key.F5" in overlay_txt and "place is >= 0 and < 4" in overlay_txt:
        for f in ("F5", "F6", "F7", "F8"):
            keys.add(f)
    for m in re.finditer(r"Key\.(Escape|Period|F4|F10|Alt|Shift|Ctrl)\b", overlay_txt):
        raw = m.group(1)
        keys.add(KEY_ALIASES.get(raw, raw))

    # 3. Building grid letters in remake/RemakeCommands.cs
    cmd_txt = COMMANDS_CS.read_text(encoding="utf-8")
    grid_m = re.search(r'public const string Grid\s*=\s*"([A-Z]+)"', cmd_txt)
    assert grid_m is not None, "Could not locate RemakeCommands.Grid"
    for ch in grid_m.group(1):
        keys.add(ch)

    return keys


def extract_port_passthrough_keys() -> set[str]:
    """Keys handled by SkirmishMain.cs that pass through to the port (e.g. F5, F9, WASD mentioned as disabled)."""
    txt = SKIRMISH_MAIN_CS.read_text(encoding="utf-8")
    out: set[str] = {"WASD"}  # LetterScrolling in SkirmishMain.cs
    for m in re.finditer(r"Key\.([A-Za-z0-9]+)", txt):
        raw = m.group(1)
        out.add(KEY_ALIASES.get(raw, raw))
    return out


def extract_guide_keys(md_text: str) -> set[str]:
    """Extract all key tokens inside backticks from the body of docs/remake-guide.md."""
    body = md_text.split("## Источники")[0]
    found: set[str] = set()
    for span in re.findall(r"`([^`]+)`", body):
        s = span.strip()
        # Skip non-key expressions (multipliers, percentages)
        if re.fullmatch(r"×\d+|80–120 %", s):
            continue
        # Handle ranges like Ctrl+1–9, Shift+1–9, 1–9
        if "1–9" in s:
            for d in range(1, 10):
                found.add(str(d))
            if "Ctrl" in s:
                found.add("Ctrl")
            if "Shift" in s:
                found.add("Shift")
            continue
        if "F5–F8" in s:
            for f in ("F5", "F6", "F7", "F8"):
                found.add(f)
            if "Ctrl" in s:
                found.add("Ctrl")
            if "Shift" in s:
                found.add("Shift")
            continue
        if s in ("+", "−", "."):
            found.add(s)
            continue
        # Space-separated letters like `Q W E R T` or `A S D F G`
        parts = re.split(r"[\s/+]+", s)
        for p in parts:
            if not p:
                continue
            if p in ("+", "−", ".", "Esc", "Space", "Backspace", "Tab", "Pause", "Shift", "Ctrl", "Alt", "WASD"):
                found.add(p)
            elif re.fullmatch(r"F\d{1,2}", p):
                found.add(p)
            elif re.fullmatch(r"[A-Z]", p):
                found.add(p)
    return found


class TestRemakeGuide(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = GUIDE_PATH.read_text(encoding="utf-8")
        cls.lines = cls.text.splitlines()
        cls.body = cls.text.split("## Источники")[0]

    def test_line_limit_150(self) -> None:
        self.assertLessEqual(
            len(self.lines),
            150,
            f"docs/remake-guide.md has {len(self.lines)} lines, max allowed is 150",
        )

    def test_no_filenames_or_hex_addresses_in_body(self) -> None:
        self.assertNotIn("/tmp/", self.text)
        # No source file names or paths in prose before ## Источники
        file_pat = re.compile(
            r"\b(?:scripts|remake|tools|assets|docs|tests)/|\b\w+\.(?:cs|py|md|json|cfg|sav|jpg|png|webp|tscn)\b",
            re.I,
        )
        hits = file_pat.findall(self.body)
        self.assertEqual(hits, [], f"Filenames/paths found in guide body: {hits}")
        # No hex addresses (0x... or 4-5 digit uppercase hex like 4AFD / 1416B)
        hex_hits = re.findall(r"\b0x[0-9a-fA-F]+\b|\b[0-9A-F]{4,5}h\b", self.body)
        self.assertEqual(hex_hits, [], f"Hex addresses found in guide body: {hex_hits}")

    def test_required_topics_and_defaults_wording(self) -> None:
        self.assertIn("по умолчанию", self.body)
        for topic in (
            "Цепочки приказов",
            "Точки сбора",
            "Автопочинка",
            "Башня разведчика",
            "Башня с катапультой",
            "Башня с баллистой",
            "Статистика",
            "Возврат предводителя",
            "Сильный ИИ",
            "Где выключить новое",
            "## Источники",
        ):
            self.assertIn(topic, self.text, f"Missing required topic '{topic}' in docs/remake-guide.md")

    def test_tower_prices_match_unit_numbers_and_formula(self) -> None:
        data = json.loads(UNIT_NUMBERS_JSON.read_text(encoding="utf-8"))
        by_idx = {int(e["template"]): e["cost_upfront"] for e in data["entries"] if e["army"] == 2}
        t, a, c, b = by_idx[13], by_idx[1], by_idx[16], by_idx[26]

        def part(tv: int, av: int, top: int) -> int:
            return tv - min(tv, av) + top // 2

        expected_rows = [
            f"| Обычная башня | {t['metal']} | {t['wood']} | {t['gold']} | {t['people']} |",
            f"| Башня разведчика | {part(t['metal'], a['metal'], 0)} | {part(t['wood'], a['wood'], 0)} | {part(t['gold'], a['gold'], 0)} | {t['people']} |",
            f"| Башня с катапультой | {part(t['metal'], a['metal'], c['metal'])} | {part(t['wood'], a['wood'], c['wood'])} | {part(t['gold'], a['gold'], c['gold'])} | {t['people']} |",
            f"| Башня с баллистой | {part(t['metal'], a['metal'], b['metal'])} | {part(t['wood'], a['wood'], b['wood'])} | {part(t['gold'], a['gold'], b['gold'])} | {t['people']} |",
        ]
        for row in expected_rows:
            self.assertIn(row, self.text, f"Tower price row mismatch: {row}")

    def test_bidirectional_key_coverage(self) -> None:
        remake_keys = extract_remake_code_keys()
        all_code_keys = remake_keys | extract_port_passthrough_keys()
        guide_keys = extract_guide_keys(self.text)

        missing_in_guide = sorted(remake_keys - guide_keys)
        self.assertEqual(
            missing_in_guide,
            [],
            f"Keys handled by remake/ but missing from docs/remake-guide.md: {missing_in_guide}",
        )

        unknown_in_code = sorted(guide_keys - all_code_keys)
        self.assertEqual(
            unknown_in_code,
            [],
            f"Keys documented in docs/remake-guide.md but absent from remake/ and scripts/: {unknown_in_code}",
        )

    def test_sabotage_key_drift_detected(self) -> None:
        # Sabotage 1: remove a real remake key (`F12`) from guide text -> missing_in_guide catches it
        remake_keys = extract_remake_code_keys()
        tampered_drop = self.text.replace("`F12`", "`F11_REMOVED`")
        dropped_missing = remake_keys - extract_guide_keys(tampered_drop)
        self.assertIn("F12", dropped_missing)

        # Sabotage 2: add a bogus key (`F15`) to guide text -> unknown_in_code catches it
        all_code_keys = remake_keys | extract_port_passthrough_keys()
        tampered_add = self.text.replace("## Источники", "Клавиша `F15`.\n\n## Источники")
        added_unknown = extract_guide_keys(tampered_add) - all_code_keys
        self.assertIn("F15", added_unknown)


if __name__ == "__main__":
    unittest.main()
