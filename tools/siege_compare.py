"""C132: compare end-of-step values, not transient writes within one x86 step."""

from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]


def events(row, original, offset):
    refs = [a["ref"] for a in original["actors"]] if "actors" in row else row["ids"]
    labels = {ref: f"actor{i}" for i, ref in enumerate(refs)}

    def field(idx, value):
        if offset == 28 and idx >= 3:
            return labels.get(value, value)
        return value

    result = {}
    for step, idx, off, old, new, *_ in row["events"]:
        if off != offset or (off == 28 and idx < 3):
            continue
        end = original["detached"][idx]
        if end is not None and step >= end:
            continue
        key = step, idx
        start = result[key][0] if key in result else field(idx, old)
        result[key] = start, field(idx, new)
    return {k: v for k, v in result.items() if v[0] != v[1]}


def compare(port, *, assault=False):
    arena = "siege-assault" if assault else "siege-world"
    native = json.loads((ROOT / f"tests/fixtures/{arena}.json").read_text())
    output = []
    for n, p in zip(native, port, strict=True):
        if n["map"] != p["map"] or len(p["frames"]) != 30 or len(set(p["ids"])) != 8:
            raise ValueError("incomplete or mismatched siege")
        for offset in (3, 20, 25, 28):
            left, right = events(n, n, offset), events(p, n, offset)
            keys = sorted(left.keys() | right.keys())
            diff = [k for k in keys if left.get(k) != right.get(k)]
            output.append(
                dict(
                    map=n["map"],
                    offset=offset,
                    native=len(left),
                    port=len(right),
                    differences=len(diff),
                    first=[*diff[0], left.get(diff[0]), right.get(diff[0])] if diff else None,
                )
            )
    return output


if __name__ == "__main__":
    for r in compare(json.loads(Path(sys.argv[1]).read_text()), assault="--assault" in sys.argv):
        print(r["map"], hex(r["offset"]), r["native"], r["port"], r["differences"], r["first"])
