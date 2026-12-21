"""G61 tests: game_parse_cache correctness, sabotage invalidation, and timing report checks."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import game_parse_cache as gpc  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
FIXTURE = ROOT / "tests/fixtures/python-test-timing.json"
DOC = ROOT / "docs/python-test-timing.md"


class PythonTestTimingArtifactTests(unittest.TestCase):
    def test_fixture_and_doc_structure(self) -> None:
        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        doc = DOC.read_text(encoding="utf-8")
        self.assertEqual(len(data["top10_slowest"]), 10)
        self.assertGreaterEqual(data["total_test_modules_profiled"], 150)
        self.assertIn("tests/test_fixture_audit.py", [r["module"] for r in data["top10_slowest"]])
        self.assertIn("## Что сделать Claude", doc)
        self.assertIn("game_parse_cache.py", doc)


@unittest.skipUnless((GAME_DIR / "NORWIND.EXE").is_file(), "NORTHWIND_GAME is not available")
class GameParseCacheTests(unittest.TestCase):
    def test_cache_stores_metadata_only_and_misses_on_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp) / "cache"
            gpc.clear_memory_cache()
            rep1, code1 = gpc.cached_analyze(GAME_DIR, cache_dir=cache_dir)
            # Only JSON metadata is written to disk (no raw .bin files).
            files = sorted(p.name for p in cache_dir.iterdir())
            self.assertEqual(len(files), 1)
            self.assertTrue(files[0].startswith("analyze-") and files[0].endswith(".json"))

            # Warm hit after clearing in-process cache
            gpc.clear_memory_cache()
            rep2, code2 = gpc.cached_analyze(GAME_DIR, cache_dir=cache_dir)
            self.assertEqual(rep1, rep2)
            self.assertEqual(code1, code2)

            # Sabotage: mutating a copy of ARMY__00.WRK must change the content-addressed key
            game_copy = Path(tmp) / "game"
            game_copy.mkdir()
            for name in ("NORWIND.EXE", *(f"ARMY__0{i}.DAT" for i in range(6)), *(f"ARMY__0{i}.WRK" for i in range(6))):
                shutil.copy2(GAME_DIR / name, game_copy / name)
            wrk = bytearray((game_copy / "ARMY__00.WRK").read_bytes())
            wrk[-1] ^= 0xFF
            (game_copy / "ARMY__00.WRK").write_bytes(wrk)
            k_orig = gpc._source_key(GAME_DIR)
            k_mut = gpc._source_key(game_copy)
            self.assertNotEqual(k_orig, k_mut)


if __name__ == "__main__":
    unittest.main()
