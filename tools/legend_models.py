"""31.12 (Alexandr: «создай новые 3D-модели местных легенд в стиле существующих юнитов»): Полевик the giant bear, Святогор the centaur bogatyr, Леший the walking tree.

Made of code: soft solids melted into one skin, fur and moss of locks, bark, mail and cloth (tools/legend_forms.py), posed by a skeleton and filmed by Blender (Cycles) from where
the units of the game were filmed. The place of the camera is measured on the ballista (ARMY__02 26): its wheels, its base and its bolt seen along and across give 55…60° above the ground;
the light comes from the upper left, the shadow is short, dark and falls to the right.

Blender comes as a module: `pip install bpy==5.3.1 scipy scikit-image pillow` (Python 3.13). Run:
  python tools/legend_models.py [--model bear] [--part 0/3] [--every]      frames of data/remake_legend_models.json → build/legends/<model>/<anim>-<direction>-<phase>-<count>.png and .shadow.png
  python tools/legend_models.py --portraits                                assets for the panel → build/legends/<model>/portrait.png
then tools/legend_model_sheets.py packs them."""
import argparse, json, math, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from legend_forms import *   # noqa: F401,F403

ROOT = Path(__file__).resolve().parents[1]
CELL, SCALE, FEET, ELEVATION = 208, 4, (104, 134), 55   # points of the world, points of the picture for one of them, the ground under the figure, degrees above the ground
SHADOW = (0.32, -0.05)   # where the shadow of a point 1 m high falls on the ground (right, away)
HEADINGS = {"S": 0, "SE": 45, "E": 90, "NE": 135, "N": 180, "NW": 225, "W": 270, "SW": 315}
SIDES = ((-1, "l"), (1, "r"))
mix = lambda a, b, t: V(*a) + (V(*b) - V(*a)) * np.asarray(t)[..., None]
step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


# ==== Полевик: a bear twice the height of a man, the master of the field: a grizzled back, a wreath of wheat and cornflowers ====
def bear():
    bones = {"root": (None, (0, 0, 0)), "hips": ("root", (0, .85, 1.45)), "spine": ("hips", (0, .45, 1.5)), "chest": ("spine", (0, -.45, 1.6)), "neck": ("chest", (0, -1.1, 1.9)), "head": ("neck", (0, -1.55, 2.0)), "jaw": ("head", (0, -1.85, 1.82))}
    solids = [Ball((0, .15, 1.45), (.80, 1.15, .74), "spine"), Ball((0, .95, 1.5), (.78, .72, .74), "hips"), Ball((0, -.62, 1.72), (.80, .78, .80), "chest"), Ball((0, -.55, 2.15), (.52, .62, .42), "chest"),
              Bone((0, -.95, 1.95), (0, -1.5, 2.05), .60, .47, "neck"), Ball((0, -1.72, 2.08), (.47, .45, .43), "head"), Ball((0, -1.78, 2.3), (.33, .30, .2), "head"),
              Bone((0, -2.0, 1.98), (0, -2.42, 1.90), .25, .17, "head", (.42, .25, .12))]
    for s, n in SIDES:
        solids += [Ball((.38 * s, -1.66, 2.52), (.19, .09, .21), "head", colour=(.05, .022, .012)), Ball((.24 * s, -1.98, 1.93), (.16, .2, .14), "head"),
                   Bone((.50 * s, -.80, 1.65), (.60 * s, -.88, .92), .46, .35, "f" + n), Bone((.60 * s, -.88, .92), (.60 * s, -.92, .28), .33, .27, "f" + n + "k"), Ball((.60 * s, -1.06, .19), (.31, .40, .20), "f" + n + "p"),
                   Bone((.46 * s, .95, 1.45), (.58 * s, .88, .85), .52, .38, "b" + n), Bone((.58 * s, .88, .85), (.60 * s, 1.12, .28), .33, .25, "b" + n + "k"), Ball((.60 * s, .98, .17), (.29, .42, .18), "b" + n + "p")]
        bones |= {"f" + n: ("chest", (.55 * s, -.80, 1.6)), "f" + n + "k": ("f" + n, (.60 * s, -.88, .92)), "f" + n + "p": ("f" + n + "k", (.60 * s, -.92, .25)),
                  "b" + n: ("hips", (.50 * s, .95, 1.4)), "b" + n + "k": ("b" + n, (.58 * s, .88, .85)), "b" + n + "p": ("b" + n + "k", (.60 * s, 1.12, .25))}
    base = (.105, .045, .019); skin = cast(solids, .22, .045, colour=base)
    muzzle = lambda p: step(-1.98, -2.12, p[:, 1]) * step(2.3, 2.1, p[:, 2])
    def coat(p, n, c):
        back = step(1.55, 2.35, p[:, 2]) * step(-.2, .7, n[:, 2]); low = step(.85, .3, p[:, 2]); c = c * (1 - back[:, None]) + V(.25, .125, .045) * back[:, None]; c = c * (1 - low[:, None] * .65)
        return c * (.65 + .7 * fbm(p, 2.2))[:, None]
    skin.paint(coat)
    fur = tufts(skin, 21000, lambda p: .17 + .13 * step(1.2, 2.2, p[:, 2]) * step(-1.6, -1.0, p[:, 1]) - .06 * step(.7, .2, p[:, 2]) - .05 * step(-1.5, -1.7, p[:, 1]), .027, lambda p: np.stack([.25 * p[:, 0], np.ones(len(p)), -.75 - .3 * np.abs(p[:, 0])], 1),
                lambda p, n, c, rng: c * rng.uniform(.7, 1.45, (len(p), 1)), where=lambda p: (1 - muzzle(p)) * (1 - .8 * step(2.42, 2.5, p[:, 2]) * step(-1.5, -1.58, p[:, 1])), droop=.25, lift=.16, mess=.15)
    parts = [skin.of("fur"), fur]
    parts.append(cast([Bone((0, -1.80, 1.80), (0, -2.30, 1.745), .17, .10, "jaw"), Ball((0, -1.75, 1.80), (.24, .2, .14), "jaw")], .1, .03, colour=(.17, .085, .04)).of("hide"))
    parts.append(cast([Bone((0, -1.85, 1.86), (0, -2.33, 1.82), .15, .10, "head")], step=.03, colour=(.16, .012, .012)).of("wet"))   # the mouth
    black, ivory, amber = (.012, .009, .008), (.62, .52, .36), (1.0, .42, .04)
    nose = cast([Ball((0, -2.57, 1.98), (.12, .09, .09), "head")], step=.03, colour=black).of("wet"); parts.append(nose)
    for s, n in SIDES:
        parts += [cast([Ball((.20 * s, -2.12, 2.215), (.066, .055, .056), "head")], step=.018, colour=amber).of("glow"), cast([Ball((.212 * s, -2.17, 2.222), (.026, .02, .036), "head")], step=.01, colour=black).of("wet"), tube([(.10 * s, -2.42, 1.84), (.105 * s, -2.45, 1.64)], [.042, .005], "head", ivory, "horn", 6), tube([(.07 * s, -2.32, 1.80), (.07 * s, -2.36, 1.95)], [.034, .005], "jaw", ivory, "horn", 6)]
        for f, y in (("f", -1.42), ("b", .60)):
            for k in range(-2, 3): parts.append(tube([(.60 * s + .11 * k, y + .03 * abs(k), .22), (.60 * s + .12 * k, y - .13 + .03 * abs(k), .16), (.60 * s + .125 * k, y - .20 + .03 * abs(k), .03)], [.045, .036, .006], f + n + "p", ivory, "horn", 6))
    parts.append(cast([Ball((0, -2.2, 1.835), (.10, .22, .02), "jaw")], step=.025, colour=(.30, .03, .03)).of("wet"))
    # the wreath: ears of wheat stuck in the fur round the neck and over the withers, with cornflowers and poppies
    rng = np.random.default_rng(5); gold = (.58, .33, .07)
    for i in range(58):
        a = rng.uniform(-1.95, 1.95); r = .62 + .05 * rng.normal(); at = V(r * math.sin(a) * 1.10, -1.02 + rng.normal(0, .10) - .10 * math.cos(a), 1.92 + r * math.cos(a)); out = unit(V(math.sin(a) * .55, rng.normal(.95, .35), math.cos(a) * .55)); L = rng.uniform(.22, .42)
        way = [at - out * .1, at + out * L * .55, at + out * L + V(0, .05, -.05)]; parts.append(tube(way, [.013, .012, .01], "neck", V(*gold) * .8, "straw", 5)); parts.append(tube([way[2] - out * .02, way[2] + out * .08, way[2] + out * .17 + V(0, .02, -.03), way[2] + out * .27 + V(0, .04, -.08)], [.02, .05, .042, .006], "neck", V(*gold) * rng.uniform(.8, 1.35), "straw", 6))
    for i in range(9):
        a = -1.7 + 3.4 * i / 8 + rng.normal(0, .05); at = V(.74 * math.sin(a) * 1.1, -1.14 + rng.normal(0, .05), 1.92 + .74 * math.cos(a)); out = unit(V(math.sin(a), -.45, math.cos(a))); s1 = unit(np.cross(out, V(0, 1, .1))); s2 = np.cross(out, s1); hue = [(.05, .10, .48), (.52, .025, .012)][i % 2]; parts.append(cast([Ball(at + .062 * (math.cos(b) * s1 + math.sin(b) * s2), .042, "neck") for b in np.arange(6) * math.pi / 3], .02, .016, colour=hue).of("petal")); parts.append(cast([Ball(at + out * .03, .034, "neck")], step=.014, colour=[(.02, .02, .12), (.02, .015, .01)][i % 2]).of("petal"))
    ground = tufts(skin, 260, .34, .02, (0, .5, 1), lambda p, n, c, rng: np.array([(.22, .34, .06), (.55, .38, .09)])[rng.integers(0, 2, len(p))], where=lambda p: (p[:, 2] > 2.15) * (p[:, 1] > -.95) * (p[:, 1] < .5), lift=1.2, seed=8, material="straw"); parts.append(ground)
    return Skeleton(bones), parts


