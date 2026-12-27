"""C143. Audit a grid of isolated runs, including order cadence and save coverage."""

import argparse
from collections import Counter
from pathlib import Path

from campaign_random import audit, orders


def economy_sequence(log):
    expected = iter(["farm/accepted", "build-mine/accepted", "hire/accepted", "mine/accepted"])
    target = next(expected)
    for event in orders(log):
        if event == target:
            target = next(expected, None)
            if target is None:
                return True
    return False


def report(folders, worlds, count, ticks, economy=False, first=1):
    total = Counter()
    commands = Counter()
    for world in worlds:
        results = Counter()
        for seed in range(first, first + count):
            name = f"{world}-{seed}-{ticks}.log"
            paths = [folder / name for folder in folders if (folder / name).is_file()]
            if not paths:
                status = "MISSING"
            elif len(paths) > 1:
                status = "DUPLICATE"
            else:
                log = paths[0].read_text(errors="replace")
                status, calls = audit(log, world, seed, ticks)
                if economy and status == "PASS" and not economy_sequence(log):
                    status = "REVIEW"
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
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument(
        "--check-economy",
        action="store_true",
        help="require farm, mine construction, hire and mining in order",
    )
    args = parser.parse_args()
    if args.count < 1 or args.ticks < 2 or len(set(args.maps)) != len(args.maps):
        parser.error("invalid count, ticks or repeated maps")
    raise SystemExit(report(args.folders, args.maps, args.count, args.ticks, args.check_economy, args.seed))
