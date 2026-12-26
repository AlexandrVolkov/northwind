"""C131: observe 1E6C2 immediately after construction and recruitment requests."""

from pathlib import Path
import json
import sys


def probe(game):
    from verify_absent_player_world import generate

    results = []
    for mission, player, step in [(1, 0, 664), (9, 2, 1174), (9, 2, 1268)]:
        case = dict(map=mission, player=player, remove_castle=False, temporary_ai=True)
        r = generate(game, [case], steps=step)["rows"][0]
        a, b = r["after"], r["restored"]
        if any(a[k] != b[k] for k in ("objects", "squads", "resources", "rng", "time")):
            raise ValueError(("restoration changed live state", mission, step))
        results.append(
            dict(
                map=mission,
                step=step,
                orders=r["orders"],
                allocations=r["allocations"],
                buildings=[o for o in a["objects"] if o["structure"]],
                squads=a["squads"],
                character=[bytes.fromhex(s["participant"])[0x16] for s in (a, b)],
            )
        )
    return results


if __name__ == "__main__":
    print(json.dumps(probe(Path(sys.argv[1])), indent=2))
