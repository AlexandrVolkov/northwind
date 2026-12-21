"""C121: observe full 3396/2D9E/26DD at the three heroes' real starting places.

Selection is supplied from EPI, not a replay of the name-entry UI. No game stubs.
Uses C120's real loader host unchanged for its default route.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import verify_campaign_revisit as core

ROOT = Path(__file__).resolve().parents[1]
NAMES = ["Олег", "Игорь", "Эйрик"]
MUTATIONS = [(0x2F05, 0x15, 0x21), (0x2F08, 0x18, 0x1C)]


def start_places(game):
    epi = (game / "GAME.EPI").read_bytes()
    return [(epi[6 + 22 * p + 20], epi[6 + 22 * p + 21]) for p in range(3)]


def summary(read, player, place):
    u = lambda at: struct.unpack("<I", read(at, 4))[0]
    pool = u(0x6AA)
    out = []
    for owner in range(read(0x6C6, 1)[0]):
        objects = []
        at = u(0x988 + 245 * owner)
        end = u(0x983 + 245 * owner)
        seen = set()
        while at != end:
            if at in seen or len(seen) > 4096:
                raise ValueError("Broken object chain")
            seen.add(at)
            obj = pool + at
            r = read(obj, 26)
            template = u(0x6CE + 86 * r[0]) + 171 * r[14]
            size = read(template, 1)[0]
            objects.append(
                dict(
                    army=r[0],
                    template=r[14],
                    owner=r[3],
                    x=u(obj + 4),
                    y=u(obj + 8),
                    layer=r[13],
                    health=r[25],
                    flags=u(template + 0x40),
                    bytes=size,
                    sha256=hashlib.sha256(read(obj, size)).hexdigest(),
                )
            )
            at = (at + u(obj + 16)) & 0xFFFFFFFF
        out.append(
            dict(slot=owner, stores=[u(0x97A + 245 * owner + o) for o in [0x18, 0x1C, 0x20]], objects=objects)
        )
    return dict(
        player=player,
        map=read(0x1EC5, 1)[0],
        place=list(place),
        participants=out,
        participant_sha256=hashlib.sha256(read(0x97A, 0xF50)).hexdigest(),
    )


def generate(game, mutation=None):
    epi = (game / "GAME.EPI").read_bytes()
    places = start_places(game)
    maps = [epi[0x166 + y * epi[0] + x] for x, y in places]
    rows = []

    def observe(cpu, state, case, player, place):
        rows.append(
            dict(
                hero=NAMES[player],
                case=case,
                original=summary(lambda a, n: bytes(cpu.mem_read(a, n)), player, place),
            )
        )

    core.generate(game, mutation, route=lambda p: [maps[p]], observe=observe)
    return dict(format_version=1, episode_sha256=hashlib.sha256(epi).hexdigest(), rows=rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
