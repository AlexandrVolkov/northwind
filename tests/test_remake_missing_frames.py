"""G174 living tests: verify data/remake_missing_frames.csv against SPR files and HD sheets.

Checks invariants without hardcoded row counts, line numbers, or source hashes:
  - Every row has valid columns, non-empty metadata, and zero /tmp/ paths.
  - No (spr_file, frame_index) duplicates another row or an already-exported HD / battle_frames frame.
  - #1118 Horde tent damage frames (ARMY__01.DAT:18 2303..2310) are already in HD and absent from CSV.
  - When NORTHWIND_GAME is available, every row decodes cleanly from real *.SPR with matching
    width * height and team_color flag.
  - Real sabotages (already-exported frame, duplicate frame, out-of-range SPR frame) all fail.
"""
from __future__ import annotations

import csv
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import remake_missing_frames_export as exporter  # noqa: E402


def _find_game() -> Path | None:
    env = os.environ.get("NORTHWIND_GAME")
    if env:
        p = Path(env)
        if (p / "ARMY__01.SPR").is_file():
            return p
    return None


class RemakeMissingFramesTests(unittest.TestCase):
    def test_csv_invariants_and_spr_decode(self) -> None:
        raw = exporter.CSV_OUT.read_text(encoding="utf-8")
        self.assertNotIn("/tmp/", raw)
        self.assertNotIn("\r\n", raw)

        game = _find_game()
        errs = exporter.verify_csv(exporter.CSV_OUT, ROOT, game)
        self.assertEqual(errs, [], f"verify_csv failed: {errs[:10]}")

        cli = ["--check"] + (["--game", str(game)] if game else [])
        self.assertEqual(exporter.main(cli), 0)

        # Verify #1118 tent damage frames are NOT listed as missing
        with exporter.CSV_OUT.open(encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertGreater(len(rows), 0)
        tent_rows = [r for r in rows if r["template_file"] == "ARMY__01.DAT" and r["template_index"] == "18"]
        self.assertEqual(tent_rows, [], "Horde tent damage frames were already fixed in #1118")

        # Named symbols in prepare_skirmish_frames.py and hd_sprites.py exist
        prep = (ROOT / "tools" / "prepare_skirmish_frames.py").read_text(encoding="utf-8")
        self.assertIn("def action_frames(", prep)
        self.assertIn("decode_spr_frame", prep)
        hd = (ROOT / "tools" / "hd_sprites.py").read_text(encoding="utf-8")
        self.assertIn("def build(", hd)

    def test_sabotage_already_exported_frame_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.csv"
            shutil.copy2(exporter.CSV_OUT, bad)
            with bad.open(encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh))
            # Append a frame already exported in ARMY__05_DAT_0.json (frame 4)
            sample = dict(rows[0])
            sample["spr_file"] = "ARMY__05.SPR"
            sample["template_file"] = "ARMY__05.DAT"
            sample["template_index"] = "0"
            sample["frame_index"] = "4"
            rows.append(sample)
            with bad.open("w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=exporter.FIELDNAMES, lineterminator="\n")
                w.writeheader()
                w.writerows(rows)
            errs = exporter.verify_csv(bad, ROOT, None)
            self.assertTrue(any("ALREADY" in e for e in errs), errs)

    def test_sabotage_duplicate_row_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "dup.csv"
            with exporter.CSV_OUT.open(encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh))
            rows.append(dict(rows[0]))
            with bad.open("w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=exporter.FIELDNAMES, lineterminator="\n")
                w.writeheader()
                w.writerows(rows)
            errs = exporter.verify_csv(bad, ROOT, None)
            self.assertTrue(any("duplicate" in e for e in errs), errs)

    def test_sabotage_nonexistent_spr_frame_fails(self) -> None:
        game = _find_game()
        if game is None:
            self.skipTest("NORTHWIND_GAME not set")
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "oob.csv"
            with exporter.CSV_OUT.open(encoding="utf-8", newline="") as fh:
                rows = list(csv.DictReader(fh))
            bad_row = dict(rows[0])
            bad_row["frame_index"] = "99999"
            rows.append(bad_row)
            with bad.open("w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=exporter.FIELDNAMES, lineterminator="\n")
                w.writeheader()
                w.writerows(rows)
            errs = exporter.verify_csv(bad, ROOT, game)
            self.assertTrue(any("failed to decode" in e for e in errs), errs)


if __name__ == "__main__":
    unittest.main()
