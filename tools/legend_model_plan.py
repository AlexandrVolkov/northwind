"""31.12: the frames the three local legends are drawn with, each with its animation, direction, phase and length (data/remake_legend_models.json).

The legends move by the animations of their base templates (data/remake_legends.json), so their new pictures keep the numbers of those frames:
the frame of the actor is looked up as it was, only in the sheet of its own model. The animation and direction of a frame come from
data/remake_frames.csv (the layout proved by the DAT tables); the Leshy's frames are those of the bear, drawn so far by the enchanted warrior
(data/remake_legend_pictures.json), so they take the layout of the frame they are drawn with.

What remains of the fallen: the corpse 161D / 102D (OriginalCorpseRules) keeps the last frame of the death and then shows the frames F + 3 · variant + 1…3 of its army, variant & 3 the
direction. The bear of ARMY__05 has no frames of death (DAT[4F] = 0): A4DF then turns 256 frames from the one after his strikes, one for two updates, whatever they are, before it takes him
away. In these numbers the Leshy falls like a tree and lies till then: a sheet for each of the four directions («falls»)."""
import csv, itertools, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPSES = {"ARMY__01.DAT": 0x221, "ARMY__02.DAT": 0x235}   # OriginalCorpseRules
FALL, FADES = 16, 196   # the phases of the Leshy's fall; the frame from which he crumbles
MODELS = {"Полевик": "bear", "Святогор": "centaur", "Леший": "leshy"}


def rows():
    by = {}
    for r in csv.DictReader(open(ROOT / "data/remake_frames.csv", encoding="utf-8")):
        by[(r["resource"], int(r["frame_index"]))] = r
    return by


def plan():
    table = rows()
    legends = json.loads((ROOT / "data/remake_legends.json").read_text(encoding="utf-8"))["legends"]
    pictures = json.loads((ROOT / "data/remake_legend_pictures.json").read_text(encoding="utf-8"))
    armies = json.loads((ROOT / "assets/imported/templates.json").read_text(encoding="utf-8"))["armies"]; out, falls = [], []
    for key, legend in enumerate(legends):
        name, file, template = legend["name"], legend["file"], legend["template"]
        if file == pictures["file"] and template == pictures["template"]:
            pairs = [(a, b) for a, b in pictures["frames"]]; source = pictures["picture_file"].replace(".DAT", ".SPR")
        else:
            source = file.replace(".DAT", ".SPR"); owner = f"{file}:{template} "
            pairs = sorted((f, f) for (res, f), r in table.items() if res == source and r["owner"].startswith(owner) and r["animation"] in ("walk", "attack", "death"))
            last = pairs[-1][0] + 1; more = table.get((source, last))   # the last frame of the last death is the first «corpse» in the table: DAT[4F..52] counts it to the death
            if more and more["animation"] == "corpse" and not more["direction"]: pairs.append((last, last)); table[(source, last)] = {**more, "animation": "death", "direction": "W"}
        frames = []
        tagged = [(own, table[(source, picture)]["animation"], table[(source, picture)]["direction"]) for own, picture in pairs]
        for (anim, direction), group in itertools.groupby(tagged, key=lambda t: (t[1], t[2])):
            group = list(group)
            for phase, (own, _, _) in enumerate(group): frames.append([own, anim, direction or "S", phase, len(group)])
        row = {"name": name, "key": key, "model": MODELS[name], "file": file, "template": template, "frames": frames}; raw = bytes.fromhex(armies[file]["templates"][template]["raw_record_hex"])
        if raw[0x4f]: row["remains"] = [[CORPSES[file] + 3 * v + stage, "NESW"[v & 3], raw[0x4f + 3], stage] for v in range(8) for stage in (1, 2, 3)]
        else:
            first = int.from_bytes(raw[0x48:0x4a], "little") + (raw[0x4a] + raw[0x4b]) * 8
            for d, direction in enumerate("NESW"):
                falls.append({"name": name, "key": len(legends) + d, "model": MODELS[name], "file": file, "template": template, "direction": direction,
                    "frames": [[first + i, "death", direction, min(i // 2, FALL - 1), FALL] for i in range(FADES)], "remains": [[first + i, direction, FALL, min(3, 1 + (i - FADES) // ((256 - FADES) // 3))] for i in range(FADES, 256)]})
        out.append(row)
    return {"format_version": 1, "note": "tools/legend_model_plan.py; the models are made and filmed by tools/legend_models.py, packed by tools/legend_model_sheets.py. frames: number, animation, direction, phase, length; remains: number, direction, length of the death, stage of decay", "legends": out, "falls": falls}


if __name__ == "__main__":
    data = plan()
    path = ROOT / "data/remake_legend_models.json"
    text = re.sub(r"\[\s+([^\[\]{}]*?)\s+\]", lambda m: "[" + re.sub(r"\s*\n\s*", " ", m[1]) + "]", json.dumps(data, ensure_ascii=False, indent=1))   # a frame a line
    if "--check" in sys.argv:
        sys.exit(0 if path.read_text(encoding="utf-8") == text + "\n" else 1)
    path.write_text(text + "\n", encoding="utf-8")
    for l in data["legends"]:
        print(l["name"], l["model"], len(l["frames"]), l["frames"][0], l["frames"][-1])
