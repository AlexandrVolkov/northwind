"""C160: collect paired Hostile worlds, preserving gameplay findings and failed attempts."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from hostile_world_report import summarize
from native_run import data_fingerprint, publish, read_log, compress_log

ROOT = Path(__file__).resolve().parents[1]
VALID = {"COMPLETE", "OUTCOME", "FINDING"}


def audit(log, expected):
    if log.endswith("exit=124\n"):
        return "TIMEOUT", None
    try:
        rows = summarize(log, require_pairs=False)
        if len(rows) != 1 or any(rows[0][k] != v for k, v in expected.items()):
            return "INVALID", None
    except (ValueError, KeyError, TypeError):
        return "INVALID", None
    row = rows[0]
    return ("FINDING" if row["findings"] else "COMPLETE" if row["complete"] else "OUTCOME"), row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("godot")
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--maps", default="1")
    parser.add_argument("--profiles", default="0")
    parser.add_argument("--policies", default="1,0")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--seconds", type=int, default=5400)
    parser.add_argument("--meet", type=int, default=120)
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument("--max-legs", type=int, default=0)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    maps, profiles, policies = (
        [int(n) for n in value.split(",")] for value in (args.maps, args.profiles, args.policies)
    )
    if (
        not set(maps) <= set(range(1, 11))
        or not set(profiles) <= {0, 1, 2}
        or not set(policies) <= {0, 1}
        or any(len(values) != len(set(values)) for values in (maps, profiles, policies))
        or args.seed < 1
        or args.count < 1
        or not 1 <= args.seconds <= 5400
        or not -1 <= args.meet <= args.seconds
        or args.timeout < 1
        or args.max_legs < 0
    ):
        parser.error("invalid scenario or budget")
    engine = subprocess.check_output([args.godot, "--version"], text=True, timeout=30).strip()
    if not engine.startswith("4.7.2.") or "mono" not in engine:
        parser.error("Godot 4.7.2 .NET editor required")
    binary = hashlib.sha256(
        (args.project / ".godot/mono/temp/bin/Debug/Northwind.dll").read_bytes()
    ).hexdigest()
    data = data_fingerprint(args.project)
    cohort = hashlib.sha256((engine + binary + data).encode()).hexdigest()[:24]
    folder = ROOT / "build/hostile-world" / cohort
    folder.mkdir(parents=True, exist_ok=True)
    manifest = vars(args).copy() | dict(
        engine=engine,
        binary_sha256=binary,
        data_sha256=data,
        launch_checkout_revision=subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        trace_sources={
            str(path.relative_to(args.project)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in (
                args.project / "tests/RemakeHostileWorldChecks.cs",
                args.project / "tests/RemakeHostileCampaignSetup.cs",
                args.project / "tests/RemakeWorldSetup.cs",
                args.project / "tests/TestRunner.cs",
            )
            if path.exists()
        },
    )
    provenance = args.project / "input-provenance.json"
    if provenance.exists():
        manifest["frozen_project"] = json.loads(provenance.read_text())
    manifest["project"] = str(args.project)
    batch_id = time.time_ns()
    (folder / f"batch-{batch_id}.json").write_text(json.dumps(manifest, indent=2) + "\n")
    statuses, rows, started, pending = Counter(), [], 0, 0
    for world in maps:
        for seed in range(args.seed, args.seed + args.count):
            for profile in profiles:
                for policy in policies:
                    expected = dict(
                        map=world,
                        seed=seed,
                        profile=profile,
                        hostile=bool(policy),
                        meet=args.meet,
                        seconds=args.seconds,
                    )
                    path = folder / f"{world}-{seed}-{profile}-{policy}-{args.seconds}-meet{args.meet}.log"
                    status, row = (
                        audit(read_log(path), expected)
                        if args.resume and (path.exists() or path.with_name(path.name + ".gz").exists())
                        else ("MISSING", None)
                    )
                    if status in VALID:
                        statuses["RESUMED"] += 1
                        rows.append(row)
                        continue
                    if args.max_legs and started >= args.max_legs:
                        pending += 1
                        continue
                    env = os.environ.copy()
                    env.update(
                        {
                            "C160_" + k: str(v)
                            for k, v in dict(
                                MAP=world,
                                SEED=seed,
                                PROFILE=profile,
                                HOSTILE=policy,
                                SECONDS=args.seconds,
                                MEET=args.meet,
                            ).items()
                        }
                    )
                    runtime = folder / "runtime" / path.stem
                    env.update(XDG_CONFIG_HOME=str(runtime / "config"), XDG_DATA_HOME=str(runtime / "data"))
                    attempt = path.with_suffix(".running")
                    with attempt.open("w") as stream:
                        stream.write(f"C160-inputs {cohort}\n")
                        stream.flush()
                        try:
                            code = subprocess.run(
                                [
                                    args.godot,
                                    "--headless",
                                    "--path",
                                    str(args.project),
                                    "tests/TestRunner.tscn",
                                    "--",
                                    "remake-hostile-world",
                                ],
                                env=env,
                                stdout=stream,
                                stderr=subprocess.STDOUT,
                                timeout=args.timeout,
                            ).returncode
                        except subprocess.TimeoutExpired:
                            code = 124
                        stream.write(f"exit={code}\n")
                    started += 1
                    status, row = audit(attempt.read_text(), expected)
                    # Valid collection can expose a gameplay failure; retain it for the comparison.
                    publish(attempt, path, "PASS" if status in VALID else "REVIEW")
                    stored = compress_log(path) if status in VALID else path
                    # The child has exited; archive its duplicate engine log too. Never touch .running output.
                    for engine_log in runtime.glob("data/godot/app_userdata/*/logs/*.log"):
                        compress_log(engine_log)
                    statuses[status] += 1
                    if row is not None:
                        rows.append(row)
                    print(status, stored, flush=True)
    (folder / "collected.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    pairs = {}
    for row in rows:
        key = tuple(row[k] for k in ("map", "seed", "profile", "meet", "seconds"))
        pairs.setdefault(key, set()).add(row["hostile"])
    (folder / f"batch-{batch_id}.result.json").write_text(
        json.dumps(
            dict(
                rows=rows,
                statuses=statuses,
                pairs=sum(p == {False, True} for p in pairs.values()),
                pending=pending,
            ),
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    print(
        "Collections",
        dict(statuses),
        "pairs",
        sum(p == {False, True} for p in pairs.values()),
        "pending",
        pending,
    )


if __name__ == "__main__":
    main()
