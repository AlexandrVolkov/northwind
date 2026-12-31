"""31.12: the shaping tools of the legends' models (tools/legend_models.py): bodies cast from soft solids, fur of tufts, tubes, plates and leaves, all of numpy.

A model is a set of parts, each a mesh in the rest pose (metres, z up, facing −y) with a colour, a material and up to four bones for every vertex.
The pose turns the bones, the vertices follow (linear blend skinning); Blender only gets the finished points and films them."""
import numpy as np
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

RNG = np.random.default_rng(1131)
V = lambda *a: np.array(a, float)


def unit(v):
    v = np.asarray(v, float); return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def euler(x=0, y=0, z=0):
    x, y, z = np.radians([x, y, z]); cx, sx, cy, sy, cz, sz = np.cos(x), np.sin(x), np.cos(y), np.sin(y), np.cos(z), np.sin(z)
    return np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])


# ---- a smooth noise of the space, the same for every frame ----
_GRID = np.random.default_rng(7).random((32, 32, 32))


def noise(p, scale=1.0):
    """0…1, trilinear over a grid of 32³ that repeats."""
    q = np.asarray(p, float) * scale + 100; i = np.floor(q).astype(int); f = q - i; f = f * f * (3 - 2 * f); out = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = np.where(a, f[..., 0], 1 - f[..., 0]) * np.where(b, f[..., 1], 1 - f[..., 1]) * np.where(c, f[..., 2], 1 - f[..., 2])
                out = out + w * _GRID[(i[..., 0] + a) % 32, (i[..., 1] + b) % 32, (i[..., 2] + c) % 32]
    return out


def fbm(p, scale=1.0, octaves=3):
    return sum(noise(p, scale * 2 ** o) / 2 ** o for o in range(octaves)) / sum(1 / 2 ** o for o in range(octaves))


# ---- solids: a distance below zero inside ----
class Ball:
    def __init__(self, at, r, bone, turn=None, colour=None): self.at, self.r, self.bone, self.turn, self.colour = V(*at), V(*(r if np.ndim(r) else (r, r, r))), bone, turn, colour
    def reach(self): m = self.r.max(); return self.at - m, self.at + m
    def __call__(self, p):
        q = p - self.at
        if self.turn is not None: q = q @ euler(*self.turn)
        a = np.linalg.norm(q / self.r, axis=-1); b = np.linalg.norm(q / self.r ** 2, axis=-1); return a * (a - 1) / np.maximum(b, 1e-6)


class Bone:
    """A round rod from a to b, ra thick there and rb here."""
    def __init__(self, a, b, ra, rb, bone, colour=None): self.a, self.b, self.ra, self.rb, self.bone, self.colour = V(*a), V(*b), ra, rb, bone, colour
    def reach(self): m = max(self.ra, self.rb); return np.minimum(self.a, self.b) - m, np.maximum(self.a, self.b) + m
    def __call__(self, p):
        d = self.b - self.a; h = np.clip((p - self.a) @ d / (d @ d), 0, 1); return np.linalg.norm(p - self.a - h[..., None] * d, axis=-1) - (self.ra + (self.rb - self.ra) * h)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)


def cast(solids, k=0.15, step=0.05, cuts=(), blur=0.07, colour=(1, 1, 1)):
    """One skin over the solids: (points, faces, bone names and weights, colours). The solids that lie near a point move it."""
    lo = np.min([s.reach()[0] for s in solids], 0) - 0.2; hi = np.max([s.reach()[1] for s in solids], 0) + 0.2
    axes = [np.arange(a, b, step) for a, b in zip(lo, hi)]; grid = np.stack(np.meshgrid(*axes, indexing="ij"), -1)
    field = np.full(grid.shape[:3], 9.0)
    for s in solids:   # each solid only where it reaches
        a, b = s.reach(); cut = tuple(slice(max(0, int((x - l - 0.35) / step)), int((y - l + 0.35) / step) + 2) for x, y, l in zip(a, b, lo))
        field[cut] = smin(field[cut], s(grid[cut]), k)
    for c in cuts: field = -smin(-field, c(grid), 0.04)
    points, faces, _, _ = marching_cubes(field, 0, spacing=(step,) * 3); points = points + lo
    a, b, c = (points[faces[:, i]] for i in range(3))
    if (a * np.cross(b, c)).sum() < 0: faces = faces[:, ::-1]   # outwards
    d = np.stack([s(points) for s in solids], 1); w = np.exp(-(d - d.min(1, keepdims=True)) / blur); w /= w.sum(1, keepdims=True)
    shades = np.array([s.colour if s.colour is not None else colour for s in solids], float)
    names = [s.bone for s in solids]; bones = sorted(set(names)); by = np.zeros((len(points), len(bones)))
    for i, n in enumerate(names): by[:, bones.index(n)] += w[:, i]
    return Part(points, faces, bones, by, w @ shades)


