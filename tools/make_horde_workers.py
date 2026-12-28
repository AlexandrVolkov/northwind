#!/usr/bin/env python3
"""The remake's workers of the horde: the pictures of the ordinary worker (ARMY__02 templates 10, 8, 11) in white clothes, asked for by the user, 28.12.2026.

    python tools/make_horde_workers.py      # needs pillow and numpy

The horde has the same three workers as ARMY__01 templates 15 (empty), 17 (ore), 16 (timber) with the same order of frames; only their numbers differ.
Written for each: assets/remake/hd/ARMY__01_DAT_N.webp, -team.webp, .json (the enlarged picture) and the same in assets/remake/horde
(the original pixels on a sheet of the same layout, scale 1).
The reader is remake/HdPictures.cs. The brown of the tunic becomes white, the skin, the tools, the load and the shadow stay.
"""
import json, pathlib, shutil
import numpy as np
from PIL import Image, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCE, HD = ROOT / "assets/imported", ROOT / "assets/remake/hd"
PIXELS = ROOT / "assets/remake/horde"
TEAM = {(130, 16, 12), (113, 12, 8), (142, 20, 12), (158, 24, 16), (170, 28, 16), (101, 12, 8), (85, 8, 4), (186, 28, 20)}   # the band and the belt: the owner's colour


def cloth(rgb):
    """The brown of the tunic; the log is yellower, the skin has more blue, the band is red."""
    r, g, b = (rgb[..., i].astype(np.float32) for i in range(3))
    return (r >= 36) & (r <= 125) & (b <= 16) & (g / np.maximum(r, 1) > .45) & (g / np.maximum(r, 1) < .6)


def beside_log(rgb):
    """The lit edge of the log has the bright brown of the shoulders: within two pixels of the yellow of the log it is wood."""
    r, g, b = (rgb[..., i].astype(np.float32) for i in range(3)); log = (r >= 115) & (b <= 10) & (g / np.maximum(r, 1) >= .6)
    return (np.array(Image.fromarray(log.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(5))) > 0) & (r >= 86)


def whiten(rgb):
    light = rgb.astype(np.float32) @ np.array([.4, .5, .1], np.float32); shade = np.clip(118 + light * 2.1, 0, 246)
    return np.stack([shade, shade * .985, shade * .94], -1)


def main():
    data = json.loads((SOURCE / "battle_frames.json").read_text(encoding="utf-8")); atlas = np.array(Image.open(SOURCE / "battle_frames.png").convert("RGBA"))
    raw = {(f, i): bytes.fromhex(t["raw_record_hex"]) for f, a in json.loads((SOURCE / "templates.json").read_text(encoding="utf-8"))["armies"].items() for i, t in enumerate(a["templates"])}
    base = lambda f, i: int.from_bytes(raw[f, i][0x48:0x4a], "little")
    PIXELS.mkdir(exist_ok=True)
    for worker, horde in ((10, 15), (8, 17), (11, 16)):
        stem = HD / f"ARMY__02_DAT_{worker}"; out = HD / f"ARMY__01_DAT_{horde}"; sheet = json.loads(stem.with_suffix(".json").read_text()); scale = int(sheet["scale"]); move = base("ARMY__01.DAT", horde) - base("ARMY__02.DAT", worker)
        big = np.array(Image.open(stem.with_suffix(".webp")).convert("RGBA")); small = np.zeros((big.shape[0] // scale, big.shape[1] // scale, 4), np.uint8)
        frames = {f["frame"]: f for f in data["frames"] if f["template_file"] == "ARMY__02.DAT" and f["template_index"] == worker}
        for number, (x, y, w, h, dx, dy) in ((int(k), v) for k, v in sheet["frames"].items()):
            f = frames[number]; small[y:y + h, x:x + w] = atlas[f["y"] + dy:f["y"] + dy + h, f["x"] + dx:f["x"] + dx + w]
        mask = cloth(small[..., :3]) & (small[..., 3] > 0)
        if horde == 16: mask &= ~beside_log(small[..., :3])
        soft = np.clip((np.array(Image.fromarray(np.kron(mask.astype(np.uint8) * 255, np.ones((scale, scale), np.uint8))).filter(ImageFilter.GaussianBlur(.45 * scale))).astype(np.float32) / 255 - .3) / .4, 0, 1)[..., None]
        rgb = big[..., :3].astype(np.float32); warm = np.clip((rgb[..., 0] - rgb[..., 2] - 14) / 14, 0, 1)[..., None]   # the enlarging has moved the edges a little: grey iron and the shadow stay
        soft = soft * warm; big[..., :3] = np.clip(rgb * (1 - soft) + whiten(rgb) * soft, 0, 255).astype(np.uint8)
        Image.fromarray(big).save(out.with_suffix(".webp"), quality=92, method=6); shutil.copy(f"{stem}-team.webp", f"{out}-team.webp")
        team = np.isin(small[..., 0].astype(int) * 65536 + small[..., 1].astype(int) * 256 + small[..., 2], [r * 65536 + g * 256 + b for r, g, b in TEAM]) & (small[..., 3] > 0)
        band = np.zeros_like(small); band[team] = 255; band[..., :3] = np.where(team[..., None], np.clip(small[..., :1].astype(int) * 255 // 186, 0, 255), 0)
        small[..., :3] = np.where(mask[..., None], whiten(small[..., :3]).astype(np.uint8), small[..., :3]); Image.fromarray(small).save(PIXELS / f"{out.name}.webp", lossless=True); Image.fromarray(band).save(PIXELS / f"{out.name}-team.webp", lossless=True)
        placed = {str(int(k) + move): v for k, v in sheet["frames"].items()}
        for name, s in ((f"{out}.json", scale), (PIXELS / f"{out.name}.json", 1)): pathlib.Path(name).write_text(json.dumps({**sheet, "scale": s, "frames": placed}) + "\n")
        print(out.name, len(placed), "frames,", int(mask.sum()), "pixels of cloth")


if __name__ == "__main__": main()
