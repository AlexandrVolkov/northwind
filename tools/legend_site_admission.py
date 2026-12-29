"""Check C167's proposed terrain cells with original x86 7C63, without running a game.

This is terrain admission on an empty local footprint. Scenario-object footprints
are checked separately by legend_sites. Roads, future objects and AI routes are
not certified by this kernel.
"""

import argparse
import hashlib
import json
from pathlib import Path

from analyze_executable import analyze, read_le_objects, INNER_MZ
from verify_movement_admission import AdmissionOracle

ROOT = Path(__file__).resolve().parents[1]


def verify(game, sites):
    paths = [ROOT / "assets/imported/map.json", ROOT / "assets/imported/templates.json", sites]
    world, templates, config = [json.loads(p.read_text()) for p in paths]
    if world["map_number"] != config["map"] or config["map"] != 1:
        raise ValueError("C167 currently specifies map 1 only")
    source, code = analyze(game)
    oracle = AdmissionOracle(code, source["fs_assignments"])
    _, objects = read_le_objects((game / "NORWIND.EXE").read_bytes(), INNER_MZ)
    oracle.cpu.mem_write(0x19C7, objects[1]["payload"][0x19C7:0x19D7])
    properties = bytes.fromhex(world["segment_properties_hex"])
    result = {
        "format_version": 1,
        "source_sha256": source["source_sha256"]["NORWIND.EXE"],
        "inputs_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        "routine": "LE:1 7C63 (existing AdmissionOracle, empty footprint)",
        "limitations": [
            "No scenario or dynamic occupancy in this terrain check",
            "Roads and AI routes are not verified",
        ],
        "legends": [],
    }
    for spec in config["legends"]:
        raw = bytes.fromhex(
            templates["armies"][spec["file"]]["templates"][spec["template"]]["raw_record_hex"]
        )
        if raw[3:5] != b"\x01\x01":
            raise ValueError("The local oracle fixture supports actual 1x1 movers only")
        x, y, size = spec["square"]
        if size < 1 or x < 0 or y < 0 or x + size > world["width"] or y + size > world["height"]:
            raise ValueError("Square outside the map")
        rows = []
        for cy in range(y, y + size):
            for cx in range(x, x + size):
                tile = world["cells"][cy * world["width"] + cx] & 0xFFFF
                terrain = properties[tile * 8]
                for direction in range(8):
                    answer = oracle.probe(
                        1,
                        1,
                        3,
                        3,
                        raw[0x77] & 3,
                        direction,
                        [terrain],
                        list(raw[0x58:0x68]),
                        [0],
                        False,
                        [0, 0, 9, 70, 10, 0x22, 4, 0, 0],
                        field=raw[0x3F],
                    )
                    rows.append(
                        {
                            "cell": [cx, cy],
                            "direction": direction,
                            "code": answer[0],
                            "hard_object": bool(answer[1]),
                        }
                    )
        sabotage = oracle.probe(
            1,
            1,
            3,
            3,
            raw[0x77] & 3,
            2,
            [0],
            [0] * 16,
            [0],
            False,
            [0, 0, 9, 70, 10, 0x22, 4, 0, 0],
            field=raw[0x3F],
        )
        blocked = [row for row in rows if row["code"] != 0 or row["hard_object"]]
        item = {
            "id": spec["id"],
            "square": spec["square"],
            "case_count": len(rows),
            "blocked": blocked,
            "answers_sha256": hashlib.sha256(
                json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest(),
            "zero_movement_sabotage_rejected": sabotage[0] == 255,
        }
        result["legends"].append(item)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--sites", type=Path, default=ROOT / "data/remake_legends.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.game, args.sites)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    for row in result["legends"]:
        print(
            row["id"],
            row["case_count"],
            "blocked",
            len(row["blocked"]),
            "sabotage",
            row["zero_movement_sabotage_rejected"],
        )
    if any(row["blocked"] or not row["zero_movement_sabotage_rejected"] for row in result["legends"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
