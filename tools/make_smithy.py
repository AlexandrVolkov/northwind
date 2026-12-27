"""The pictures of the smithy of the remake (docs/remake.md): the laboratory of the original with a roof of dark red shingle in the place of the green thatch and an anvil in the yard.

    python tools/make_smithy.py
Needs pillow and numpy. Writes assets/remake/hd/SMITHY__02_DAT_12.webp/.json (four times larger, from the sheet of tools/hd_sprites.py), remake/art/smithy.png (the frames of the original size, 13 in a row, cells of 128 x 96)
and remake/art/smithy_portrait.webp. The readers are remake/SmithyLook.cs and remake/HdPictures.cs.
"""
import json, pathlib
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
HD, ART = ROOT / "assets/remake/hd", ROOT / "remake/art"
FIRST, LAST, COLUMNS, CELL = 1665, 1690, 13, (128, 96)
YARD = range(1671, 1684)          # the frames where the hut stands whole
ANVIL_AT = (74, 66)               # the left upper corner of the anvil in a frame


def roof(image):
    """Green becomes a dark red brown; the light and the dark of the thatch stay."""
    a = np.asarray(image.convert("RGBA")).astype(np.float32); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    light = np.maximum(r, g); green = np.clip((g / (r + 1) - .74) / .12, 0, 1) * np.clip((g / (b + 1) - 1.25) / .35, 0, 1)   # timber stands at 0.6, thatch above 0.85
    tone = light[..., None] * np.array([.92, .40, .27], np.float32) + np.array([14, 7, 6], np.float32)
    a[..., :3] = a[..., :3] * (1 - green[..., None]) + tone * green[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def anvil(scale):
    """An anvil on a block with a hammer, 26 x 24 points."""
    k = 16; image = Image.new("RGBA", (26 * k, 24 * k)); d = ImageDraw.Draw(image)
    def shape(points, colour): d.polygon([(x * k, y * k) for x, y in points], colour)
    shadow = Image.new("RGBA", image.size); ImageDraw.Draw(shadow).ellipse([7 * k, 16 * k, 25 * k, 23 * k], (0, 0, 0, 130)); image.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(k * .8)))
    shape([(7, 13), (17, 13), (17, 20), (15, 22), (9, 22), (7, 20)], (92, 52, 22, 255)); shape([(7, 13), (10, 13), (10, 22), (9, 22), (7, 20)], (128, 76, 32, 255)); d.ellipse([7 * k, 11 * k, 17 * k, 15 * k], (158, 104, 52, 255))
    shape([(9, 10), (15, 10), (16.5, 13.4), (7.5, 13.4)], (48, 50, 58, 255)); shape([(1, 6.5), (6, 5.5), (19, 5.5), (19, 9), (15, 10.6), (9, 10.6), (6, 9)], (66, 70, 80, 255))
    shape([(1, 6.5), (6, 4), (19, 4), (19, 6), (6, 6.6)], (150, 158, 172, 255)); shape([(6, 4), (19, 4), (19, 4.7), (5, 4.8)], (206, 214, 226, 255))
    shape([(11, 2.6), (22, .4), (22.4, 1.7), (11.4, 4)], (150, 98, 48, 255)); shape([(9, 1.4), (12.6, .8), (13.4, 4.4), (9.8, 5)], (84, 88, 98, 255)); shape([(9, 1.4), (12.6, .8), (12.8, 1.8), (9.2, 2.4)], (176, 182, 194, 255))
    return image.resize((26 * scale, 24 * scale), Image.LANCZOS)


def main():
    data = json.loads((HD / "ARMY__02_DAT_12.json").read_text()); scale = int(data["scale"]); sheet = roof(Image.open(HD / "ARMY__02_DAT_12.webp"))
    for name, (x, y, w, h, ox, oy) in data["frames"].items():
        if int(name) in YARD: sheet.alpha_composite(anvil(scale), ((x + ANVIL_AT[0] - ox) * scale, (y + ANVIL_AT[1] - oy) * scale))
    sheet.save(HD / "SMITHY__02_DAT_12.webp", quality=92, method=6); (HD / "SMITHY__02_DAT_12.json").write_text(json.dumps(data, separators=(",", ":")))

    frames = {f["frame"]: f for f in json.loads((ROOT / "assets/imported/battle_frames.json").read_text())["frames"] if f["template_file"] == "ARMY__02.DAT" and f["template_index"] == 12}
    source = Image.open(ROOT / "assets/imported/battle_frames.png").convert("RGBA"); small = Image.new("RGBA", (CELL[0] * COLUMNS, CELL[1] * 2))
    for number in range(FIRST, LAST + 1):
        f = frames[number]; at = ((number - FIRST) % COLUMNS * CELL[0], (number - FIRST) // COLUMNS * CELL[1]); assert (f["width"], f["height"]) <= CELL
        small.paste(roof(source.crop((f["x"], f["y"], f["x"] + f["width"], f["y"] + f["height"]))), at)
        if number in YARD: small.alpha_composite(anvil(1), (at[0] + ANVIL_AT[0], at[1] + ANVIL_AT[1]))
    small.save(ART / "smithy.png")

    # The portrait: the cell 12 of the enlarged portraits, 80 x 50 points in 8 columns.
    face = roof(Image.open(ART / "army02_portraits.webp").convert("RGBA").crop((4 * 320, 200, 5 * 320, 400))); face.save(ART / "smithy_portrait.webp", quality=92, method=6)


if __name__ == "__main__":
    main()
