"""The roofs of the levels of the buildings of the remake (docs/remake.md, «Уровни зданий»): for every building of assets/remake/hd a sheet of its roof alone, laid with shingles and nearly white, which the game tints by the level.

    python tools/make_roofs.py
Needs pillow, numpy and scipy. Reads ARMY__02_DAT_<n>.webp/.json (tools/hd_sprites.py) and writes ARMY__02_DAT_<n>-roof.webp with the same places of the frames. The reader is HdPictures.Roof.
"""
import json, pathlib
import numpy as np
from PIL import Image
from scipy import ndimage

HD = pathlib.Path(__file__).resolve().parent.parent / "assets/remake/hd"
THATCH, CHURCH, STANDING = (2, 3, 4, 6, 9, 12, 13, 15, 22, 23), 24, range(2831, 2838)
ROW, WIDE, SLOPE = 15, 13, -.24      # a row of shingles and a shingle, in points of the large picture; the ridges run up to the right


def shingles(shape):
    """Rows of round-ended shingles, 0…1."""
    y, x = np.mgrid[:shape[0], :shape[1]].astype(np.float32); y = y - SLOPE * x; row = np.floor(y / ROW); down = y / ROW - row; across = (x / WIDE + (row % 2) * .5) % 1
    edge = .72 + .28 * np.sqrt(np.clip(1 - (2 * across - 1) ** 2, 0, 1)); light = .62 + .38 * np.clip(down / edge, 0, 1); light[down > edge] = .42
    light *= 1 - .22 * (np.abs(across - .5) > .44); tone = np.sin(row * 12.9898 + np.floor(x / WIDE + (row % 2) * .5) * 78.233) * 43758.5453
    return light * (.9 + .16 * (tone - np.floor(tone)))


def roof(frame, church):
    a = np.asarray(frame).astype(np.float32); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    if church:
        mask = np.clip((b / (r + 1) - .2) / .06, 0, 1) * np.clip((.8 - g / (r + 1)) / .08, 0, 1) * (r > 26); mask[int(mask.shape[0] * .68):] = 0   # red planks among the yellow logs; the stones of the foot have this colour too
    else:
        mask = np.clip((g / (r + 1) - .74) / .12, 0, 1) * np.clip((g / (b + 1) - 1.25) / .35, 0, 1) * (np.maximum(r, g) > 30)
    mask *= a[..., 3] / 255; solid = ndimage.binary_closing(ndimage.binary_opening(mask > .5, iterations=2), iterations=7) & (a[..., 3] > 128)
    parts, count = ndimage.label(solid)
    if count: sizes = ndimage.sum(solid, parts, range(1, count + 1)); solid = np.isin(parts, 1 + np.flatnonzero(sizes > 500))
    soft = ndimage.gaussian_filter(solid.astype(np.float32), 1.1); light = np.maximum(r, g)
    smooth = ndimage.gaussian_filter(light * solid, 5) / np.maximum(ndimage.gaussian_filter(solid.astype(np.float32), 5), .05); norm = np.percentile(light[solid], 85) if solid.any() else 1
    shade = np.clip(smooth / norm, .25, 1.15); grain = np.clip(light / np.maximum(smooth, 1), .5, 1.5)
    tone = shade * grain if church else shade * shingles(shade.shape) * (.75 + .25 * grain) * 1.12
    return np.dstack([np.repeat(np.clip(tone * 235, 0, 255)[..., None], 3, 2), soft * 255 * (a[..., 3] > 0)]).astype(np.uint8)


def main():
    for template in (*THATCH, CHURCH):
        stem = HD / f"ARMY__02_DAT_{template}"; data = json.loads(stem.with_suffix(".json").read_text()); scale = int(data["scale"]); body = Image.open(stem.with_suffix(".webp")).convert("RGBA"); sheet = Image.new("RGBA", body.size)
        for number, (x, y, w, h, *_) in data["frames"].items():
            if template == CHURCH and int(number) not in STANDING: continue   # no planks there yet, or none any more
            box = (x * scale, y * scale, (x + w) * scale, (y + h) * scale); sheet.paste(Image.fromarray(roof(body.crop(box), template == CHURCH)), box[:2])
        sheet.save(HD / f"ARMY__02_DAT_{template}-roof.webp", quality=80, method=6)


if __name__ == "__main__":
    main()
