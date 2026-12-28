"""Living tests for runtime file reads against export_presets.cfg (G179).

Zero frozen file counts, zero source hashes, zero line numbers.
"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from tools.export_files_audit import audit_repo

REPO_ROOT = Path(__file__).resolve().parents[1]

# Known unfixed bugs on main documented in docs/export-files.md (E01, E02):
# raw FileAccess calls on imported .png textures (stripped from .pck because
# *.png is not in include_filter and .import uses importer="texture").
# Removing these bugs in scripts/ or export_presets.cfg keeps the test green.
KNOWN_RAW_PNG_BUGS = {
    "assets/imported/visibility/fog_weights.png",
    "assets/imported/visibility/shade_indices.png",
    "assets/imported/visibility/palette.png",
    "assets/imported/template_previews.png",
}


def make_minimal_project(tmp: Path) -> Path:
    (tmp / "scripts").mkdir(parents=True)
    (tmp / "remake").mkdir(parents=True)
    (tmp / "scenes").mkdir(parents=True)
    (tmp / "data").mkdir(parents=True)
    (tmp / "assets").mkdir(parents=True)
    (tmp / "export_presets.cfg").write_text(
        '[preset.0]\n'
        'name="Windows Desktop"\n'
        'custom_features="remake"\n'
        'export_filter="all_resources"\n'
        'include_filter="*.json, *.OBE, *.SCN"\n'
        'exclude_filter="build/*, tests/fixtures/*"\n\n'
        '[preset.1]\n'
        'name="Port Windows Desktop"\n'
        'custom_features="port"\n'
        'export_filter="all_resources"\n'
        'include_filter="*.json, *.OBE, *.SCN"\n'
        'exclude_filter="build/*, tests/fixtures/*, remake/*"\n',
        encoding="utf-8",
    )
    (tmp / "project.godot").write_text(
        'config_version=5\n'
        '[application]\n'
        'run/main_scene="res://remake/remake.tscn"\n'
        'run/main_scene.port="res://scenes/menus.tscn"\n',
        encoding="utf-8",
    )
    (tmp / "remake/remake.tscn").write_text("[gd_scene format=3]\n", encoding="utf-8")
    (tmp / "scenes/menus.tscn").write_text("[gd_scene format=3]\n", encoding="utf-8")
    (tmp / "data/rules.json").write_text("{}\n", encoding="utf-8")
    (tmp / "assets/sprite.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (tmp / "assets/sprite.png.import").write_text('[remap]\nimporter="texture"\n', encoding="utf-8")
    (tmp / "scripts/Game.cs").write_text(
        'using Godot;\n'
        'class Game {\n'
        '    void Load() {\n'
        '        var r = GameData.Read<object>("res://data/rules.json");\n'
        '        var t = GD.Load<Texture2D>("res://assets/sprite.png");\n'
        '    }\n'
        '}\n',
        encoding="utf-8",
    )
    return tmp


class ExportFilesAuditTests(unittest.TestCase):
    def test_real_repo_invariants(self) -> None:
        report = audit_repo(REPO_ROOT)
        self.assertGreaterEqual(len(report.presets), 2)
        self.assertGreater(len(report.reads), 0)

        unexpected = [
            v
            for v in report.violations
            if not (v.kind == "raw_not_in_include_filter" and v.path in KNOWN_RAW_PNG_BUGS)
        ]
        self.assertEqual(
            unexpected,
            [],
            "Unexpected export packaging violations:\n"
            + "\n".join(f"  [{v.kind}] ({v.preset}) {v.path} <- {v.source}: {v.detail}" for v in unexpected),
        )

    def test_new_valid_files_do_not_break_audit(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = make_minimal_project(Path(td))
            self.assertEqual(audit_repo(root).violations, [])

            # Add a new valid JSON, a new imported WEBP, and a new remake-only asset
            (root / "data/extra_rules.json").write_text("{}\n", encoding="utf-8")
            (root / "assets/extra.webp").write_bytes(b"RIFF")
            (root / "assets/extra.webp.import").write_text('[remap]\nimporter="texture"\n', encoding="utf-8")
            (root / "remake/icon.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (root / "remake/icon.png.import").write_text('[remap]\nimporter="texture"\n', encoding="utf-8")
            (root / "scripts/Extra.cs").write_text(
                'class Extra {\n'
                '    void f() {\n'
                '        GameData.Read<object>("res://data/extra_rules.json");\n'
                '        GD.Load<Texture2D>("res://assets/extra.webp");\n'
                '    }\n'
                '}\n',
                encoding="utf-8",
            )
            (root / "remake/Panel.cs").write_text(
                'class Panel { void f() { GD.Load<Texture2D>("res://remake/icon.png"); } }\n',
                encoding="utf-8",
            )
            self.assertEqual(audit_repo(root).violations, [])

    def test_sabotage_raw_png_via_fileaccess_caught(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = make_minimal_project(Path(td))
            (root / "scripts/BadFog.cs").write_text(
                'class BadFog { void f() { Godot.FileAccess.Open("res://assets/sprite.png", 0); } }\n',
                encoding="utf-8",
            )
            kinds = {v.kind for v in audit_repo(root).violations}
            self.assertIn("raw_not_in_include_filter", kinds)

    def test_sabotage_csv_or_txt_outside_include_filter_caught(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = make_minimal_project(Path(td))
            (root / "data/table.csv").write_text("a,b\n1,2\n", encoding="utf-8")
            (root / "scripts/Table.cs").write_text(
                'class Table { void f() { Godot.FileAccess.GetFileAsString("res://data/table.csv"); } }\n',
                encoding="utf-8",
            )
            kinds = {v.kind for v in audit_repo(root).violations}
            self.assertIn("raw_not_in_include_filter", kinds)

    def test_sabotage_globalize_path_on_res_caught(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = make_minimal_project(Path(td))
            (root / "scripts/BadIo.cs").write_text(
                'class BadIo { void f() { var p = ProjectSettings.GlobalizePath("res://data/rules.json"); } }\n',
                encoding="utf-8",
            )
            kinds = {v.kind for v in audit_repo(root).violations}
            self.assertIn("globalized_res", kinds)

    def test_sabotage_port_reads_remake_caught(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = make_minimal_project(Path(td))
            (root / "remake/only.json").write_text("{}\n", encoding="utf-8")
            (root / "scripts/Leak.cs").write_text(
                'class Leak { void f() { GameData.Read<object>("res://remake/only.json"); } }\n',
                encoding="utf-8",
            )
            kinds = {v.kind for v in audit_repo(root).violations}
            self.assertIn("port_reads_remake", kinds)
            self.assertIn("excluded_by_preset", kinds)

    def test_sabotage_case_mismatch_and_fixtures_caught(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = make_minimal_project(Path(td))
            (root / "tests/fixtures").mkdir(parents=True)
            (root / "tests/fixtures/sample.json").write_text("{}\n", encoding="utf-8")
            (root / "scripts/BadCase.cs").write_text(
                'class BadCase {\n'
                '    void f() {\n'
                '        GameData.Read<object>("res://data/Rules.json");\n'
                '        GameData.Read<object>("res://tests/fixtures/sample.json");\n'
                '    }\n'
                '}\n',
                encoding="utf-8",
            )
            kinds = {v.kind for v in audit_repo(root).violations}
            self.assertIn("case_mismatch", kinds)
            self.assertIn("forbidden_dir", kinds)


if __name__ == "__main__":
    unittest.main()
