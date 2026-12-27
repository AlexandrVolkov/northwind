"""C143. Run isolated seeded games with a wall-clock timeout and resumable logs."""

import argparse
import os
import re
from collections import Counter
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def passed(log, world, seed, ticks):
    start = f"C143 start map={world} seed={seed} ticks={ticks}"
    end = f"C143 end map={world} seed={seed} tick={ticks} compared={min(1000,ticks-ticks//2)} "
    return (
        log.endswith("exit=0\n")
        and start in log.splitlines()
        and any(line.startswith(end) for line in log.splitlines())
        and "C# campaign-random: PASS (" in log
    )


def classify(log, world, seed, ticks):
    if passed(log, world, seed, ticks):
        return "PASS"
    if log.endswith("exit=124\n"):
        return "TIMEOUT"
    # A normal campaign result may stop the clock before the requested budget.
    end = re.search(
        rf"^C143 end map={world} seed={seed} tick=(\d+) compared=(\d+) outcome=(.+?) orders=", log, re.M
    )
    horizon = min(1000, ticks - ticks // 2)
    if (
        end
        and end[3].strip()
        and int(end[1]) < ticks
        and f"C143 start map={world} seed={seed} ticks={ticks}" in log.splitlines()
        and int(end[2]) == max(0, int(end[1]) - ticks // 2) < horizon
        and f"C143 incomplete continuation {end[2]}/{horizon}" in log
        and log.endswith("exit=1\n")
    ):
        return "SHORT"
    if (
        end
        and end[3].strip()
        and int(end[1]) < ticks
        and int(end[2]) == min(1000, ticks - ticks // 2)
        and f"C143 start map={world} seed={seed} ticks={ticks}" in log.splitlines()
        and "C# campaign-random: PASS (" in log
        and log.endswith("exit=0\n")
    ):
        return "EARLY"
    return "REVIEW"


def orders(log):
    for line in log.splitlines():
        if line.startswith("C143 end ") and " orders=" in line:
            for entry in line.split(" orders=", 1)[1].split(";"):
                fields = entry.partition(":")[2].split()
                if fields:
                    result = (
                        "issued"
                        if fields[0] in ("answer", "empty", "wait")
                        else "rejected" if fields[-1] in ("False", "0") else "accepted"
                    )
                    yield fields[0] + "/" + result


def audit(log, world, seed, ticks):
    status = classify(log, world, seed, ticks)
    if status in ("TIMEOUT", "REVIEW"):
        return status, Counter()
    starts = [line for line in log.splitlines() if line.startswith("C143 start ")]
    ends = [line for line in log.splitlines() if line.startswith("C143 end ")]
    if len(starts) != 1 or len(ends) != 1:
        return "REVIEW", Counter()
    row = re.fullmatch(
        r"C143 end map=\d+ seed=-?\d+ tick=(\d+) compared=\d+ outcome=(.*?) orders=(.*)", ends[0]
    )
    if not row or not 0 < int(row[1]) <= ticks:
        return "REVIEW", Counter()
    entries = row[3].split(";")
    expected = range(0, int(row[1]), 25)
    if len(entries) != len(expected) or any(
        not entry.startswith(f"{tick}:") or not entry.partition(":")[2].strip()
        for tick, entry in zip(expected, entries)
    ):
        return "REVIEW", Counter()
    progress = [line for line in log.splitlines() if line.startswith("C143 progress ")]
    trace = [
        line.removeprefix("C143 order tick=").replace(" ", ":", 1)
        for line in log.splitlines()
        if line.startswith("C143 order tick=")
    ]
    if progress or trace:
        if entries != trace or not progress:
            return "REVIEW", Counter()
        previous = -1
        for line in progress:
            point = re.fullmatch(
                rf"C143 progress map={world} seed={seed} completed=(\d+) compared=(\d+)", line
            )
            if not point:
                return "REVIEW", Counter()
            completed, compared = map(int, point.groups())
            if not previous < completed < int(row[1]) or (previous == -1 and completed != 0):
                return "REVIEW", Counter()
            if compared != min(1000, max(0, completed - ticks // 2)):
                return "REVIEW", Counter()
            previous = completed
    return status, Counter(orders(log))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("godot")
    p.add_argument("--maps", default="1,2,3,4,5,6,7,8,9,10")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--ticks", type=int, default=10000)
    p.add_argument("--trace", type=int, default=100, help="progress interval, 0 disables tracing")
    p.add_argument("--timeout", type=int, default=600)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--delivery", action="store_true", help="wait for the first miner to deliver ore on map 1")
    args = p.parse_args()
    if args.delivery and args.maps != "1":
        p.error("--delivery requires --maps 1")
    if args.trace < 0 or args.count < 1 or args.ticks < 2 or args.timeout <= 0:
        p.error("invalid trace, count, ticks or timeout")
    version = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    folder = ROOT / "build" / "campaign-random" / version
    if args.delivery:
        folder = folder / "delivery"
    folder.mkdir(parents=True, exist_ok=True)
    results, commands = Counter(), Counter()
    for world in map(int, args.maps.split(",")):
        if not 1 <= world <= 10:
            p.error("map must be 1..10")
        for seed in range(args.seed, args.seed + args.count):
            path = folder / f"{world}-{seed}-{args.ticks}.log"
            if (
                args.resume
                and path.exists()
                and audit(path.read_text(errors="replace"), world, seed, args.ticks)[0] == "PASS"
            ):
                results["PASS"] += 1
                commands.update(orders(path.read_text(errors="replace")))
                continue
            env = dict(
                os.environ,
                RANDOM_TRACE=str(args.trace),
                RANDOM_DELIVERY="1" if args.delivery else "0",
                RANDOM_MAP=str(world),
                RANDOM_SEED=str(seed),
                RANDOM_COUNT="1",
                RANDOM_TICKS=str(args.ticks),
            )
            with path.open("w") as stream:
                try:
                    code = subprocess.run(
                        [
                            args.godot,
                            "--headless",
                            "--path",
                            str(ROOT),
                            "tests/TestRunner.tscn",
                            "--",
                            "campaign-random",
                        ],
                        env=env,
                        timeout=args.timeout,
                        stdout=stream,
                        stderr=subprocess.STDOUT,
                    ).returncode
                except subprocess.TimeoutExpired:
                    code = 124
                print(f"exit={code}", file=stream)
            log = path.read_text(errors="replace")
            status, calls = audit(log, world, seed, args.ticks)
            results[status] += 1
            commands.update(calls)
            print(status, path, flush=True)
            if status in ("TIMEOUT", "REVIEW"):
                for prefix in ("C143 progress ", "C143 order "):
                    last = next(
                        (line for line in reversed(log.splitlines()) if line.startswith(prefix)), None
                    )
                    if last:
                        print(last, flush=True)
    print("Games", dict(results))
    print("Orders", dict(sorted(commands.items())))
    return int(any(status != "PASS" for status in results))


if __name__ == "__main__":
    raise SystemExit(main())