class Part:
    """A mesh in the rest pose: points n×3, faces m×3, the weights n×bones, colours n×3 (linear), the material's name."""
    def __init__(self, points, faces, bones, weights, colours, material="skin", smooth=True):
        self.points, self.faces, self.bones, self.weights = np.asarray(points, float), np.asarray(faces, int), list(bones), np.asarray(weights, float)
        self.colours = np.broadcast_to(np.asarray(colours, float), self.points.shape).copy(); self.material, self.smooth = material, smooth

    def normals(self):
        a, b, c = (self.points[self.faces[:, i]] for i in range(3)); f = np.cross(b - a, c - a); n = np.zeros_like(self.points)
        for i in range(3): np.add.at(n, self.faces[:, i], f)
        return unit(n)

    def of(self, material): self.material = material; return self
    def flat(self): self.smooth = False; return self
    def paint(self, f): self.colours = np.clip(f(self.points, self.normals(), self.colours), 0, 1); return self
    def push(self, f): self.points = self.points + self.normals() * np.asarray(f(self.points))[:, None]; return self


def join(parts):
    """Parts of one material as one mesh."""
    bones = sorted({b for p in parts for b in p.bones}); points, faces, weights, colours, at = [], [], [], [], 0
    for p in parts:
        w = np.zeros((len(p.points), len(bones)))
        for i, b in enumerate(p.bones): w[:, bones.index(b)] += p.weights[:, i]
        points.append(p.points); faces.append(p.faces + at); weights.append(w); colours.append(p.colours); at += len(p.points)
    return Part(np.concatenate(points), np.concatenate(faces), bones, np.concatenate(weights), np.concatenate(colours), parts[0].material, parts[0].smooth)


def tube(path, radii, bones, colour, material="skin", sides=8, twist=0.0):
    """A tube along the points of a path; bones: one name, or a name for each point."""
    path = np.asarray(path, float); radii = np.broadcast_to(np.asarray(radii, float), len(path)); way = unit(np.gradient(path, axis=0)); up = V(0.13, 0.21, 0.97) if abs(way[0][2]) < 0.9 else V(1, 0.1, 0)
    points, faces = [], []
    for i, (p, t, r) in enumerate(zip(path, way, radii)):
        s = unit(np.cross(t, up)); u = np.cross(s, t); up = u; a = np.linspace(0, 2 * np.pi, sides, endpoint=False) + twist * i
        points.append(p + r * (np.cos(a)[:, None] * s + np.sin(a)[:, None] * u))
    n = len(path)
    for i in range(n - 1):
        for j in range(sides):
            a, b, c, d = i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j; faces += [(a, b, c), (a, c, d)]
    points = np.concatenate(points + [path[:1], path[-1:]]); e = n * sides
    for j in range(sides): faces += [(e, (j + 1) % sides, j), (e + 1, (n - 1) * sides + j, (n - 1) * sides + (j + 1) % sides)]
    per = [bones] * n if isinstance(bones, str) else list(bones); names = sorted(set(per)); w = np.zeros((len(points), len(names)))
    for i, b in enumerate(per): w[i * sides:(i + 1) * sides, names.index(b)] = 1
    w[e, names.index(per[0])] = 1; w[e + 1, names.index(per[-1])] = 1
    return Part(points, faces, names, w, colour, material)


