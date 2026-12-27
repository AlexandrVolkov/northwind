"""The remake's sprites in high resolution: enlarge the frames of battle_frames*.png with Real-ESRGAN x4plus.

    python tools/hd_sprites.py ARMY__02.DAT:0 ARMY__02.DAT:2      # templates of a file; no arguments: every template
Needs pillow, numpy, scipy and realesrgan-ncnn-py (docs/remake.md, "Графика в высоком разрешении").

Every frame is cut to its content, all frames of a template are laid on one sheet and enlarged at once. For each template the
result is three files in assets/remake/hd: NAME.webp (colour and outline), NAME-team.webp (where the owner's colour goes:
brightness and cover, only for templates that have it) and NAME.json (the place of every frame).
The reader is remake/HdPictures.cs.
"""
import argparse, hashlib, json, pathlib, time
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, uniform_filter
from hd_terrain import blades, grass

Image.MAX_IMAGE_PIXELS = None
ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE = ROOT / "assets/imported"
SPECKS = {("ARMY__03.EFF", 0), *(("ARMY__00.EFF", i) for i in (30, 31, 32))}   # lightning: the darkest colour of the palette stands in the middle of the white
SCALE, RIM, PAD = 4, 4, 8          # PAD: clear pixels around a frame, so the neighbours do not change it


def bleed(rgb, keep):
    """Colour of the nearest pixel of `keep` for every other pixel: the edge has no dark or foreign rim after the enlarging."""
    if not keep.any(): return rgb
    return rgb[tuple(distance_transform_edt(~keep, return_distances=False, return_indices=True))]


def outline(mask, sigma=.62, level=.42, soft=.16):
    """A hard mask enlarged with an even edge; the level is under a half so that one-pixel things (a spear, its shadow) stay."""
    def grown(some, level):
        return np.clip((gaussian_filter(np.kron(some.astype(np.float32), np.ones((SCALE, SCALE), np.float32)), sigma * SCALE) - level) / (2 * soft) + .5, 0, 1)
    lone = mask & (uniform_filter(mask.astype(np.float32), 3, mode="constant") * 9 < 2.5)   # a spark of one or two pixels: the smoothing alone would put it out
    return np.maximum(grown(mask, level), grown(lone, .17)) if lone.any() else grown(mask, level)


def pack(sizes):
    """Rows of frames on a sheet about as wide as it is tall (a texture may have 16384 pixels on a side)."""
    area = sum((w + 2 * PAD) * (h + 2 * PAD) for w, h in sizes); width = max(256, max(w for w, _ in sizes) + 2 * PAD, int(area ** .5 * 1.04)) + 7 & ~7
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i][1]); places = [None] * len(sizes); x = y = row = 0
    for i in order:
        w, h = sizes[i][0] + 2 * PAD, sizes[i][1] + 2 * PAD
        if x + w > width: x, y, row = 0, y + row, 0
        places[i] = (x + PAD, y + PAD); x += w; row = max(row, h)
    return places, y + row, width


