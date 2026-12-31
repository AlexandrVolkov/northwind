"""31.12: the sheets of the legends' own models (assets/remake/legends/LEGENDS_DAT_<key>.webp and .json, read by remake/HdPictures.cs).

Input: build/legends/<model>/<frame>.png of the mode render-legends (tests/LegendModelRender.cs), 200 × 200 points for 100 × 100 of the world, the feet at (50, 78).
Each frame gets a shadow thrown to the lower right, as the units of the game have it (the light from the upper left), and goes into a sheet of cells of 200;
the json gives for each frame [x, y, w, h, dx, dy] in points of the world as remake/HdPictures.cs reads them (region from (x − 1, y − 1), w + 2 × h + 2;
drawn from the corner of the original 62 × 62 frame plus dx − 1, dy − 1): the feet of the model stand where the feet of the base unit stood (31, 48)."""
import json, math, sys
from pathlib import Path
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
CELL, SCALE, FEET = 100, 2, (50, 78)
BASE_FEET = (31, 48)


def shadow(img):
    """The alpha of the figure leaned over the ground to the lower right: a point h above the feet falls at (x + 0.55 h, feet + 0.3 h)."""
    size = img.size[0]; fy = FEET[1] * SCALE; a, b = 0.55, 0.3
    alpha = img.getchannel("A")
    # output (X, Y) takes the source y = fy − (Y − fy) / b, x = X − a (Y − fy) / b
    data = (1, -a / b, a / b * fy, 0, -1 / b, fy + fy / b)
    leaned = alpha.transform(img.size, Image.AFFINE, data, resample=Image.BILINEAR)
    mask = Image.new("L", img.size, 0); mask.paste(255, (0, int(fy - 4 * SCALE), size, size))   # only the ground below the feet line takes it
    leaned = Image.composite(leaned, Image.new("L", img.size, 0), mask).filter(ImageFilter.GaussianBlur(2.2))
    shade = Image.new("RGBA", img.size, (12, 16, 6, 0)); shade.putalpha(leaned.point(lambda v: int(v * 0.42)))
    out = shade; out.alpha_composite(img); return out


def main():
    plan = json.loads((ROOT / "data/remake_legend_models.json").read_text(encoding="utf-8"))
    folder = ROOT / "assets/remake/legends"; folder.mkdir(parents=True, exist_ok=True)
    for legend in plan["legends"]:
        frames = legend["frames"]; cols = math.ceil(math.sqrt(len(frames)))
        rows = math.ceil(len(frames) / cols)
        sheet = Image.new("RGBA", (cols * CELL * SCALE, rows * CELL * SCALE), (0, 0, 0, 0)); table = {}
        for i, (frame, anim, direction, phase, count) in enumerate(frames):
            src = ROOT / f"build/legends/{legend['model']}/{frame}.png"
            img = shadow(Image.open(src).convert("RGBA"))
            cx, cy = i % cols * CELL, i // cols * CELL
            sheet.alpha_composite(img, (cx * SCALE, cy * SCALE))
            table[str(frame)] = [cx + 1, cy + 1, CELL - 2, CELL - 2, BASE_FEET[0] - FEET[0] + 1, BASE_FEET[1] - FEET[1] + 1]
        stem = folder / f"LEGENDS_DAT_{legend['key']}"
        sheet.save(stem.with_suffix(".webp"), "WEBP", quality=88, method=6)
        stem.with_suffix(".json").write_text(json.dumps({"model": legend["model"], "name": legend["name"], "scale": SCALE, "team": False, "frames": table}, ensure_ascii=False) + "\n", encoding="utf-8")
        print(legend["name"], legend["model"], sheet.size, len(table), stem.with_suffix(".webp").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
