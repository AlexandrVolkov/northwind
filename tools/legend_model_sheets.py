"""31.12: the sheets of the legends' own models (assets/remake/legends/LEGENDS_DAT_<key>.webp and .json, read by remake/HdPictures.cs) and their portraits.

Input: build/legends/<model>/<anim>-<direction>-<phase>-<count>.png with its .shadow.png, and portrait.png, all by tools/legend_models.py. Each picture is laid on its shadow, brought to the
colours and the brush of the enlarged units (dark, a little muted, flat strokes: tools/hd_sprites.py), cut to its edges and put into the sheet once, however many frames show it.
The json gives for each frame [x, y, w, h, dx, dy] in points of the world as remake/HdPictures.cs reads them (region from (x − 1, y − 1), w + 2 × h + 2; drawn from the corner of the
original 62 × 62 frame plus dx − 1, dy − 1): the feet of the model stand where the feet of the base unit stood (31, 47).
Run with the Python of tools/legend_models.py (numpy, scipy, pillow)."""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import uniform_filter
sys.path.insert(0, str(Path(__file__).resolve().parent))
from legend_models import CELL, SCALE, FEET

ROOT = Path(__file__).resolve().parents[1]
BASE_FEET, WIDE = (31, 47), 1300   # the width of a sheet in points of the world
PACKED = 3   # points of the sheet for one of the world: the figures are twice as large as a knight, with 4 a sheet would take three times the memory of his
SHADE, DEPTH = (14, 8, 4), .86     # the shadow of the units: nearly black, warm, nearly solid


def brush(rgb, r=1):
    """Kuwahara: every point takes the calmest of the four squares it is a corner of: strokes instead of a film."""
    size = 2 * r + 1; mean = uniform_filter(rgb, (size, size, 1)); light = rgb.mean(2); spread = uniform_filter(light ** 2, size) - uniform_filter(light, size) ** 2
    best, out = None, None
    for y, x in ((-r, -r), (-r, r), (r, -r), (r, r)):
        s, m = np.roll(spread, (y, x), (0, 1)), np.roll(mean, (y, x), (0, 1))
        if best is None: best, out = s, m
        else: use = s < best; best = np.where(use, s, best); out = np.where(use[..., None], m, out)
    return out


def grade(rgb):
    """The light of the units: darker middles, a little less colour, warm shadows."""
    x = np.clip(rgb, 0, 1) ** 1.27 * 1.02; grey = x.mean(2, keepdims=True); x = grey + (x - grey) * .90
    return np.clip(x * np.array([1.03, 1.0, .94]), 0, 1)


def picture(folder, name):
    a = np.asarray(Image.open(folder / f"{name}.png").convert("RGBA"), float) / 255; alpha = a[..., 3:]; solid = a[..., :3] * alpha
    rgb = brush(solid, 1) / np.maximum(brush(np.repeat(alpha, 3, 2), 1), .05); rgb = np.where(alpha > .02, grade(rgb), 0)
    shadow = np.asarray(Image.open(folder / f"{name}.shadow.png").filter(ImageFilter.GaussianBlur(1.4)), float)[..., None] / 255 * DEPTH
    whole = alpha + shadow * (1 - alpha); mixed = (rgb * alpha + np.array(SHADE) / 255 * shadow * (1 - alpha)) / np.maximum(whole, 1e-6)
    return Image.fromarray((np.dstack([np.where(whole > .004, mixed, 0), whole]) * 255 + .5).astype("uint8"), "RGBA")


