"""C145. Diplomatic messages in the player-map x86 world with sound."""

import argparse
import json
from pathlib import Path
from verify_campaign_hour import OWNERS
from verify_player_maps import BASE, DIGEST_EVERY, trace


def generate(game, world, recipient, offer, ticks, common=False, trace_senders=False):
    plan = [(10, "message", 3, recipient)]
    if common:
        enemy = 7 - recipient
        plan.extend([(20, "message", 5, enemy), (30, "shared-war", recipient, enemy)])
    if offer != 3:
        plan.append((50, "message", offer, recipient))
    sends = []

    def capture(tick, ret, eax, ebx, ebp):
        sends.append([tick, ret - BASE, eax & 0xFFFF, ebx & 0xFFFF, ebp])

    row = trace(
        game,
        world,
        "village",
        ticks,
        campaign=(OWNERS[world], plan),
        diplomacy=True,
        on_send=capture if trace_senders else None,
    )
    if trace_senders:
        row["edd5"] = sends
    return dict(sound=True, digest_every=DIGEST_EVERY, rows=[row])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--map", type=int, choices=OWNERS, default=1)
    p.add_argument("--recipient", type=int, choices=[3, 4], default=3)
    p.add_argument("--offer", type=int, choices=[0, 3, 5, 6], default=6)
    p.add_argument(
        "--trace-senders", action="store_true", help="record tick, return offset, AX, BX and EBP at EDD5"
    )
    p.add_argument("--common", action="store_true")
    p.add_argument("--updates", type=int, default=2100)
    p.add_argument("--fixture", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if not 60 <= args.updates <= 65000:
        p.error("updates must be in 60..65000")
    data = generate(
        args.game, args.map, args.recipient, args.offer, args.updates, args.common, args.trace_senders
    )
    if args.check:
        if data != json.loads(args.fixture.read_text()):
            raise SystemExit("C145 reference differs")
    else:
        args.fixture.write_text(json.dumps(data, separators=(",", ":")) + "\n")
    print(args.map, args.recipient, args.offer, len(data["rows"][0]["diplomacy"]))
