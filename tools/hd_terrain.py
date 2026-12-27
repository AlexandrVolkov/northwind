"""The remake's ground in high resolution: enlarge the tiles of terrain.png of every map with Real-ESRGAN x4plus.

    python tools/hd_terrain.py 1 2          # numbers of maps; no arguments: every map
A tile is enlarged together with the edges of the neighbours it has most often on the maps, so that the seams meet; the same tile of
several maps is counted once (build/hd-tiles). The result, assets/remake/hd/terrain_NN.webp, has 32 cells of 136 pixels in a row: the tile
and 4 pixels of its neighbours around it, for the smooth reading. The reader is remake/HdPictures.cs.
"""
import argparse, collections, hashlib, json, pathlib
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCALE, EDGE, RIM, COLUMNS, BATCH = 4, 10, 4, 32, 9


def maps():
    yield 1, ROOT / "assets/imported"
    for folder in sorted((ROOT / "assets/imported/maps").iterdir()): yield int(folder.name), folder


def blades():
    """Thin strokes of grass, -1..1, that repeat every tile and so meet at every seam."""
    n = 32 * SCALE; noise = np.fft.fft2(np.random.default_rng(3).normal(0, 1, (n, n))); fy, fx = np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n), indexing="ij"); out = np.zeros((n, n))
    for angle in (-.5, 0., .45):   # leaning strokes, long along y and thin along x
        along, across = fy * np.cos(angle) + fx * np.sin(angle), fx * np.cos(angle) - fy * np.sin(angle)
        part = np.fft.ifft2(noise * np.exp(-(along / .06) ** 2) * np.exp(-((np.abs(across) - .17) / .09) ** 2) * np.exp(1j * angle * 40 * fx)).real; out = np.where(np.abs(part / part.std()) > np.abs(out), part / part.std(), out)
    return np.clip(out / 2.5, -1, 1)


def grass(big, small, strokes):
    """The network takes the grain of the grass for noise and wipes it off. What it wiped off is put back on the even places, with thin strokes as strong as the grain was there;
    the edges of stones, trees and bushes stay as the network drew them. big: a cell of the sheet, small: the same place in the original."""
    high, wide = big.shape[0] // SCALE, big.shape[1] // SCALE; big = big.astype(np.float32); lost = small.astype(np.float32) - big.reshape(high, SCALE, wide, SCALE, 3).mean((1, 3))
    grown = np.dstack([zoom(np.pad(lost[..., k], 2, "edge"), SCALE, order=3, mode="nearest", grid_mode=True)[2 * SCALE:-2 * SCALE, 2 * SCALE:-2 * SCALE] for k in range(3)])
    light = gaussian_filter(big.mean(-1), 1.5); slope = gaussian_filter(np.hypot(*np.gradient(light)), 3); even = np.clip(1.6 - slope / 2.2, 0, 1)[..., None]
    strength = gaussian_filter(np.abs(grown).mean(-1), 6)[..., None]; tint = big / np.maximum(big.mean(-1, keepdims=True), 1)
    hue = np.dstack([gaussian_filter(grown[..., k], 5) for k in range(3)])   # stones come out of the network pinkish: the colour of a place is that of the original everywhere
    return np.clip(big + (1 - even) * hue + even * (grown * .8 + strokes[..., None] * strength * tint * 2.2), 0, 255).astype(np.uint8)


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("maps", nargs="*", type=int); options = parser.parse_args()
    cache = ROOT / "build/hd-tiles"; cache.mkdir(parents=True, exist_ok=True); sheets, around, pixels = {}, {}, {}
    for number, folder in maps():
        data = json.loads((folder / "map.json").read_text()); image = np.array(Image.open(folder / "terrain.png").convert("RGB")); keys = []
        for t in range(data["tile_count"]):
            tile = image[t // COLUMNS * 32:t // COLUMNS * 32 + 32, t % COLUMNS * 32:t % COLUMNS * 32 + 32]; key = hashlib.sha1(tile.tobytes()).hexdigest()[:16]
            keys.append(key); pixels[key] = tile
        w, h = data["width"], data["height"]; cells = [keys[c & 65535] for c in data["cells"]]; sheets[number] = keys
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                i = y * w + x; around.setdefault(cells[i], collections.Counter())[tuple(cells[i + dy * w + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1))] += 1
    wanted = options.maps or list(sheets); size = 32 + 2 * EDGE
    def place(key):
        """The tile with the edges of its usual neighbours."""
        if key not in around: return np.pad(pixels[key], ((EDGE, EDGE), (EDGE, EDGE), (0, 0)), "reflect")   # a tile that only appears in play: a crater, a stump
        near = around[key].most_common(1)[0][0]; wide = np.vstack([np.hstack([pixels[k] for k in near[r * 3:r * 3 + 3]]) for r in range(3)])
        return wide[32 - EDGE:64 + EDGE, 32 - EDGE:64 + EDGE]
    todo = [k for k in dict.fromkeys(k for m in wanted for k in sheets[m]) if not (cache / f"{k}.png").exists()]
    print(f"{len(pixels)} different tiles, {len(todo)} to enlarge", flush=True)
    if todo:
        from realesrgan_ncnn_py import Realesrgan
        network = Realesrgan(gpuid=0, model=4)
    for start in range(0, len(todo), BATCH * BATCH):
        part = todo[start:start + BATCH * BATCH]; sheet = np.zeros((-(-len(part) // BATCH) * size, BATCH * size, 3), np.uint8)
        for n, key in enumerate(part):
            y, x = n // BATCH * size, n % BATCH * size; sheet[y:y + size, x:x + size] = place(key)
        big = np.array(network.process_pil(Image.fromarray(sheet)).convert("RGB")); rim = EDGE * SCALE - RIM; cell = 32 * SCALE + 2 * RIM
        for n, key in enumerate(part):
            y, x = n // BATCH * size * SCALE + rim, n % BATCH * size * SCALE + rim; Image.fromarray(big[y:y + cell, x:x + cell]).save(cache / f"{key}.png")
        print(f"{start + len(part)} of {len(todo)}", flush=True)
    out = ROOT / "assets/remake/hd"; out.mkdir(parents=True, exist_ok=True); cell = 32 * SCALE + 2 * RIM; strokes = np.pad(blades(), RIM, "wrap")
    for m in wanted:
        keys = sheets[m]; sheet = Image.new("RGB", (COLUMNS * cell, -(-len(keys) // COLUMNS) * cell))
        for t, key in enumerate(keys):
            picture = grass(np.array(Image.open(cache / f"{key}.png")), place(key)[EDGE - 1:EDGE + 33, EDGE - 1:EDGE + 33], strokes); sheet.paste(Image.fromarray(picture), (t % COLUMNS * cell, t // COLUMNS * cell))
        sheet.save(out / f"terrain_{m:02d}.webp", quality=82, method=6); print(m, sheet.size, flush=True)


if __name__ == "__main__": main()