def decayed(image, stage):
    """What is left of the fallen after a while (three stages, as the corpses of the units have): it darkens, crumbles and goes."""
    a = np.asarray(image, float) / 255; rng = np.random.default_rng(3); h, w = a.shape[:2]; g = Image.fromarray((rng.random((h // 14 + 2, w // 14 + 2)) * 255).astype("uint8")).resize((w, h), Image.BICUBIC); hole = np.asarray(g, float) / 255
    keep = np.clip((hole - (.12, .34, .52)[stage - 1]) * 7, 0, 1); a[..., :3] *= (.80, .62, .46)[stage - 1]; a[..., 3] *= keep * (1, .85, .6)[stage - 1]; return Image.fromarray((a * 255).astype("uint8"), "RGBA")


def sheet_of(legend, folder):
    names = {}   # frame → (picture, stage of decay)
    for frame, anim, direction, phase, count in legend["frames"]: names[frame] = (f"{anim}-{direction}-{phase}-{count}", 0)
    for frame, direction, count, stage in legend.get("remains", []): names[frame] = (f"death-{direction}-{count - 1}-{count}", stage)
    cuts, whole = {}, {}
    for name, stage in sorted(set(names.values()), key=lambda n: n[1]):
        if (name, 0) not in whole: whole[name, 0] = picture(folder, name)
        image = decayed(whole[name, 0], stage) if stage else whole[name, 0]; box = image.getchannel("A").point(lambda v: 255 if v > 6 else 0).getbbox()
        assert box[0] > 0 and box[1] > 0 and box[2] < CELL * SCALE and box[3] < CELL * SCALE, f"{legend['model']} {name}: cut by the edge of the cell {box}"
        x0, y0, x1, y1 = box[0] // SCALE, box[1] // SCALE, -(-box[2] // SCALE), -(-box[3] // SCALE); cuts[name, stage] = (image.crop((x0 * SCALE, y0 * SCALE, x1 * SCALE, y1 * SCALE)).convert("RGBa").resize(((x1 - x0) * PACKED, (y1 - y0) * PACKED), Image.LANCZOS).convert("RGBA"), x0, y0, x1 - x0, y1 - y0)
    at, x, y, row = {}, 1, 1, 0   # shelves, the tallest first
    for key in sorted(cuts, key=lambda k: -cuts[k][4]):
        _, _, _, w, h = cuts[key]
        if x + w + 1 > WIDE: x, y, row = 1, y + row + 2, 0
        at[key] = (x, y); x += w + 2; row = max(row, h)
    sheet = Image.new("RGBA", (WIDE * PACKED, (y + row + 1) * PACKED))
    for key, (px, py) in at.items(): sheet.paste(cuts[key][0], (px * PACKED, py * PACKED))
    table = {str(f): [*at[k], cuts[k][3], cuts[k][4], BASE_FEET[0] - FEET[0] + cuts[k][1], BASE_FEET[1] - FEET[1] + cuts[k][2]] for f, k in sorted(names.items())}
    return sheet, table


def main():
    plan = json.loads((ROOT / "data/remake_legend_models.json").read_text(encoding="utf-8")); target = ROOT / "assets/remake/legends"; target.mkdir(parents=True, exist_ok=True)
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build/legends"
    for legend in plan["legends"] + plan["falls"]:
        folder = source / legend["model"]; sheet, table = sheet_of(legend, folder); stem = target / f"LEGENDS_DAT_{legend['key']}"
        sheet.save(stem.with_suffix(".webp"), "WEBP", quality=90, method=4)
        stem.with_suffix(".json").write_text(json.dumps({"model": legend["model"], "name": legend["name"], "scale": PACKED, "team": False, "frames": table}, ensure_ascii=False) + "\n", encoding="utf-8")
        print(legend["name"], legend["key"], sheet.size, len(table), stem.with_suffix(".webp").stat().st_size // 1024, "KB")
        if (folder / "portrait.png").exists() and "direction" not in legend:
            a = np.asarray(Image.open(folder / "portrait.png").convert("RGB"), float) / 255; Image.fromarray((grade(brush(a, 1)) * 255).astype("uint8")).save(target / f"{legend['model']}_portrait.webp", "WEBP", quality=92, method=4)


if __name__ == "__main__":
    main()
