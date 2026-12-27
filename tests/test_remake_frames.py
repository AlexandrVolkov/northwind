"""Tests for G156: frame catalog for remake upscaling (units, buildings, effects, terrain)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import remake_frames_audit as mod


class RemakeFramesAuditTests(unittest.TestCase):
    def test_offline_csv_doc_and_invariants(self) -> None:
        self.assertTrue(mod.CSV_PATH.is_file(), f"Missing {mod.CSV_PATH}")
        self.assertTrue(mod.META_PATH.is_file(), f"Missing {mod.META_PATH}")
        self.assertTrue(mod.DOC_PATH.is_file(), f"Missing {mod.DOC_PATH}")

        csv_text = mod.CSV_PATH.read_text(encoding="utf-8")
        meta = json.loads(mod.META_PATH.read_text(encoding="utf-8"))
        doc_text = mod.DOC_PATH.read_text(encoding="utf-8")

        rows = mod.parse_csv_rows(csv_text)
        self.assertGreater(len(rows), 10_000)

        # Verify categories, anchors, dimensions, and SHA-256 format
        cats = set()
        for r in rows:
            cats.add(r["category"])
            self.assertGreater(r["width"], 0)
            self.assertGreater(r["height"], 0)
            self.assertEqual(len(r["pixel_sha256"]), 64)
            self.assertNotIn("unresolved", r["owner"])
            if r["category"] == "terrain":
                self.assertEqual((r["width"], r["height"]), (32, 32))
                self.assertEqual((r["anchor_x"], r["anchor_y"]), (0, 0))
            else:
                self.assertEqual(r["anchor_x"], r["width"] >> 1)
                self.assertEqual(r["anchor_y"], r["height"] >> 1)
                # Excluded UI portraits/buttons must NOT appear in work CSV
                self.assertNotEqual((r["width"], r["height"]), (80, 50))
                self.assertNotEqual((r["width"], r["height"]), (69, 35))
        self.assertEqual(cats, {"unit", "building", "effect", "terrain"})

        # Exact markdown match + zero constant columns + no /tmp/ paths
        self.assertEqual(doc_text, mod.render_markdown(rows, meta))
        self.assertEqual(mod.check_no_constant_columns(doc_text), [])
        self.assertNotIn("/tmp/", doc_text)
        self.assertNotIn("/tmp/", csv_text)
        self.assertNotIn("/tmp/", mod.META_PATH.read_text(encoding="utf-8"))

        # Check offline --check CLI exits 0
        env = {k: v for k, v in os.environ.items() if k != "NORTHWIND_GAME"}
        proc = subprocess.run(
            [sys.executable, str(TOOLS / "remake_frames_audit.py"), "--check"],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"offline --check failed:\n{proc.stdout}\n{proc.stderr}")

    def test_live_check_and_real_input_sabotages(self) -> None:
        game = mod.resolve_game_dir()
        if game is None:
            self.skipTest("NORTHWIND_GAME not set")

        # 1. Live --check must pass against real game binaries
        proc = subprocess.run(
            [sys.executable, str(TOOLS / "remake_frames_audit.py"), "--check"],
            cwd=str(ROOT),
            env={**os.environ, "NORTHWIND_GAME": str(game)},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"live --check failed:\n{proc.stdout}\n{proc.stderr}")

        base_rows = mod.parse_csv_rows(mod.CSV_PATH.read_text(encoding="utf-8"))
        base_by_key = {(r["resource"], r["frame_index"]): r for r in base_rows}
        base_summary = mod.summarize_rows(base_rows)
        base_meta = json.loads(mod.META_PATH.read_text(encoding="utf-8"))

        # Stage a lightweight symlinked temp game dir so sabotages copy & mutate only 1 file at a time
        with tempfile.TemporaryDirectory(prefix="g156-sab-") as td:
            tdir = Path(td)
            for p in game.iterdir():
                if p.is_file():
                    (tdir / p.name).symlink_to(p)

            # Sabotage 1: flip 1 literal pixel byte in ARMY__02.SPR frame 5 -> pixel_sha256 changes
            spr2_path = tdir / "ARMY__02.SPR"
            spr2 = bytearray(spr2_path.read_bytes())
            spr2_path.unlink()
            cnt = struct.unpack_from("<H", spr2, 0)[0]
            base_off = 2 + cnt * 3
            off5 = int.from_bytes(spr2[2 + 5 * 3 : 5 + 5 * 3], "little")
            off6 = int.from_bytes(spr2[2 + 6 * 3 : 5 + 6 * 3], "little")
            # Find first literal token (>= 0x80) inside frame 5 and flip its first pixel byte
            cur = base_off + off5
            while cur < base_off + off6:
                tok = spr2[cur]
                if tok & 0x80 and (tok & 0x7F) > 0:
                    spr2[cur + 1] ^= 0x01
                    break
                cur += 1 + ((tok & 0x7F) if (tok & 0x80) else 0)
            spr2_path.write_bytes(bytes(spr2))
            sab1_rows, _ = mod.build_catalog(tdir)
            sab1_by_key = {(r["resource"], r["frame_index"]): r for r in sab1_rows}
            self.assertNotEqual(
                sab1_by_key[("ARMY__02.SPR", 5)]["pixel_sha256"],
                base_by_key[("ARMY__02.SPR", 5)]["pixel_sha256"],
            )
            spr2_path.unlink()
            spr2_path.symlink_to(game / "ARMY__02.SPR")

            # Sabotage 2: duplicate frame 4 over frame 5 in ARMY__05.SPR -> unique count decreases by 1
            spr5_path = tdir / "ARMY__05.SPR"
            spr5 = spr5_path.read_bytes()
            spr5_path.unlink()
            recs5 = mod.spr_records(spr5)
            recs5[5] = recs5[4]
            rebuilt = bytearray(struct.pack("<H", len(recs5)))
            pos = 0
            for rec in recs5:
                rebuilt.extend(pos.to_bytes(3, "little"))
                pos += len(rec)
            for rec in recs5:
                rebuilt.extend(rec)
            spr5_path.write_bytes(bytes(rebuilt))
            sab2_rows, _ = mod.build_catalog(tdir)
            sab2_sum = mod.summarize_rows(sab2_rows)
            self.assertEqual(
                sab2_sum["by_res"]["ARMY__05.SPR"]["all"]["unique_frames"],
                base_summary["by_res"]["ARMY__05.SPR"]["all"]["unique_frames"] - 1,
            )
            spr5_path.unlink()
            spr5_path.symlink_to(game / "ARMY__05.SPR")

            # Sabotage 3: mutate 1 pixel byte in tile 0 of MAPSEG01.SEG -> terrain hash changes
            seg1_path = tdir / "MAPSEG01.SEG"
            seg1 = bytearray(seg1_path.read_bytes())
            seg1_path.unlink()
            tile_cnt = struct.unpack_from("<I", seg1, 4)[0]
            tile0_off = 21 + tile_cnt * 9
            seg1[tile0_off] ^= 0x55
            seg1_path.write_bytes(bytes(seg1))
            sab3_rows, _ = mod.build_catalog(tdir)
            sab3_by_key = {(r["resource"], r["frame_index"]): r for r in sab3_rows}
            self.assertNotEqual(
                sab3_by_key[("MAPSEG01.SEG", 0)]["pixel_sha256"],
                base_by_key[("MAPSEG01.SEG", 0)]["pixel_sha256"],
            )
            seg1_path.unlink()
            seg1_path.symlink_to(game / "MAPSEG01.SEG")

            # Sabotage 4: overwrite all cells of MAP_1.MAP with tile 0 -> direct placed maps 1-3 tile count drops
            map1_path = tdir / "MAP_1.MAP"
            map1 = bytearray(map1_path.read_bytes())
            map1_path.unlink()
            w, h = struct.unpack_from("<II", map1, 17)
            map1[25 : 25 + w * h * 4] = bytes(w * h * 4)
            map1_path.write_bytes(bytes(map1))
            _, sab4_meta = mod.build_catalog(tdir)
            self.assertLess(
                sab4_meta["terrain_meta"]["maps_1_3_direct_placed_unique_tiles"],
                base_meta["terrain_meta"]["maps_1_3_direct_placed_unique_tiles"],
            )


if __name__ == "__main__":
    unittest.main()
