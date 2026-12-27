"""C143. Audit a grid of isolated runs, including order cadence and save coverage."""

import argparse
from collections import Counter
from pathlib import Path

from campaign_random import audit


def report(folders, worlds, count, ticks):
    total = Counter()
    commands = Counter()
    for world in worlds:
        results = Counter()
        for seed in range(1, count + 1):
            name = f"{world}-{seed}-{ticks}.log"
            paths = [folder / name for folder in folders if (folder / name).is_file()]
            if not paths:
                status = "MISSING"
            elif len(paths) > 1:
                status = "DUPLICATE"
            else:
                status, calls = audit(paths[0].read_text(errors="replace"), world, seed, ticks)
                commands.update(calls)
            if status in ("TIMEOUT", "REVIEW", "DUPLICATE"):
                print(status, name)
            results[status] += 1
        print("map", world, dict(results))
        total.update(results)
    print("games", dict(total))
    print("orders", dict(sorted(commands.items())))
    return int(any(key != "PASS" for key in total))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", type=Path, nargs="+")
    parser.add_argument("--maps", type=int, nargs="+", default=list(range(1, 11)), choices=range(1, 11))
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--ticks", type=int, default=10000)
    args = parser.parse_args()
    if args.count < 1 or args.ticks < 2 or len(set(args.maps)) != len(args.maps):
        parser.error("invalid count, ticks or repeated maps")
    raise SystemExit(report(args.folders, args.maps, args.count, args.ticks))
