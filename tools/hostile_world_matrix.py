"""Bounded-memory progress and final matrix reports for a C160 cohort."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

from hostile_world_report import summarize
from native_run import read_log

NAME = re.compile(r"(\d+)-(\d+)-(\d+)-([01])-(\d+)-meet(-?\d+)\.log(?:\.gz)?$")
BASE = re.compile(r"(\d+)-(\d+)-(\d+)-([01])-(\d+)-meet(-?\d+)(?:\.log)?(?:\.running)?$")
BASE_FIELDS = ("map", "seed", "profile", "hostile", "seconds", "meet")
PAIR_FIELDS = ("map", "seed", "profile", "meet", "seconds")


def parse_name(name):
    match = NAME.fullmatch(name)
    if not match:
        return None
    values = [int(x) for x in match.groups()]
    return dict(zip(BASE_FIELDS, values[:3] + [bool(values[3])] + values[4:]))


def expected_rows(maps, profiles, seed, count, seconds, meets):
    return [
        dict(map=m, seed=s, profile=p, hostile=h, seconds=seconds, meet=meet)
        for m in maps
        for s in range(seed, seed + count)
        for p in profiles
        for meet in meets
        for h in (False, True)
    ]


def _identity(folder):
    manifests = sorted(p for p in folder.iterdir() if re.fullmatch(r"batch-\d+\.json", p.name))
    if not manifests:
        raise ValueError("no batch manifests")
    identities = set()
    for path in manifests:
        manifest = json.loads(path.read_text())
        values = tuple(manifest[k] for k in ("engine", "binary_sha256", "data_sha256"))
        expected = hashlib.sha256("".join(values).encode()).hexdigest()[:24]
        if folder.name != expected:
            raise ValueError("cohort folder does not match manifest fingerprints")
        identities.add(values)
    if len(identities) != 1:
        raise ValueError("mixed engine, binary, or data manifests")
    engine, binary, data = next(iter(identities))
    return dict(cohort_id=folder.name, engine=engine, binary_sha256=binary, data_sha256=data)


def _case_files(folder):
    found = defaultdict(list)
    running = defaultdict(list)
    for path in folder.iterdir():
        match = NAME.fullmatch(path.name)
        if match:
            row = parse_name(path.name)
            found[tuple(row[k] for k in BASE_FIELDS)].append(path)
        else:
            match = BASE.fullmatch(path.name)
            if match and path.suffix == ".running":
                vals = [int(x) for x in match.groups()]
                row = dict(zip(BASE_FIELDS, vals[:3] + [bool(vals[3])] + vals[4:]))
                running[tuple(row[k] for k in BASE_FIELDS)].append(path)
    return found, running


def _check_header(log, cohort):
    first = log.splitlines()[0] if log else ""
    if first != "C160-inputs " + cohort:
        raise ValueError("missing or mismatched C160 cohort header")


def _group_summaries(valid_rows, groups):
    out = []
    for keys, subset in groups:
        paired_keys = defaultdict(dict)
        for row in subset:
            key = tuple(row[k] for k in PAIR_FIELDS if k not in keys)
            paired_keys[key][row["hostile"]] = row
        paired = [
            side for pair in paired_keys.values() if set(pair) == {False, True} for side in pair.values()
        ]
        countries = sorted({c["slot"] for row in paired for c in row["countries"]})
        policy_stats = {}
        for hostile in (False, True):
            selected = [r for r in paired if r["hostile"] == hostile]
            policy_stats[str(int(hostile))] = {
                "paired_seed_count": len(selected),
                "full_budget_without_outcome": sum(r["complete"] and not r["outcome"] for r in selected),
                "outcome_count": sum(bool(r["outcome"]) for r in selected),
                "outcomes": dict(
                    (name, sum(r["outcome"] == name for r in selected))
                    for name in sorted({r["outcome"] for r in selected if r["outcome"]})
                ),
            }
        war_ranges = []
        for slot in countries:
            for hostile in (False, True):
                times = [
                    c["first_war"]
                    for r in paired
                    if r["hostile"] == hostile
                    for c in r["countries"]
                    if c["slot"] == slot and c["first_war"] is not None
                ]
                no_war = sum(
                    c["first_war"] is None
                    for r in paired
                    if r["hostile"] == hostile
                    for c in r["countries"]
                    if c["slot"] == slot
                )
                war_ranges.append(
                    dict(
                        slot=slot,
                        hostile=hostile,
                        n_war_observed=len(times),
                        min_first_war=min(times) if times else None,
                        max_first_war=max(times) if times else None,
                        n_no_war_by_end=no_war,
                    )
                )
        entry = dict(zip(keys, (subset[0][k] for k in keys)))
        entry.update(
            paired_seed_count=sum(set(pair) == {False, True} for pair in paired_keys.values()),
            paired_policy=policy_stats,
            first_war=war_ranges,
            available_closed_count=len(subset),
            unpaired_valid_count=sum(len(pair) == 1 for pair in paired_keys.values()),
        )
        out.append(entry)
    return out


def build_report(folder, maps=(1,), profiles=(0, 1, 2), seed=1, count=10, seconds=5400, meets=(-1, 120)):
    identity = _identity(folder)
    expected = expected_rows(maps, profiles, seed, count, seconds, meets)
    found, running = _case_files(folder)
    rows, invalid, active, pending = [], [], 0, 0
    for spec in expected:
        key = tuple(spec[k] for k in BASE_FIELDS)
        files = found.get(key, [])
        canonical = f"{spec['map']}-{spec['seed']}-{spec['profile']}-{int(spec['hostile'])}-{spec['seconds']}-meet{spec['meet']}.log"
        normalized_names = {path.name.removesuffix(".gz") for path in files}
        if len(normalized_names) > 1 or any(name != canonical for name in normalized_names):
            invalid.append(
                dict(
                    **spec,
                    reason="noncanonical or conflicting semantic filenames",
                    paths=[p.name for p in files],
                )
            )
            continue
        if files:
            path = next((p for p in files if p.name == canonical), files[0])
            try:
                log = read_log(path)
                _check_header(log, identity["cohort_id"])
                audited = summarize(log, require_pairs=False)
                if len(audited) != 1 or any(audited[0][k] != v for k, v in spec.items()):
                    raise ValueError("events do not match canonical filename")
                row = audited[0]
                row["raw_log_sha256"] = hashlib.sha256(log.encode()).hexdigest()
                row["canonical_path"] = path.name.removesuffix(".gz")
                row["status"] = (
                    "finding"
                    if row["findings"]
                    else "complete-budget" if row["complete"] else "early-outcome"
                )
                rows.append(row)
            except (ValueError, KeyError, TypeError, json.JSONDecodeError, OSError) as exc:
                invalid.append(dict(**spec, reason=str(exc), path=path.name))
        elif running.get(key):
            active += 1
        else:
            pending += 1
    paired_keys = defaultdict(set)
    for row in rows:
        paired_keys[tuple(row[k] for k in PAIR_FIELDS)].add(row["hostile"])
    groups = []
    for keys in (("map", "profile", "meet"),):
        buckets = defaultdict(list)
        for row in rows:
            buckets[tuple(row[k] for k in keys)].append(row)
        groups.extend((keys, bucket) for bucket in buckets.values())
    report = dict(
        identity=identity,
        requested=dict(
            maps=list(maps),
            profiles=list(profiles),
            seed=seed,
            count=count,
            seconds=seconds,
            meets=list(meets),
        ),
        counts=dict(
            expected_cases=len(expected),
            valid_closed=len(rows),
            complete_budget=sum(r["complete"] for r in rows),
            early_outcome=sum(not r["complete"] for r in rows),
            findings=sum(bool(r["findings"]) for r in rows),
            paired_units=sum(v == {False, True} for v in paired_keys.values()),
            active=active,
            pending=pending,
            native_invalid=len(invalid),
            failed_attempts=sum(1 for p in folder.glob("*.failure-*.log") if p.is_file()),
        ),
        invalid=invalid,
        cases=sorted(rows, key=lambda r: tuple(r[k] for k in BASE_FIELDS)),
        comparisons=_group_summaries(rows, groups),
    )
    return report


def markdown(report):
    c = report["counts"]
    lines = [
        "# C160 hostile world matrix",
        "",
        "| Expected | Valid closed | Complete budget | Early outcome | Findings | Paired units | Active | Pending | Native invalid |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        "| "
        + " | ".join(
            str(c[k])
            for k in (
                "expected_cases",
                "valid_closed",
                "complete_budget",
                "early_outcome",
                "findings",
                "paired_units",
                "active",
                "pending",
                "native_invalid",
            )
        )
        + " |",
        "",
        "Findings remain valid collected gameplay data. First-war ranges use paired policy units only; a missing war is censored at the observed end.",
        "",
        "| Map | Profile | Seed | Meet | Hostile | Slot | Contact | Deadline | First plan | First war | First wave size | First wave | Castle target | Castle HP loss | Outcome | Full budget |",
        "|---:|---:|---:|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|:---:|",
    ]
    for r in report["cases"]:
        for country in r["countries"]:
            vals = (
                r["map"],
                r["profile"],
                r["seed"],
                r["meet"],
                int(r["hostile"]),
                country["slot"],
                country["first_contact"],
                country["first_deadline"],
                country["first_observed_war_plan"],
                country["first_war"],
                country["first_player_wave_size"],
                country["first_player_wave"],
                country["first_castle_target"],
                r["castle_first_observed_hp_loss"],
                r["outcome"] or "—",
                r["complete"],
            )
            lines.append("| " + " | ".join(str(x) for x in vals) + " |")
    lines += [
        "",
        "## Paired spread",
        "",
        "| Map | Profile | Meet | Policy | Paired seeds | Full budget, no outcome | Outcomes | Slot | Wars observed | First war min | First war max | No war by end |",
        "|---:|---:|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for group in report["comparisons"]:
        for policy, stats in group["paired_policy"].items():
            for war in group["first_war"]:
                if int(war["hostile"]) == int(policy):
                    lines.append(
                        "| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
                            group["map"],
                            group["profile"],
                            group["meet"],
                            policy,
                            stats["paired_seed_count"],
                            stats["full_budget_without_outcome"],
                            stats["outcome_count"],
                            war["slot"],
                            war["n_war_observed"],
                            war["min_first_war"],
                            war["max_first_war"],
                            war["n_no_war_by_end"],
                        )
                    )
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--maps", default="1")
    parser.add_argument("--profiles", default="0,1,2")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--seconds", type=int, default=5400)
    parser.add_argument("--meets", default="-1,120")
    parser.add_argument("--json", type=Path, default=Path("hostile-world-matrix.json"))
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args(argv)
    try:
        values = (
            [int(x) for x in args.maps.split(",")],
            [int(x) for x in args.profiles.split(",")],
            [int(x) for x in args.meets.split(",")],
        )
        if (
            not set(values[0]) <= set(range(1, 11))
            or not set(values[1]) <= {0, 1, 2}
            or not values[2]
            or any(len(v) != len(set(v)) for v in values)
            or args.seed < 1
            or args.count < 1
            or not 1 <= args.seconds <= 5400
            or any(m < -1 or m > args.seconds for m in values[2])
        ):
            raise ValueError("invalid matrix scenario")
        report = build_report(args.folder, *values[:2], args.seed, args.count, args.seconds, values[2])
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        if args.markdown:
            args.markdown.write_text(markdown(report))
        print(json.dumps(report["counts"], ensure_ascii=False))
        return (
            1
            if args.require_complete
            and report["counts"]["valid_closed"] != report["counts"]["expected_cases"]
            else 0
        )
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"hostile-world-matrix: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
