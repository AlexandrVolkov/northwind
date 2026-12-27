"""Tests and real image sabotages for G158 (remake HD sprite & terrain audit)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import remake_hd_audit as audit  # noqa: E402


class TestRemakeHdCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixture = json.loads(audit.FIXTURE_PATH.read_text(encoding="utf-8"))
        cls.doc_text = audit.DOC_PATH.read_text(encoding="utf-8")
        cls.game_dir = audit.resolve_game_dir()

    def test_offline_check_passes(self) -> None:
        errors = audit.check_report(game_dir=None)
        self.assertEqual(errors, [], f"Offline check failed: {errors}")

    def test_fixture_schema_and_invariants(self) -> None:
        s = self.fixture["summary"]
        self.assertGreaterEqual(s["hd_sprite_sheets"], 120)
        self.assertGreaterEqual(s["hd_sprite_frame_entries"], 7000)
        self.assertEqual(s["geometry_issues"], len(self.fixture["geometry_issues"]))
        self.assertGreater(s["covered_unique_frames"], 6900)
        self.assertEqual(
            s["covered_unique_frames"] + s["missing_unique_nonempty"] + s["missing_unique_empty_orig"],
            s["csv_unique_frames"],
        )
        # Top-50 lists populated and sorted worst-first
        for key in ("silhouette", "color", "brightness", "team_mask", "animation", "terrain_seams"):
            self.assertEqual(len(self.fixture["top50"][key]), 50, f"top50.{key} must have 50 rows")
        sil = [r["sil_iou"] for r in self.fixture["top50"]["silhouette"]]
        self.assertEqual(sil, sorted(sil))
        col = [r["rgb_mae"] for r in self.fixture["top50"]["color"]]
        self.assertEqual(col, sorted(col, reverse=True))
        lum = [r["luma_delta"] for r in self.fixture["top50"]["brightness"]]
        self.assertEqual(lum, sorted(lum, reverse=True))
        tm = [r["team_iou"] for r in self.fixture["top50"]["team_mask"]]
        self.assertEqual(tm, sorted(tm))
        anim = [r["excess"] for r in self.fixture["top50"]["animation"]]
        self.assertEqual(anim, sorted(anim, reverse=True))
        seams = [r["excess"] for r in self.fixture["top50"]["terrain_seams"]]
        self.assertEqual(seams, sorted(seams, reverse=True))

    def test_doc_has_no_constant_columns_or_tmp_paths(self) -> None:
        self.assertNotIn("/tmp/", self.doc_text)
        lines = self.doc_text.splitlines()
        i = 0
        while i < len(lines):
            if lines[i].startswith("| ") and i + 1 < len(lines) and lines[i + 1].startswith("| ---"):
                headers = [c.strip() for c in lines[i].strip("|").split("|")]
                rows = []
                j = i + 2
                while j < len(lines) and lines[j].startswith("| "):
                    rows.append([c.strip() for c in lines[j].strip("|").split("|")])
                    j += 1
                if len(rows) >= 2:
                    for ci, h in enumerate(headers):
                        vals = {r[ci] for r in rows}
                        self.assertGreater(
                            len(vals), 1, f"Constant column '{h}' in table starting at line {i + 1}"
                        )
                i = j
            else:
                i += 1

    def _prepare_clean_sheet(self, stem: str = "ARMY__02_DAT_0") -> tuple[tempfile.TemporaryDirectory, Path, int, list[int]]:
        """Copy one real passing team-colored HD sheet into a temp dir and pick a clean passing frame."""
        tmp = tempfile.TemporaryDirectory()
        td = Path(tmp.name)
        for suffix in (".json", ".webp", "-team.webp"):
            src = audit.HD_DIR / f"{stem}{suffix}"
            if src.is_file():
                shutil.copy2(src, td / src.name)
        meta = json.loads((td / f"{stem}.json").read_text(encoding="utf-8"))
        # Pick the first frame that has both opaque pixels and >= 8 team pixels and passes baseline cleanly
        assert self.game_dir is not None
        base_rep = audit.run_live_audit(self.game_dir, hd_dir=td, only_sheets={stem})
        recalc_fis = {r["frame_index"] for r in base_rep["recalculate"]["sprites"]}
        # Find a clean frame with substantial team color
        res = stem[:8] + ".SPR"
        lut_bytes, _ = audit.build_palette_lut(self.game_dir)
        recs = audit.spr_records((self.game_dir / res).read_bytes())
        csv_rows = {}
        with audit.CSV_PATH.open(encoding="utf-8") as fh:
            import csv
            for r in csv.DictReader(fh):
                if r["resource"] == res:
                    csv_rows[int(r["frame_index"])] = r
        chosen_fi = None
        chosen_box = None
        for fk in sorted(meta["frames"], key=int):
            fi = int(fk)
            if fi in recalc_fis or fi not in csv_rows:
                continue
            row = csv_rows[fi]
            dec = audit.decode_original_sprite(recs, fi, int(row["width"]), int(row["height"]), lut_bytes)
            if dec is None:
                continue
            t_px = sum(1 for v in dec[2].tobytes() if v >= 128)
            o_px = sum(1 for v in dec[1].tobytes() if v >= 128)
            if t_px >= 12 and o_px >= 80:
                chosen_fi = fi
                chosen_box = meta["frames"][fk]
                break
        self.assertIsNotNone(chosen_fi, f"No clean passing team frame found in {stem}")
        assert chosen_fi is not None and chosen_box is not None
        return tmp, td, chosen_fi, chosen_box

    def _run_sabotage_eval(self, td: Path, stem: str, fi: int) -> dict:
        assert self.game_dir is not None
        rep = audit.run_live_audit(self.game_dir, hd_dir=td, only_sheets={stem})
        for r in rep["recalculate"]["sprites"]:
            if r["frame_index"] == fi:
                return r
        return {}

    def test_sabotage_1_shift_frame_by_one_pixel(self) -> None:
        if self.game_dir is None:
            self.skipTest("NORTHWIND_GAME not set")
        stem = "ARMY__02_DAT_0"
        tmp, td, fi, box = self._prepare_clean_sheet(stem)
        try:
            x, y, w, h, _, _ = box
            s = audit.SCALE
            rect = ((x - 1) * s, (y - 1) * s, (x + w + 1) * s, (y + h + 1) * s)
            for fname in (f"{stem}.webp", f"{stem}-team.webp"):
                p = td / fname
                im = Image.open(p).convert("RGBA")
                patch = im.crop(rect)
                shifted = Image.new("RGBA", patch.size, (0, 0, 0, 0))
                shifted.paste(patch, (s, 0))  # shift by 1 original pixel (+4 HD px) right
                im.paste(shifted, rect[:2])
                im.save(p, lossless=True)
            hit = self._run_sabotage_eval(td, stem, fi)
            self.assertTrue(hit, "Oracle missed 1-original-pixel frame shift sabotage")
            self.assertGreater(hit["centroid_shift"], audit.THRESHOLDS["centroid_shift_max"])
        finally:
            tmp.cleanup()

    def test_sabotage_2_blank_empty_frame(self) -> None:
        if self.game_dir is None:
            self.skipTest("NORTHWIND_GAME not set")
        stem = "ARMY__02_DAT_0"
        tmp, td, fi, box = self._prepare_clean_sheet(stem)
        try:
            x, y, w, h, _, _ = box
            s = audit.SCALE
            rect = ((x - 1) * s, (y - 1) * s, (x + w + 1) * s, (y + h + 1) * s)
            blank = Image.new("RGBA", (rect[2] - rect[0], rect[3] - rect[1]), (0, 0, 0, 0))
            for fname in (f"{stem}.webp", f"{stem}-team.webp"):
                p = td / fname
                im = Image.open(p).convert("RGBA")
                im.paste(blank, rect[:2])
                im.save(p, lossless=True)
            hit = self._run_sabotage_eval(td, stem, fi)
            self.assertTrue(hit, "Oracle missed blank/empty frame sabotage")
            self.assertEqual(hit["sil_iou"], 0.0)
            self.assertEqual(hit["rgb_mae"], 255.0)
            self.assertGreater(hit["centroid_shift"], audit.THRESHOLDS["centroid_shift_max"])
        finally:
            tmp.cleanup()

    def test_sabotage_3_foreign_frame_swap(self) -> None:
        if self.game_dir is None:
            self.skipTest("NORTHWIND_GAME not set")
        stem = "ARMY__02_DAT_0"
        tmp, td, fi, box = self._prepare_clean_sheet(stem)
        try:
            x, y, w, h, _, _ = box
            s = audit.SCALE
            rect = ((x - 1) * s, (y - 1) * s, (x + w + 1) * s, (y + h + 1) * s)
            # Load a completely foreign frame from another sheet (building/tree/projectile) and paste it in
            foreign_im = Image.open(audit.HD_DIR / "ARMY__00_DAT_10.webp").convert("RGBA")
            foreign_meta = json.loads((audit.HD_DIR / "ARMY__00_DAT_10.json").read_text(encoding="utf-8"))
            fx, fy, fw, fh, _, _ = next(iter(foreign_meta["frames"].values()))
            foreign_crop = foreign_im.crop((fx * s, fy * s, (fx + fw) * s, (fy + fh) * s)).resize(
                (rect[2] - rect[0], rect[3] - rect[1]), Image.Resampling.BILINEAR
            )
            p = td / f"{stem}.webp"
            im = Image.open(p).convert("RGBA")
            im.paste(foreign_crop, rect[:2])
            im.save(p, lossless=True)
            hit = self._run_sabotage_eval(td, stem, fi)
            self.assertTrue(hit, "Oracle missed foreign frame swap sabotage")
            self.assertTrue(
                hit["rgb_mae"] > audit.THRESHOLDS["rgb_mae_max"]
                or hit["sil_iou"] < audit.THRESHOLDS["sil_iou_min"],
                f"Foreign frame not strongly flagged: {hit}",
            )
        finally:
            tmp.cleanup()

    def test_sabotage_4_erased_team_color_mask(self) -> None:
        if self.game_dir is None:
            self.skipTest("NORTHWIND_GAME not set")
        stem = "ARMY__02_DAT_0"
        tmp, td, fi, box = self._prepare_clean_sheet(stem)
        try:
            x, y, w, h, _, _ = box
            s = audit.SCALE
            rect = ((x - 1) * s, (y - 1) * s, (x + w + 1) * s, (y + h + 1) * s)
            p = td / f"{stem}-team.webp"
            im = Image.open(p).convert("RGBA")
            blank = Image.new("RGBA", (rect[2] - rect[0], rect[3] - rect[1]), (0, 0, 0, 0))
            im.paste(blank, rect[:2])
            im.save(p, lossless=True)
            hit = self._run_sabotage_eval(td, stem, fi)
            self.assertTrue(hit, "Oracle missed erased team color mask sabotage")
            self.assertEqual(hit["team_hd_px"], 0)
            self.assertEqual(hit["team_iou"], 0.0)
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
