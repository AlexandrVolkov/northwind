"""C147. Exercise the sound-enabled player-map host with ordinary scenario balances."""

import argparse
import json
from pathlib import Path
from verify_player_maps import FOOT, HORSE, DIGEST_EVERY, trace

OWNERS = {1: 0, 7: 1, 9: 2}


def orders():
    plan = [
        (10, "build", 9),
        (50, "build", 4),
        (301, "build", 9),
        (901, "build", 3),
        (1501, "hire", (2, 0), [10, 10]),
        (2300, "timber", (10, -1)),
        (3200, "build", 6),
        (4400, "mine", (10, -2)),
        (5500, "build", 9),
        (7749, "war", 3),  # EDD5 before 1F306: this stand bypasses the confirmation at 4F04
    ]
    for tick in range(6000, 58000, 4000):
        plan.append((tick + 1, "hire", (3, 0), [0, 0, 0]))
        plan.append((tick + 1700, "box", FOOT + HORSE))
        plan.append((tick + 1750, "strike", -1, "wall" if tick < 14000 else "castle"))
    return sorted(plan, key=lambda order: order[0])


def generate(game, world, updates):
    row = trace(game, world, "village", updates, campaign=(OWNERS[world], orders()))
    return dict(digest_every=DIGEST_EVERY, sound=True, rows=[row])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--map", type=int, choices=OWNERS)
    parser.add_argument("--updates", type=int, default=65000)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.updates <= 65000:
        parser.error("updates must be in 1..65000")
    worlds = [args.map] if args.map else OWNERS
    data = dict(digest_every=DIGEST_EVERY, sound=True, rows=[])
    for world in worlds:
        result = generate(args.game, world, args.updates)["rows"][0]
        data["rows"].append(result)
        print(
            f"C147 x86 map={world} updates={result['updates']} orders={len(result.get('orders',[]))}",
            flush=True,
        )
    if args.check:
        if data != json.loads(args.fixture.read_text()):
            raise SystemExit("C147 fixture differs from x86")
    else:
        args.fixture.write_text(json.dumps(data, separators=(",", ":")) + "\n")
