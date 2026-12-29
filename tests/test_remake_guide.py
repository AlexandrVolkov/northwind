"""G160 tests: verify docs/remake-guide.md cleanliness and bidirectional key coverage."""
from __future__ import annotations

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parent.parent
GUIDE_PATH = ROOT / "docs" / "remake-guide.md"
SETTINGS_CS = ROOT / "remake" / "RemakeSettings.cs"
OVERLAY_CS = ROOT / "remake" / "RemakeOverlay.cs"
COMMANDS_CS = ROOT / "remake" / "RemakeCommands.cs"
SKILL_COMMANDS_CS = ROOT / "remake" / "SkillCommands.cs"
SKIRMISH_MAIN_CS = ROOT / "scripts" / "SkirmishMain.cs"
DISPLAY_SETTINGS_CS = ROOT / "scripts" / "DisplaySettings.cs"

KEY_ALIASES: dict[str, str] = {
    "Equal": "+",
    "Minus": "−",
    "Period": ".",
    "Quoteleft": "`",
    "Escape": "Esc",
    "Space": "Space",
    "Backspace": "Backspace",
    "Tab": "Tab",
    "Pause": "Pause",
    "Insert": "Insert",
    "Home": "Home",
    "Pageup": "PageUp",
    "End": "End",
    "Enter": "Enter",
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

    # 4. Preferred skill hotkeys in remake/SkillCommands.cs (Wish switch)
    skill_txt = SKILL_COMMANDS_CS.read_text(encoding="utf-8")
    wish_m = re.search(r"Wish\(SkillKind kind\)\s*=>\s*kind switch\s*\{(.*?)\};", skill_txt, re.S)
    assert wish_m is not None, "Could not locate SkillCommands.Wish"
    for m in re.finditer(r'=>\s*"([A-Z])"', wish_m.group(1)):
        keys.add(m.group(1))

    return keys


def extract_port_passthrough_keys() -> set[str]:
    """Keys handled by SkirmishMain.cs / DisplaySettings.cs that pass through to the port."""
    out: set[str] = {"WASD"}  # LetterScrolling in SkirmishMain.cs
    for path in (SKIRMISH_MAIN_CS, DISPLAY_SETTINGS_CS):
        txt = path.read_text(encoding="utf-8")
        for m in re.finditer(r"Key\.([A-Za-z0-9]+)", txt):
            raw = m.group(1)
            out.add(KEY_ALIASES.get(raw, raw))
    return out


def extract_guide_keys(md_text: str) -> set[str]:
    """Extract all key tokens inside backticks from the body of docs/remake-guide.md."""
    body = md_text.split("## Источники")[0]
    found: set[str] = set()
    # Handle literal backtick key `` ` `` first so it does not confuse single-backtick spans
    if re.search(r"``\s*`\s*``", body):
        found.add("`")
        body = re.sub(r"``\s*`\s*``", "", body)
    for span in re.findall(r"`([^`]+)`", body):
        s = span.strip()
        # Skip non-key expressions (speed multipliers, preset name QWERT)
        if re.fullmatch(r"×[½\d]+|QWERT", s):
            continue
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
        parts = re.split(r"[\s/+]+", s)
        for p in parts:
            if not p:
                continue
            if p in (
                "+",
                "−",
                ".",
                "`",
                "Esc",
                "Space",
                "Backspace",
                "Tab",
                "Pause",
                "Insert",
                "Home",
                "PageUp",
                "End",
                "Enter",
                "Shift",
                "Ctrl",
                "Alt",
                "WASD",
            ):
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

    def test_no_filenames_or_hex_addresses_in_body(self) -> None:
        self.assertNotIn("/tmp/", self.text)
        file_pat = re.compile(
            r"\b(?:scripts|remake|tools|assets|docs|tests)/|\b\w+\.(?:cs|py|md|json|cfg|sav|jpg|png|webp|tscn)\b",
            re.I,
        )
        hits = file_pat.findall(self.body)
        self.assertEqual(hits, [], f"Filenames/paths found in guide body: {hits}")
        hex_hits = re.findall(r"\b0x[0-9a-fA-F]+\b|\b[0-9A-F]{4,5}h\b", self.body)
        self.assertEqual(hex_hits, [], f"Hex addresses found in guide body: {hex_hits}")

    def test_required_groups_and_defaults_wording(self) -> None:
        self.assertIn("по умолчанию", self.body)
        for heading in (
            "## Выбор",
            "## Приказы",
            "## Стройка и заказы",
            "## Камера",
            "## Сохранения",
            "## Окна",
            "## Источники",
        ):
            self.assertIn(heading, self.text, f"Missing required section '{heading}' in docs/remake-guide.md")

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
        remake_keys = extract_remake_code_keys()
        tampered_drop = self.text.replace("`F12`", "`F11_REMOVED`")
        dropped_missing = remake_keys - extract_guide_keys(tampered_drop)
        self.assertIn("F12", dropped_missing)

        tampered_drop_new = self.text.replace("`End`", "`END_REMOVED`")
        self.assertIn("End", remake_keys - extract_guide_keys(tampered_drop_new))

        all_code_keys = remake_keys | extract_port_passthrough_keys()
        tampered_add = self.text.replace("## Источники", "Клавиша `F15`.\n\n## Источники")
        added_unknown = extract_guide_keys(tampered_add) - all_code_keys
        self.assertIn("F15", added_unknown)


if __name__ == "__main__":
    unittest.main()
