"""C144. Real player lab in full sounding 319F frames, using the C147 host."""

import argparse
import json
from pathlib import Path
from verify_campaign_hour import OWNERS
from verify_player_maps import DIGEST_EVERY, trace


def experiment(game, world, action, ticks):
    plan = [(10, "build", 9), (201, "build", 9), (2501, "build", 12)]
    if action != "pay":
        plan.append((3301, action, (12, 0)))
    row = trace(game, world, "village", ticks, campaign=(OWNERS[world], plan), research=True)
    row["lab_action"] = action
    if action != "pay" and row["orders"][-1][1] != action:
        raise ValueError(f"{action} not issued")
    states = [bytes.fromhex(state[2]) for state in row["research"]]
    active = [int.from_bytes(s[3:7], "little") for s in states if s and s[0] and s[7] == 16]
    if len(set(active)) < 2:
        raise ValueError("expected a running catapult study and payment")
    return row


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--map", type=int, choices=OWNERS, default=1)
    p.add_argument("--updates", type=int, default=4500)
    p.add_argument("--action", choices=["pay", "pull"], default="pay")
    p.add_argument("--fixture", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if not 3360 <= args.updates <= 65000:
        p.error("updates must be in 3360..65000")
    row = experiment(args.game, args.map, args.action, args.updates)
    result = dict(sound=True, digest_every=DIGEST_EVERY, rows=[row])
    if args.check:
        if json.loads(args.fixture.read_text()) != result:
            raise SystemExit("C144 lab reference differs")
    else:
        args.fixture.write_text(json.dumps(result, separators=(",", ":")) + "\n")
    print(args.action, row["orders"][-1], row["research"][-1][2])
