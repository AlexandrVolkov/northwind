"""C155. Run each policy independently and resume from completed legs."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from peace_world_report import summarize

ROOT = Path(__file__).resolve().parents[1]


def audit_leg(log, world, seed, profile, calm, seconds, meet):
    if not log.endswith("exit=0\n"):
        return "TIMEOUT" if log.endswith("exit=124\n") else "REVIEW"
    try:
        rows = summarize(log, require_pairs=False)
    except ValueError:
        return "REVIEW"
    expected = dict(map=world, seed=seed, profile=profile, calm=calm, seconds=seconds, meet=meet)
    if len(rows) != 1 or any(rows[0][key] != value for key, value in expected.items()):
        return "REVIEW"
    return "PASS" if rows[0]["complete"] else "EARLY"


def data_fingerprint(project):
    digest = hashlib.sha256()
    paths = sorted((project / "data").rglob("*.json")) + sorted((project / "assets/imported").rglob("*.json"))
    for path in paths:
        digest.update(path.relative_to(project).as_posix().encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def publish(attempt, path, status):
    if status in ("PASS", "EARLY"):
        attempt.replace(path)
    else:
        attempt.replace(path.with_name(path.stem + f".failure-{time.time_ns()}.log"))


def run_leg(command, env, path, timeout, identity):
    attempt = path.with_suffix(".running")
    with attempt.open("w", encoding="utf-8") as stream:
        print(f"C155 identity {identity}", file=stream, flush=True)
        try:
            code = subprocess.run(
                command, env=env, stdout=stream, stderr=subprocess.STDOUT, timeout=timeout
            ).returncode
        except subprocess.TimeoutExpired:
            code = 124
        print(f"exit={code}", file=stream)
    return attempt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("godot")
    parser.add_argument("--project", type=Path, default=ROOT)
    parser.add_argument("--maps", default="1")
    parser.add_argument("--profiles", default="0,1,2")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--seconds", type=int, default=5400)
    parser.add_argument(
        "--meet", type=int, default=-1, help="scripted contact time, -1 keeps natural encounters"
    )
    parser.add_argument("--timeout", type=int, default=1200, help="wall seconds for each individual policy")
    parser.add_argument("--max-legs", type=int, default=0, help="new processes in this batch, 0 means all")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--jobs", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    maps, profiles = [int(x) for x in args.maps.split(",")], [int(x) for x in args.profiles.split(",")]
    if (
        any(not 1 <= x <= 10 for x in maps)
        or any(not 0 <= x <= 2 for x in profiles)
        or len(set(maps)) != len(maps)
        or len(set(profiles)) != len(profiles)
        or args.seed < 1
        or args.count < 1
        or not 1 <= args.seconds <= 5400
        or not -1 <= args.meet <= args.seconds
        or args.timeout < 1
        or args.max_legs < 0
    ):
        parser.error("invalid scenario or budget")
    binary = args.project / ".godot/mono/temp/bin/Debug/Northwind.dll"
    identity = hashlib.sha256(binary.read_bytes()).hexdigest()
    version = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    data_hash = data_fingerprint(args.project)
    engine = subprocess.check_output([args.godot, "--version"], text=True, timeout=30).strip()
    if not engine.startswith("4.7.2.") or "mono" not in engine:
        parser.error("Godot 4.7.2 .NET editor required")
    cohort = hashlib.sha256((identity + data_hash + engine).encode()).hexdigest()
    folder = ROOT / "build/peace-world" / cohort[:24]
    folder.mkdir(parents=True, exist_ok=True)
    manifest = dict(
        engine=engine,
        data_sha256=data_hash,
        commit=version,
        binary_sha256=identity,
        maps=maps,
        profiles=profiles,
        seed=args.seed,
        count=args.count,
        seconds=args.seconds,
        meet=args.meet,
        timeout=args.timeout,
    )
    (folder / f"batch-{version[:12]}-{time.time_ns()}.json").write_text(json.dumps(manifest, indent=2) + "\n")
    results, pairs, cases, pair_files = Counter(), [], [], []
    pending = 0
    for world in maps:
        for seed in range(args.seed, args.seed + args.count):
            for profile in profiles:
                files = []
                for calm in (False, True):
                    path = folder / f"{world}-{seed}-{profile}-{int(calm)}-{args.seconds}-meet{args.meet}.log"
                    files.append(path)
                    config = (world, seed, profile, calm, args.seconds, args.meet)
                    if (
                        args.resume
                        and path.exists()
                        and audit_leg(path.read_text(), *config) in ("PASS", "EARLY")
                    ):
                        results["RESUMED"] += 1
                        continue
                    if args.max_legs and len(cases) >= args.max_legs:
                        pending += 1
                        continue
                    cases.append((path, config))
                pair_files.append(files)

    def execute(case):
        path, config = case
        world, seed, profile, calm, seconds, meet = config
        env = dict(
            os.environ,
            C155_MAP=str(world),
            C155_SEED=str(seed),
            C155_COUNT="1",
            C155_PROFILE=str(profile),
            C155_CALM=str(int(calm)),
            C155_SECONDS=str(seconds),
            C155_MEET=str(meet),
            XDG_DATA_HOME=str(folder / "runtime" / path.stem),
        )
        command = [
            args.godot,
            "--headless",
            "--path",
            str(args.project.resolve()),
            "tests/TestRunner.tscn",
            "--",
            "remake-peace-world",
        ]

        def unchanged():
            return (
                hashlib.sha256(binary.read_bytes()).hexdigest() == identity
                and data_fingerprint(args.project) == data_hash
            )

        if not unchanged():
            raise RuntimeError("The compiled project or game data changed during the batch")
        attempt = run_leg(command, env, path, args.timeout, cohort)
        if not unchanged():
            raise RuntimeError("The compiled project or game data changed during a leg")
        status = audit_leg(attempt.read_text(), *config)
        publish(attempt, path, status)
        return status, path

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for future in as_completed([pool.submit(execute, case) for case in cases]):
            status, path = future.result()
            results[status] += 1
            print(status, path, flush=True)
    for files in pair_files:
        if all(f.exists() for f in files):
            try:
                rows = summarize("\n".join(f.read_text() for f in files))
                pairs.extend(rows)
            except ValueError:
                results["PAIR_REVIEW"] += 1
    (folder / "pairs.json").write_text(json.dumps(pairs, indent=2, ensure_ascii=False) + "\n")
    print("Legs", dict(results), "pairs", len(pairs) // 2, "pending", pending, flush=True)
    return 1 if any(results[x] for x in ("TIMEOUT", "REVIEW", "PAIR_REVIEW")) else 2 if pending else 0


if __name__ == "__main__":
    raise SystemExit(main())
