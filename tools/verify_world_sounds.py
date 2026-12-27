"""The sounds of the world on the maps 1 to 10 (docs/world-sounds.md): the calls of 1416B in 15000 whole updates of the original with its sound banks loaded.

The stand of verify_ai_maps with [9090] = 1 while the map loads, so 1416B is not cut off by [9091] and takes its byte of the third random stream (14188).
A sound is the bank (the number of the army, 255 for WORK.FX), the number and the cell. Every 60 updates the fixture keeps a digest of the random indices
and the sounds (the lines "update bank number x y") and one of the records of the pool.

  python3 tools/verify_world_sounds.py --game DIR --fixture FILE    (--map M --from A --to B: prints the sounds instead)
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import verify_ai_maps as maps

UPDATES, DIGEST_EVERY = maps.UPDATES, maps.DIGEST_EVERY
# The cell of an effect (A48F) and of an object (A42A) is taken with a shift of 4; the squad that draws back (1F72C) counts its time in every step but one.
MUTATIONS = [(0xA48F, b"\xc1\xe9\x05", b"\xc1\xe9\x04"), (0xA42A, b"\xc1\xe9\x05", b"\xc1\xe9\x04"), (0x1F733, b"\x75\x06", b"\x74\x06")]


def trace(game, mission, updates=UPDATES, mutation=None):
    events = []
    row = maps.trace(game, mission, updates, mutation, sound=lambda *e: events.append(e))
    return row, events


def summary(row, events, updates):
    parts = {}
    for e in events:
        parts.setdefault((e[0] - 1) // DIGEST_EVERY, []).append(" ".join(map(str, e)))
    size = DIGEST_EVERY * 6
    streams = [
        hashlib.sha256("\n".join([row["rng"][k * size : (k + 1) * size], *parts.get(k, [])]).encode()).hexdigest()[:16]
        for k in range(updates // DIGEST_EVERY)
    ]
    return dict(
        map=row["map"],
        owner=row["owner"],
        streams=streams,
        records=row["digests"],
        sounds=[[*k, n] for k, n in sorted(Counter(e[1:3] for e in events).items())],
    )


def generate(game):
    return dict(
        format_version=1,
        updates=UPDATES,
        digest_every=DIGEST_EVERY,
        sources={n: hashlib.sha256((game / n).read_bytes()).hexdigest() for n in ["NORWIND.EXE", "ARMY__00.WRK", "ARMY__01.WRK", "ARMY__02.WRK", "ARMY__03.WRK"]},
        rows=[summary(*trace(game, m), UPDATES) for m in maps.OWNERS],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path)
    p.add_argument("--map", type=int)
    p.add_argument("--from", type=int, default=1, dest="start")
    p.add_argument("--to", type=int, default=600)
    a = p.parse_args()
    if a.map:
        print(*(" ".join(map(str, e)) for e in trace(a.game, a.map, a.to)[1] if e[0] >= a.start), sep="\n")
    else:
        a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