# ==== Святогор: a bogatyr grown into his horse (Полкан of the tales): a grey horse, mail with a mirror of gold, a pointed helmet, a red cloak, a sword and an almond shield ====
def centaur():
    bones = {"root": (None, (0, 0, 0)), "hips": ("root", (0, .9, 1.75)), "spine": ("hips", (0, .3, 1.75)), "chest": ("spine", (0, -.55, 1.8)), "waist": ("chest", (0, -.85, 2.15)), "torso": ("waist", (0, -.88, 2.6)), "head": ("torso", (0, -.95, 3.5)),
             "tail": ("hips", (0, 1.45, 1.95)), "tail2": ("tail", (0, 1.75, 1.45)), "cloak": ("torso", (0, -.62, 3.2)), "cloak2": ("cloak", (0, .2, 2.65))}
    grey, dark = (.40, .37, .33), (.07, .06, .06)
    solids = [Ball((0, .15, 1.72), (.52, 1.0, .53), "spine"), Ball((0, .95, 1.80), (.54, .56, .54), "hips"), Ball((0, -.65, 1.75), (.50, .52, .60), "chest"), Bone((0, -.75, 1.95), (0, -.88, 2.35), .46, .38, "waist")]
    for s, n in SIDES:
        solids += [Bone((.27 * s, -.78, 1.55), (.29 * s, -.85, .85), .26, .13, "f" + n), Bone((.29 * s, -.85, .85), (.29 * s, -.83, .28), .125, .085, "f" + n + "k", dark), Ball((.29 * s, -.86, .85), .14, "f" + n + "k"),
                   Bone((.28 * s, 1.02, 1.65), (.31 * s, 1.0, 1.15), .36, .24, "b" + n), Bone((.31 * s, 1.0, 1.15), (.31 * s, 1.36, .82), .2, .12, "b" + n), Bone((.31 * s, 1.36, .82), (.31 * s, 1.22, .28), .115, .085, "b" + n + "k", dark)]
        bones |= {"f" + n: ("chest", (.27 * s, -.78, 1.5)), "f" + n + "k": ("f" + n, (.29 * s, -.85, .85)), "f" + n + "p": ("f" + n + "k", (.29 * s, -.83, .25)), "b" + n: ("hips", (.28 * s, 1.0, 1.55)), "b" + n + "k": ("b" + n, (.31 * s, 1.36, .82)), "b" + n + "p": ("b" + n + "k", (.31 * s, 1.22, .25))}
    horse = cast(solids, .16, .04, colour=grey)
    def coat(p, n, c):
        spots = step(.50, .62, fbm(p, 3.6, 2)) * step(1.1, 1.6, p[:, 2]); return c * (1.12 - .42 * spots)[:, None] * (.8 + .4 * fbm(p, 1.6))[:, None] * (.55 + .45 * step(.8, 1.5, p[:, 2]))[:, None]
    horse.paint(coat); parts = [horse.of("hide")]
    for s, n in SIDES:
        for f, y in (("f", -.83), ("b", 1.22)):
            hoof = lathe([(.0, 0), (.165, 0), (.115, .22), (0, .22)], (.29 * s if f == "f" else .31 * s, y - .04, 0), (0, .12, 1), f + n + "p", (.035, .028, .025), "horn", 12); parts.append(hoof)
            ring = tube([(.29 * s if f == "f" else .31 * s, y, .20), (.29 * s if f == "f" else .31 * s, y, .42)], [.10, .09], f + n + "p", (.6, .57, .5), sides=10); parts.append(tufts(ring, 90, .22, .028, (0, .3, -1), (.62, .58, .52), lift=.55, seed=11 + s))
    # the tail
    for i in range(60):
        rng = np.random.default_rng(100 + i); o = rng.normal(0, .07, 3); parts.append(tube([V(0, 1.42, 1.98) + o * .4, V(0, 1.68, 1.85) + o, V(0, 1.82, 1.35) + o * 1.6, V(0, 1.80, .85) + o * 2 + V(0, 0, rng.uniform(-.2, .2))], [.03, .036, .03, .004], ["hips", "tail", "tail2", "tail2"], V(*dark) * rng.uniform(.6, 2.6), "hair", 5))
    # the man
    steel, gold, red = (.24, .26, .30), (.70, .38, .07), (.33, .014, .010); mail = [Bone((0, -.86, 2.30), (0, -.90, 2.75), .37, .42, "waist"), Ball((0, -.92, 2.95), (.55, .38, .46), "torso"), Bone((-.42, -.90, 3.22), (.42, -.90, 3.22), .24, .24, "torso")]
    for s, n in SIDES:
        mail += [Ball((.60 * s, -.90, 3.20), .27, "a" + n), Bone((.62 * s, -.90, 3.15), (.74 * s, -.92, 2.55), .22, .17, "a" + n)]
        bones |= {"a" + n: ("torso", (.58 * s, -.90, 3.18)), "a" + n + "k": ("a" + n, (.74 * s, -.92, 2.55)), "a" + n + "h": ("a" + n + "k", (.76 * s, -1.0, 2.02))}
    skirt = lathe([(.42, .62), (.47, .4), (.60, .15), (.70, -.08), (.66, -.08), (.40, .5)], (0, -.80, 2.1), (0, -.05, 1), "waist", steel, "mail", 26); skirt.points[:, 1] = -.80 + (skirt.points[:, 1] + .80) * .92
    coat_of_mail = cast(mail, .13, .036, colour=steel).of("mail"); parts += [coat_of_mail, skirt]
    parts.append(lathe([(.435, -.055), (.475, -.055), (.475, .055), (.435, .055)], (0, -.865, 2.50), (0, 0, 1), "waist", (.25, .02, .015), "cloth", 26)); parts.append(lathe([(0, 0), (.085, 0), (.075, .04), (0, .05)], (0, -1.33, 2.50), (0, -1, 0), "waist", gold, "metal", 14))
    parts.append(lathe([(0, .07), (.10, .06), (.13, .03), (.235, .03), (.25, 0), (.22, -.05)], (0, -1.275, 2.98), (0, -1, .12), "torso", gold, "metal", 24))   # the mirror
    parts += [lathe([(.10, .05), (.125, .05), (.125, .063), (.10, .063)], (0, -1.275, 2.98), (0, -1, .12), "torso", red, "cloth", 20)]
    skin = (.55, .27, .15)
    for s, n in SIDES:
        parts.append(lathe([(.02, .30), (.15, .27), (.25, .16), (.29, .02), (.27, 0), (.02, .1)], (.60 * s, -.90, 3.16), (.55 * s, 0, 1), "a" + n, gold, "metal", 18))   # shoulder plates
        arm = cast([Bone((.74 * s, -.92, 2.55), (.76 * s, -1.0, 2.08), .165, .125, "a" + n + "k", (.30, .02, .015))], step=.035).of("cloth"); parts.append(arm)
        parts.append(tube([(.747 * s, -.945, 2.42), (.757 * s, -.99, 2.14)], [.175, .15], "a" + n + "k", gold, "metal", 14)); parts.append(cast([Ball((.76 * s, -1.02, 1.98), (.125, .14, .14), "a" + n + "h")], step=.035, colour=skin).of("skin"))
    face = cast([Ball((0, -1.0, 3.72), (.235, .25, .29), "head"), Bone((0, -.93, 3.35), (0, -.97, 3.6), .18, .17, "head"), Ball((0, -1.26, 3.70), (.05, .07, .09), "head"), Ball((0, -1.2, 3.81), (.17, .06, .05), "head")], .05, .025, colour=skin).of("skin"); parts.append(face)
    for s, n in SIDES: parts.append(cast([Ball((.095 * s, -1.232, 3.762), (.046, .03, .028), "head")], step=.012, colour=(.72, .68, .62)).of("wet")); parts.append(cast([Ball((.09 * s, -1.256, 3.764), (.021, .013, .022), "head")], step=.007, colour=(.03, .06, .12)).of("wet")); parts.append(tube([(.03 * s, -1.275, 3.825), (.17 * s, -1.22, 3.835)], [.028, .016], "head", (.42, .38, .33), "hair", 6))
    beard = tufts(cast([Ball((0, -1.12, 3.54), (.21, .16, .15), "head")], step=.03), 480, lambda p: .26 + .42 * step(.17, 0, np.abs(p[:, 0])), .034, lambda p: np.stack([-.5 * p[:, 0], np.full(len(p), -.28), -np.ones(len(p))], 1), lambda p, n, c, rng: V(.62, .56, .47) * rng.uniform(.55, 1.4, (len(p), 1)), where=lambda p: (p[:, 1] < -1.05) * (p[:, 2] < 3.64), lift=.12, seed=4, material="hair", free=True, mess=.07); parts.append(beard)
    for s, n in SIDES: parts.append(tube([(.02 * s, -1.30, 3.62), (.12 * s, -1.30, 3.60), (.24 * s, -1.24, 3.50)], [.035, .042, .006], "head", (.72, .66, .56), "hair", 6))
    parts.append(lathe([(.285, 0), (.305, .0), (.305, .09), (.29, .11), (.272, .22), (.20, .36), (.10, .47), (.045, .58), (.030, .74), (.0, .80)], (0, -.985, 3.82), (0, .04, 1), "head", (.55, .57, .60), "metal", 26)); parts.append(lathe([(.30, -.01), (.322, -.01), (.322, .085), (.30, .085)], (0, -.985, 3.82), (0, .04, 1), "head", gold, "metal", 26))
    parts.append(tube([(0, -1.31, 3.92), (0, -1.325, 3.70)], [.036, .026], "head", gold, "metal", 6)); parts.append(lathe([(.283, .10), (.31, -.12), (.40, -.34), (.38, -.34), (.27, 0)], (0, -.93, 3.80), (0, .1, 1), "head", steel, "mail", 22))   # the nose-guard and the mail at the nape
    keep = parts[-1]; keep.points[:, 1] = np.where((keep.points[:, 1] < -1.02) & (np.abs(keep.points[:, 0]) < .27), -1.02, keep.points[:, 1])
    # the cloak over the back of the horse
    nu, nv = 15, 22; pts, w = [], []; names = ["torso", "cloak", "cloak2"]
    for j in range(nv):
        t = j / (nv - 1); spine = V(0, -.60 + 1.62 * t ** 1.15, 3.36 - 1.02 * t ** .8 - .06 * t); half = .50 + .42 * t
        for i in range(nu): u = i / (nu - 1) * 2 - 1; pts.append(spine + V(half * u, -.12 * (1 - t) * abs(u), -(.10 + .52 * t) * u * u + .055 * t * math.sin(u * 13 + 1) + .02 * math.sin(t * 9))); a = min(1, t * 3); b = min(1, max(0, (t - .4) * 2.2)); w.append([1 - a, a * (1 - b), a * b])
    faces = [q for j in range(nv - 1) for i in range(nu - 1) for q in ((j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1), (j * nu + i, (j + 1) * nu + i + 1, (j + 1) * nu + i))]; pts = np.array(pts); hem = np.array([j >= nv - 2 or i in (0, nu - 1) for j in range(nv) for i in range(nu)])
    parts.append(Part(pts, faces, names, w, np.where(hem[:, None], V(.58, .31, .06), V(*red)), "cloth"))
    collar = tube([V(.50 * math.sin(a), -.90 - .36 * math.cos(a), 3.40 - .05 * math.cos(a)) for a in np.linspace(-2.6, 2.6, 16)], .075, "torso", (.16, .09, .05), sides=8); parts.append(tufts(collar, 420, .12, .025, (0, 0, -1), (.20, .11, .06), lift=1.0, seed=21))   # fur
    # the sword: held in the right fist, its blade forward and up
    h = V(.76, -1.02, 1.98); d = unit(V(.10, -.95, .42)); flat = unit(np.cross(d, V(0, 0, 1))); bones["sword"] = ("arh", tuple(h))
    blade = [(-.085, 0), (-.085, 1.45), (0, 1.75), (.085, 1.45), (.085, 0)]; parts += [plate(blade, h + d * .20, np.cross(flat, d), d, .022, "sword", (.70, .73, .78), "metal", .018), plate(blade, h + d * .20, -np.cross(flat, d), d, .022, "sword", (.70, .73, .78), "metal", .018)]
    cross = np.cross(flat, d); parts += [tube([h + d * .2 - cross * .27, h + d * .2, h + d * .2 + cross * .27], [.035, .05, .035], "sword", gold, "metal", 8), tube([h - d * .24, h + d * .2], .037, "sword", (.13, .05, .02), "cloth", 8), cast([Ball(h - d * .28, .07, "sword")], step=.025, colour=gold).of("metal")]
    # the shield on the left arm: red with a sun
    outline = [(.47 * math.cos(a) * (1 if math.sin(a) > 0 else 1 - .55 * abs(math.sin(a)) ** 1.4), .47 * math.sin(a) if math.sin(a) > 0 else .98 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 32, endpoint=False)]; at, right, up = V(-1.00, -1.10, 2.42), V(-.45, -.90, 0), V(0, 0, 1); bones["shield"] = ("alk", (-.76, -.98, 2.3)); right = unit(V(.80, -.60, 0))
    parts.append(plate(outline, at, right, up, .05, "shield", red, "paint", -.13)); face_of = -np.cross(right, up) if np.cross(right, up)[0] > 0 else np.cross(right, up); rim = [at + x * right + y * up for x, y in outline + outline[:1]]; parts.append(tube(rim, .036, "shield", gold, "metal", 6)); boss = at + face_of * .14
    parts.append(lathe([(.17, 0), (.15, .05), (.07, .10), (0, .11)], boss, face_of, "shield", gold, "metal", 16))
    for i in range(8):
        a = i * math.pi / 4; way = math.cos(a) * right + math.sin(a) * up; parts.append(tube([boss - face_of * .01 + way * .17, boss - face_of * .055 + way * (.36 if i % 2 else .30)], [.045, .008], "shield", gold, "metal", 5))
    return Skeleton(bones), parts


