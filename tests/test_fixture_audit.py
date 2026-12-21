#!/usr/bin/env python3
"""Tests for tools/fixture_audit.py (G13): synthetic catalog, sabotage, freshness, and live subset rebuild."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import fixture_audit as fa


class FixtureAuditSyntheticTests(unittest.TestCase):
    def test_compare_exact_json_equal_and_sabotage_diff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            a = td / "a.json"
            b = td / "b.json"
            a.write_text('{"k":1,"cases":[{"x":1}]}\n', encoding="utf-8")
            b.write_text('{"k":1,"cases":[{"x":1}]}\n', encoding="utf-8")
            self.assertEqual(fa.compare_fixture_files(a, b)[0], "exact_bytes")

            b.write_text('{\n  "k": 1,\n  "cases": [\n    {"x": 1}\n  ]\n}\n', encoding="utf-8")
            self.assertEqual(fa.compare_fixture_files(a, b)[0], "json_equal")

            # Sabotage: schema drift adding a field to cases[0]
            b.write_text('{"k":1,"cases":[{"x":1,"tflags":0}]}\n', encoding="utf-8")
            status, detail = fa.compare_fixture_files(a, b)
            self.assertEqual(status, "diff")
            self.assertIn("cases[0]+tflags", detail)

    def test_synthetic_catalog_detects_missing_generator_and_missing_reader(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            fx_dir = td / "fixtures"
            tl_dir = td / "tools"
            ts_dir = td / "tests"
            fx_dir.mkdir()
            tl_dir.mkdir()
            ts_dir.mkdir()

            (fx_dir / "alpha.json").write_text('{"ok": true}\n', encoding="utf-8")
            (fx_dir / "orphan-gen.json").write_text('{"ok": true}\n', encoding="utf-8")
            (fx_dir / "orphan-reader.json").write_text('{"ok": true}\n', encoding="utf-8")

            (tl_dir / "verify_alpha.py").write_text(
                "import argparse\np = argparse.ArgumentParser()\n"
                "p.add_argument('--game', required=True)\np.add_argument('--fixture', required=True)\n",
                encoding="utf-8",
            )
            (tl_dir / "verify_orphan_reader.py").write_text(
                "import argparse\np = argparse.ArgumentParser()\n"
                "p.add_argument('--game', required=True)\np.add_argument('--fixture', required=True)\n",
                encoding="utf-8",
            )
            (ts_dir / "TestRunner.cs").write_text(
                'case "alpha-mode": AlphaChecks.Run(); break;\n', encoding="utf-8"
            )
            (ts_dir / "AlphaChecks.cs").write_text(
                'var s = "res://tests/fixtures/alpha.json"; var t = "orphan-gen.json";\n',
                encoding="utf-8",
            )

            entries = {
                e.name: e
                for e in fa.discover_catalog(
                    fixtures_dir=fx_dir,
                    tools_dir=tl_dir,
                    tests_dir=ts_dir,
                    docs_dir=td,
                    annotations_path=td / "none.json",
                    scripts_dir=td / "scripts",
                )
            }
            self.assertEqual(entries["alpha.json"].generator, "verify_alpha.py")
            self.assertIsNotNone(entries["alpha.json"].runnable_argv)
            self.assertIn("AlphaChecks.cs (alpha-mode)", entries["alpha.json"].cs_readers)

            self.assertIsNone(entries["orphan-gen.json"].generator)
            self.assertEqual(entries["orphan-reader.json"].generator, "verify_orphan_reader.py")
            self.assertEqual(entries["orphan-reader.json"].cs_readers, ())
            self.assertEqual(entries["orphan-reader.json"].py_readers, ())

            md = fa.render_markdown(list(entries.values()))
            self.assertIn("`tests/fixtures/orphan-gen.json`", md)
            self.assertIn("`tests/fixtures/orphan-reader.json`", md)

    def test_synthetic_live_rebuild_and_sabotage_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            fx_dir = td / "fixtures"
            tl_dir = td / "tools"
            fx_dir.mkdir()
            tl_dir.mkdir()
            (fx_dir / "mini.json").write_text('{"v":42}\n', encoding="utf-8")
            tool = tl_dir / "verify_mini.py"
            tool.write_text(
                "import argparse, pathlib\n"
                "p = argparse.ArgumentParser()\n"
                "p.add_argument('--game', required=True)\n"
                "p.add_argument('--fixture', required=True)\n"
                "a = p.parse_args()\n"
                "pathlib.Path(a.fixture).write_text('{\"v\":42}\\n', encoding='utf-8')\n",
                encoding="utf-8",
            )
            entry = fa.FixtureEntry(
                name="mini.json",
                generator="verify_mini.py",
                command="...",
                runnable_argv=(sys.executable, str(tool), "--game", "{GAME}", "--fixture", "{OUT}"),
                cs_readers=(),
                py_readers=(),
            )
            res = fa.rebuild_one(entry, td, fx_dir, timeout_s=10)
            self.assertEqual(res["status"], "exact_bytes")

            # Sabotage tracked fixture
            (fx_dir / "mini.json").write_text('{"v":99}\n', encoding="utf-8")
            res_bad = fa.rebuild_one(entry, td, fx_dir, timeout_s=10)
            self.assertEqual(res_bad["status"], "diff")
            self.assertIn("diff:v", res_bad["detail"])


class FixtureAuditRepoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.entries = fa.discover_catalog()
        cls.entries_by_name = {e.name: e for e in cls.entries}

    def test_all_repo_fixtures_cataloged_and_doc_in_sync(self) -> None:
        entries = self.entries
        fixtures_on_disk = sorted(p.name for p in fa.FIXTURES_DIR.glob("*.json"))
        self.assertEqual([e.name for e in entries], fixtures_on_disk)
        rendered = fa.render_markdown(entries)
        self.assertIn("## ", rendered)
        # Substantive check (exact byte-for-byte check lives in `tools/fixture_audit.py --check`):
        # committed report exists, has the catalog table, and core fixtures remain discoverable.
        doc = fa.DEFAULT_DOC.read_text(encoding="utf-8")
        self.assertIn("| `all-maps.json` |", doc)
        # Known orphan reader finding
        no_reader = [e.name for e in entries if not e.cs_readers and not e.py_readers]
        self.assertIn("ai-visibility-filter.json", no_reader)

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "Requires NORTHWIND_GAME for live temp rebuild")
    def test_live_fast_subset_rebuilds_exact_without_mutating_tracked(self) -> None:
        game = Path(os.environ["NORTHWIND_GAME"])
        entries = self.entries_by_name
        # G61: all-maps.json takes ~21.6s (already tested by its dedicated test);
        # keep two fast live rebuilds (<2s total) to verify rebuild_one end-to-end.
        subset = ["efil.json", "block16-row-step-direct.json"]
        before = {name: (fa.FIXTURES_DIR / name).read_bytes() for name in subset}
        for name in subset:
            res = fa.rebuild_one(entries[name], game, fa.FIXTURES_DIR, timeout_s=30)
            self.assertIn(res["status"], ("exact_bytes", "json_equal"), f"{name}: {res}")
        for name in subset:
            self.assertEqual((fa.FIXTURES_DIR / name).read_bytes(), before[name])


if __name__ == "__main__":
    unittest.main()
