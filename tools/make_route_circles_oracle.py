#!/usr/bin/env python3
"""Whole walks on the grids of the real maps by the original search: 73F5 is run in Unicorn, the unit is put at the end of the partial route and 73F5 is run again, until it arrives, gets no step or comes back to a cell it has
already searched from (then it goes round for ever: the search depends on nothing but the grid, the cell and the goal). docs/route-circles.md.

The grids are those of the port (the cells the leader can stand on, units do not count as walls): ROUTE_CIRCLES_GRIDS=file ... -- route-circles writes them, --grids file takes them into the fixture. tests/RouteCircleChecks.cs builds them
again and repeats every walk."""
import argparse
import json
import random
from multiprocessing import Pool
from pathlib import Path

from analyze_executable import INNER_MZ, analyze, read_le_objects
from verify_route_search import DELTAS, SearchOracle

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "route-circles.json"
SIDE = 128
# The leader of the walk of Олег (docs/campaign-finish.md): the pocket between the ridges of the map 8.
NAMED = {8: [((1, 52), (127, 73))]}


def oracle(game: Path) -> SearchOracle:
    report, code = analyze(game)
    cpu = SearchOracle(code, report["fs_assignments"])
    _, objects = read_le_objects((game / "NORWIND.EXE").read_bytes(), INNER_MZ)
    cpu.cpu.mem_write(0x19c7, objects[1]["payload"][0x19c7:0x19e0])
    return cpu


def walk(cpu: SearchOracle, blocked: str, start, goal) -> dict:
    at, seen, legs = tuple(start), set(), []
    while True:
        if at == tuple(goal):
            return {"start": list(start), "goal": list(goal), "how": "arrive", "legs": legs}
        if at in seen:
            return {"start": list(start), "goal": list(goal), "how": "circle", "legs": legs}
        seen.add(at)
        _, route, found = cpu.search({"name": f"{at}-{goal}", "size": [SIDE, SIDE], "footprint": [1, 1], "start": at, "target": goal, "blocked": blocked})
        route = route if found else b""
        legs.append([at[0], at[1], "".join(str(d & 7) for d in route)])
        if not route:
            return {"start": list(start), "goal": list(goal), "how": "stop", "legs": legs}
        for d in route:
            at = (at[0] + DELTAS[d & 7][0], at[1] + DELTAS[d & 7][1])


def cells(bits: str) -> str:
    return "".join("01" if b == "1" else "00" for b in f"{int(bits, 16):0{SIDE * SIDE}b}")


def joined(blocked: str) -> list[int]:
    comp, count = [0] * (SIDE * SIDE), 0
    for first in range(SIDE * SIDE):
        if comp[first] or blocked[2 * first + 1] == "1":
            continue
        count += 1
        comp[first] = count
        stack = [first]
        while stack:
            c = stack.pop()
            for dx, dy in DELTAS:
                x, y = c % SIDE + dx, c // SIDE + dy
                n = y * SIDE + x
                if 0 <= x < SIDE and 0 <= y < SIDE and not comp[n] and blocked[2 * n + 1] == "0":
                    comp[n] = count
                    stack.append(n)
    return comp


def survey(job: tuple) -> dict:
    """Random orders between two cells a way joins: what the original makes of them."""
    game, number, bits, pairs, keep = job
    cpu = oracle(game)
    blocked = cells(bits)
    comp, rnd = joined(blocked), random.Random(number)
    counts, kept = {"arrive": 0, "stop": 0, "circle": 0}, []
    while sum(counts.values()) < pairs:
        a, g = rnd.randrange(SIDE * SIDE), rnd.randrange(SIDE * SIDE)
        if a == g or not comp[a] or comp[a] != comp[g]:
            continue
        result = walk(cpu, blocked, (a % SIDE, a // SIDE), (g % SIDE, g // SIDE))
        counts[result["how"]] += 1
        if sum(1 for k in kept if k["how"] == result["how"]) < keep:
            kept.append(result)
    return {"map": number, "blocked": bits, "counts": counts, "cases": [walk(cpu, blocked, *n) for n in NAMED.get(number, [])] + kept}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--grids", type=Path, help="the grids the mode route-circles has written; without it those of the fixture")
    parser.add_argument("--pairs", type=int, default=200)
    parser.add_argument("--keep", type=int, default=6)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        cpu = oracle(args.game)
        for entry in json.loads(FIXTURE.read_text(encoding="utf-8"))["maps"]:
            blocked = cells(entry["blocked"])
            for case in entry["cases"]:
                if walk(cpu, blocked, case["start"], tuple(case["goal"])) != case:
                    print("DIFFERS", entry["map"], case["start"], case["goal"])
                    return 1
        print("OK")
        return 0
    grids = json.loads((args.grids or FIXTURE).read_text(encoding="utf-8"))["maps"]
    with Pool(4) as pool:
        maps = pool.map(survey, [(args.game, g["map"], g["blocked"], args.pairs, args.keep) for g in grids], 1)
    FIXTURE.write_text(json.dumps({"source": "LE:1 73F5 in Unicorn", "pairs": args.pairs, "maps": maps}, separators=(",", ":")) + "\n", encoding="utf-8")
    for m in maps:
        print(m["map"], m["counts"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
