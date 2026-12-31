"""31.12: the frames the three local legends are drawn with, each with its animation, direction, phase and length (data/remake_legend_models.json).

The legends move by the animations of their base templates (data/remake_legends.json), so their new pictures keep the numbers of those frames:
the frame of the actor is looked up as it was, only in the sheet of its own model. The animation and direction of a frame come from
data/remake_frames.csv (the layout proved by the DAT tables); the Leshy's frames are those of the bear, drawn so far by the enchanted warrior
(data/remake_legend_pictures.json), so they take the layout of the frame they are drawn with."""
import csv, itertools, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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
    out = []
    for key, legend in enumerate(legends):
        name, file, template = legend["name"], legend["file"], legend["template"]
        if file == pictures["file"] and template == pictures["template"]:
            pairs = [(a, b) for a, b in pictures["frames"]]; source = pictures["picture_file"].replace(".DAT", ".SPR")
        else:
            source = file.replace(".DAT", ".SPR"); owner = f"{file}:{template} "
            pairs = sorted((f, f) for (res, f), r in table.items() if res == source and r["owner"].startswith(owner) and r["animation"] in ("walk", "attack", "death"))
            corpse = [f for (res, f), r in table.items() if res == source and r["animation"] == "corpse" and f == pairs[-1][0] + 1]
            pairs += [(f, f) for f in corpse]
        frames = []
        tagged = [(own, table[(source, picture)]["animation"], table[(source, picture)]["direction"]) for own, picture in pairs]
        for (anim, direction), group in itertools.groupby(tagged, key=lambda t: (t[1], t[2])):
            group = list(group)
            for phase, (own, _, _) in enumerate(group): frames.append([own, anim, direction or "S", phase, len(group)])
        out.append({"name": name, "key": key, "model": MODELS[name], "file": file, "template": template, "frames": frames})
    return {"format_version": 1, "note": "tools/legend_model_plan.py; the models are made and rendered by tests/LegendModelRender.cs (mode render-legends), packed by tools/legend_model_sheets.py", "legends": out}


if __name__ == "__main__":
    data = plan()
    path = ROOT / "data/remake_legend_models.json"
    text = json.dumps(data, ensure_ascii=False, indent=1)
    if "--check" in sys.argv:
        sys.exit(0 if path.read_text(encoding="utf-8") == text + "\n" else 1)
    path.write_text(text + "\n", encoding="utf-8")
    for l in data["legends"]:
        print(l["name"], l["model"], len(l["frames"]), l["frames"][0], l["frames"][-1])