def lathe(profile, at, axis, bone, colour, material="skin", sides=20):
    """A turned thing: (radius, height) along the axis from the point."""
    axis = unit(axis); s = unit(np.cross(axis, V(0.3, 0.9, 0.1) if abs(axis[1]) < 0.9 else V(1, 0, 0))); u = np.cross(axis, s); a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    ring = np.cos(a)[:, None] * s + np.sin(a)[:, None] * u; points = np.concatenate([V(*at) + axis * h + ring * max(r, 1e-3) for r, h in profile]); faces = []
    for i in range(len(profile) - 1):
        for j in range(sides):
            p, q, r, t = i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j; faces += [(p, q, r), (p, r, t)]
    return Part(points, faces, [bone], np.ones((len(points), 1)), colour, material)


def plate(outline, at, right, up, thick, bone, colour, material="skin", bulge=0.0):
    """A flat piece (a blade, a shield): the outline in its plane, bulging in the middle."""
    outline = np.asarray(outline, float); right, up = unit(right), unit(up); out = np.cross(right, up); n = len(outline); mid = outline.mean(0)
    front, back, rings = [], [], (1.0, 0.75, 0.45, 0.0)
    for s in rings:
        o = mid + (outline - mid) * s; h = bulge * (1 - s * s); front.append(V(*at) + o[:, :1] * right + o[:, 1:] * up + out * (h + thick / 2)); back.append(V(*at) + o[:, :1] * right + o[:, 1:] * up + out * (h - thick / 2))
    points = np.concatenate(front + back); faces = []; m = len(rings) * n
    for i in range(len(rings) - 1):
        for j in range(n):
            a, b, c, d = i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j; faces += [(a, b, c), (a, c, d), (a + m, c + m, b + m), (a + m, d + m, c + m)]
    for j in range(n): a, b = j, (j + 1) % n; faces += [(a, a + m, b + m), (a, b + m, b)]
    return Part(points, faces, [bone], np.ones((len(points), 1)), colour, material)


def tufts(skin, count, length, width, comb, colour, where=None, lift=0.35, droop=0.0, seed=1, material="fur", free=False, mess=0.22):
    """Locks of fur (or moss, grass, feather) over a skin. length, colour: functions of the place and its normal and colour; comb: the way the hair is laid."""
    rng = np.random.default_rng(seed); a, b, c = (skin.points[skin.faces[:, i]] for i in range(3)); area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    if where is not None: area = area * np.maximum(where((a + b + c) / 3), 0)
    f = rng.choice(len(area), count, p=area / area.sum()); u = rng.random((count, 2)); u = np.where(u.sum(1, keepdims=True) > 1, 1 - u, u)
    n = skin.normals(); pick = lambda x: x[skin.faces[f, 0]] * (1 - u.sum(1))[:, None] + x[skin.faces[f, 1]] * u[:, :1] + x[skin.faces[f, 2]] * u[:, 1:]
    p, nn, base, w = pick(skin.points), unit(pick(n)), pick(skin.colours), pick(skin.weights)
    way = np.broadcast_to(np.asarray(comb(p) if callable(comb) else comb, float), p.shape); 
    if not free: way = way - (way * nn).sum(1, keepdims=True) * nn   # along the skin; a free lock hangs as it is told
    way = unit(unit(way) + nn * lift + rng.normal(0, mess, p.shape)); L = (length(p) if callable(length) else np.full(count, length)) * rng.uniform(0.7, 1.3, count); W = (width(p) if callable(width) else np.full(count, width)) * rng.uniform(0.75, 1.25, count)
    side = unit(np.cross(way, nn)); top = np.cross(side, way); bend = V(0, 0, -1) * droop; rows = []
    for t, s in ((0, 1.0), (0.45, 0.85), (0.8, 0.45)):   # the lock: three-sided, thin to the tip
        m = p - nn * 0.02 + way * (L * t)[:, None] + bend * (L * t * t)[:, None]
        rows += [m + side * (W * s)[:, None], m - side * (W * s)[:, None], m + top * (W * s * 0.7)[:, None]]
    points = np.stack(rows + [p + way * L[:, None] + bend * L[:, None]], 1).reshape(-1, 3); faces = []
    for r in (0, 3):
        for i, j in ((0, 2), (2, 1), (1, 0)): faces += [(r + i, r + j, r + 3 + j), (r + i, r + 3 + j, r + 3 + i)]
    faces += [(6, 8, 9), (8, 7, 9), (7, 6, 9)]
    faces = (np.arange(count)[:, None, None] * 10 + np.array(faces)[None]).reshape(-1, 3)
    shade = colour(p, nn, base, rng) if callable(colour) else np.broadcast_to(np.asarray(colour, float), p.shape) * rng.uniform(0.75, 1.25, (count, 1))
    tone = np.array([0.62] * 3 + [0.95] * 3 + [1.12] * 3 + [1.25]); shades = np.clip(shade[:, None] * tone[None, :, None], 0, 1).reshape(-1, 3)
    return Part(points, faces, skin.bones, np.repeat(w, 10, 0), shades, material)


