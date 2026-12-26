"""Draws the tops of the towers of the remake (docs/remake.md): a catapult and a ballista on a pivot, without wheels, and the crow's nest of the scout.

They are small models of beams rendered in the view of the original's sprites (orthographic, 42 degrees from above) and put into its palette. Not pictures of the original.
Usage: python3 tools/render_tower_tops.py   (writes remake/art/tower_tops.png and tower_scout.png)

The sheet has cells of 64x64: rows 0-7 the catapult looking N, NE, E ... NW, rows 8-15 the ballista; ten cells in a row: 0 loaded, 1-9 from the shot to loaded again.
The pivot stands at (32, 44) of a cell.
tower_scout.png is what lies over the scout on his tower: walls, posts and roof are cut from the original's frames, the nest is a model."""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CELL, SCALE, PIVOT, TILT = 64, 4, (32, 44), math.radians(42)
WOOD, DARK, ROPE, IRON, STONE, BOW, FEATHER = (178, 104, 30), (112, 64, 24), (176, 152, 100), (92, 96, 104), (150, 146, 138), (150, 66, 44), (222, 222, 214)
LIGHT = np.array([-.55, -.35, .76]); LIGHT = LIGHT / np.linalg.norm(LIGHT)


class Model:
    def __init__(self):
        self.faces = []

    def quad(self, points, color):
        self.faces.append((np.array(points, float), color))

    def beam(self, a, b, width, height=None, color=WOOD):
        """A box from a to b; its height lies as near to the vertical as it can."""
        a, b = np.array(a, float), np.array(b, float); height = height or width
        along = (b - a) / np.linalg.norm(b - a); up = np.array([0, 0, 1.]) if abs(along[2]) < .95 else np.array([0, 1., 0])
        side = np.cross(along, up); side /= np.linalg.norm(side); up = np.cross(side, along)
        s, u = side * width / 2, up * height / 2
        c = [p + i * s + j * u for p in (a, b) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for f in ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.quad([c[k] for k in f], color)

    def drum(self, centre, radius, height, color, sides=18, top=True, inner=None, lower=None):
        x, y, z = centre; lower = radius if lower is None else lower
        ring = [(math.cos(2 * math.pi * k / sides), math.sin(2 * math.pi * k / sides)) for k in range(sides + 1)]
        for (c0, s0), (c1, s1) in zip(ring, ring[1:]):
            self.quad([(x + c0 * lower, y + s0 * lower, z), (x + c1 * lower, y + s1 * lower, z), (x + c1 * radius, y + s1 * radius, z + height), (x + c0 * radius, y + s0 * radius, z + height)], color)
            if top:
                self.quad([(x, y, z + height), (x + c0 * radius, y + s0 * radius, z + height), (x + c1 * radius, y + s1 * radius, z + height), (x, y, z + height)], inner or color)

    def ball(self, centre, radius, color):
        x, y, z = centre
        def p(a, b): return (x + radius * math.cos(a) * math.cos(b), y + radius * math.sin(a) * math.cos(b), z + radius * math.sin(b))
        for i in range(12):
            for k in range(-4, 4):
                a, a2, b, b2 = i * math.pi / 6, (i + 1) * math.pi / 6, k * math.pi / 8, (k + 1) * math.pi / 8
                self.quad([p(a, b), p(a2, b), p(a2, b2), p(a, b2)], color)

    def turned(self, direction):
        """Models look along +y (north); the directions go clockwise."""
        t = -direction * math.pi / 4; m = np.array([[math.cos(t), -math.sin(t), 0], [math.sin(t), math.cos(t), 0], [0, 0, 1]])
        out = Model(); out.faces = [(p @ m.T, c) for p, c in self.faces]; return out


def render(model, keep=None):
    n = CELL * SCALE; depth = np.full((n, n), np.inf); rgb = np.zeros((n, n, 3))
    for points, color in model.faces:
        if keep is not None and not keep(points.mean(axis=0)):
            continue
        normal = np.zeros(3)
        for k in range(4):
            normal += np.cross(points[k] - points[0], points[(k + 1) % 4] - points[0])
        if np.linalg.norm(normal) < 1e-9:
            continue
        normal /= np.linalg.norm(normal); view = np.array([0, -math.cos(TILT), math.sin(TILT)])
        if normal @ view < 0:
            normal = -normal
        shade = .34 + .86 * max(0, normal @ LIGHT)
        sx = (points[:, 0] + PIVOT[0]) * SCALE; sy = (PIVOT[1] - points[:, 1] * math.sin(TILT) - points[:, 2] * math.cos(TILT)) * SCALE; dz = points[:, 1] * math.cos(TILT) - points[:, 2] * math.sin(TILT)
        for tri in ((0, 1, 2), (0, 2, 3)):
            x, y, z = sx[list(tri)], sy[list(tri)], dz[list(tri)]; area = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
            if abs(area) < 1e-6:
                continue
            x0, x1, y0, y1 = max(0, int(x.min())), min(n, int(x.max()) + 2), max(0, int(y.min())), min(n, int(y.max()) + 2)
            if x0 >= x1 or y0 >= y1:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
            w1 = ((gx - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (gy - y[0])) / area; w2 = ((x[1] - x[0]) * (gy - y[0]) - (gx - x[0]) * (y[1] - y[0])) / area
            d = z[0] + w1 * (z[1] - z[0]) + w2 * (z[2] - z[0]); inside = (w1 >= -1e-6) & (w2 >= -1e-6) & (w1 + w2 <= 1 + 1e-6) & (d < depth[y0:y1, x0:x1] - 1e-6)
            depth[y0:y1, x0:x1][inside] = d[inside]; rgb[y0:y1, x0:x1][inside] = np.array(color) * shade
    cover = np.isfinite(depth); blocks = cover.reshape(CELL, SCALE, CELL, SCALE); part = blocks.mean(axis=(1, 3))
    total = (rgb * cover[..., None]).reshape(CELL, SCALE, CELL, SCALE, 3).sum(axis=(1, 3)); color = total / np.maximum(blocks.sum(axis=(1, 3)), 1)[..., None]
    return color, part >= .4


def catapult(arm, loaded):
    """arm: degrees from the horizontal behind the machine up to the front."""
    m = Model(); m.drum((0, 0, 0), 9, 2, DARK, inner=WOOD); m.drum((0, 0, 2), 4, 2, IRON)
    for x in (-6.5, 6.5):
        m.beam((x, -13, 5), (x, 13, 5), 2.4, 2.6)                       # the bed
        m.beam((x, 4, 5), (x, 4, 17), 2.4, 2.4)                          # the posts
        m.beam((x, 12, 6), (x, 4.6, 15), 1.8, 1.8, DARK); m.beam((x, -5, 6), (x, 3.4, 13), 1.8, 1.8, DARK)
    for y, z in ((-12, 5), (0, 5), (12, 5)):
        m.beam((-7.5, y, z), (7.5, y, z), 2.2, 2.2, DARK if y == 0 else WOOD)
    m.beam((-8, 4, 17), (8, 4, 17), 2.8, 2.8); m.beam((-2.6, 4, 17), (2.6, 4, 17), 3.8, 3.8, ROPE); m.beam((-6, 0, 6.6), (6, 0, 6.6), 2.8, 2.8, ROPE)
    a = math.radians(arm); y, z = -math.cos(a), math.sin(a); foot = np.array([0, 0, 6.6]); tip = foot + np.array([0, y, z]) * 17
    m.beam(foot, tip, 1.9, 1.9); bowl = foot + np.array([0, y, z]) * 18.5; m.drum(bowl - [0, 0, 1.4], 3.7, 2.6, DARK, 12, inner=(70, 40, 16), lower=2.2)
    if loaded:
        m.ball(bowl + [0, 0, 2], 2.9, STONE)
    return m


def ballista(drawn, loaded):
    """drawn: 0 the string is loose, 1 it is held back."""
    m = Model(); m.drum((0, 0, 0), 9, 2, DARK, inner=WOOD); m.drum((0, 0, 2), 3.4, 6, DARK)
    m.beam((0, -5, 2), (0, -1, 8), 2, 2); m.beam((-5, 0, 2), (-1, 0, 8), 2, 2); m.beam((5, 0, 2), (1, 0, 8), 2, 2)
    m.beam((0, -15, 9), (0, 14, 11), 4.4, 2.6); m.beam((0, -15, 10.6), (0, 14, 12.6), 1.2, 1, DARK); m.beam((-4, -13, 9.6), (4, -13, 9.6), 1.8, 1.8, IRON)
    bend = 1 + 4 * drawn; curve = [(17 * t * (1 - .1 * drawn * t), 12 - bend * 1.7 * t * t + 1.8 * math.sin(t * math.pi), 12.2) for t in (0, .25, .5, .75, 1)]
    for s in (-1, 1):
        for p, q, w in zip(curve, curve[1:], (3, 2.8, 2.3, 1.7)):
            m.beam((s * p[0], p[1], p[2]), (s * q[0], q[1], q[2]), w, w, BOW)
        m.beam((s * curve[-1][0], curve[-1][1], 12.4), (0, 9 - 18 * drawn if drawn else curve[-1][1], 12.6), .7, .7, FEATHER)
    m.drum((0, 12, 10), 2.4, 4, IRON, 10)
    if loaded:
        m.beam((0, -9, 13.2), (0, 17, 14.6), 1.5, 1.5, (236, 150, 48)); m.beam((0, 16, 14.6), (0, 20.5, 14.8), 2.6, 1.6, IRON); m.beam((0, -10, 13.6), (0, -6, 13.8), 3.2, 1.2, FEATHER)
    return m


def nest():
    m = Model(); m.drum((0, 0, 0), 7.5, 1.4, DARK, inner=WOOD, lower=6)
    for k in range(10):
        a = 2 * math.pi * k / 10 + .15; m.beam((7 * math.cos(a), 7 * math.sin(a), 0), (8 * math.cos(a), 8 * math.sin(a), 7.5), 2, 2, WOOD if k % 2 else DARK)
    for z, r, c in ((3.4, 7.7, ROPE), (7.4, 8.2, WOOD)):
        for k in range(14):
            a, b = 2 * math.pi * k / 14, 2 * math.pi * (k + 1) / 14; m.beam((r * math.cos(a), r * math.sin(a), z), (r * math.cos(b), r * math.sin(b), z), 1.7, 1.7, c)
    return m


def frame(number):
    """A frame of the tower of the original (ARMY__02, the template 13) from the atlas of the port."""
    f = next(f for f in json.loads((ROOT / "assets/imported/battle_frames.json").read_text())["frames"] if f["template_file"] == "ARMY__02.DAT" and f["template_index"] == 13 and f["frame"] == number)
    return np.array(Image.open(ROOT / "assets/imported/battle_frames.png").convert("RGBA").crop((f["x"], f["y"], f["x"] + f["width"], f["y"] + f["height"])))


def scout(put_nest):
    """What lies over the scout who stands on the deck of the open tower (the frame 1615): the front walls up to the rim, two posts, the straw roof of the frame 1616 lifted, the nest. 64x116; the frame begins at the row 21."""
    lift, top = 14, 21; out = Image.new("RGBA", (64, 116)); whole, bare = frame(1616), frame(1615); y, x = np.mgrid[:whole.shape[0], :64]
    r, g, b = (whole[..., k].astype(int) for k in range(3)); straw = (whole[..., 3] > 0) & (y < 44) & (g > r * .82) & (g > b * 1.5)
    front = bare.copy(); front[y < 34 + 11 * (1 - np.abs(x - 28) / 20)] = 0; front[:, (x[0] < 6) | (x[0] > 49)] = 0; out.alpha_composite(Image.fromarray(front), (0, top))
    pixels = out.load()
    for left in (8, 45):
        for row in range(20, 36):
            for k, c in enumerate(((132, 78, 20), (92, 52, 16), (60, 34, 12))):
                pixels[left + k, top + row] = (*c, 255)
    roof = whole.copy(); roof[~straw] = 0; roof = Image.fromarray(roof); shade = Image.fromarray(np.dstack([np.full(straw.shape + (3,), 26, np.uint8), straw * 255]).astype(np.uint8))
    out.alpha_composite(shade, (0, top - lift + 2)); out.alpha_composite(roof, (0, top - lift))   # the dark underside of the straw
    for cell in put_nest:
        out.alpha_composite(cell.crop((3, 24, 61, 50)), (0, 0))
    return out


def palette():
    atlas = np.array(Image.open(ROOT / "assets/imported/battle_frames.png").convert("RGBA")); used = atlas[atlas[..., 3] == 255][:, :3]
    colours, counts = np.unique(used, axis=0, return_counts=True); return colours[counts > 200].astype(float)


def main():
    colours = palette(); sheet = np.zeros((17 * CELL, 10 * CELL, 4), np.uint8); noise = np.random.default_rng(7).normal(1, .07, (CELL, CELL, 1))
    def put(row, column, picture):
        color, mask = picture; near = np.zeros((CELL, CELL, 3), np.uint8)
        if mask.any():
            c = np.clip(color * noise, 0, 255)[mask]; near[mask] = colours[((c[:, None] - colours[None]) ** 2).sum(-1).argmin(1)]
        sheet[row * CELL:(row + 1) * CELL, column * CELL:(column + 1) * CELL] = np.dstack([near, mask * 255])
    arms = [(14, True), (70, False), (112, False), (100, False), (84, False), (68, False), (52, False), (36, False), (20, False), (14, False)]
    strings = [(1, True), (0, False), (0, False), (.15, False), (.3, False), (.5, False), (.65, False), (.8, False), (1, False), (1, True)]
    for d in range(8):
        for k in range(10):
            put(d, k, render(catapult(*arms[k]).turned(d))); put(8 + d, k, render(ballista(*strings[k]).turned(d)))
    put(16, 0, render(nest(), lambda p: p[1] > 0 or p[2] < 1.5)); put(16, 1, render(nest(), lambda p: p[1] <= 0 and p[2] >= 1.5))
    cells = [Image.fromarray(sheet[16 * CELL:17 * CELL, k * CELL:(k + 1) * CELL].copy()) for k in (0, 1)]; scout(cells).save(ROOT / "remake/art/tower_scout.png", optimize=True)
    sheet = sheet[:16 * CELL]
    Image.fromarray(sheet).save(ROOT / "remake/art/tower_tops.png", optimize=True)


if __name__ == "__main__":
    main()
