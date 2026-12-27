"""C143. Run isolated seeded games with a wall-clock timeout and resumable logs."""

import argparse
import os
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


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("godot")
    p.add_argument("--maps", default="1,2,3,4,5,6,7,8,9,10")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--ticks", type=int, default=10000)
    p.add_argument("--timeout", type=int, default=600)
    p.add_argument("--resume", action="store_true")
    args = p.parse_args()
    if args.count < 1 or args.ticks < 2 or args.timeout <= 0:
        p.error("invalid count, ticks or timeout")
    version = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    folder = ROOT / "build" / "campaign-random" / version
    folder.mkdir(parents=True, exist_ok=True)
    failures = 0
    for world in map(int, args.maps.split(",")):
        if not 1 <= world <= 10:
            p.error("map must be 1..10")
        for seed in range(args.seed, args.seed + args.count):
            path = folder / f"{world}-{seed}-{args.ticks}.log"
            if args.resume and path.exists() and passed(path.read_text(), world, seed, args.ticks):
                continue
            env = dict(
                os.environ,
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
            ok = code == 0 and passed(path.read_text(), world, seed, args.ticks)
            print("PASS" if ok else "REVIEW", path, flush=True)
            failures += not ok
    return int(failures > 0)


if __name__ == "__main__":
    raise SystemExit(main())
