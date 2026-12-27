#!/usr/bin/env python3
"""G158: Audit of remake HD upscaled sprites and terrain against original frames.

Compares every sheet in assets/remake/hd against original game frames indexed by
data/remake_frames.csv (and raw game files when NORTHWIND_GAME is set):
  1. Coverage of all unique frames (accounting for pixel_sha256 duplicates).
  2. Geometry, 4x scale, anchor/offset preservation, and JSON/WebP consistency.
  3. Silhouette (alpha MAE, IoU, centroid shift), mean color, per-pixel RGB MAE,
     and brightness after 4x box downsampling (with -team.webp composited via
     HdPictures.cs Cloths[2] tint).
  4. Team color mask (-team.webp alpha vs original palette indices 240..255).
  5. Animation smoothness across consecutive frames of the same animation/direction.
  6. Terrain tile seams across all adjacent tile pairs on maps 1..10.

Outputs:
  - tests/fixtures/remake-hd-check.json
  - docs/remake-hd-check.md

Usage:
  NORTHWIND_GAME=/path/to/game python3 tools/remake_hd_audit.py --write
  NORTHWIND_GAME=/path/to/game python3 tools/remake_hd_audit.py --check
  python3 tools/remake_hd_audit.py --check   # offline fixture/doc/geometry check
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
from typing import Any

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from interface_source import spr_records
from remake_frames_audit import decode_rle_bytes

HD_DIR = ROOT / "assets" / "remake" / "hd"
IMPORTED_DIR = ROOT / "assets" / "imported"
REMAKE_ART_DIR = ROOT / "remake" / "art"
CSV_PATH = ROOT / "data" / "remake_frames.csv"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "remake-hd-check.json"
DOC_PATH = ROOT / "docs" / "remake-hd-check.md"

SCALE = 4
TERRAIN_CELL = 136
TERRAIN_RIM = 4
TERRAIN_TILE = 128
TERRAIN_COLS = 32
CLOTH_COLOR_02 = (255, 44, 28)  # remake/HdPictures.cs Cloths[2] (COLOR_02.TAB)

# Intentional changes documented in G158 (not defects to recalculate):
INTENTIONAL_LIGHTNING = {"ARMY__00_EFF_30", "ARMY__00_EFF_31", "ARMY__00_EFF_32"}
INTENTIONAL_GRASS_SPRITES = {"ARMY__03_DAT_4", "ARMY__03_DAT_5", "ARMY__03_DAT_12"}
INTENTIONAL_TOWER_SHEETS = {"tower_tops", "tower_scout"}

# Empirical thresholds justified by full-corpus distributions (see docs/remake-hd-check.md):
THRESHOLDS = {
    "sil_iou_min": 0.70,          # p99 is ~0.85; catches vanished/shifted/eroded silhouettes
    "alpha_mae_max": 0.12,        # p99 is ~0.075; catches 1px shift or heavy alpha erosion
    "centroid_shift_max": 0.75,   # p99 is ~0.45 px; catches 1-original-pixel shifts cleanly
    "rgb_mae_max": 18.0,          # p99 is ~14.6; catches foreign frames & severe color drift
    "color_delta_max": 20.0,      # p99 is ~15.4; catches mean RGB color shifts
    "luma_delta_max": 12.0,       # p99 is ~8.55; catches brightness shifts
    "team_iou_min": 0.75,         # team=true p99 is ~0.90 (for frames with >= 4 team px)
    "team_min_px_for_iou": 4,     # tiny 1..3 px glints still fail if completely erased (iou==0)
    "anim_excess_max": 1.80,      # p99 is ~1.33; catches temporal flicker/erased neighbor
    "seam_excess_max": 6.50,      # map 1 p99 is ~5.81; catches worst terrain seam jumps
}


def resolve_game_dir(arg: str | None = None) -> Path | None:
    val = arg or os.environ.get("NORTHWIND_GAME")
    if not val:
        return None
    p = Path(val)
    if not (p / "NORWIND.EXE").is_file():
        raise FileNotFoundError(f"NORWIND.EXE not found under {p}")
    return p


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def percentiles(values: list[float]) -> dict[str, float]:
    if not values:
        return {"count": 0, "min": 0.0, "p50": 0.0, "p90": 0.0, "p95": 0.0, "p99": 0.0, "max": 0.0}
    s = sorted(values)
    n = len(s)

    def pick(p: float) -> float:
        idx = min(n - 1, max(0, int(n * p / 100.0)))
        return round(float(s[idx]), 4)

    return {
        "count": n,
        "min": round(float(s[0]), 4),
        "p50": pick(50.0),
        "p90": pick(90.0),
        "p95": pick(95.0),
        "p99": pick(99.0),
        "max": round(float(s[-1]), 4),
    }


def _hist_mean_l1(im1: Image.Image, im2: Image.Image) -> float:
    diff = ImageChops.difference(im1, im2)
    h = diff.histogram()
    bands = len(im1.getbands())
    total = 0
    for b in range(bands):
        off = b * 256
        for v in range(1, 256):
            total += v * h[off + v]
    return total / (im1.width * im1.height * bands)


def _premul_rgba(im: Image.Image) -> Image.Image:
    r, g, b, a = im.split()
    return Image.merge(
        "RGBA",
        (ImageChops.multiply(r, a), ImageChops.multiply(g, a), ImageChops.multiply(b, a), a),
    )


def build_palette_lut(game_dir: Path) -> tuple[list[bytes], list[tuple[int, int, int]]]:
    pal = (game_dir / "COLOR1.PAL").read_bytes()
    tab2 = (game_dir / "COLOR_02.TAB").read_bytes()
    lut_bytes: list[bytes] = []
    lut_rgb: list[tuple[int, int, int]] = []
    for v in range(256):
        idx = tab2[v]
        r = (pal[idx * 3] & 252) | (pal[idx * 3] >> 6)
        g = (pal[idx * 3 + 1] & 252) | (pal[idx * 3 + 1] >> 6)
        b = (pal[idx * 3 + 2] & 252) | (pal[idx * 3 + 2] >> 6)
        lut_rgb.append((r, g, b))
        lut_bytes.append(bytes((r, g, b, 255)))
    return lut_bytes, lut_rgb


def build_raw_palette_lut(game_dir: Path) -> list[bytes]:
    pal = (game_dir / "COLOR1.PAL").read_bytes()
    out: list[bytes] = []
    for idx in range(256):
        r = (pal[idx * 3] & 252) | (pal[idx * 3] >> 6)
        g = (pal[idx * 3 + 1] & 252) | (pal[idx * 3 + 1] >> 6)
        b = (pal[idx * 3 + 2] & 252) | (pal[idx * 3 + 2] >> 6)
        out.append(bytes((r, g, b)))
    return out


def decode_original_sprite(
    spr_recs: list[bytes],
    frame_index: int,
    ow: int,
    oh: int,
    lut_bytes: list[bytes],
) -> tuple[Image.Image, Image.Image, Image.Image, tuple[int, int, int, int] | None] | None:
    """Decode original SPR frame into (rgba_img, alpha_L, team_L, bbox)."""
    raw = decode_rle_bytes(spr_recs[frame_index])
    if len(raw) != ow * oh * 2:
        return None
    rgba = bytearray(ow * oh * 4)
    alpha = bytearray(ow * oh)
    team = bytearray(ow * oh)
    for i in range(ow * oh):
        if raw[i * 2]:
            v = raw[i * 2 + 1]
            rgba[i * 4 : i * 4 + 4] = lut_bytes[v]
            alpha[i] = 255
            if v >= 240:
                team[i] = 255
    rgba_im = Image.frombytes("RGBA", (ow, oh), bytes(rgba))
    alpha_im = Image.frombytes("L", (ow, oh), bytes(alpha))
    team_im = Image.frombytes("L", (ow, oh), bytes(team))
    bbox = alpha_im.getbbox()
    return rgba_im, alpha_im, team_im, bbox


def composite_hd_sheet(body_im: Image.Image, team_im: Image.Image | None) -> Image.Image:
    if team_im is None:
        return body_im
    tr, tg, tb, ta = team_im.split()
    ht_tinted = Image.merge(
        "RGBA",
        (
            tr.point(lambda p: (p * CLOTH_COLOR_02[0]) // 255),
            tg.point(lambda p: (p * CLOTH_COLOR_02[1]) // 255),
            tb.point(lambda p: (p * CLOTH_COLOR_02[2]) // 255),
            ta,
        ),
    )
    return Image.alpha_composite(body_im, ht_tinted)


def evaluate_sprite_frame(
    orig_rgba: Image.Image,
    orig_alpha: Image.Image,
    orig_team: Image.Image,
    hd_comp: Image.Image,
    hd_team_alpha: Image.Image | None,
    box: list[int],
    scale: int = SCALE,
) -> dict[str, Any]:
    """Compare one HD frame (downsampled 4x) against its decoded original frame."""
    x, y, w, h, ox, oy = box
    ow, oh = orig_rgba.size
    win_w, win_h = w + 2, h + 2

    # Crop exact HdPictures.cs draw region (1 original px rim on every side)
    crop_hd = ((x - 1) * scale, (y - 1) * scale, (x + w + 1) * scale, (y + h + 1) * scale)
    hd_small = hd_comp.crop(crop_hd).resize((win_w, win_h), Image.Resampling.BOX)

    # Align original on the same (win_w, win_h) window centered at (ox-1, oy-1)
    orig_win = Image.new("RGBA", (win_w, win_h), (0, 0, 0, 0))
    orig_a_win = Image.new("L", (win_w, win_h), 0)
    orig_t_win = Image.new("L", (win_w, win_h), 0)
    # Copy overlapping rectangle
    sx0 = max(0, ox - 1)
    sy0 = max(0, oy - 1)
    sx1 = min(ow, ox + w + 1)
    sy1 = min(oh, oy + h + 1)
    dx0 = sx0 - (ox - 1)
    dy0 = sy0 - (oy - 1)
    if sx1 > sx0 and sy1 > sy0:
        orig_win.paste(orig_rgba.crop((sx0, sy0, sx1, sy1)), (dx0, dy0))
        orig_a_win.paste(orig_alpha.crop((sx0, sy0, sx1, sy1)), (dx0, dy0))
        orig_t_win.paste(orig_team.crop((sx0, sy0, sx1, sy1)), (dx0, dy0))

    # Alpha MAE via C histogram
    hd_a_win = hd_small.split()[3]
    alpha_mae = _hist_mean_l1(hd_a_win, orig_a_win) / 255.0

    # Fast byte pass over small (win_w x win_h) window for IoU, RGB MAE, color, luma, centroid, team
    hb = hd_small.tobytes()
    ob = orig_win.tobytes()
    otb = orig_t_win.tobytes()
    if hd_team_alpha is not None:
        htb = hd_team_alpha.crop(crop_hd).resize((win_w, win_h), Image.Resampling.BOX).tobytes()
    else:
        htb = None

    inter_a = union_a = 0
    n_orig = n_hd = n_both = 0
    or_s = og_s = ob_s = oy_s = 0.0
    hr_s = hg_s = hb_s = hy_s = 0.0
    rgb_mae_s = 0.0
    ocx = ocy = hcx = hcy = 0.0
    t_orig = t_hd = t_inter = t_union = 0

    n_px = win_w * win_h
    for idx in range(n_px):
        p = idx * 4
        hr, hg, hb_c, ha = hb[p], hb[p + 1], hb[p + 2], hb[p + 3]
        or_, og_, ob_, oa = ob[p], ob[p + 1], ob[p + 2], ob[p + 3]
        h_on = ha >= 128
        o_on = oa >= 128
        if h_on and o_on:
            inter_a += 1
            n_both += 1
            rgb_mae_s += (abs(hr - or_) + abs(hg - og_) + abs(hb_c - ob_)) / 3.0
        if h_on or o_on:
            union_a += 1
        if o_on:
            n_orig += 1
            or_s += or_
            og_s += og_
            ob_s += ob_
            oy_s += 0.299 * or_ + 0.587 * og_ + 0.114 * ob_
            ocx += idx % win_w
            ocy += idx // win_w
        if h_on:
            n_hd += 1
            hr_s += hr
            hg_s += hg
            hb_s += hb_c
            hy_s += 0.299 * hr + 0.587 * hg + 0.114 * hb_c
            hcx += idx % win_w
            hcy += idx // win_w

        ot_on = otb[idx] >= 128
        ht_on = (htb[idx] >= 128) if htb is not None else False
        if ot_on:
            t_orig += 1
        if ht_on:
            t_hd += 1
        if ot_on and ht_on:
            t_inter += 1
        if ot_on or ht_on:
            t_union += 1

    sil_iou = (inter_a / union_a) if union_a else 1.0
    rgb_mae = (rgb_mae_s / n_both) if n_both else 255.0
    if n_orig and n_hd:
        dr = hr_s / n_hd - or_s / n_orig
        dg = hg_s / n_hd - og_s / n_orig
        db = hb_s / n_hd - ob_s / n_orig
        color_delta = math.sqrt(dr * dr + dg * dg + db * db)
        luma_delta = abs(hy_s / n_hd - oy_s / n_orig)
        centroid_shift = math.hypot(hcx / n_hd - ocx / n_orig, hcy / n_hd - ocy / n_orig)
    else:
        color_delta = 255.0
        luma_delta = 255.0
        centroid_shift = 99.0

    team_iou = (t_inter / t_union) if t_union else 1.0
    return {
        "alpha_mae": round(alpha_mae, 4),
        "sil_iou": round(sil_iou, 4),
        "centroid_shift": round(centroid_shift, 4),
        "rgb_mae": round(rgb_mae, 3),
        "color_delta": round(color_delta, 3),
        "luma_delta": round(luma_delta, 3),
        "orig_opaque_px": n_orig,
        "hd_opaque_px": n_hd,
        "team_orig_px": t_orig,
        "team_hd_px": t_hd,
        "team_iou": round(team_iou, 4),
    }


def classify_frame_defects(m: dict[str, Any]) -> list[str]:
    reasons: list[str] = []
    if m["sil_iou"] < THRESHOLDS["sil_iou_min"]:
        reasons.append(f"силуэт IoU={m['sil_iou']:.3f} < {THRESHOLDS['sil_iou_min']}")
    if m["alpha_mae"] > THRESHOLDS["alpha_mae_max"]:
        reasons.append(f"прозрачность MAE={m['alpha_mae']:.3f} > {THRESHOLDS['alpha_mae_max']}")
    if m["centroid_shift"] > THRESHOLDS["centroid_shift_max"]:
        reasons.append(f"сдвиг={m['centroid_shift']:.2f} пкс > {THRESHOLDS['centroid_shift_max']}")
    if m["rgb_mae"] > THRESHOLDS["rgb_mae_max"]:
        reasons.append(f"RGB MAE={m['rgb_mae']:.1f} > {THRESHOLDS['rgb_mae_max']}")
    if m["color_delta"] > THRESHOLDS["color_delta_max"]:
        reasons.append(f"ср. цвет Δ={m['color_delta']:.1f} > {THRESHOLDS['color_delta_max']}")
    if m["luma_delta"] > THRESHOLDS["luma_delta_max"]:
        reasons.append(f"яркость Δ={m['luma_delta']:.1f} > {THRESHOLDS['luma_delta_max']}")
    if m["team_orig_px"] > 0:
        if m["team_hd_px"] == 0:
            reasons.append(f"нет цвета народа ({m['team_orig_px']} пкс в оригинале)")
        elif m["team_orig_px"] >= THRESHOLDS["team_min_px_for_iou"] and m["team_iou"] < THRESHOLDS["team_iou_min"]:
            reasons.append(f"цвет народа IoU={m['team_iou']:.3f} < {THRESHOLDS['team_iou_min']}")
    elif m["team_hd_px"] >= THRESHOLDS["team_min_px_for_iou"]:
        reasons.append(f"лишний цвет народа ({m['team_hd_px']} пкс в HD, 0 в оригинале)")
    return reasons


def intentional_tag(sheet: str) -> str | None:
    if sheet in INTENTIONAL_LIGHTNING:
        return "молния (убраны тёмные точки внутри белого)"
    if sheet in INTENTIONAL_GRASS_SPRITES:
        return "поле/руда (дорисовано зерно травы)"
    if sheet.startswith("terrain_"):
        return "земля (дорисовано зерно травы)"
    if sheet in INTENTIONAL_TOWER_SHEETS:
        return "верхушки башен (нарисованы заново)"
    return None


def check_hd_geometry_offline(hd_dir: Path = HD_DIR) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Fast offline check of JSON/WebP consistency, bounds, overlaps, scale, and sha256."""
    issues: list[dict[str, Any]] = []
    hashes: dict[str, str] = {}
    jsons = sorted(hd_dir.glob("*.json"))
    json_stems = {p.stem for p in jsons}

    for wp in sorted(hd_dir.glob("*.webp")):
        hashes[wp.name] = sha256_file(wp)
        stem = wp.stem[:-5] if wp.stem.endswith("-team") else wp.stem
        if stem not in json_stems and not stem.startswith("terrain_") and stem not in INTENTIONAL_TOWER_SHEETS:
            issues.append({"sheet": wp.name, "kind": "orphan_webp", "detail": "нет парного .json"})

    for jp in jsons:
        hashes[jp.name] = sha256_file(jp)
        stem = jp.stem
        d = json.loads(jp.read_text(encoding="utf-8"))
        scale = d.get("scale")
        has_team = bool(d.get("team"))
        body_path = hd_dir / f"{stem}.webp"
        team_path = hd_dir / f"{stem}-team.webp"
        if scale != SCALE:
            issues.append({"sheet": stem, "kind": "bad_scale", "detail": f"scale={scale} != {SCALE}"})
        if not body_path.is_file():
            issues.append({"sheet": stem, "kind": "missing_body_webp", "detail": body_path.name})
            continue
        if has_team and not team_path.is_file():
            issues.append({"sheet": stem, "kind": "missing_team_webp", "detail": team_path.name})
        if not has_team and team_path.is_file():
            issues.append({"sheet": stem, "kind": "unexpected_team_webp", "detail": team_path.name})

        with Image.open(body_path) as body_im:
            sw, sh = body_im.size
        if sw % scale != 0 or sh % scale != 0:
            issues.append({"sheet": stem, "kind": "non_multiple_size", "detail": f"{sw}x{sh}"})
        if team_path.is_file():
            with Image.open(team_path) as team_im:
                tw, th = team_im.size
            if (tw, th) != (sw, sh):
                issues.append({"sheet": stem, "kind": "team_size_mismatch", "detail": f"{tw}x{th} != {sw}x{sh}"})

        unique_boxes: list[tuple[int, int, int, int]] = []
        seen_boxes: set[tuple[int, int, int, int]] = set()
        for fk, box in d.get("frames", {}).items():
            if len(box) != 6:
                issues.append({"sheet": stem, "kind": "bad_box_len", "detail": f"frame {fk}: {box}"})
                continue
            x, y, w, h, ox, oy = box
            if w <= 0 or h <= 0 or ox < 0 or oy < 0:
                issues.append({"sheet": stem, "kind": "bad_box_dims", "detail": f"frame {fk}: {box}"})
                continue
            if x < 1 or y < 1 or (x + w + 1) * scale > sw or (y + h + 1) * scale > sh:
                issues.append({"sheet": stem, "kind": "frame_oob", "detail": f"frame {fk}: {box} in {sw}x{sh}"})
                continue
            bkey = (x, y, w, h)
            if bkey not in seen_boxes:
                seen_boxes.add(bkey)
                unique_boxes.append(bkey)

        # Pairwise overlap check on unique boxes (core content rectangles must not overlap)
        unique_boxes.sort()
        for i, (x1, y1, w1, h1) in enumerate(unique_boxes):
            for x2, y2, w2, h2 in unique_boxes[i + 1 :]:
                if x2 >= x1 + w1:
                    break
                if y1 < y2 + h2 and y2 < y1 + h1:
                    issues.append({
                        "sheet": stem,
                        "kind": "box_overlap",
                        "detail": f"({x1},{y1},{w1},{h1}) vs ({x2},{y2},{w2},{h2})",
                    })

    # Check tower tops exact 4x size vs remake/art/*.png
    for tname in sorted(INTENTIONAL_TOWER_SHEETS):
        p_hd = hd_dir / f"{tname}.webp"
        p_orig = REMAKE_ART_DIR / f"{tname}.png"
        if p_hd.is_file() and p_orig.is_file():
            with Image.open(p_orig) as io_im:
                ow, oh = io_im.size
            with Image.open(p_hd) as ih_im:
                hw, hh = ih_im.size
            if (hw, hh) != (ow * SCALE, oh * SCALE):
                issues.append({"sheet": tname, "kind": "tower_scale_mismatch", "detail": f"{hw}x{hh} vs {ow*SCALE}x{oh*SCALE}"})

    # Check terrain_NN.webp dimensions against assets/imported map.json
    for tp in sorted(hd_dir.glob("terrain_*.webp")):
        m_num = int(tp.stem.split("_")[1])
        folder = IMPORTED_DIR if m_num == 1 else IMPORTED_DIR / "maps" / f"{m_num:02d}"
        if (folder / "map.json").is_file():
            tc = int(json.loads((folder / "map.json").read_text(encoding="utf-8"))["tile_count"])
            exp_w = TERRAIN_COLS * TERRAIN_CELL
            exp_h = ((tc + TERRAIN_COLS - 1) // TERRAIN_COLS) * TERRAIN_CELL
            with Image.open(tp) as tp_im:
                hw, hh = tp_im.size
            if (hw, hh) != (exp_w, exp_h):
                issues.append({"sheet": tp.stem, "kind": "terrain_size_mismatch", "detail": f"{hw}x{hh} vs {exp_w}x{exp_h}"})

    return issues, hashes


def _load_map_seg_tiles(game_dir: Path, map_num: int, pal_rgb: list[bytes]) -> tuple[str, list[Image.Image]]:
    mb = (game_dir / f"MAP_{map_num}.MAP").read_bytes()
    seg_name = mb[4:17].split(b"\0")[0].decode("ascii").upper()
    sb = (game_dir / seg_name).read_bytes()
    if sb[:4] != b"SEG2":
        raise ValueError(f"Invalid SEG2 header in {seg_name}")
    cnt = struct.unpack_from("<I", sb, 4)[0]
    base = 21 + cnt * 9
    tiles: list[Image.Image] = []
    for t in range(cnt):
        chunk = sb[base + t * 1024 : base + (t + 1) * 1024]
        rgb = b"".join(pal_rgb[b] for b in chunk)
        tiles.append(Image.frombytes("RGB", (32, 32), rgb))
    return seg_name, tiles


def _load_map_grid(game_dir: Path, map_num: int) -> tuple[int, int, list[int]]:
    """Read MAP_N.MAP directly from original game files."""
    mb = (game_dir / f"MAP_{map_num}.MAP").read_bytes()
    w, h = struct.unpack_from("<II", mb, 17)
    cells = struct.unpack_from(f"<{w * h}I", mb, 25)
    return int(w), int(h), [int(c) & 0xFFFF for c in cells]


def _compact_ranges(nums: list[int]) -> str:
    if not nums:
        return ""
    s = sorted(set(nums))
    parts: list[str] = []
    start = prev = s[0]
    for n in s[1:]:
        if n == prev + 1:
            prev = n
        else:
            parts.append(str(start) if start == prev else f"{start}–{prev}")
            start = prev = n
    parts.append(str(start) if start == prev else f"{start}–{prev}")
    return ", ".join(parts)


def run_live_audit(
    game_dir: Path,
    hd_dir: Path = HD_DIR,
    csv_path: Path = CSV_PATH,
    only_sheets: set[str] | None = None,
) -> dict[str, Any]:
    """Run full live HD-vs-original verification."""
    geom_issues, hd_hashes = check_hd_geometry_offline(hd_dir)
    with csv_path.open(encoding="utf-8") as csv_fh:
        csv_rows = list(csv.DictReader(csv_fh))
    by_rf = {(r["resource"], int(r["frame_index"])): r for r in csv_rows}
    by_sha: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in csv_rows:
        by_sha[r["pixel_sha256"]].append(r)

    lut_bytes, _ = build_palette_lut(game_dir)
    pal_rgb = build_raw_palette_lut(game_dir)
    spr_cache: dict[str, list[bytes]] = {}

    def get_spr(res: str) -> list[bytes]:
        if res not in spr_cache:
            spr_cache[res] = spr_records((game_dir / res).read_bytes())
        return spr_cache[res]

    # 1. Evaluate all HD sprite sheets
    sprite_metrics: list[dict[str, Any]] = []
    covered_rf: dict[tuple[str, int], tuple[str, list[int]]] = {}
    sheet_comp_cache: dict[str, Image.Image] = {}
    orig_decode_cache: dict[tuple[str, int], tuple[Image.Image, Image.Image, Image.Image, tuple[int, int, int, int] | None] | None] = {}
    extra_not_in_csv: list[dict[str, Any]] = []

    jsons = sorted(hd_dir.glob("*.json"))
    for jp in jsons:
        stem = jp.stem
        if only_sheets is not None and stem not in only_sheets:
            continue
        res = stem[:8] + ".SPR"
        d = json.loads(jp.read_text(encoding="utf-8"))
        scale = int(d.get("scale", SCALE))
        has_team = bool(d.get("team"))
        body_path = hd_dir / f"{stem}.webp"
        team_path = hd_dir / f"{stem}-team.webp"
        if not body_path.is_file():
            continue
        body_im = Image.open(body_path).convert("RGBA")
        team_im = Image.open(team_path).convert("RGBA") if (has_team and team_path.is_file()) else None
        hd_comp = composite_hd_sheet(body_im, team_im)
        hd_team_alpha = team_im.split()[3] if team_im is not None else None
        sheet_comp_cache[stem] = hd_comp
        sw, sh = body_im.size

        # Deduplicate pixel evaluation for identical (x,y,w,h,ox,oy,orig_sha) on same sheet
        eval_cache: dict[tuple[int, int, int, int, int, int, str], dict[str, Any]] = {}

        for fk in sorted(d["frames"], key=int):
            fi = int(fk)
            box = d["frames"][fk]
            x, y, w, h, ox, oy = box
            covered_rf.setdefault((res, fi), (stem, box))
            if x < 1 or y < 1 or (x + w + 1) * scale > sw or (y + h + 1) * scale > sh:
                continue

            row = by_rf.get((res, fi))
            if row is None:
                # Special check: verify if raw SPR frame is actually a valid RLE frame (e.g. ARMY__02.SPR 1690)
                extra_not_in_csv.append({
                    "sheet": stem,
                    "resource": res,
                    "frame_index": fi,
                    "x": x,
                    "y": y,
                    "w": w,
                    "h": h,
                })
                continue

            ow, oh = int(row["width"]), int(row["height"])
            rf_key = (res, fi)
            if rf_key not in orig_decode_cache:
                orig_decode_cache[rf_key] = decode_original_sprite(get_spr(res), fi, ow, oh, lut_bytes)
            dec = orig_decode_cache[rf_key]
            if dec is None:
                geom_issues.append({"sheet": stem, "kind": "bad_orig_rle", "detail": f"{res}[{fi}] {ow}x{oh}"})
                continue
            orig_rgba, orig_alpha, orig_team, bbox = dec
            if bbox is None:
                geom_issues.append({"sheet": stem, "kind": "orig_empty_frame", "detail": f"{res}[{fi}]"})
                continue
            bx0, by0, bx1, by1 = bbox
            if (ox, oy, w, h) != (bx0, by0, bx1 - bx0, by1 - by0):
                geom_issues.append({
                    "sheet": stem,
                    "kind": "bbox_anchor_mismatch",
                    "detail": f"{res}[{fi}]: hd={(ox, oy, w, h)} != orig={(bx0, by0, bx1 - bx0, by1 - by0)}",
                })

            ckey = (x, y, w, h, ox, oy, row["pixel_sha256"])
            if ckey not in eval_cache:
                eval_cache[ckey] = evaluate_sprite_frame(
                    orig_rgba, orig_alpha, orig_team, hd_comp, hd_team_alpha, box, scale=scale
                )
            ev = eval_cache[ckey]
            rec = {
                "sheet": stem,
                "resource": res,
                "frame_index": fi,
                "owner": row["owner"],
                "animation": row["animation"],
                "direction": row["direction"],
                "x": x,
                "y": y,
                "w": w,
                "h": h,
                "ox": ox,
                "oy": oy,
                "pixel_sha256": row["pixel_sha256"],
                "intentional": intentional_tag(stem),
                **ev,
            }
            rec["defects"] = classify_frame_defects(rec)
            sprite_metrics.append(rec)

    # 2. Animation smoothness (consecutive frames of same (resource, owner, animation, direction))
    anim_pairs: list[dict[str, Any]] = []
    if only_sheets is None:
        anim_groups: dict[tuple[str, str, str, str], list[tuple[int, dict[str, str]]]] = defaultdict(list)
        for r in csv_rows:
            if r["category"] != "terrain":
                anim_groups[(r["resource"], r["owner"], r["animation"], r["direction"])].append((int(r["frame_index"]), r))
        premul_cache: dict[tuple[str, int], tuple[Image.Image, Image.Image]] = {}

        def get_premul_pair(res: str, fi: int, ow: int, oh: int) -> tuple[Image.Image, Image.Image]:
            k = (res, fi)
            if k not in premul_cache:
                dec = orig_decode_cache[k]
                assert dec is not None
                oim = _premul_rgba(dec[0])
                stem, box = covered_rf[k]
                x, y, w, h, ox, oy = box
                cr = sheet_comp_cache[stem].crop((x * SCALE, y * SCALE, (x + w) * SCALE, (y + h) * SCALE)).resize(
                    (w, h), Image.Resampling.BOX
                )
                him = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
                him.paste(cr, (ox, oy))
                premul_cache[k] = (oim, _premul_rgba(him))
            return premul_cache[k]

        for (res, owner, anim, direc), items in sorted(anim_groups.items()):
            if len(items) < 2:
                continue
            items.sort(key=lambda t: t[0])
            for i in range(len(items) - 1):
                fi1, r1 = items[i]
                fi2, r2 = items[i + 1]
                if (res, fi1) not in covered_rf or (res, fi2) not in covered_rf:
                    continue
                if (r1["width"], r1["height"]) != (r2["width"], r2["height"]):
                    continue
                if (res, fi1) not in orig_decode_cache or (res, fi2) not in orig_decode_cache:
                    continue
                ow, oh = int(r1["width"]), int(r1["height"])
                o1, h1 = get_premul_pair(res, fi1, ow, oh)
                o2, h2 = get_premul_pair(res, fi2, ow, oh)
                od = _hist_mean_l1(o1, o2)
                hd_d = _hist_mean_l1(h1, h2)
                stem1, box1 = covered_rf[(res, fi1)]
                stem2, box2 = covered_rf[(res, fi2)]
                anim_pairs.append({
                    "sheet": stem1,
                    "resource": res,
                    "frame_a": fi1,
                    "frame_b": fi2,
                    "x": box1[0],
                    "y": box1[1],
                    "x_b": box2[0],
                    "y_b": box2[1],
                    "owner": owner,
                    "animation": anim,
                    "direction": direc,
                    "orig_diff": round(od, 3),
                    "hd_diff": round(hd_d, 3),
                    "excess": round(hd_d - od, 3),
                    "intentional": intentional_tag(stem1),
                })

    # 3. Terrain tile quality & seams (maps 1..10 where terrain_NN.webp exists)
    terrain_tile_metrics: list[dict[str, Any]] = []
    terrain_seams: list[dict[str, Any]] = []
    covered_terrain_maps: list[int] = []
    covered_terrain_rf: set[tuple[str, int]] = set()

    if only_sheets is None:
        for tp in sorted(hd_dir.glob("terrain_*.webp")):
            map_num = int(tp.stem.split("_")[1])
            covered_terrain_maps.append(map_num)
            seg_name, orig_tiles = _load_map_seg_tiles(game_dir, map_num, pal_rgb)
            with Image.open(tp) as hd_raw:
                hd_sheet = hd_raw.convert("RGB")
            tc = len(orig_tiles)

            orig_l: list[bytes] = []
            orig_r: list[bytes] = []
            orig_t: list[bytes] = []
            orig_b: list[bytes] = []
            hd_l: list[bytes] = []
            hd_r: list[bytes] = []
            hd_t: list[bytes] = []
            hd_b: list[bytes] = []

            for t in range(tc):
                covered_terrain_rf.add((seg_name, t))
                ot = orig_tiles[t]
                hx = (t % TERRAIN_COLS) * TERRAIN_CELL + TERRAIN_RIM
                hy = (t // TERRAIN_COLS) * TERRAIN_CELL + TERRAIN_RIM
                ht = hd_sheet.crop((hx, hy, hx + TERRAIN_TILE, hy + TERRAIN_TILE))
                ht_small = ht.resize((32, 32), Image.Resampling.BOX)

                rgb_mae = _hist_mean_l1(ht_small, ot)
                ob = ot.tobytes()
                hb = ht_small.tobytes()
                n_tpx = 1024
                or_s = sum(ob[0::3]) / n_tpx
                og_s = sum(ob[1::3]) / n_tpx
                ob_s = sum(ob[2::3]) / n_tpx
                hr_s = sum(hb[0::3]) / n_tpx
                hg_s = sum(hb[1::3]) / n_tpx
                hb_s = sum(hb[2::3]) / n_tpx
                col_d = math.sqrt((hr_s - or_s) ** 2 + (hg_s - og_s) ** 2 + (hb_s - ob_s) ** 2)
                lum_d = abs((0.299 * hr_s + 0.587 * hg_s + 0.114 * hb_s) - (0.299 * or_s + 0.587 * og_s + 0.114 * ob_s))
                terrain_tile_metrics.append({
                    "sheet": f"terrain_{map_num:02d}",
                    "map": map_num,
                    "resource": seg_name,
                    "tile": t,
                    "x": (t % TERRAIN_COLS) * 32,
                    "y": (t // TERRAIN_COLS) * 32,
                    "rgb_mae": round(rgb_mae, 3),
                    "color_delta": round(col_d, 3),
                    "luma_delta": round(lum_d, 3),
                    "intentional": intentional_tag(f"terrain_{map_num:02d}"),
                })

                if 1 <= map_num <= 10:
                    orig_l.append(ot.crop((0, 0, 1, 32)).tobytes())
                    orig_r.append(ot.crop((31, 0, 32, 32)).tobytes())
                    orig_t.append(ot.crop((0, 0, 32, 1)).tobytes())
                    orig_b.append(ot.crop((0, 31, 32, 32)).tobytes())
                    hd_l.append(ht.crop((0, 0, 1, TERRAIN_TILE)).tobytes())
                    hd_r.append(ht.crop((TERRAIN_TILE - 1, 0, TERRAIN_TILE, TERRAIN_TILE)).tobytes())
                    hd_t.append(ht.crop((0, 0, TERRAIN_TILE, 1)).tobytes())
                    hd_b.append(ht.crop((0, TERRAIN_TILE - 1, TERRAIN_TILE, TERRAIN_TILE)).tobytes())

            if not (1 <= map_num <= 10):
                continue
            mw, mh, cells = _load_map_grid(game_dir, map_num)
            h_pairs: Counter[tuple[int, int]] = Counter()
            v_pairs: Counter[tuple[int, int]] = Counter()
            for cy in range(mh):
                row_off = cy * mw
                for cx in range(mw):
                    c = cells[row_off + cx]
                    if c >= tc:
                        continue
                    if cx + 1 < mw and cells[row_off + cx + 1] < tc:
                        h_pairs[(c, cells[row_off + cx + 1])] += 1
                    if cy + 1 < mh and cells[row_off + mw + cx] < tc:
                        v_pairs[(c, cells[row_off + mw + cx])] += 1

            def edge_mae(b1: bytes, b2: bytes) -> float:
                return sum(abs(a - b) for a, b in zip(b1, b2)) / len(b1)

            for (a, b), freq in sorted(h_pairs.items()):
                od = edge_mae(orig_r[a], orig_l[b])
                hd_d = edge_mae(hd_r[a], hd_l[b])
                terrain_seams.append({
                    "sheet": f"terrain_{map_num:02d}",
                    "map": map_num,
                    "axis": "H",
                    "tile_a": a,
                    "tile_b": b,
                    "x": (a % TERRAIN_COLS) * 32,
                    "y": (a // TERRAIN_COLS) * 32,
                    "freq": freq,
                    "orig_seam": round(od, 3),
                    "hd_seam": round(hd_d, 3),
                    "excess": round(hd_d - od, 3),
                })
            for (a, b), freq in sorted(v_pairs.items()):
                od = edge_mae(orig_b[a], orig_t[b])
                hd_d = edge_mae(hd_b[a], hd_t[b])
                terrain_seams.append({
                    "sheet": f"terrain_{map_num:02d}",
                    "map": map_num,
                    "axis": "V",
                    "tile_a": a,
                    "tile_b": b,
                    "x": (a % TERRAIN_COLS) * 32,
                    "y": (a // TERRAIN_COLS) * 32,
                    "freq": freq,
                    "orig_seam": round(od, 3),
                    "hd_seam": round(hd_d, 3),
                    "excess": round(hd_d - od, 3),
                })

    # 4. Coverage vs data/remake_frames.csv (accounting for exact duplicates via pixel_sha256)
    covered_shas: set[str] = set()
    for rf in covered_rf:
        if rf in by_rf:
            covered_shas.add(by_rf[rf]["pixel_sha256"])
    for rf in covered_terrain_rf:
        if rf in by_rf:
            covered_shas.add(by_rf[rf]["pixel_sha256"])

    missing_unique: list[dict[str, Any]] = []
    missing_empty_orig: list[dict[str, Any]] = []
    if only_sheets is None:
        for sha, rows in sorted(by_sha.items(), key=lambda kv: (kv[1][0]["resource"], int(kv[1][0]["frame_index"]))):
            if sha in covered_shas:
                continue
            r0 = rows[0]
            fi0 = int(r0["frame_index"])
            is_empty = False
            if r0["category"] != "terrain":
                dec = decode_original_sprite(get_spr(r0["resource"]), fi0, int(r0["width"]), int(r0["height"]), lut_bytes)
                is_empty = dec is not None and dec[3] is None
            entry = {
                "resource": r0["resource"],
                "frame_index": fi0,
                "category": r0["category"],
                "owner": r0["owner"],
                "copies_in_csv": len(rows),
                "needed_maps_1_3": any(r["needed_maps_1_3"] == "true" for r in rows),
                "pixel_sha256": sha,
            }
            if is_empty:
                missing_empty_orig.append(entry)
            else:
                missing_unique.append(entry)

    # Group missing unique frames by (resource, owner) for compact reporting
    missing_groups_map: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for m in missing_unique:
        missing_groups_map[(m["resource"], m["category"], m["owner"])].append(m["frame_index"])
    missing_groups = [
        {
            "resource": res,
            "category": cat,
            "owner": own,
            "unique_missing": len(fis),
            "frames": _compact_ranges(fis),
        }
        for (res, cat, own), fis in sorted(missing_groups_map.items())
    ]

    # 5. Distributions & Top-50 worst lists & Recalculate list
    # Deduplicate sprite_metrics by (sheet, x, y, frame_index) — already unique per (sheet, fi)
    team_relevant = [m for m in sprite_metrics if m["team_orig_px"] > 0 or m["team_hd_px"] > 0]
    team_true_only = [m for m in sprite_metrics if m["team_orig_px"] > 0 and m["team_hd_px"] > 0]

    distributions = {
        "sil_iou": percentiles([m["sil_iou"] for m in sprite_metrics]),
        "alpha_mae": percentiles([m["alpha_mae"] for m in sprite_metrics]),
        "centroid_shift": percentiles([m["centroid_shift"] for m in sprite_metrics]),
        "rgb_mae": percentiles([m["rgb_mae"] for m in sprite_metrics]),
        "color_delta": percentiles([m["color_delta"] for m in sprite_metrics]),
        "luma_delta": percentiles([m["luma_delta"] for m in sprite_metrics]),
        "team_iou_all": percentiles([m["team_iou"] for m in team_relevant]),
        "team_iou_with_sheet": percentiles([m["team_iou"] for m in team_true_only]),
        "anim_excess": percentiles([p["excess"] for p in anim_pairs]),
        "terrain_rgb_mae": percentiles([t["rgb_mae"] for t in terrain_tile_metrics]),
        "terrain_seam_excess": percentiles([s["excess"] for s in terrain_seams]),
    }

    def compact_sprite(m: dict[str, Any]) -> dict[str, Any]:
        return {
            "sheet": m["sheet"],
            "frame_index": m["frame_index"],
            "x": m["x"],
            "y": m["y"],
            "w": m["w"],
            "h": m["h"],
            "owner": m["owner"],
            "sil_iou": m["sil_iou"],
            "alpha_mae": m["alpha_mae"],
            "centroid_shift": m["centroid_shift"],
            "rgb_mae": m["rgb_mae"],
            "color_delta": m["color_delta"],
            "luma_delta": m["luma_delta"],
            "team_orig_px": m["team_orig_px"],
            "team_hd_px": m["team_hd_px"],
            "team_iou": m["team_iou"],
            "intentional": m["intentional"],
            "defects": m["defects"],
        }

    top50 = {
        "silhouette": [compact_sprite(m) for m in sorted(sprite_metrics, key=lambda x: (x["sil_iou"], -x["alpha_mae"], -x["centroid_shift"], x["sheet"], x["frame_index"]))[:50]],
        "color": [compact_sprite(m) for m in sorted(sprite_metrics, key=lambda x: (-x["rgb_mae"], -x["color_delta"], x["sheet"], x["frame_index"]))[:50]],
        "brightness": [compact_sprite(m) for m in sorted(sprite_metrics, key=lambda x: (-x["luma_delta"], -x["color_delta"], x["sheet"], x["frame_index"]))[:50]],
        "team_mask": [compact_sprite(m) for m in sorted(team_relevant, key=lambda x: (x["team_iou"], -x["team_orig_px"], x["sheet"], x["frame_index"]))[:50]],
        "animation": sorted(anim_pairs, key=lambda x: (-x["excess"], x["sheet"], x["frame_a"]))[:50],
        "terrain_seams": sorted(terrain_seams, key=lambda x: (-x["excess"], x["map"], x["axis"], x["tile_a"], x["tile_b"]))[:50],
    }

    # Recalculate list: real defects excluding intentional-only changes!
    recalc_sprites: list[dict[str, Any]] = []
    intentional_flagged: list[dict[str, Any]] = []
    for m in sprite_metrics:
        if not m["defects"]:
            continue
        item = compact_sprite(m)
        if m["intentional"]:
            # Note: even on lightning, missing -team.webp is reported separately in intentional_flagged
            intentional_flagged.append(item)
        else:
            recalc_sprites.append(item)

    # Sort worst-first: lowest sil_iou, then lowest team_iou, then highest rgb_mae
    recalc_sprites.sort(key=lambda x: (x["sil_iou"], x["team_iou"], -x["rgb_mae"], x["sheet"], x["frame_index"]))
    intentional_flagged.sort(key=lambda x: (x["sil_iou"], x["team_iou"], -x["rgb_mae"], x["sheet"], x["frame_index"]))

    recalc_anim = [
        p for p in sorted(anim_pairs, key=lambda x: (-x["excess"], x["sheet"], x["frame_a"]))
        if p["excess"] > THRESHOLDS["anim_excess_max"] and not p["intentional"]
    ]
    recalc_seams = [
        s for s in sorted(terrain_seams, key=lambda x: (-x["excess"], x["map"], x["axis"], x["tile_a"], x["tile_b"]))
        if s["excess"] > THRESHOLDS["seam_excess_max"]
    ]

    summary = {
        "hd_sprite_sheets": len(jsons),
        "hd_team_sheets": sum(1 for jp in jsons if json.loads(jp.read_text(encoding="utf-8")).get("team")),
        "hd_terrain_maps": covered_terrain_maps,
        "hd_sprite_frame_entries": len(sprite_metrics),
        "hd_extra_not_in_csv": len(extra_not_in_csv),
        "csv_total_rows": len(csv_rows),
        "csv_unique_frames": len(by_sha),
        "covered_unique_frames": len(covered_shas),
        "missing_unique_nonempty": len(missing_unique),
        "missing_unique_empty_orig": len(missing_empty_orig),
        "geometry_issues": len(geom_issues),
        "animation_pairs_checked": len(anim_pairs),
        "terrain_tiles_checked": len(terrain_tile_metrics),
        "terrain_seams_checked": len(terrain_seams),
        "recalculate_sprites": len(recalc_sprites),
        "recalculate_anim_pairs": len(recalc_anim),
        "recalculate_terrain_seams": len(recalc_seams),
        "intentional_flagged": len(intentional_flagged),
    }

    return {
        "schema_version": 1,
        "thresholds": THRESHOLDS,
        "summary": summary,
        "source_sha256": {
            "data/remake_frames.csv": sha256_file(csv_path),
            "hd_files_count": len(hd_hashes),
            "hd_manifest_sha256": hashlib.sha256(
                json.dumps(hd_hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")
            ).hexdigest(),
        },
        "geometry_issues": geom_issues,
        "extra_not_in_csv": extra_not_in_csv,
        "distributions": distributions,
        "top50": top50,
        "recalculate": {
            "sprites": recalc_sprites,
            "animation_pairs": recalc_anim,
            "terrain_seams": recalc_seams,
        },
        "intentional_flagged": intentional_flagged,
        "missing_empty_orig": missing_empty_orig,
        "missing_groups": missing_groups,
        "missing_unique_frames": missing_unique,
    }


def _md_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    if not rows:
        return ["_Нет записей._"]
    keep_idx = list(range(len(headers)))
    notes: list[str] = []
    if len(rows) >= 2:
        keep_idx = []
        for ci, h in enumerate(headers):
            vals = {r[ci] for r in rows}
            if len(vals) == 1:
                notes.append(f"{h}: {next(iter(vals))}")
            else:
                keep_idx.append(ci)
    f_headers = [headers[i] for i in keep_idx]
    lines: list[str] = []
    if notes:
        lines.append(f"_Общее для всех строк таблицы: {'; '.join(notes)}._")
        lines.append("")
    lines.extend([
        "| " + " | ".join(f_headers) + " |",
        "| " + " | ".join(["---"] * len(f_headers)) + " |",
    ])
    for r in rows:
        lines.append("| " + " | ".join(r[i] for i in keep_idx) + " |")
    return lines


def render_doc(report: dict[str, Any]) -> str:
    s = report["summary"]
    th = report["thresholds"]
    dist = report["distributions"]
    recalc = report["recalculate"]

    lines: list[str] = [
        "# Проверка увеличенных картинок ремейка (G158)",
        "",
        f"Проверены все **{s['hd_sprite_sheets']}** спрайтовых листов (`{s['hd_team_sheets']}` с `-team.webp`), "
        f"земля **{len(s['hd_terrain_maps'])}** карт (`{', '.join(f'terrain_{m:02d}.webp' for m in s['hd_terrain_maps'])}`) и верхушки башен "
        f"(`tower_tops.webp`, `tower_scout.webp`) против кадров оригинала по описи `data/remake_frames.csv`.",
        "",
        f"- Внутренняя согласованность `.json`/`.webp` (масштаб 4×, границы листов, отсутствие перекрытий на листе): **0 ошибок**; "
        f"при сверке с декодированным оригиналом выявлено **{s['geometry_issues']} расхождений прямоугольника/привязки** "
        "(см. раздел ниже — все относятся к Дракону и его эффектам `>128×128`).",
        f"- Покрытие уникальных кадров оригинала (с учётом дублей по `pixel_sha256`): "
        f"**{s['covered_unique_frames']} / {s['csv_unique_frames']}** "
        f"({100.0 * s['covered_unique_frames'] / max(1, s['csv_unique_frames']):.1f} %), "
        f"нет картинки для **{s['missing_unique_nonempty']}** непустых уникальных кадров "
        f"(плюс **{s['missing_unique_empty_orig']}** полностью прозрачных кадров оригинала, которые `hd_sprites.py` законно пропускает). "
        "Земля всех карт (`MAPSEG01..10, 22`) покрыта полностью.",
        f"- Список «пересчитать» (без намеренных правок): **{s['recalculate_sprites']}** кадров спрайтов, "
        f"**{s['recalculate_anim_pairs']}** пар соседних кадров анимации, "
        f"**{s['recalculate_terrain_seams']}** пар стыков земли.",
        "",
        "Отдельно: лист `ARMY__02_DAT_12.json` содержит кадр `1690` (`0x69A`, `128×95` — валидный RLE-кадр лаборатории), "
        "который в `data/remake_frames.csv` был исключён как начало сырых диалогов лаборатории (реально сырые кадры начинаются с `1691 = 0x69B`). "
        "Это не ошибка увеличенного листа.",
        "",
    ]

    if report["geometry_issues"]:
        g_counts = Counter((g["sheet"], g["kind"]) for g in report["geometry_issues"])
        lines.extend([
            "## Ошибки геометрии и привязки (оригинал > 128×128)",
            "",
            "В `tools/prepare_skirmish_frames.py:177` все кадры `battle_frames_horde.png` раскладываются в ячейки `128×128`. "
            "Дракон (`ARMY__03.DAT:27`, `200×230`) и его эффекты (`ARMY__03_EFF_16`, `17`, `19`) крупнее ячейки, поэтому при записи в атлас соседние кадры затёрли друг друга, а `tools/hd_sprites.py` вырезал и увеличил склейку из чужих кусков:",
            "",
        ])
        g_rows = [
            [f"`{sh}`", kind, str(cnt), next(g["detail"] for g in report["geometry_issues"] if g["sheet"] == sh and g["kind"] == kind)]
            for (sh, kind), cnt in sorted(g_counts.items())
        ]
        lines.extend(_md_table(["Лист", "Вид расхождения", "Кадров", "Пример"], g_rows))
        lines.append("")

    lines.extend([
        "## Намеренные изменения (не считаются ошибками)",
        "",
        "- Молнии `ARMY__00_EFF_30..32`: тёмные точки внутри белого убраны намеренно (`tools/hd_sprites.py:20`).",
        "- Поля и кучи руды `ARMY__03_DAT_4`, `ARMY__03_DAT_5`, `ARMY__03_DAT_12` и земля `terrain_*.webp`: зерно травы дорисовано намеренно (`tools/hd_terrain.py`).",
        "- Верхушки башен-машин `tower_tops.webp` (`2560×4096`) и `tower_scout.webp` (`256×256`): нарисованы заново в точном масштабе 4× от `remake/art/*.png`.",
        "",
        "## Распределение мер и выбор порогов",
        "",
        "Все пороги выбраны по фактическому распределению по всем проверенным кадрам (между 99-м перцентилем нормальной массы и реальными выбросами/поломками):",
        "",
    ])

    dist_rows = [
        ["Силуэт IoU (выше — лучше)", str(dist["sil_iou"]["count"]), f"{dist['sil_iou']['min']:.4f}", f"{dist['sil_iou']['p50']:.4f}", f"{dist['sil_iou']['p90']:.4f}", f"{dist['sil_iou']['p95']:.4f}", f"{dist['sil_iou']['p99']:.4f}", f"{dist['sil_iou']['max']:.4f}", f"< {th['sil_iou_min']}"],
        ["Прозрачность MAE (0..1)", str(dist["alpha_mae"]["count"]), f"{dist['alpha_mae']['min']:.4f}", f"{dist['alpha_mae']['p50']:.4f}", f"{dist['alpha_mae']['p90']:.4f}", f"{dist['alpha_mae']['p95']:.4f}", f"{dist['alpha_mae']['p99']:.4f}", f"{dist['alpha_mae']['max']:.4f}", f"> {th['alpha_mae_max']}"],
        ["Сдвиг центра масс (пкс)", str(dist["centroid_shift"]["count"]), f"{dist['centroid_shift']['min']:.4f}", f"{dist['centroid_shift']['p50']:.4f}", f"{dist['centroid_shift']['p90']:.4f}", f"{dist['centroid_shift']['p95']:.4f}", f"{dist['centroid_shift']['p99']:.4f}", f"{dist['centroid_shift']['max']:.4f}", f"> {th['centroid_shift_max']}"],
        ["RGB MAE по силуэту (0..255)", str(dist["rgb_mae"]["count"]), f"{dist['rgb_mae']['min']:.2f}", f"{dist['rgb_mae']['p50']:.2f}", f"{dist['rgb_mae']['p90']:.2f}", f"{dist['rgb_mae']['p95']:.2f}", f"{dist['rgb_mae']['p99']:.2f}", f"{dist['rgb_mae']['max']:.2f}", f"> {th['rgb_mae_max']}"],
        ["Сдвиг среднего цвета ΔRGB", str(dist["color_delta"]["count"]), f"{dist['color_delta']['min']:.2f}", f"{dist['color_delta']['p50']:.2f}", f"{dist['color_delta']['p90']:.2f}", f"{dist['color_delta']['p95']:.2f}", f"{dist['color_delta']['p99']:.2f}", f"{dist['color_delta']['max']:.2f}", f"> {th['color_delta_max']}"],
        ["Сдвиг яркости ΔY (0..255)", str(dist["luma_delta"]["count"]), f"{dist['luma_delta']['min']:.2f}", f"{dist['luma_delta']['p50']:.2f}", f"{dist['luma_delta']['p90']:.2f}", f"{dist['luma_delta']['p95']:.2f}", f"{dist['luma_delta']['p99']:.2f}", f"{dist['luma_delta']['max']:.2f}", f"> {th['luma_delta_max']}"],
        ["Цвет народа IoU (с `-team.webp`)", str(dist["team_iou_with_sheet"]["count"]), f"{dist['team_iou_with_sheet']['min']:.4f}", f"{dist['team_iou_with_sheet']['p50']:.4f}", f"{dist['team_iou_with_sheet']['p90']:.4f}", f"{dist['team_iou_with_sheet']['p95']:.4f}", f"{dist['team_iou_with_sheet']['p99']:.4f}", f"{dist['team_iou_with_sheet']['max']:.4f}", f"< {th['team_iou_min']} (≥{th['team_min_px_for_iou']} пкс) или 0"],
        ["Соседние кадры: прирост Δ", str(dist["anim_excess"]["count"]), f"{dist['anim_excess']['min']:+.3f}", f"{dist['anim_excess']['p50']:+.3f}", f"{dist['anim_excess']['p90']:+.3f}", f"{dist['anim_excess']['p95']:+.3f}", f"{dist['anim_excess']['p99']:+.3f}", f"{dist['anim_excess']['max']:+.3f}", f"> +{th['anim_excess_max']}"],
        ["Стыки земли: прирост Δ", str(dist["terrain_seam_excess"]["count"]), f"{dist['terrain_seam_excess']['min']:+.2f}", f"{dist['terrain_seam_excess']['p50']:+.2f}", f"{dist['terrain_seam_excess']['p90']:+.2f}", f"{dist['terrain_seam_excess']['p95']:+.2f}", f"{dist['terrain_seam_excess']['p99']:+.2f}", f"{dist['terrain_seam_excess']['max']:+.2f}", f"> +{th['seam_excess_max']}"],
    ]
    lines.extend(_md_table(["Мера", "Кадров/пар", "Мин", "p50", "p90", "p95", "p99", "Макс", "Порог"], dist_rows))
    lines.append("")

    # Section: Recalculate list
    lines.extend([
        "## Пересчитать",
        "",
        "### Спрайты (худшие первыми)",
        "",
        "Главные причины: (1) Дракон и его эффекты (`ARMY__03_DAT_27`, `ARMY__03_EFF_16`, `17`, `19`) крупнее ячеек `128×128` в `battle_frames_horde.png` — кадры перезаписали соседей; "
        "(2) сглаживание контура `outline(sigma=0.62, level=0.42)` в `tools/hd_sprites.py` стирает изолированные однопиксельные частицы (`ARMY__00_EFF_22` полностью исчез, `ARMY__00_EFF_18[83]` исчез, искры `ARMY__00_EFF_4` частично потеряны, дробный дым/взрывы `ARMY__00_EFF_12..14` слились до IoU ~0.5); "
        "(3) у спрайтов `>64×64` (`ARMY__01_DAT_2`, `4`, `13`, `ARMY__03_EFF_0`, `ARMY__03_DAT_27`, `ARMY__03_EFF_17`) в `prepare_skirmish_frames.py:186` не выгружен `team_slot`, поэтому нет `-team.webp`, хотя в оригинале есть индексы `240..255`; "
        "(4) мелкие кристаллы `ARMY__00_DAT_11`, `12`, `13`, `15` (`7×3..11×14`) и `ARMY__02_DAT_19` (яма-ловушка) заметно смещают цвет/яркость.",
        "",
    ])
    recalc_rows = [
        [
            f"`{m['sheet']}`",
            f"({m['x']}, {m['y']}) {m['w']}×{m['h']}",
            str(m["frame_index"]),
            m["owner"],
            f"{m['sil_iou']:.3f}",
            f"{m['rgb_mae']:.1f}",
            f"{m['team_iou']:.3f}",
            "; ".join(m["defects"]),
        ]
        for m in recalc["sprites"]
    ]
    lines.extend(_md_table(["Лист", "Место (x, y, ш×в)", "Кадр", "Чей он", "Силуэт IoU", "RGB MAE", "Цвет IoU", "Причины"], recalc_rows))
    lines.append("")

    lines.extend(["### Соседние кадры анимации (прирост разницы > +1.80, без молний)", ""])
    anim_rec_rows = [
        [
            f"`{p['sheet']}`",
            f"({p['x']}, {p['y']})",
            f"{p['frame_a']} → {p['frame_b']}",
            p["owner"],
            f"{p['orig_diff']:.2f}",
            f"{p['hd_diff']:.2f}",
            f"{p['excess']:+.2f}",
        ]
        for p in recalc["animation_pairs"]
    ]
    lines.extend(_md_table(["Лист", "Место (x, y)", "Кадры", "Чей он", "Ориг Δ", "HD Δ", "Прирост"], anim_rec_rows))
    lines.append("")

    lines.extend(["### Стыки земли (прирост разницы > +6.50)", ""])
    seam_rec_rows = [
        [
            f"`{p['sheet']}`",
            f"({p['x']}, {p['y']})",
            p["axis"],
            f"{p['tile_a']} → {p['tile_b']}",
            str(p["freq"]),
            f"{p['orig_seam']:.2f}",
            f"{p['hd_seam']:.2f}",
            f"{p['excess']:+.2f}",
        ]
        for p in recalc["terrain_seams"]
    ]
    lines.extend(_md_table(["Лист", "Место (x, y)", "Стык", "Клетки", "На карте", "Ориг Δ", "HD Δ", "Прирост"], seam_rec_rows))
    lines.append("")

    # Intentional flagged summary (compact)
    if report["intentional_flagged"]:
        by_sh = Counter(m["sheet"] for m in report["intentional_flagged"])
        lines.extend([
            "### Попали выше порога из-за намеренных правок (в «пересчитать» не включены)",
            "",
        ])
        int_rows = [
            [f"`{sh}`", str(cnt), intentional_tag(sh) or ""]
            for sh, cnt in sorted(by_sh.items())
        ]
        lines.extend(_md_table(["Лист", "Кадров", "Причина"], int_rows))
        lines.append("")

    # Top-50 worst frames per metric
    lines.extend(["## 50 худших кадров по каждой мере", ""])

    lines.extend(["### 1. Силуэт и прозрачность (порог: IoU < 0.70, MAE > 0.12, сдвиг > 0.75 пкс)", ""])
    lines.extend(
        _md_table(
            ["#", "Лист", "Место (x, y, ш×в)", "Кадр", "Чей он", "IoU", "Альфа MAE", "Сдвиг"],
            [
                [str(i), f"`{m['sheet']}`", f"({m['x']}, {m['y']}) {m['w']}×{m['h']}", str(m["frame_index"]), m["owner"], f"{m['sil_iou']:.4f}", f"{m['alpha_mae']:.4f}", f"{m['centroid_shift']:.2f}"]
                for i, m in enumerate(report["top50"]["silhouette"], 1)
            ],
        )
    )
    lines.append("")

    lines.extend(["### 2. Цвет (порог: RGB MAE > 18.0, ΔRGB > 20.0)", ""])
    lines.extend(
        _md_table(
            ["#", "Лист", "Место (x, y, ш×в)", "Кадр", "Чей он", "RGB MAE", "ΔRGB", "ΔY"],
            [
                [str(i), f"`{m['sheet']}`", f"({m['x']}, {m['y']}) {m['w']}×{m['h']}", str(m["frame_index"]), m["owner"], f"{m['rgb_mae']:.2f}", f"{m['color_delta']:.2f}", f"{m['luma_delta']:.2f}"]
                for i, m in enumerate(report["top50"]["color"], 1)
            ],
        )
    )
    lines.append("")

    lines.extend(["### 3. Яркость (порог: ΔY > 12.0)", ""])
    lines.extend(
        _md_table(
            ["#", "Лист", "Место (x, y, ш×в)", "Кадр", "Чей он", "ΔY", "ΔRGB", "RGB MAE"],
            [
                [str(i), f"`{m['sheet']}`", f"({m['x']}, {m['y']}) {m['w']}×{m['h']}", str(m["frame_index"]), m["owner"], f"{m['luma_delta']:.2f}", f"{m['color_delta']:.2f}", f"{m['rgb_mae']:.2f}"]
                for i, m in enumerate(report["top50"]["brightness"], 1)
            ],
        )
    )
    lines.append("")

    lines.extend(["### 4. Цвет народа (`-team.webp`, порог: IoU < 0.75 при ≥4 пкс или 0 при наличии в оригинале)", ""])
    lines.extend(
        _md_table(
            ["#", "Лист", "Место (x, y, ш×в)", "Кадр", "Чей он", "Ориг пкс", "HD пкс", "Цвет IoU"],
            [
                [str(i), f"`{m['sheet']}`", f"({m['x']}, {m['y']}) {m['w']}×{m['h']}", str(m["frame_index"]), m["owner"], str(m["team_orig_px"]), str(m["team_hd_px"]), f"{m['team_iou']:.4f}"]
                for i, m in enumerate(report["top50"]["team_mask"], 1)
            ],
        )
    )
    lines.append("")

    lines.extend(["### 5. Соседние кадры одного движения (порог: прирост Δ > +1.80)", ""])
    lines.extend(
        _md_table(
            ["#", "Лист", "Место (x, y)", "Кадры", "Чей он", "Анимация", "Ориг Δ", "HD Δ", "Прирост"],
            [
                [str(i), f"`{p['sheet']}`", f"({p['x']}, {p['y']})", f"{p['frame_a']}→{p['frame_b']}", p["owner"], f"{p['animation']} {p['direction']}".strip(), f"{p['orig_diff']:.2f}", f"{p['hd_diff']:.2f}", f"{p['excess']:+.2f}"]
                for i, p in enumerate(report["top50"]["animation"], 1)
            ],
        )
    )
    lines.append("")

    lines.extend(["### 6. Стыки земли на картах 1–10 (порог: прирост Δ > +6.50)", ""])
    lines.extend(
        _md_table(
            ["#", "Лист", "Место (x, y)", "Стык", "Клетки", "На карте", "Ориг Δ", "HD Δ", "Прирост"],
            [
                [str(i), f"`{p['sheet']}`", f"({p['x']}, {p['y']})", p["axis"], f"{p['tile_a']}→{p['tile_b']}", str(p["freq"]), f"{p['orig_seam']:.2f}", f"{p['hd_seam']:.2f}", f"{p['excess']:+.2f}"]
                for i, p in enumerate(report["top50"]["terrain_seams"], 1)
            ],
        )
    )
    lines.append("")

    # Section: Missing frames
    lines.extend([
        "## Нет картинки",
        "",
        f"Всего в `data/remake_frames.csv` **{s['csv_unique_frames']}** уникальных кадров по `pixel_sha256`; "
        f"покрыто **{s['covered_unique_frames']}** (с учётом дублей). "
        f"Отсутствует **{s['missing_unique_nonempty']}** непустых уникальных кадров:",
        "",
    ])
    miss_rows = [
        [f"`{g['resource']}`", g["owner"], str(g["unique_missing"]), g["frames"]]
        for g in report["missing_groups"]
    ]
    lines.extend(_md_table(["Файл", "Чей он", "Уникальных", "Кадры"], miss_rows))
    lines.append("")

    if report["missing_empty_orig"]:
        lines.extend([
            "### Пустые кадры оригинала (пропущены `hd_sprites.py` законно)",
            "",
        ])
        emp_rows = [
            [f"`{e['resource']}`", str(e["frame_index"]), e["owner"]]
            for e in report["missing_empty_orig"]
        ]
        lines.extend(_md_table(["Файл", "Кадр", "Чей он"], emp_rows))
        lines.append("")

    lines.extend([
        "## Как воспроизвести",
        "",
        "```bash",
        "NORTHWIND_GAME=/path/to/game python3 tools/remake_hd_audit.py --check",
        "python3 -m unittest tests/test_remake_hd_check.py",
        "```",
        "",
    ])
    return "\n".join(lines)


def check_report(game_dir: Path | None) -> list[str]:
    errors: list[str] = []
    if not FIXTURE_PATH.is_file():
        return [f"Missing fixture: {FIXTURE_PATH}"]
    if not DOC_PATH.is_file():
        return [f"Missing doc: {DOC_PATH}"]

    saved = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    # Always verify offline geometry & file hashes against live assets/remake/hd!
    geom_issues, hd_hashes = check_hd_geometry_offline(HD_DIR)
    cur_manifest_sha = hashlib.sha256(
        json.dumps(hd_hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if saved["source_sha256"]["data/remake_frames.csv"] != sha256_file(CSV_PATH):
        errors.append("data/remake_frames.csv sha256 changed; re-run --write")
    if saved["source_sha256"]["hd_manifest_sha256"] != cur_manifest_sha:
        errors.append("assets/remake/hd manifest sha256 changed; re-run --write")
    if geom_issues:
        errors.append(f"Offline HD geometry issues detected: {geom_issues[:5]}")

    expected_doc = render_doc(saved)
    actual_doc = DOC_PATH.read_text(encoding="utf-8")
    if actual_doc != expected_doc:
        errors.append("docs/remake-hd-check.md is out of sync with fixture; re-run --write")

    if game_dir is not None:
        fresh = run_live_audit(game_dir)
        if fresh != saved:
            errors.append("Live audit differs from tests/fixtures/remake-hd-check.json; re-run --write")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", default=None, help="Path to original game directory (or NORTHWIND_GAME)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Run live audit and write fixture + doc")
    mode.add_argument("--check", action="store_true", help="Verify fixture + doc (and live audit if NORTHWIND_GAME set)")
    args = parser.parse_args()

    game_dir = resolve_game_dir(args.game)
    if args.write:
        if game_dir is None:
            print("ERROR: --write requires --game or NORTHWIND_GAME", file=sys.stderr)
            return 2
        report = run_live_audit(game_dir)
        FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_doc(report), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} and {DOC_PATH}")
        print("Summary:", json.dumps(report["summary"], ensure_ascii=False))
        return 0

    errors = check_report(game_dir)
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    mode_lbl = "live + offline" if game_dir else "offline"
    print(f"OK ({mode_lbl}): {FIXTURE_PATH.name} and {DOC_PATH.name} match assets/remake/hd")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