# ==== Леший: an old tree that walks: legs of roots, a face in the hollow, a beard of moss, a crown of branches, fly-agarics on the shoulder ====
def leshy():
    bones = {"root": (None, (0, 0, 0)), "hips": ("root", (0, 0, 1.55)), "trunk": ("hips", (0, 0, 1.8)), "chest": ("trunk", (0, 0, 2.6)), "head": ("chest", (0, -.05, 3.35)), "crown": ("head", (0, .05, 4.0))}
    bark, deep, mossy = (.23, .145, .080), (.05, .03, .018), (.16, .27, .035); rng = np.random.default_rng(17)
    solids = [Bone((0, 0, 1.55), (0, .02, 2.3), .47, .50, "trunk"), Bone((0, .02, 2.3), (0, .02, 3.0), .50, .62, "chest"), Bone((-.50, .02, 3.05), (.50, .02, 3.12), .36, .33, "chest"), Bone((0, 0, 3.05), (0, .03, 3.95), .50, .40, "head"), Bone((-.25, -.40, 3.80), (.25, -.40, 3.80), .13, .13, "head"),
              Ball((0, -.44, 3.55), (.12, .20, .13), "head"), Ball((.42, .12, 2.2), .22, "trunk"), Ball((-.36, -.22, 2.55), .24, "chest"), Bone((-.18, -.40, 3.23), (.18, -.40, 3.23), .10, .10, "head")]
    limbs = []
    for s, n in SIDES:
        solids += [Bone((.26 * s, 0, 1.6), (.42 * s, -.05, .95), .34, .27, "l" + n), Bone((.42 * s, -.05, .95), (.44 * s, 0, .22), .26, .32, "l" + n + "k"), Ball((.62 * s, .03, 3.08), (.36, .33, .33), "a" + n),
                   Bone((.70 * s, .02, 3.02), (1.02 * s, -.05, 2.15), .24, .17, "a" + n), Ball((1.02 * s, -.05, 2.15), .22, "a" + n + "k"), Bone((1.02 * s, -.05, 2.15), (1.08 * s, -.28, 1.25), .18, .20, "a" + n + "k")]
        bones |= {"l" + n: ("hips", (.28 * s, 0, 1.55)), "l" + n + "k": ("l" + n, (.42 * s, -.05, .95)), "l" + n + "p": ("l" + n + "k", (.44 * s, 0, .2)), "a" + n: ("chest", (.66 * s, .03, 3.05)), "a" + n + "k": ("a" + n, (1.02 * s, -.05, 2.15)), "a" + n + "h": ("a" + n + "k", (1.08 * s, -.28, 1.25))}
        for k in range(7):   # roots for toes
            a = 2 * math.pi * k / 7 + .3; L = .62 if math.sin(a) < 0 else .42; way = V(math.cos(a), math.sin(a), 0); c = V(.44 * s, 0, 0); limbs.append(tube([c + way * .12 + V(0, 0, .36), c + way * .30 + V(0, 0, .18), c + way * (L * .8) + V(0, 0, .07) + rng.normal(0, .03, 3), c + way * (L * 1.12) + V(0, 0, .02)], [.15, .12, .07, .015], ["l" + n + "k"] + ["l" + n + "p"] * 3, V(*bark) * .75, "bark", 7))
        for k in range(5):   # fingers of twigs
            a = -.9 + 1.8 * k / 4; b = V(1.08 * s, -.28, 1.22); w = V(math.sin(a) * .55, -.32 - .1 * math.cos(a), -.9); limbs.append(tube([b, b + w * .22, b + w * .45 + V(0, -.05, .01), b + w * .68 + V(0, -.17, .02)], [.095, .075, .05, .008], "a" + n + "h", V(*bark) * .9, "bark", 6))
    holes = [Ball((s * .20, -.55, 3.66), (.125, .16, .10), "head", (0, 0, 0)) for s, _ in SIDES] + [Ball((0, -.55, 3.33), (.21, .16, .075), "head")]
    body = cast(solids, .16, .04, cuts=holes, colour=bark)
    def furrow(p):
        a = np.arctan2(p[:, 1], p[:, 0] - np.where(p[:, 2] < 1.5, np.sign(p[:, 0]) * .4, np.where((np.abs(p[:, 0]) > .72), np.sign(p[:, 0]) * .95, 0))); q = np.stack([np.cos(a) * 2.6, np.sin(a) * 2.6, p[:, 2] * .55], 1); return np.abs(fbm(q, 1.9, 3) * 2 - 1)
    rough = furrow(body.points); body.push(lambda p: (np.clip(rough * 3, 0, 1) - .6) * .085 + (fbm(p, 2.0) - .5) * .10); grove = np.clip(rough * 3.4, 0, 1)[:, None]
    eye = np.min([np.linalg.norm((body.points - h.at) / h.r, axis=1) for h in holes], 0)
    def shade(p, n, c):
        c = V(*deep) * (1 - grove) + c * (.75 + .6 * fbm(p, 3))[:, None] * grove; green = step(.15, .75, n[:, 2]) * step(.42, .6, fbm(p, 1.7)) + .55 * step(.55, .7, fbm(p + 9, 1.5)) * step(.3, -.3, n[:, 0] * 1.0); green = np.clip(green, 0, 1)[:, None] * .85
        c = c * (1 - green) + V(*mossy) * (.6 + .9 * fbm(p, 5))[:, None] * green; return c * np.clip((eye - .9) * 3.2, .10, 1)[:, None]
    body.paint(shade); parts = [body.of("bark")] + limbs
    for s, n in SIDES: parts.append(cast([Ball((.20 * s, -.50, 3.655), (.085, .06, .068), "head")], step=.02, colour=(.62, 1.0, .10)).of("glow"))
    green = lambda p, n, c, rng: np.array([(.17, .27, .04), (.27, .36, .07), (.10, .18, .03)])[rng.integers(0, 3, len(p))] * rng.uniform(.7, 1.35, (len(p), 1))
    chin = cast([Ball((0, -.44, 3.16), (.30, .15, .12), "head")], step=.035); parts.append(tufts(chin, 420, lambda p: .35 + .62 * step(.32, 0, np.abs(p[:, 0])), .034, lambda p: np.stack([-.25 * p[:, 0], np.full(len(p), -.16), -np.ones(len(p))], 1), green, where=lambda p: p[:, 1] < -.36, lift=.10, seed=5, material="moss", free=True, mess=.08))   # the beard
    parts.append(tufts(body, 1500, .15, .032, (0, 0, -1), green, where=lambda p: (step(2.9, 3.25, p[:, 2]) * (np.abs(p[:, 0]) > .33) + .10 * (p[:, 2] < 1.1) + step(2.35, 2.1, p[:, 2]) * step(.95, 1.0, np.abs(p[:, 0])) * .5) * (step(.42, .55, fbm(p, 1.7)) + .15), lift=.5, seed=6, material="moss"))
    for s, n in SIDES: hang = cast([Bone((.80 * s, .02, 2.72), (1.0 * s, -.05, 2.25), .17, .13, "a" + n)], step=.04); parts.append(tufts(hang, 130, .42, .03, (0, 0, -1), green, where=lambda p: p[:, 2] > 2.2, lift=.10, seed=7 + s, material="moss", free=True, mess=.08))
    # the crown
    spots, owners = [], []
    def branch(at, way, length, thick, depth, bone):
        way = unit(way); p1 = at + way * length * .5 + rng.normal(0, .06, 3); p2 = at + way * length + rng.normal(0, .08, 3) + V(0, 0, .05); parts.append(tube([at - way * .08, p1, p2], [thick, thick * .75, thick * .42], bone, V(*bark) * rng.uniform(.7, 1.0), "bark", 7))
        if depth == 0: spots.append(p2); owners.append(bone); return
        for k in range(3 if depth > 1 else 2): branch(p2 if k else p1, unit(way + rng.normal(0, .55, 3) + V(0, 0, .18)), length * rng.uniform(.55, .75), thick * .5, depth - 1, bone)
    for s, _ in SIDES: branch(V(.22 * s, .12, 3.92), V(.95 * s, .42, .72), .66, .15, 2, "crown"); branch(V(.12 * s, .26, 3.98), V(.35 * s, .95, .75), .55, .12, 1, "crown")
    branch(V(0, .16, 4.02), V(.1, .35, 1), .50, .13, 1, "crown"); branch(V(-.62, .16, 3.3), V(-.6, .5, .8), .36, .08, 1, "al"); branch(V(.66, .18, 3.3), V(.5, .6, .7), .33, .08, 1, "ar")
    greens = [(.06, .15, .018), (.09, .20, .028), (.14, .24, .035), (.045, .11, .02), (.30, .19, .03)]; parts.append(leaves(spots, owners, .19, greens, spread=.15, count=17)); parts.append(leaves([(.95, -.05, 2.4), (-1.0, 0, 2.3), (.45, .3, 2.4)], ["ar", "al", "chest"], .15, greens, seed=9, spread=.1, count=9))
    for at, r, bone in (((-.66, -.24, 3.36), .15, "al"), ((-.84, -.12, 3.26), .10, "al"), ((-.52, -.38, 3.26), .085, "chest"), ((.40, -.42, 2.12), .11, "trunk")):   # fly-agarics
        at = V(*at); parts += [tube([at - V(0, 0, .12), at + V(0, 0, r * .7)], [r * .33, r * .26], bone, (.75, .68, .52), "petal", 8), lathe([(r * 1.05, 0), (r, r * .28), (r * .7, r * .62), (r * .3, r * .8), (0, r * .84)], at + V(0, 0, r * .55), (0, -.12, 1), bone, (.62, .025, .012), "wet", 16)]
        for k in range(6): a = k * 1.05; parts.append(cast([Ball(at + V(math.cos(a) * r * .66, math.sin(a) * r * .66 - .02, r * 1.12), (r * .15,) * 3, bone)], step=r * .09, colour=(.85, .82, .72)).of("petal"))
    return Skeleton(bones), parts


