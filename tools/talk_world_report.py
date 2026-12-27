"""C145. Join one native scenario with the matching headless comparison."""

import argparse
import json
from pathlib import Path
import re

OWNERS = {1: 0, 7: 1, 9: 2}


def summarize(row, log):
    world, owner, ticks = row["map"], row["owner"], row["updates"]
    if owner != OWNERS[world] or ticks < 1500:
        raise ValueError("unexpected player or duration")
    commands = row["orders"]
    other = commands[0][3]
    shared = any(c[1] == "shared-war" for c in commands)
    offer = commands[-1][2]
    if commands[0] != [10, "message", 3, other] or other not in (3, 4):
        raise ValueError("missing contact")
    actual = []
    for tick, raw, accepted in re.findall(r"^C147 order (\d+) (\[.*\]) accepted=(True|False)$", log, re.M):
        order = json.loads(raw)
        if accepted != "True" or int(tick) != order[0]:
            raise ValueError("wrong tick or rejected command")
        actual.append(order)
    if actual != commands:
        raise ValueError("commands do not match")
    if (
        "ERROR:" in log
        or f"C147 map={world} updates={ticks} rng={ticks} records={ticks}" not in log.splitlines()
        or not re.search(r"^C# campaign-hour: PASS \(\d+ checks\)$", log, re.M)
    ):
        raise ValueError("missing complete replay")
    changes = row["diplomacy"]
    if changes[0][0] != 1 or any(not a[0] < b[0] <= ticks for a, b in zip(changes, changes[1:])):
        raise ValueError("invalid change timeline")
    replies = {0: {1, 2}, 6: {7, 8}, 5: set(), 3: set()}[offer]
    answer = None
    expires = None
    seen = False
    for tick, parties in changes:
        if tick < commands[-1][0]:
            continue
        for speaker, listener in ((owner, other), (other, owner)):
            for _, raw in parties[speaker][2]:
                msg = bytes.fromhex(raw)
                if msg[9] != listener:
                    continue
                if msg[0] in replies and answer is None:
                    answer = (tick, msg[0])
        active = any(
            bytes.fromhex(raw)[0] == offer and bytes.fromhex(raw)[9] == other for _, raw in parties[owner][2]
        )
        if seen and not active and expires is None:
            expires = tick
        seen |= active
    if shared:
        enemy = 7 - other
        before = next(p for t, p in reversed(changes) if t <= 50)
        if not all(
            int.from_bytes(bytes.fromhex(before[a][0]), "little") & (1 << enemy) for a in (owner, other)
        ):
            raise ValueError("no common enemy")
    if expires is None and answer is None:
        raise ValueError("no observed outcome")
    if ticks - (answer[0] if answer else expires) < 1500:
        raise ValueError("insufficient follow-up")
    if not seen:
        raise ValueError("message was not queued")
    last = changes[-1][1]
    return dict(
        map=world,
        owner=owner,
        other=other,
        common=shared,
        offer=offer,
        answer=answer,
        removed=expires,
        after=ticks - (answer[0] if answer else expires),
        relations=[bytes.fromhex(last[a][1])[b] for a, b in ((owner, other), (other, owner))],
        war=bool(int.from_bytes(bytes.fromhex(last[owner][0]), "little") & (1 << other)),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    rows = []
    for prefix in ("conversation", "common"):
        for f in sorted(args.folder.glob(prefix + "-*-*-*.json")):
            log = f.with_name("play" + f.stem + ".log")
            row = json.loads(f.read_text())["rows"][0]
            if not log.exists():
                raise SystemExit(f"incomplete {f}")
            rows.append(summarize(row, log.read_text()))
    if not rows:
        raise SystemExit("no cases")
    result = json.dumps(rows, indent=1) + "\n"
    if args.output:
        args.output.write_text(result)
    else:
        print(result, end="")
