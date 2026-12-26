"""The port must not know the remake (docs/remake.md): scripts/ and scenes/ never name it, and its settings stay behind the feature tag."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class RemakeIsolation(unittest.TestCase):
    def test_port_does_not_name_the_remake(self):
        files = [*(ROOT / "scripts").glob("*.cs"), *(ROOT / "scenes").glob("*.tscn")]
        self.assertTrue(files)
        named = [f.name for f in files if re.search(r"Northwind\.Remake|res://remake", f.read_text(encoding="utf-8"))]
        self.assertEqual(named, [])

    def test_settings_of_the_port(self):
        lines = (ROOT / "project.godot").read_text(encoding="utf-8").splitlines()
        self.assertIn('run/main_scene="res://scenes/menus.tscn"', lines)
        for line in lines:
            if not line.startswith(";") and re.search("remake", line, re.I):
                self.assertRegex(line.split("=")[0], r"\.remake$")

    def test_only_the_remake_preset_has_the_feature(self):
        presets = re.split(r"^\[preset\.\d+\]$", (ROOT / "export_presets.cfg").read_text(encoding="utf-8"), flags=re.M)[1:]
        tagged = [re.search(r'^name="(.*)"', p, re.M)[1] for p in presets if 'custom_features="remake"' in p]
        self.assertEqual(tagged, ["Remake Windows Desktop"])


if __name__ == "__main__":
    unittest.main()
