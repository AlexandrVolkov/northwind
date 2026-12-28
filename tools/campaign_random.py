"""C143 and C150. Run isolated seeded games with a wall-clock timeout and resumable logs."""

import argparse
import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path
import subprocess
import time
from native_run import data_fingerprint, publish

ROOT = Path(__file__).resolve().parents[1]


def passed(log, world, seed, ticks, remake=False):
    label = "C150" if remake else "C143"
    limit = 2000 if remake else 1000
    mode = "remake-random" if remake else "campaign-random"
    start = f"{label} start map={world} seed={seed} ticks={ticks}"
    end = f"{label} end map={world} seed={seed} tick={ticks} compared={min(limit,ticks-ticks//2)} "
    return (
        log.endswith("exit=0\n")
        and start in log.splitlines()
        and any(line.startswith(end) for line in log.splitlines())
        and f"C# {mode}: PASS (" in log
    )


def classify(log, world, seed, ticks, remake=False):
    label = "C150" if remake else "C143"
    limit = 2000 if remake else 1000
    mode = "remake-random" if remake else "campaign-random"
    if passed(log, world, seed, ticks, remake):
        return "PASS"
    if log.endswith("exit=124\n"):
        return "TIMEOUT"
    # A normal campaign result may stop the clock before the requested budget.
    end = re.search(
        rf"^{label} end map={world} seed={seed} tick=(\d+) compared=(\d+) outcome=(.+?) orders=", log, re.M
    )
    horizon = min(limit, ticks - ticks // 2)
    if (
        end
        and end[3].strip()
        and int(end[1]) < ticks
        and f"{label} start map={world} seed={seed} ticks={ticks}" in log.splitlines()
        and int(end[2]) == max(0, int(end[1]) - ticks // 2) < horizon
        and f"{label} incomplete continuation {end[2]}/{horizon}" in log
        and log.endswith("exit=1\n")
    ):
        return "SHORT"
    if (
        end
        and end[3].strip()
        and int(end[1]) < ticks
        and int(end[2]) == min(limit, ticks - ticks // 2)
        and f"{label} start map={world} seed={seed} ticks={ticks}" in log.splitlines()
        and f"C# {mode}: PASS (" in log
        and log.endswith("exit=0\n")
    ):
        return "EARLY"
    return "REVIEW"


def orders(log, remake=False):
    label = "C150" if remake else "C143"
    for line in log.splitlines():
        if line.startswith(f"{label} end ") and " orders=" in line:
            for entry in line.split(" orders=", 1)[1].split(";"):
                fields = entry.partition(":")[2].split()
                if fields:
                    result = (
                        "issued"
                        if fields[0] in ("answer", "empty", "wait", "autogrades")
                        else "rejected" if fields[-1] in ("False", "0") else "accepted"
                    )
                    yield fields[0] + "/" + result


def audit(log, world, seed, ticks, remake=False):
    label = "C150" if remake else "C143"
    limit = 2000 if remake else 1000
    status = classify(log, world, seed, ticks, remake)
    if status in ("PASS", "EARLY") and any(mark in log for mark in ("ERROR:", "CHECK FAILED:")):
        return "REVIEW", Counter()
    if status in ("TIMEOUT", "REVIEW"):
        return status, Counter()
    starts = [line for line in log.splitlines() if line.startswith(f"{label} start ")]
    ends = [line for line in log.splitlines() if line.startswith(f"{label} end ")]
    if len(starts) != 1 or len(ends) != 1:
        return "REVIEW", Counter()
    row = re.fullmatch(
        rf"{label} end map=\d+ seed=-?\d+ tick=(\d+) compared=\d+ outcome=(.*?) orders=(.*)", ends[0]
    )
    if not row or not 0 < int(row[1]) <= ticks:
        return "REVIEW", Counter()
    if remake:
        replays = [line for line in log.splitlines() if line.startswith("C150 replay ")]
        if len(replays) != 1 or not re.fullmatch(
            rf"C150 replay map={world} seed={seed} ticks={row[1]} events=[1-9]\d*", replays[0]
        ):
            return "REVIEW", Counter()
    entries = row[3].split(";")
    expected = range(0, int(row[1]), 25)
    if len(entries) != len(expected) or any(
        not entry.startswith(f"{tick}:") or not entry.partition(":")[2].strip()
        for tick, entry in zip(expected, entries)
    ):
        return "REVIEW", Counter()
    progress = [line for line in log.splitlines() if line.startswith(f"{label} progress ")]
    trace = [
        line.removeprefix(f"{label} order tick=").replace(" ", ":", 1)
        for line in log.splitlines()
        if line.startswith(f"{label} order tick=")
    ]
    if progress or trace:
        if entries != trace or not progress:
            return "REVIEW", Counter()
        previous = -1
        for line in progress:
            point = re.fullmatch(
                rf"{label} progress map={world} seed={seed} completed=(\d+) compared=(\d+)", line
            )
            if not point:
                return "REVIEW", Counter()
            completed, compared = map(int, point.groups())
            if not previous < completed < int(row[1]) or (previous == -1 and completed != 0):
                return "REVIEW", Counter()
            if compared != min(limit, max(0, completed - ticks // 2)):
                return "REVIEW", Counter()
            previous = completed
    return status, Counter(orders(log, remake))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("godot")
    p.add_argument(
        "--project", type=Path, default=ROOT, help="compiled Godot project, including an isolated build"
    )
    p.add_argument("--maps", default="1,2,3,4,5,6,7,8,9,10")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--count", type=int)
    p.add_argument("--ticks", type=int)
    p.add_argument("--trace", type=int, default=100, help="progress interval, 0 disables tracing")
    p.add_argument("--timeout", type=int, default=600)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--delivery", action="store_true", help="wait for the first miner to deliver ore on map 1")
    p.add_argument("--prepare", action="store_true", help="ordinary economy opening for C150")
    p.add_argument("--remake", action="store_true", help="C150, 10 seeds, 20000 updates")
    args = p.parse_args()
    mode = "remake-random" if args.remake else "campaign-random"
    label = "C150" if args.remake else "C143"
    if args.count is None:
        args.count = 10 if args.remake else 20
    if args.ticks is None:
        args.ticks = 20000 if args.remake else 10000
    if args.prepare and not args.remake:
        p.error("--prepare requires --remake")
    if args.remake and args.delivery:
        p.error("--delivery is only for C143")
    if args.delivery and args.maps != "1":
        p.error("--delivery requires --maps 1")
    if args.trace < 0 or args.count < 1 or args.ticks < 2 or args.timeout <= 0:
        p.error("invalid trace, count, ticks or timeout")
    version = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    binary = args.project / ".godot/mono/temp/bin/Debug/Northwind.dll"
    dll_hash = hashlib.sha256(binary.read_bytes()).hexdigest()
    data_hash = data_fingerprint(args.project)
    engine = subprocess.check_output([args.godot, "--version"], text=True, timeout=30).strip()
    if not engine.startswith("4.7.2.") or "mono" not in engine:
        p.error("Godot 4.7.2 .NET is required")
    identity = hashlib.sha256(
        json.dumps([dll_hash, data_hash, engine, os.getenv("RANDOM_LEVEL")]).encode()
    ).hexdigest()
    folder = ROOT / "build" / mode / identity[:24]
    if args.delivery:
        folder = folder / "delivery"
    if args.prepare:
        folder = folder / "prepared"
    folder.mkdir(parents=True, exist_ok=True)
    manifest = dict(
        revision=version, dll=dll_hash, data=data_hash, engine=engine, identity=identity, options=vars(args)
    )
    (folder / f"batch-{time.time_ns()}.json").write_text(json.dumps(manifest, indent=2, default=str) + "\n")

    def unchanged():
        return (
            hashlib.sha256(binary.read_bytes()).hexdigest() == dll_hash
            and data_fingerprint(args.project) == data_hash
        )

    results, commands = Counter(), Counter()
    for world in map(int, args.maps.split(",")):
        if not 1 <= world <= 10:
            p.error("map must be 1..10")
        for seed in range(args.seed, args.seed + args.count):
            path = folder / f"{world}-{seed}-{args.ticks}.log"
            if (
                args.resume
                and path.exists()
                and f"{label} identity {identity}\n" in path.read_text()
                and audit(path.read_text(errors="replace"), world, seed, args.ticks, args.remake)[0] == "PASS"
            ):
                results["PASS"] += 1
                commands.update(orders(path.read_text(errors="replace"), args.remake))
                continue
            env = dict(
                os.environ,
                RANDOM_TRACE=str(args.trace),
                RANDOM_PREPARE="1" if args.prepare else "0",
                RANDOM_DELIVERY="1" if args.delivery else "0",
                RANDOM_MAP=str(world),
                RANDOM_SEED=str(seed),
                RANDOM_COUNT="1",
                RANDOM_TICKS=str(args.ticks),
            )
            if not unchanged():
                raise RuntimeError("The compiled project or game data changed during the batch")
            attempt = path.with_suffix(".running")
            with attempt.open("w") as stream:
                print(f"{label} identity {identity}", file=stream, flush=True)
                try:
                    code = subprocess.run(
                        [
                            args.godot,
                            "--headless",
                            "--path",
                            str(args.project.resolve()),
                            "tests/TestRunner.tscn",
                            "--",
                            mode,
                        ],
                        env=env,
                        timeout=args.timeout,
                        stdout=stream,
                        stderr=subprocess.STDOUT,
                    ).returncode
                except subprocess.TimeoutExpired:
                    code = 124
                print(f"exit={code}", file=stream)
            if not unchanged():
                raise RuntimeError("The compiled project or game data changed during a game")
            log = attempt.read_text(errors="replace")
            status, calls = audit(log, world, seed, args.ticks, args.remake)
            publish(attempt, path, status)
            results[status] += 1
            commands.update(calls)
            print(status, path, flush=True)
            if status in ("TIMEOUT", "REVIEW"):
                for prefix in (f"{label} progress ", f"{label} order "):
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
