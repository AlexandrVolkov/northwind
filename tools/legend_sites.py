"""List map-1 dry, object-free legend-square candidates. Road checking is intentionally visual."""

import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw
from PIL import ImageFont

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "assets/imported/map.json"
SCENARIO = ROOT / "assets/imported/scenario.json"
DEFAULT_SIZE = 8
REGIONS = {
    "south_of_oleg": {
        "bounds": [0, 48, 36, 96],
        "priority": ["forest", "ground"],
        "anchor": [19, 22],
        "reason": "south of Oleg; lower middle of map",
    },
    "north_of_ilya": {
        "bounds": [45, 86, 0, 40],
        "priority": ["forest", "ground"],
        "anchor": [61, 63],
        "reason": "north of Ilya; upper middle",
    },
    "northeast_forest": {
        "bounds": [88, 128, 0, 40],
        "priority": ["forest", "ground"],
        "anchor": [110, 12],
        "reason": "upper-right forest",
    },
}


def read_inputs(map_path=MAP, scenario_path=SCENARIO):
    m, s = json.loads(Path(map_path).read_text()), json.loads(Path(scenario_path).read_text())
    if m["map_number"] != 1 or m["width"] != 128 or m["height"] != 128:
        raise ValueError("expected 128x128 map 1 inputs")
    return m, s