def leaves(places, bones, size, colours, seed=3, spread=0.3, count=8, material="leaf"):
    """Clusters of folded leaves round the given places."""
    rng = np.random.default_rng(seed); points, faces, shades, names, owner = [], [], [], sorted(set(bones)), []
    for place, bone in zip(places, bones):
        for _ in range(count):
            at = V(*place) + rng.normal(0, spread, 3) * V(1, 1, 0.7); way = unit(at - V(*place) + V(0, 0, -0.04) + rng.normal(0, 0.12, 3)); up = unit(rng.normal(0, 0.5, 3) + V(0, 0, 1)); s = unit(np.cross(way, up)); up = np.cross(s, way)
            L = size * rng.uniform(0.7, 1.4); i = len(points); points += [at, at + way * L * 0.5 + s * L * 0.36 + up * L * 0.12, at + way * L, at + way * L * 0.5 - s * L * 0.36 + up * L * 0.12, at + way * L * 0.5]
            faces += [(i, i + 1, i + 4), (i + 1, i + 2, i + 4), (i, i + 4, i + 3), (i + 4, i + 2, i + 3)]; c = V(*colours[rng.integers(len(colours))]) * rng.uniform(0.7, 1.3); shades += [c * 0.7, c, c * 1.2, c, c * 0.9]; owner += [names.index(bone)] * 5
    w = np.zeros((len(points), len(names))); w[np.arange(len(points)), owner] = 1
    return Part(points, faces, names, w, np.clip(shades, 0, 1), material, False)


def follow(part, skin):
    """The part takes the bones of the nearest place of a skin."""
    _, i = cKDTree(skin.points).query(part.points); part.bones, part.weights = skin.bones, skin.weights[i]; return part


# ---- the skeleton ----
class Skeleton:
    def __init__(self, bones): self.bones = {n: (parent, V(*at)) for n, (parent, at) in bones.items()}   # a parent stands before its children

    def pose(self, turns, moves=None):
        """Each bone's 3×4 matrix from the rest pose: turns {bone: (x, y, z)} in degrees about its joint, moves {bone: (x, y, z)}."""
        out = {}
        for n, (parent, at) in self.bones.items():
            r = euler(*turns.get(n, (0, 0, 0))); t = at - r @ at + V(*(moves or {}).get(n, (0, 0, 0)))
            if parent: R, T = out[parent]; r, t = R @ r, R @ t + T
            out[n] = (r, t)
        return out


def bend(part, pose):
    out = np.zeros_like(part.points)
    for i, b in enumerate(part.bones):
        w = part.weights[:, i]; use = w > 1e-3
        if use.any(): r, t = pose[b]; out[use] += w[use, None] * (part.points[use] @ r.T + t)
    return out / np.where(part.weights > 1e-3, part.weights, 0).sum(1, keepdims=True)
