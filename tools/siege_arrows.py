"""First unequal multiset of flying arrows (+7,+C,+18,+1C) per arena."""

from collections import Counter
from pathlib import Path
import json
import sys


def native_arrows(game):
    from siege_world import capture

    arrows = []
    for m in (2, 7, 9):
        capture(game, m, 50, assault=True, arrows=arrows)
    return arrows


def compare(native, port):
    def index(rows):
        output = {}
        for m, step, x, y, vx, vy in rows:
            if m not in (2, 7, 9) or not 1 <= step <= 50:
                raise ValueError("invalid arrow sample")
            output.setdefault((m, step), Counter())[x, y, vx, vy] += 1
        return output

    left, right = index(native), index(port)
    first = {}
    for m, step in sorted(left.keys() | right.keys()):
        a, b = left.get((m, step), Counter()), right.get((m, step), Counter())
        if a != b and m not in first:
            first[m] = (step, sorted((a - b).elements()), sorted((b - a).elements()))
    return first


if __name__ == "__main__":
    print(compare(native_arrows(Path(sys.argv[1])), json.loads(Path(sys.argv[2]).read_text())))