def scan(map_data, scenario, templates, size=DEFAULT_SIZE):
    w, h, cells, terrain = map_data["width"], map_data["height"], map_data["cells"], map_data["terrain"]
    occupied = set()
    registry = []
    for slot in scenario["slots"]:
        for obj in slot["objects"]:
            x, y = obj["raw_x"] // 32, obj["raw_y"] // 32
            template = templates["armies"][obj["template_file"]]["templates"][obj["template_index"]]
            raw = bytes.fromhex(template["raw_record_hex"])
            fw, fh = raw[3], raw[4]
            if fw <= 0 or fh <= 0:
                raise ValueError(f"invalid footprint: {obj['template_file']}[{obj['template_index']}]")
            for oy in range(y - fh // 2, y - fh // 2 + fh):
                for ox in range(x - fw // 2, x - fw // 2 + fw):
                    occupied.add((ox, oy))
            if slot["slot_index"] in (0, 3) and obj["template_name"] == "Замок":
                registry.append(
                    {
                        "slot": slot["slot_index"],
                        "leader": slot["leader_name"],
                        "settlement": slot["settlement_name"],
                        "template": obj["template_name"],
                        "cell": [x, y],
                    }
                )
    result = []
    for name, region in REGIONS.items():
        x0, x1, y0, y1 = region["bounds"]
        candidates = []
        for y in range(y0, min(y1, h) - size + 1):
            for x in range(x0, min(x1, w) - size + 1):
                tile_ids = [cells[(y + dy) * w + x + dx] & 0xFFFF for dy in range(size) for dx in range(size)]
                classes = [terrain[t] for t in tile_ids]
                if any(kind not in ("forest", "ground") for kind in classes) or "forest" not in classes:
                    continue
                if any((x + dx, y + dy) in occupied for dy in range(size) for dx in range(size)):
                    continue
                counts = {kind: classes.count(kind) for kind in sorted(set(classes))}
                candidates.append(
                    {
                        "top_left": [x, y],
                        "size": size,
                        "terrain_counts": counts,
                        "forest_fraction": classes.count("forest") / len(classes),
                        "all_forest": all(v == "forest" for v in classes),
                        "road_verified": False,
                    }
                )
        candidates.sort(key=lambda c: (-c["forest_fraction"], c["top_left"][1], c["top_left"][0]))
        result.append({"id": name, **region, "candidates": candidates})
    return {
        "map": 1,
        "source": {"map": MAP.name, "scenario": SCENARIO.name, "templates": "templates.json"},
        "square_size": size,
        "size_is_search_parameter": True,
        "footprints_source": "templates.json raw_record_hex bytes +3/+4; centered as Skirmish.FootprintCells",
        "terrain_verified": False,
        "terrain_classification": map_data.get("terrain_classification", "unknown"),
        "limitations": [
            "terrain labels are experimental palette heuristics, not OriginalCreationPlacement/Skirmish.CanStand results",
            "roads are not classified; verify against map image and segment properties",
        ],
        "road_verified": False,
        "road_note": "roads not encoded in the available terrain classification; inspect image",
        "landmarks": sorted(registry, key=lambda r: r["slot"]),
        "regions": result,
    }


def draw(map_data, report, output):
    src = (
        Image.open(ROOT / "assets/imported/minimap.png")
        .convert("RGB")
        .resize((512, 512), Image.Resampling.NEAREST)
    )
    d = ImageDraw.Draw(src, "RGBA")
    colors = [(240, 190, 60, 90), (90, 210, 130, 90), (70, 160, 245, 90)]
    for region, color in zip(report["regions"], colors):
        for c in region["candidates"]:
            x, y = c["top_left"]
            d.rectangle(
                (x * 4, y * 4, (x + c["size"]) * 4 - 1, (y + c["size"]) * 4 - 1),
                fill=color,
                outline=color[:3] + (255,),
                width=1,
            )
    for item in report["landmarks"]:
        x, y = item["cell"]
        d.ellipse((x * 4 - 4, y * 4 - 4, x * 4 + 4, y * 4 + 4), fill=(255, 50, 50, 255))
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    src.save(output)


def draw_chosen(chosen_path, report, output):
    data = json.loads(Path(chosen_path).read_text())
    if data.get("map") != 1:
        raise ValueError("chosen sites must belong to map 1")
    entries = data.get("legends", data.get("sites", []))
    if len(entries) != 3:
        raise ValueError("chosen config must contain exactly three legends/sites")
    image = Image.open(ROOT / "assets/imported/map_preview.png").convert("RGB")
    w, h = image.size
    if w != 1024 or h != 1024:
        raise ValueError("map_preview.png must be 1024x1024")
    draw = ImageDraw.Draw(image, "RGBA")
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    font = ImageFont.truetype(font_path, 20)
    colors = [(248, 185, 52), (52, 210, 125), (67, 162, 246)]
    map_data, scenario = read_inputs()
    templates = json.loads((ROOT / "assets/imported/templates.json").read_text())
    candidate_keys = set()
    normalized = []
    for index, entry in enumerate(entries):
        square = entry.get("square", {})
        if isinstance(square, list) and len(square) == 3:
            top, size = square[:2], square[2]
        else:
            top = entry.get("top_left", square.get("top_left"))
            size = entry.get("size", square.get("size"))
        home = entry.get("home", entry.get("home_cell"))
        name = entry.get("name", entry.get("id", f"Legend {index + 1}"))
        if (
            not isinstance(top, list)
            or len(top) != 2
            or type(size) is not int
            or not isinstance(home, list)
            or len(home) != 2
        ):
            raise ValueError(f"invalid chosen legend entry: {name}")
        x, y = top
        if x < 0 or y < 0 or x + size > 128 or y + size > 128:
            raise ValueError(f"chosen square outside map: {name}")
        if not (x <= home[0] < x + size and y <= home[1] < y + size):
            raise ValueError(f"home cell outside chosen square: {name}")
        if (tuple(top), size) not in candidate_keys:
            size_report = scan(map_data, scenario, templates, size)
            candidate_keys.update(
                (tuple(c["top_left"]), c["size"])
                for region in size_report["regions"]
                for c in region["candidates"]
            )
        if (tuple(top), size) not in candidate_keys:
            raise ValueError(f"chosen square is not a dry, footprint-clear candidate at its own size: {name}")
        normalized.append((name, x, y, size, tuple(home), colors[index]))
    for index, (name, x, y, size, home, color) in enumerate(normalized, 1):
        rect = (x * 8, y * 8, (x + size) * 8 - 1, (y + size) * 8 - 1)
        draw.rectangle(rect, fill=(*color, 85), outline=(*color, 255), width=4)
        hx, hy = home
        draw.ellipse(
            (hx * 8 - 7, hy * 8 - 7, hx * 8 + 7, hy * 8 + 7),
            fill=(255, 64, 64, 255),
            outline=(255, 255, 255, 255),
            width=2,
        )
        label = f"{index}. {name}"
        bx, by = x * 8, y * 8
        tx, ty = min(max(4, bx), w - 220), min(max(4, by - 28), h - 32)
        box = draw.textbbox((tx, ty), label, font=font)
        draw.rounded_rectangle(
            (box[0] - 6, box[1] - 3, box[2] + 6, box[3] + 3), radius=4, fill=(15, 19, 25, 225)
        )
        draw.text((tx, ty), label, font=font, fill=(255, 255, 255, 255))
    for landmark in report["landmarks"]:
        x, y = landmark["cell"]
        draw.ellipse(
            (x * 8 - 8, y * 8 - 8, x * 8 + 8, y * 8 + 8),
            fill=(225, 38, 43, 255),
            outline=(255, 255, 255, 255),
            width=2,
        )
        label = "Олег" if landmark["leader"] == "Олег" else "Илья"
        tx, ty = min(x * 8 + 10, w - 80), min(y * 8 + 8, h - 32)
        box = draw.textbbox((tx, ty), label, font=font)
        draw.rounded_rectangle(
            (box[0] - 5, box[1] - 3, box[2] + 5, box[3] + 3), radius=4, fill=(15, 19, 25, 225)
        )
        draw.text((tx, ty), label, font=font, fill=(255, 255, 255, 255))
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    image.convert("RGB").save(output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--json", type=Path, default=Path("work/c167-sites.json"))
    p.add_argument("--image", type=Path, default=Path("work/c167-sites.png"))
    p.add_argument("--chosen", type=Path)
    p.add_argument("--size", type=int, default=DEFAULT_SIZE)
    args = p.parse_args()
    if not 1 <= args.size <= 32:
        p.error("size must be 1..32")
    m, s = read_inputs()
    templates = json.loads((ROOT / "assets/imported/templates.json").read_text())
    report = scan(m, s, templates, args.size)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    if args.chosen:
        draw_chosen(args.chosen, report, args.image)
    else:
        draw(m, report, args.image)
    print(json.dumps({r["id"]: len(r["candidates"]) for r in report["regions"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
