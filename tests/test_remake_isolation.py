"""The port must not know the remake (docs/remake.md): scripts/ and scenes/ never name it, and the port keeps its own start, name and folder of saves."""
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

    def test_the_remake_starts_and_the_port_keeps_its_folder(self):
        lines = (ROOT / "project.godot").read_text(encoding="utf-8").splitlines()
        self.assertIn('run/main_scene="res://remake/remake.tscn"', lines)
        self.assertIn('run/main_scene.port="res://scenes/menus.tscn"', lines)
        # The saves of the port lie in the folder with this name: without a feature nothing may move them.
        self.assertIn('config/name="Орда — Северный ветер: ранняя версия"', lines)
        self.assertFalse([l for l in lines if re.match(r"config/(use_custom_user_dir|custom_user_dir_name)=", l)])

    def test_each_preset_has_its_feature(self):
        presets = re.split(r"^\[preset\.\d+\]$", (ROOT / "export_presets.cfg").read_text(encoding="utf-8"), flags=re.M)[1:]
        tagged = {re.search(r'^name="(.*)"', p, re.M)[1]: re.search(r'^custom_features="(.*)"', p, re.M)[1] for p in presets}
        self.assertEqual(tagged, {"Windows Desktop": "remake", "Port Windows Desktop": "port"})
        port = next(p for p in presets if 'custom_features="port"' in p)
        self.assertIn("remake/*", re.search(r'^exclude_filter="(.*)"', port, re.M)[1])


if __name__ == "__main__":
    unittest.main()