def build(name, index, frames, pages, teams, network, out):
    items, unique, table = [], {}, {}
    for f in frames:
        box = (f["x"], f["y"], f["x"] + f["width"], f["y"] + f["height"]); image = pages[f["page"]].crop(box); cut = image.getbbox()
        if cut is None: continue
        pixels = np.array(image.crop(cut)); team = np.zeros(pixels.shape[:2], bool); slot = f.get("team_slot", -1)
        if slot is not None and slot >= 0:
            left, top = slot % 64 * 64, slot // 64 * 64; place = (left + cut[0], top + cut[1], left + cut[2], top + cut[3])
            for sheet in teams: team |= (np.array(sheet.crop(place)) != pixels).any(-1)
        if (name, index) in SPECKS:
            body = pixels[..., 3] > 127; inside = distance_transform_edt(np.pad(body, 1))[1:-1, 1:-1] > 2
            pixels[..., :3] = bleed(pixels[..., :3], body & ~(inside & (pixels[..., :3].max(-1) < 80)))
        key = (pixels.shape, pixels.tobytes(), team.tobytes())
        if key not in unique: unique[key] = len(items); items.append((pixels, team))
        table[f["frame"]] = (unique[key], cut[0], cut[1])
    places, height, width = pack([(p.shape[1], p.shape[0]) for p, _ in items]); shape = (height, width)
    colour = np.zeros((*shape, 3), np.uint8); solid = np.zeros(shape, bool); owner = np.zeros(shape, bool)
    for (pixels, team), (x, y) in zip(items, places):
        area = np.s_[y:y + pixels.shape[0], x:x + pixels.shape[1]]
        colour[area] = pixels[..., :3]; solid[area] = pixels[..., 3] > 127; owner[area] = team
    started = time.time(); sheet = bleed(colour, solid); kept = ROOT / f"build/hd-raw/{hashlib.sha1(sheet.tobytes() + str(shape).encode()).hexdigest()[:16]}.png"
    if not kept.exists():   # the slow part, kept for the next run of the tool
        kept.parent.mkdir(parents=True, exist_ok=True); Image.fromarray(np.array(network.process_pil(Image.fromarray(sheet)).convert("RGB"))).save(kept)
    big = np.array(Image.open(kept))
    if all(p.shape[0] % 32 == 0 and p.shape[1] % 32 == 0 and (p[..., 3] > 127).mean() > .95 for p, _ in items):
        # a piece of the ground (a pile of ore, a field): the same grain as the ground of the map, straight edges up to the neighbour
        for (pixels, _), (x, y) in zip(items, places):
            h, w = pixels.shape[:2]; area = np.s_[y - RIM:y + h + RIM, x - RIM:x + w + RIM]; fine = np.s_[(y - RIM) * SCALE:(y + h + RIM) * SCALE, (x - RIM) * SCALE:(x + w + RIM) * SCALE]
            lines = np.pad(blades(), ((RIM * SCALE, h * SCALE - 32 * SCALE + RIM * SCALE), (RIM * SCALE, w * SCALE - 32 * SCALE + RIM * SCALE)), "wrap")
            green = big[fine].astype(np.float32); lines = lines * gaussian_filter((green[..., 1] > green[..., 0] * 1.15).astype(np.float32), 3)   # no strokes on stone and ploughed soil
            big[fine] = grass(big[fine], sheet[area], lines); solid[area] = np.pad(solid[y:y + h, x:x + w], RIM, "edge")
    cover = outline(solid)
    stem = f"{name.replace('.', '_')}_{index}"; out.mkdir(parents=True, exist_ok=True); base = big
    if owner.any():
        cloth = outline(owner & solid, .5, .36, .22); base = bleed(big, cloth <= 0)
        light = np.clip(big.max(-1), 0, 255).astype(np.uint8)
        Image.fromarray(np.dstack([light, light, light, (cloth * cover * 255).astype(np.uint8)])).save(out / f"{stem}-team.webp", quality=90, method=6)
    Image.fromarray(np.dstack([base, (cover * 255).astype(np.uint8)])).save(out / f"{stem}.webp", quality=92, method=6)
    # a frame: x, y of its content on the sheet and its size in original pixels, then its shift inside the original frame
    rows = {str(n): [*places[i], items[i][0].shape[1], items[i][0].shape[0], dx, dy] for n, (i, dx, dy) in table.items()}
    (out / f"{stem}.json").write_text(json.dumps({"scale": SCALE, "team": bool(owner.any()), "frames": rows}, separators=(",", ":")) + "\n")
    print(f"{stem}: {len(table)} frames, {len(items)} different, {width}x{height}, {time.time() - started:.0f} s", flush=True)


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("templates", nargs="*"); parser.add_argument("--missing", action="store_true", help="only templates that have no sheet yet")
    options = parser.parse_args()
    from realesrgan_ncnn_py import Realesrgan
    data = json.loads((SOURCE / "battle_frames.json").read_text()); groups = {}
    for f in data["frames"]: groups.setdefault((f["template_file"], f["template_index"]), []).append(f)
    pages = [Image.open(SOURCE / n).convert("RGBA") for n in ("battle_frames.png", "battle_frames_horde.png")]
    teams = [Image.open(SOURCE / f"battle_frames_team_{t:02d}.png").convert("RGBA") for t in data["team_tables"]]
    wanted = [(t.split(":")[0], int(t.split(":")[1])) for t in options.templates] or sorted(groups)
    network = Realesrgan(gpuid=0, model=4); out = ROOT / "assets/remake/hd"
    for name, index in wanted:
        if options.missing and (out / f"{name.replace('.', '_')}_{index}.json").exists(): continue
        build(name, index, groups[name, index], pages, teams, network, out)


if __name__ == "__main__": main()
