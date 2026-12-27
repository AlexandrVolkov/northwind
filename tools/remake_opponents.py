"""C148. Require a complete starting-map matrix before reporting timings."""

import argparse
from pathlib import Path
import re

HEROES = {1: ("Олег", 0), 7: ("Игорь", 1), 9: ("Эйрик", 2)}
ROW = re.compile(
    r"C148 map=(\d+) owner=(\d+) careful=(True|False) level=(\d+) elapsed=(\d+[.,]\d+) "
    r"actions=(\d+) first=(-?\d+[.,]\d+) wave=(\d+) attacker=(-?\d+) troops=(\d+) lost=(\d+) stores=.*? outcome=(.*)"
)


def matrix(log, seconds=2400):
    rows = {}
    attacks = {}
    batches = set()
    for line in log.splitlines():
        if line.startswith("C148-wave "):
            event = re.fullmatch(
                r"C148-wave map=(\d+) owner=(\d+) careful=(True|False) level=1 time=(\d+[.,]\d+) slot=(\d+) target=(-?\d+) size=(\d+)",
                line,
            )
            if not event:
                raise ValueError(line)
            world, owner, careful, when, slot, target, size = event.groups()
            key = (int(world), careful == "True")
            when = float(when.replace(",", "."))
            if (
                key in rows
                or int(owner) != HEROES.get(key[0], ("", -1))[1]
                or slot == owner
                or target == "-1"
                or not 0 < when <= seconds + 0.1
                or int(size) < 1
            ):
                raise ValueError(f"invalid wave {line}")
            batches.add((key, when))
            if target == owner:
                attacks.setdefault(key, (when, slot, size))
            continue
        if not line.startswith("C148 "):
            continue
        m = ROW.fullmatch(line)
        if not m:
            raise ValueError(line)
        world, owner, careful, level, elapsed, actions, first, wave, attacker, troops, lost, outcome = (
            m.groups()
        )
        world = int(world)
        key = (world, careful == "True")
        if world not in HEROES or int(owner) != HEROES[world][1] or level != "1" or key in rows:
            raise ValueError(f"unexpected or duplicate setup {key}")
        elapsed, first = (float(v.replace(",", ".")) for v in (elapsed, first))
        if (
            not int(actions)
            or not 0 < elapsed <= seconds + 0.1
            or (elapsed < seconds and not outcome.strip())
        ):
            raise ValueError(f"incomplete game {key}")
        if int(lost) > int(troops) or not (
            (first == -1 and wave == "0") or (0 <= first <= elapsed and int(wave) > 0)
        ):
            raise ValueError(f"inconsistent measurements {key}")
        if (first, attacker, wave) != attacks.get(key, (-1, "-1", "0")):
            raise ValueError(f"unverified target {key}")
        rows[key] = (elapsed, first, int(wave), int(troops), int(lost), outcome)
    if len(rows) != 6 or f"C# remake-opponents: PASS ({12+len(batches)} checks)" not in log.splitlines():
        raise ValueError("incomplete matrix")
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("log", type=Path)
    p.add_argument("--seconds", type=int, default=2400)
    args = p.parse_args()
    for (world, careful), (elapsed, first, wave, troops, lost, outcome) in sorted(
        matrix(args.log.read_text(), args.seconds).items()
    ):
        start = "—" if first == -1 else f"{first/60:.2f}"
        print(
            HEROES[world][0],
            world,
            "осторожный" if careful else "слабый",
            1,
            start,
            wave,
            f"{lost}/{troops}",
            f"{elapsed/60:.2f}",
            outcome or "лимит",
            sep=" | ",
        )
