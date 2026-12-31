"""C160: audit collected world traces separately from their gameplay findings."""

import argparse
import json
import math
from pathlib import Path

from peace_world_report import DOCUMENTED_RATES
from native_run import read_log

FIELDS = ("map", "seed", "profile", "hostile", "meet", "seconds")


def sampled_gates(events, slot, deadline):
    """Describe observations, never infer a Decide cause or interpolate missing ticks."""
    samples = [e for e in events if e["kind"] == "decision-state" and e["data"]["slot"] == slot]
    if not samples:
        return None  # Legacy traces did not observe these fields.
    after = [e for e in samples if deadline is not None and e["time"] >= deadline]

    def first(predicate):
        return next((dict(time=e["time"], data=e["data"]) for e in samples if predicate(e["data"])), None)

    return dict(
        observation="post-update samples, not exact Decide branch or transition times",
        count=len(samples),
        after_first_deadline_count=len(after),
        first_known_home=first(lambda d: d["knows_home"]),
        first_demand=first(lambda d: d["demand"] is not None),
        first_expired_demand=first(lambda d: d["demand"] is not None and d["demand"]["left"] <= 0),
        after_first_deadline_unknown_home=sum(not e["data"]["knows_home"] for e in after),
        last=dict(time=samples[-1]["time"], data=samples[-1]["data"]),
    )


def observed_leader(events):
    """Track the sampled Hero getter without assuming stable identity or rebirth."""
    samples = [e for e in events if e["kind"] == "player"]
    if not samples:
        return None
    changes = [dict(before=a, after=b) for a, b in zip(samples, samples[1:])
               if a["data"]["id"] != b["data"]["id"]]
    return dict(first=samples[0], last=samples[-1], identity_changes=changes,
                zero_health_samples=[e for e in samples if e["data"]["health"] == 0],
                scope="sampled Hero getter, not proof of original leader survival or exact death/replacement cause")


