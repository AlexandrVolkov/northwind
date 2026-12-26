"""Compare the first 50 end-of-step positions during a gate assault."""

import json
from pathlib import Path
import sys


def native_paths(game):
    from siege_world import capture

    paths = []
    for mission in (2, 7, 9):
        capture(game, mission, 50, assault=True, paths=paths)
    return paths


def first_moves(native, port):
    if len(native) != 150:
        raise ValueError("incomplete siege paths")
    result = {}
    for ix, (a, b) in enumerate(zip(native, port, strict=True)):
        expected = (2, 7, 9)[ix // 50], ix % 50 + 1
        if any((r["map"], r["step"]) != expected or len(r["xy"]) != 5 for r in (a, b)):
            raise ValueError("bad siege sample")
        for actor, (x, y) in enumerate(zip(a["xy"], b["xy"]), 3):
            if x is not None and x != y:
                result.setdefault((a["map"], actor), (a["step"], x, y))
    return result


if __name__ == "__main__":
    native = native_paths(Path(sys.argv[1]))
    for key, value in sorted(first_moves(native, json.loads(Path(sys.argv[2]).read_text())).items()):
        print(*key, *value)