# ==== the poses: the angles of the joints, x to the ground for what looks forward (a hanging limb swings back) ====
wave = lambda t, at=0.0: math.sin(math.tau * (t + at))
ease = lambda t: (lambda x: x * x * (3 - 2 * x))(min(1, max(0, t)))


def keys(t, *marks):
    """A course through (time, value) marks, eased between them."""
    for (a, x), (b, y) in zip(marks, marks[1:]):
        if t <= b: return x + (y - x) * ease((t - a) / (b - a))
    return marks[-1][1]


def stepping(leg, hip, knee, foot, t, stride, lift, fold):
    """A leg of the walk: the foot goes back along the ground for half of the time and forward over it for the other; the angles of the hip and the knee that bring it there.
    The points are those of the rest pose; fold: the side the knee gives to, 1 — the shin goes back."""
    dy = -stride * math.cos(math.tau * t); up = lift * max(0, -math.sin(math.tau * t)); a, b, c = (V(*q)[1:] for q in (hip, knee, foot)); goal = c + V(dy, up) - a
    l1, l2 = np.linalg.norm(b - a), np.linalg.norm(c - b); d = min(np.linalg.norm(goal), (l1 + l2) * .9995); inner = math.acos(np.clip((l1 * l1 + l2 * l2 - d * d) / (2 * l1 * l2), -1, 1)); lean = math.acos(np.clip((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1))
    turn = lambda v: math.atan2(v[0], -v[1])   # the angle of a hanging rod, back is plus
    thigh = turn(goal) - fold * lean; shin = thigh + fold * (math.pi - inner); x = math.degrees(thigh - turn(b - a)); k = math.degrees(shin - turn(c - b)) - x
    return {leg: (x, 0, 0), leg + "k": (k, 0, 0), leg + "p": (-(x + k) + 34 * up / lift, 0, 0)}


def pose_bear(anim, t):
    if anim == "walk":   # the amble: the legs of a side one after another
        r, m = {}, {"root": (0, 0, -.07 + .03 * abs(wave(t)))}
        for leg, at in (("fl", 0), ("br", .25), ("fr", .5), ("bl", .75)): k = 1 if leg[1] == "r" else -1; r |= stepping(leg, *(((.55 * k, -.80, 1.6), (.60 * k, -.88, .92), (.60 * k, -.92, .25)) if leg[0] == "f" else ((.50 * k, .95, 1.4), (.58 * k, .88, .85), (.60 * k, 1.12, .25))), t + at, .40, .26, 1 if leg[0] == "f" else -1)
        return r | {"hips": (0, 3 * wave(t, .1), 4 * wave(t)), "chest": (0, -4 * wave(t, .1), -6 * wave(t)), "neck": (3 * wave(2 * t), 0, -3 * wave(t)), "head": (-9 + 4 * wave(2 * t, .2), 0, 5 * wave(t)), "jaw": (8, 0, 0)}, m
    if anim == "attack":   # rears up with a roar and falls on the foe with both paws
        up = keys(t, (0, .15), (.45, 1), (.60, .95), (.82, -.10), (1, 0)); claw = keys(t, (0, 0), (.45, 1), (.62, .7), (.80, -1), (1, -.3)); roar = keys(t, (0, .2), (.4, 1), (.8, .8), (1, .2))
        r = {"root": (0, 0, 0), "hips": (-50 * up, 0, 0), "spine": (-12 * up, 0, 0), "chest": (-6 * up, 0, 0), "neck": (32 * up, 0, 0), "head": (16 * up - 8 * (claw < 0), 0, 0), "jaw": (32 * roar, 0, 0)}
        for s, n in SIDES: r["b" + n] = (44 * up, 0, 0); r["b" + n + "k"] = (8 * up, 0, 0); r["f" + n] = (-62 * max(0, claw) * (1 if s > 0 else .8) - 22 * max(0, -claw), -30 * s * max(0, claw), -10 * s * max(0, claw)); r["f" + n + "k"] = (-30 * max(0, claw), 0, 0); r["f" + n + "p"] = (38 * max(0, claw), 0, 0)
        return r, {"root": (0, .22 * up - .15 * max(0, -claw), -.02 * up)}
    d = ease(t * 1.12); buck = keys(t, (0, 0), (.3, 1), (1, 0))   # falls on his side
    r = {"root": (0, -84 * d, 0), "hips": (-10 * buck, 0, 0), "neck": (14 * d - 25 * buck, 0, 12 * d), "head": (10 * d, 0, 10 * d), "jaw": (22 * d, 0, 0)}
    for i, leg in enumerate(("fl", "fr", "bl", "br")): r[leg] = ((-26, 14, 18, -16)[i] * d - 20 * buck, 0, 0); r[leg + "k"] = ((22, 34, 10, 26)[i] * d, 0, 0)
    return r, {"root": (.75 * d, 0, .72 * d - .1 * buck)}


def pose_centaur(anim, t):
    rest = {"ar": (-22, 0, -14), "ark": (-52, 0, 0), "arh": (18, 0, 0), "al": (-14, 0, 12), "alk": (-42, 0, 0)}
    if anim == "walk":   # the trot: the legs cross by cross
        r = {}
        for leg, at in (("fl", 0), ("br", .04), ("fr", .5), ("bl", .54)):
            k = 1 if leg[1] == "r" else -1; r |= stepping(leg, *(((.27 * k, -.78, 1.5), (.29 * k, -.85, .85), (.29 * k, -.83, .25)) if leg[0] == "f" else ((.28 * k, 1.0, 1.55), (.31 * k, 1.36, .82), (.31 * k, 1.22, .25))), t + at, .50, .34, 1 if leg[0] == "f" else -1)
        b = wave(2 * t); return rest | r | {"spine": (1.5 * b, 0, 0), "waist": (3 + 2 * b, 0, 4 * wave(t)), "torso": (0, 0, 3 * wave(t)), "head": (-12 - 2 * b, 0, -5 * wave(t)), "ar": (-22 + 7 * wave(t), 0, -14), "al": (-14 - 6 * wave(t), 0, 12), "tail": (-16 + 8 * b, 0, 9 * wave(t)), "tail2": (-8, 0, 10 * wave(t, -.15)), "cloak": (-7 + 4 * b, 0, 0), "cloak2": (-9 + 7 * wave(2 * t, -.2), 0, 0)}, {"root": (0, 0, -.09 + .07 * abs(wave(t, .1)))}
    if anim == "attack":   # rises on his hind legs with the sword behind the head, hews down
        up = keys(t, (0, .1), (.42, 1), (.58, .9), (.82, 0), (1, 0)); hew = keys(t, (0, 0), (.42, 1), (.55, 1), (.80, -1), (1, -.55)); a, b = max(0, hew), max(0, -hew)
        r = rest | {"hips": (-24 * up, 0, 0), "br": (22 * up, 0, 0), "bl": (22 * up, 0, 0), "waist": (12 * up + 22 * b, 0, -18 * a + 16 * b), "torso": (-6 * a + 12 * b, 0, -14 * a + 12 * b), "head": (6 * up, 0, 14 * a), "ar": (-22 - 140 * a - 42 * b, 0, -14 + 4 * a), "ark": (-52 - 20 * a + 38 * b, 0, 0), "arh": (18 + 6 * a + 38 * b, 0, 0),
                    "al": (-30 - 12 * a, 0, 20), "alk": (-50, 0, 0), "tail": (-26 * up, 0, 0), "tail2": (-15 * up, 0, 0), "cloak": (-14 * a, 0, 0), "cloak2": (-18 * a + 6 * b, 0, 0)}
        for leg, k in (("fl", 1), ("fr", .75)): r[leg] = (-46 * up * k, 0, 0); r[leg + "k"] = (92 * up * k, 0, 0); r[leg + "p"] = (25 * up, 0, 0)
        return r, {"root": (0, -.12 * b, -.03 * up)}
    d = ease(t * 1.12); knee = keys(t, (0, 0), (.4, 1), (1, 1)); side = ease((t - .25) / .62)   # to his knees, then over
    r = {k: tuple(x * (1 - d) for x in v) for k, v in rest.items()} | {"root": (0, -78 * side, 0), "spine": (6 * knee * (1 - side), 0, 0), "waist": (18 * d, 14 * side, 0), "torso": (12 * d, 14 * side, 0), "head": (18 * d, 12 * side, 0), "tail": (-10 * d, 0, 0), "cloak": (-4 * d, 0, 0), "ar": (-70 * d, 0, -30 * d), "ark": (-20, 0, 0), "al": (-30 * d, 0, 6), "alk": (-60, 0, 0)}
    for i, leg in enumerate(("fl", "fr", "bl", "br")): f = leg[0] == "f"; r[leg] = ((-50, -34, -22, 12)[i] * knee, 0, 0); r[leg + "k"] = ((105, 80, 48, 22)[i] * knee, 0, 0)
    return r, {"root": (.55 * side, .1 * d, -.52 * knee * (1 - side) + .50 * side)}


def pose_leshy(anim, t):
    if anim == "walk":
        a = wave(t); r = {"trunk": (4, 4 * a, 3 * a), "chest": (2, -3 * a, -7 * a), "head": (-13 + 3 * wave(2 * t, .1), 3 * a, 4 * a), "crown": (3 * wave(2 * t, -.1), 4 * wave(t, -.12), 0), "al": (-20 * a - 4, -3, 0), "ar": (20 * a - 4, 3, 0), "alk": (-14 - 10 * max(0, a), 0, 0), "ark": (-14 - 10 * max(0, -a), 0, 0), "alh": (8 * wave(t, -.1), 0, 0), "arh": (-8 * wave(t, -.1), 0, 0)}
        for leg, at in (("ll", .25), ("lr", .75)): k = 1 if leg[1] == "r" else -1; r |= stepping(leg, (.28 * k, 0, 1.55), (.42 * k, -.05, .95), (.44 * k, 0, .2), t + at, .46, .30, 1)
        return r, {"root": (.05 * a, 0, .05 * abs(wave(t, .25)) - .10)}
    if anim == "attack":   # both arms up over the crown and down like falling boughs
        hew = keys(t, (0, .1), (.45, 1), (.57, 1), (.80, -1), (1, -.4)); a, b = max(0, hew), max(0, -hew)
        r = {"hips": (6 * b, 0, 0), "trunk": (-9 * a + 16 * b, 0, 0), "chest": (-9 * a + 20 * b, 0, 0), "head": (-6 * a - 14 * b, 0, 0), "crown": (-8 * a + 10 * b, 0, 0), "ll": (-14 * b + 6 * a, 0, 0), "lr": (18 * b - 6 * a, 0, 0), "llk": (12 * b, 0, 0), "lrk": (8 * b, 0, 0)}
        for s, n in SIDES: r["a" + n] = (-148 * a - 58 * b, 14 * s * a, 0); r["a" + n + "k"] = (-34 * a - 8 * b, 0, 0); r["a" + n + "h"] = (-20 * a + 20 * b, 0, 0)
        return r, {"root": (0, -.12 * b, 0)}
    fall = ease(max(0, t - .12) / .72) ** 1.5; jolt = keys(t, (0, 0), (.14, 1), (.3, 0), (1, 0)); bounce = keys(t, (0, 0), (.80, 0), (.88, 1), (1, 0))   # shakes, creaks and falls on his back as a felled tree
    r = {"root": (-86 * fall + 5 * bounce, 0, 5 * jolt), "trunk": (6 * jolt, 0, 4 * fall), "head": (12 * jolt - 6 * fall, 0, 14 * fall), "crown": (-14 * jolt + 12 * fall * (1 - fall) * 4 - 6 * bounce, 0, 0)}
    for s, n in SIDES: r["a" + n] = (-55 * jolt - (38 if s > 0 else 16) * fall - 70 * fall * (1 - fall), (22 if s > 0 else 34) * s * fall, 0); r["a" + n + "k"] = (-24 * fall, 0, 0); r["l" + n] = ((-14 if s > 0 else 5) * fall, 0, 0); r["l" + n + "k"] = ((22 if s > 0 else 6) * fall, 0, 0)
    return r, {"root": (0, -1.1 * fall, .50 * fall)}


MODELS = {"bear": (bear, pose_bear, 21.0), "centaur": (centaur, pose_centaur, 19.5), "leshy": (leshy, pose_leshy, 18.5)}   # …, points of the world in a metre


def pose_of(model, anim, phase, count):
    return MODELS[model][1](anim, phase / count if anim == "walk" else 1.0 if count <= 1 else phase / (count - 1))


# ==== the film ====
LOOKS = {   # roughness, metal, grain (scale, bump), coat of light
    "fur": (.85, 0, 14, .15), "hide": (.55, 0, 10, .10), "hair": (.65, 0, 20, .1), "moss": (.95, 0, 20, .2), "straw": (.7, 0, 20, .1), "leaf": (.6, 0, 12, .1), "bark": (.92, 0, 11, .9), "skin": (.55, 0, 16, .12), "horn": (.35, 0, 12, .1),
    "wet": (.15, 0, 5, 0), "petal": (.6, 0, 9, .1), "cloth": (.8, 0, 16, .25), "paint": (.45, 0, 9, .15), "metal": (.28, .85, 9, .08), "mail": (.42, .55, 26, 1.0), "glow": (.4, 0, 5, 0)}


class Studio:
    def __init__(self, model, samples=20):
        import bpy
        self.bpy = bpy; bpy.ops.wm.read_factory_settings(use_empty=True); self.scene = sc = bpy.context.scene; self.model = model
        self.skeleton, parts = MODELS[model][0](); by = {}
        for p in parts: by.setdefault((p.material, p.smooth), []).append(p)
        self.parts = [join(v) for v in by.values()]; self.meshes = []; self.holder = bpy.data.objects.new("turn", None); sc.collection.objects.link(self.holder)
        for p in self.parts:
            m = bpy.data.meshes.new(p.material); m.from_pydata(p.points.tolist(), [], p.faces.tolist()); m.polygons.foreach_set("use_smooth", [p.smooth and p.material not in ("fur", "moss") or len(p.points) < 9000] * len(p.faces))
            c = m.color_attributes.new("shade", "FLOAT_COLOR", "POINT"); c.data.foreach_set("color", np.c_[p.colours, np.ones(len(p.colours))].astype("f").ravel()); r = m.attributes.new("rest", "FLOAT_VECTOR", "POINT"); r.data.foreach_set("vector", p.points.astype("f").ravel())
            m.materials.append(self.look(p.material)); o = bpy.data.objects.new(p.material, m); o.parent = self.holder; sc.collection.objects.link(o); self.meshes.append(m)
        sc.render.engine = "CYCLES"; cy = sc.cycles; cy.device = "CPU"; cy.samples = samples; cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"; cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 2; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .05
        sc.render.use_persistent_data = True; sc.render.film_transparent = True; sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
        w = bpy.data.worlds.new("sky"); sc.world = w; w.use_nodes = True; b = w.node_tree.nodes["Background"]; b.inputs[0].default_value = (.62, .66, .80, 1); b.inputs[1].default_value = .38
        self.sun((-.75, -.42, 1.0), 4.3, (1, .93, .80), .06); self.sun((.8, .6, .7), .9, (.65, .75, 1), .3)
        cam = bpy.data.cameras.new("eye"); self.eye = bpy.data.objects.new("eye", cam); sc.collection.objects.link(self.eye); sc.camera = self.eye

    def sun(self, towards, energy, colour, angle):
        from mathutils import Vector
        l = self.bpy.data.lights.new("sun", "SUN"); l.energy, l.color, l.angle = energy, colour, angle; o = self.bpy.data.objects.new("sun", l); o.rotation_euler = Vector(towards).to_track_quat("Z", "Y").to_euler(); self.scene.collection.objects.link(o); return o

    def look(self, name):
        rough, metal, grain, bump = LOOKS[name]; m = self.bpy.data.materials.new(name); m.use_nodes = True; n, l = m.node_tree.nodes, m.node_tree.links; p = n["Principled BSDF"]; p.inputs["Roughness"].default_value = rough; p.inputs["Metallic"].default_value = metal
        c = n.new("ShaderNodeAttribute"); c.attribute_name = "shade"
        if name == "glow": l.new(c.outputs["Color"], p.inputs["Emission Color"]); self.glow = p.inputs["Emission Strength"]; self.glow.default_value = 3.0; l.new(c.outputs["Color"], p.inputs["Base Color"]); return m
        rest = n.new("ShaderNodeAttribute"); rest.attribute_name = "rest"; t = n.new("ShaderNodeTexVoronoi" if name == "mail" else "ShaderNodeTexNoise"); l.new(rest.outputs["Vector"], t.inputs["Vector"]); t.inputs["Scale"].default_value = grain; f = t.outputs["Distance"] if name == "mail" else t.outputs[0]
        r = n.new("ShaderNodeMapRange"); r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = (.0, .6) if name == "mail" else (.3, .7); r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = (1.25, .35) if name == "mail" else (.72, 1.25); l.new(f, r.inputs["Value"])
        x = n.new("ShaderNodeVectorMath"); x.operation = "SCALE"; l.new(c.outputs["Color"], x.inputs[0]); l.new(r.outputs[0], x.inputs["Scale"]); l.new(x.outputs[0], p.inputs["Base Color"])
        if bump: b = n.new("ShaderNodeBump"); b.inputs["Strength"].default_value = bump; b.inputs["Distance"].default_value = .03; b.invert = name == "mail"; l.new(f, b.inputs["Height"]); l.new(b.outputs[0], p.inputs["Normal"])
        return m

    def pose(self, turns, moves, heading):
        bones = self.skeleton.pose(turns, moves); r = euler(0, 0, heading).T   # to the eye: its turn is done here, for the shadow needs it too
        self.shown = [bend(p, bones) @ r for p in self.parts]
        for m, q in zip(self.meshes, self.shown): m.vertices.foreach_set("co", q.astype("f").ravel()); m.update()

    def stand(self, px):
        """The camera of the units: parallel rays, 55° above the ground, the feet at FEET of the cell."""
        cam = self.eye.data; cam.type = "ORTHO"; cam.ortho_scale = CELL / px; e = math.radians(ELEVATION); self.eye.rotation_euler = (math.pi / 2 - e, 0, 0); right, up, back = V(1, 0, 0), V(0, math.sin(e), math.cos(e)), V(0, -math.cos(e), math.sin(e))
        self.eye.location = back * 30 + right * (CELL / 2 - FEET[0]) / px + up * (FEET[1] - CELL / 2) / px; r = self.scene.render; r.resolution_x = r.resolution_y = CELL * SCALE; r.resolution_percentage = 100

    def frame(self, px):
        """Only the part of the picture with the figure is counted."""
        e = math.radians(ELEVATION); q = np.concatenate(self.shown); x = (FEET[0] + q[:, 0] * px) / CELL; y = 1 - (FEET[1] - (q[:, 1] * math.sin(e) + q[:, 2] * math.cos(e)) * px) / CELL; r = self.scene.render; r.use_border, r.use_crop_to_border = True, False; edge = 3 / CELL
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = max(0, x.min() - edge), min(1, x.max() + edge), max(0, y.min() - edge), min(1, y.max() + edge)

    def dim(self, share):
        """The eyes of the dying go out."""
        if hasattr(self, "glow"): self.glow.default_value = 3.0 * share

    def shoot(self, path):
        self.scene.render.filepath = str(path); self.bpy.ops.render.render(write_still=True)

    def shadow(self, path, px):
        """The figure laid on the ground along the light, seen from the same place: every face drawn flat."""
        from PIL import Image, ImageDraw
        side = CELL * SCALE; im = Image.new("L", (side, side), 0); d = ImageDraw.Draw(im); e = math.sin(math.radians(ELEVATION)); k = px * SCALE
        for p, q in zip(self.parts, self.shown):
            z = np.maximum(q[:, 2], 0); x = FEET[0] * SCALE + (q[:, 0] + z * SHADOW[0]) * k; y = FEET[1] * SCALE - (q[:, 1] + z * SHADOW[1]) * e * k; xy = np.stack([x, y], 1)
            for f in xy[p.faces].reshape(-1, 6).tolist(): d.polygon(f, fill=255)
        im.save(path)


def film(model, frames, folder, part=(0, 1), samples=12, threads=0, again=True):
    todo = sorted({(a, d, p, c) for _, a, d, p, c in frames}); todo = [t for t in todo[part[0]::part[1]] if again or not (folder / f"{'-'.join(map(str, t))}.png").exists()]
    if not todo: return
    s = Studio(model, samples); px = MODELS[model][2]; s.stand(px)
    if threads: s.scene.render.threads_mode = "FIXED"; s.scene.render.threads = threads
    folder.mkdir(parents=True, exist_ok=True)
    for anim, direction, phase, count in todo:
        name = f"{anim}-{direction}-{phase}-{count}"; s.pose(*pose_of(model, anim, phase, count), HEADINGS[direction]); s.shadow(folder / f"{name}.shadow.png", px); s.frame(px); s.dim(1 - phase / max(1, count - 1) if anim == "death" else 1); s.shoot(folder / f"{name}.png")


PORTRAITS = {   # the eye, what it looks at, the width of the picture in metres, the pose: turns and heading
    "bear": ((1.2, -7.5, 2.9), (-.12, -1.75, 2.02), 3.5, {"neck": (-6, 0, 0), "head": (-10, 0, -10), "jaw": (30, 0, 0)}, -20),
    "centaur": ((.6, -8.0, 3.7), (.05, -1.0, 3.38), 3.3, {"ar": (-24, 0, -8), "ark": (-72, 0, 0), "arh": (22, 0, -14), "al": (-8, 0, 0), "alk": (-46, 0, 0), "head": (-3, 0, -8)}, -10),
    "leshy": ((-1.6, -8.0, 3.9), (0, -.3, 3.55), 3.9, {"head": (-4, 0, 8), "ar": (-62, 22, 0), "ark": (-62, 0, 0), "al": (-14, -6, 0), "alk": (-24, 0, 0)}, -16)}


def portrait(model, folder, samples=64):
    """The bust for the panel: before a wall of stone with the light of a side, as the portraits of the units have it (remake/art/army02_portraits.webp)."""
    import bpy
    from mathutils import Vector
    s = Studio(model, samples); eye, at, width, turns, heading = PORTRAITS[model]; s.pose(turns, {}, heading); r = s.scene.render; r.film_transparent = False; r.resolution_x, r.resolution_y = 640, 400
    s.eye.location = eye; s.eye.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y").to_euler(); s.eye.data.type = "ORTHO"; s.eye.data.ortho_scale = width
    rng = np.random.default_rng(4); parts = []   # the wall: rough blocks in courses
    for j in range(11):
        x = -4.2 + rng.uniform(0, .5)
        while x < 4.2:
            w = rng.uniform(.55, 1.1); c = cast([Ball((x + w / 2, 1.95 + rng.normal(0, .03), .6 + j * .46), (w * .66, .16, .30), "wall")], step=.06, colour=V(.085, .070, .060) * rng.uniform(.6, 1.15)); parts.append(c.push(lambda p: (fbm(p, 4) - .5) * .12)); x += w
    parts.append(Part([(-6, 2.05, -1), (6, 2.05, -1), (6, 2.05, 7), (-6, 2.05, 7)], [(0, 1, 2), (0, 2, 3)], ["wall"], np.ones((4, 1)), (.03, .022, .018))); wall = join(parts)
    m = bpy.data.meshes.new("wall"); m.from_pydata(wall.points.tolist(), [], wall.faces.tolist()); c = m.color_attributes.new("shade", "FLOAT_COLOR", "POINT"); c.data.foreach_set("color", np.c_[wall.colours, np.ones(len(wall.colours))].astype("f").ravel()); q = m.attributes.new("rest", "FLOAT_VECTOR", "POINT"); q.data.foreach_set("vector", wall.points.astype("f").ravel()); m.materials.append(s.look("bark")); s.scene.collection.objects.link(bpy.data.objects.new("wall", m))
    folder.mkdir(parents=True, exist_ok=True); s.shoot(folder / "portrait.png")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--model", default=""); ap.add_argument("--part", default="0/1"); ap.add_argument("--every", action="store_true", help="a few frames of each kind, to look at"); ap.add_argument("--portraits", action="store_true"); ap.add_argument("--rest", action="store_true", help="only the frames not filmed yet"); ap.add_argument("--threads", type=int, default=0); ap.add_argument("--samples", type=int, default=12); ap.add_argument("--out", default=str(ROOT / "build/legends")); a = ap.parse_args()
    plan = json.loads((ROOT / "data/remake_legend_models.json").read_text(encoding="utf-8")); part = tuple(map(int, a.part.split("/")))
    for model in MODELS:
        if a.model not in ("", model): continue
        if a.portraits: portrait(model, Path(a.out) / model); continue
        if a.every: frames = [(0, *f) for f in [("walk", "S", 2, 11), ("walk", "SE", 5, 11), ("walk", "E", 2, 11), ("walk", "N", 8, 11), ("attack", "SW", 3, 7), ("attack", "SE", 5, 7), ("death", "S", 4, 10), ("death", "E", 9, 10)]]
        else: frames = [f for l in plan["legends"] + plan["falls"] if l["model"] == model for f in l["frames"]]
        film(model, frames, Path(a.out) / model, part, a.samples, a.threads, not a.rest)


if __name__ == "__main__": main()
