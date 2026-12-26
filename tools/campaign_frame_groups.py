"""C130: local per-update records, with no changes to the loaded worlds."""

import json
from pathlib import Path
import sys


def native(game):
    from campaign_frame_trace import capture, PLAYERS

    for mission in PLAYERS:
        with Path(f"build/c130-native-{mission}.jsonl").open("w") as out:

            def snapshot(read, u, width):
                actors = []
                owners = range(read(0x6C6, 1)[0])
                pool = u(0x6AA)
                for owner in owners:
                    at, end = u(0x988 + 245 * owner), u(0x983 + 245 * owner)
                    while at != end:
                        head = read(pool + at, 20)
                        tp = u(0x6CE + 86 * head[0]) + 171 * head[14]
                        actors.append(
                            dict(
                                at=at,
                                building=bool(u(tp + 64) & 8),
                                raw=read(pool + at, read(tp, 1)[0]).hex(),
                            )
                        )
                        stride = u(pool + at + 16)
                        if not stride or len(actors) > 65536:
                            raise ValueError("invalid chain")
                        at += stride
                effects = read(u(0x6B2), 0x8000)

                def squads(i):
                    if i >= read(0x6C8, 1)[0]:
                        return "00"
                    address = u(0x6BA) + i * 0x1A35 + 0x9DF
                    return read(address, 1 + 82 * read(address, 1)[0]).hex()

                print(
                    json.dumps(
                        dict(
                            actors=actors,
                            effects={
                                i: effects[j : j + 34].hex()
                                for i, j in enumerate(range(0, 0x7FDF, 34))
                                if effects[j] != 255
                            },
                            participants=[read(0x97A + 245 * i, 245).hex() for i in owners],
                            squads=[squads(i) for i in owners],
                            fog=read(u(0x18DA), width**2).hex(),
                        )
                    ),
                    file=out,
                )

            capture(game, mission, observer=snapshot)
            print(mission, flush=True)


if __name__ == "__main__":
    native(Path(sys.argv[1]))