def summarize(log, require_pairs=True):
    if not log.endswith("exit=0\n") or "C# remake-hostile-world: PASS (" not in log:
        raise ValueError("native collection did not finish cleanly")
    if any(line.startswith("exit=") and line != "exit=0" for line in log.splitlines()):
        raise ValueError("failed process inside combined collection")
    if any(line.startswith("ERROR:") for line in log.splitlines()):
        raise ValueError("engine error in collection")
    cases = {}
    for line in log.splitlines():
        if not line.startswith("C160 "):
            continue
        event = json.loads(line[5:])
        key = tuple(event[k] for k in FIELDS)
        if not isinstance(event["hostile"], bool):
            raise ValueError("invalid policy tag")
        cases.setdefault(key, []).append(event)
    if not cases:
        raise ValueError("no C160 events")
    rows = []
    for key, events in cases.items():
        starts = [e for e in events if e["kind"] == "start"]
        ends = [e for e in events if e["kind"] == "end"]
        if len(starts) != 1 or len(ends) != 1 or events[0] != starts[0] or events[-1] != ends[0]:
            raise ValueError("missing or duplicate collection boundaries")
        initial, end = starts[0], ends[0]
        start = initial["data"]
        began_tick, began_time = initial["tick"], initial["time"]
        rate = start["rate"]
        if rate not in DOCUMENTED_RATES:
            raise ValueError("undocumented world rate")
        if start.get("top_ai") is not True or start.get("long_peace") is not True:
            raise ValueError("missing full policy")
        if start["peace"] != 60 * (32 - 2 * max(1, start["map_level"])):
            raise ValueError("wrong peace period")
        route = start.get("route")
        if route is not None:
            if (
                not isinstance(route, list)
                or not route
                or route[0] != (key[0] if key[0] in (7, 9) else 1)
                or route[-1] != key[0]
                or any(type(m) is not int or not 1 <= m <= 10 for m in route)
                or start["map_level"] != min(10, len(route))
                or start.get("arrival_steps") != (5 if len(route) > 1 else 0)
                or (len(route) > 1 and not isinstance(start.get("arrival_clock"), dict))
            ):
                raise ValueError("invalid campaign arrival provenance")
        elif key[0] not in (1, 7, 9):
            raise ValueError("intermediate map without campaign arrival provenance")
        total, tick = end["data"]["total"], end["data"]["ticks"]
        if total != math.ceil(key[-1] * rate) or not 0 < tick <= total:
            raise ValueError("wrong update budget")
        if tick < total and not end["data"]["outcome"]:
            raise ValueError("short collection without outcome")
        if (
            end["tick"] != began_tick + tick
            or abs(end["time"] - began_time - tick / rate) > 0.1
            or began_tick < 0
            or began_time < 0
            or not math.isfinite(began_time)
        ):
            raise ValueError("wrong final clock")
        previous = (-1, -1.0)
        for event in events:
            at = (event["tick"], event["time"])
            if not math.isfinite(at[1]) or at[0] < previous[0] or at[1] < previous[1]:
                raise ValueError("nonmonotonic event")
            if (
                not began_tick <= at[0] <= end["tick"]
                or abs(at[1] - began_time - (at[0] - began_tick) / rate) > 1 / rate + 0.000001
            ):
                raise ValueError("wrong event clock")
            previous = at
        owner = {7: 1, 9: 2}.get(key[0], 0)
        findings = []
        castles = [e for e in events if e["kind"] == "castle"]
        ready_castles = [e for e in events if e["kind"] == "castle-ready"]
        if (
            key[2] != 0
            and route
            and len(route) > 1
            and tick == total
            and end["time"] - began_time >= 60
            and not ready_castles
        ):
            findings.append({"kind": "developing-player-without-ready-castle"})
        for event in events:
            data = event["data"]
            if event["kind"] == "attempt" and data["sender"] != owner and data["other"] == owner:
                if (
                    not data["held"]
                    and not data["at_war"]
                    and (data["since"] == 0 or event["time"] - data["since"] < start["peace"])
                ):
                    findings.append(
                        {"kind": "premature-allowed-attempt", "time": event["time"], "slot": data["sender"]}
                    )
        countries = []
        for slot in start["slots"]:
            relation = [e for e in events if e["kind"] == "relation" and e["data"]["slot"] == slot]
            plans = [
                e
                for e in events
                if e["kind"] == "plan" and e["data"]["slot"] == slot and e["data"]["target"] == owner
            ]
            wars = [e for e in relation if e["data"]["relation"] == 2]
            deadlines = [e["data"]["deadline"] for e in relation if e["data"]["since"] > 0]
            last_deadline, previous_relation = None, None
            for event in relation:
                data = event["data"]
                if data["relation"] == 2 and previous_relation not in (None, 2):
                    if last_deadline is None or event["time"] < last_deadline:
                        findings.append(
                            {
                                "kind": "war-before-observed-deadline",
                                "slot": slot,
                                "time": event["time"],
                                "deadline": last_deadline,
                            }
                        )
                if data["since"] > 0:
                    last_deadline = data["deadline"]
                previous_relation = data["relation"]

            def first_plan(list_offset, mode):
                return next(
                    (
                        e["time"]
                        for e in plans
                        if e["data"]["list"] == list_offset and e["data"]["mode"] == mode
                    ),
                    None,
                )

            groups = [
                e for e in events if e["kind"] in ("squad", "wave", "hunt") and e["data"]["slot"] == slot
            ]
            samples = [e for e in events if e["kind"] == "sample" and e["data"]["slot"] == slot]
            player_waves = [
                e
                for e in groups
                if e["kind"] == "wave" and e["data"]["fresh"] > 0 and e["data"]["goal_owner"] == owner
            ]
            if key[3] and not wars and deadlines and end["time"] >= deadlines[-1]:
                findings.append({"kind": "war-not-observed-by-end", "slot": slot})
            if (
                key[3]
                and tick == total
                and end["time"] - began_time >= start["peace"]
                and relation
                and all(e["data"]["relation"] == 0 and e["data"]["since"] == 0 for e in relation)
            ):
                # A factual missing prerequisite, not proof that the war rule is wrong.
                findings.append({"kind": "peace-clock-not-started", "slot": slot})
            countries.append(
                dict(
                    slot=slot,
                    first_contact=next((e["time"] for e in relation if e["data"]["relation"] != 0), None),
                    first_deadline=deadlines[0] if deadlines else None,
                    sampled_gates=sampled_gates(events, slot, deadlines[0] if deadlines else None),
                    first_observed_war_plan=first_plan(0x697, 1),
                    first_observed_military7=first_plan(0x1AB, 7),
                    first_war=wars[0]["time"] if wars else None,
                    war_at_first_observation=bool(relation and relation[0]["data"]["relation"] == 2),
                    first_relation_tick=relation[0]["tick"] if relation else None,
                    first_castle_target=next(
                        (e["time"] for e in groups if e["data"]["targeting_castle"] > 0), None
                    ),
                    nearest_castle_distance_squared=min(
                        (
                            e["data"]["castle_distance_squared"]
                            for e in groups
                            if e["data"]["castle_distance_squared"] >= 0
                        ),
                        default=None,
                    ),
                    wave_observations=sum(e["kind"] == "wave" for e in groups),
                    detached_partition=start.get("detached_partition", "legacy: Hunting not separated"),
                    hunt_observations=sum(e["kind"] == "hunt" for e in groups),
                    player_wave_observations=[
                        dict(
                            time=e["time"],
                            launch_counter=e["data"]["launches"],
                            fresh=e["data"]["fresh"],
                            declared_size=e["data"]["declared_size"],
                            observed_members=len(e["data"]["members"]),
                            goal=e["data"]["goal"],
                        )
                        for e in player_waves
                    ],
                    first_player_wave=player_waves[0]["time"] if player_waves else None,
                    first_player_wave_size=player_waves[0]["data"]["declared_size"] if player_waves else None,
                    last_sample_time=samples[-1]["time"] if samples else None,
                    last_participant_kind=samples[-1]["data"].get("kind") if samples else None,
                )
            )
        rows.append(
            dict(zip(FIELDS, key))
            | dict(
                rate=rate,
                map_level=start["map_level"],
                peace_period=start["peace"],
                ticks=tick,
                elapsed=end["time"],
                duration=end["time"] - began_time,
                start_tick=began_tick,
                start_time=began_time,
                route=route,
                arrival_clock=start.get("arrival_clock"),
                arrival_steps=start.get("arrival_steps"),
                campaign_world_time=start.get("campaign_world_time"),
                castle_present_at_start=start.get("castle_present"),
                first_observed_castle=castles[0]["time"] if castles else None,
                first_ready_castle=ready_castles[0]["time"] if ready_castles else None,
                castle_ids=[e["data"]["id"] for e in castles],
                castle_status=(
                    "ready-observed"
                    if ready_castles
                    else (
                        "construction-observed"
                        if castles
                        else (
                            "none-idle-arrival"
                            if route and len(route) > 1 and key[2] == 0
                            else "not-recorded"
                        )
                    )
                ),
                complete=tick == total,
                outcome=end["data"]["outcome"],
                observed_leader=observed_leader(events),
                castle_first_observed_hp_loss=next(
                    (e["time"] for e in events if e["kind"] == "castle-damage"), None
                ),
                countries=countries,
                findings=findings,
            )
        )
    if require_pairs:
        pairs = {}
        for row in rows:
            key = tuple(row[k] for k in FIELDS if k != "hostile")
            pairs.setdefault(key, set()).add(row["hostile"])
        if any(policies != {False, True} for policies in pairs.values()):
            raise ValueError("unpaired policy comparison")
    return sorted(rows, key=lambda r: tuple(r[k] for k in FIELDS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+", type=Path)
    parser.add_argument("--single", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            summarize("\n".join(read_log(p) for p in args.logs), not args.single),
            ensure_ascii=False,
            indent=2,
        )
    )
