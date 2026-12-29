"""C160: audit collected world traces separately from their gameplay findings."""

import argparse
import json
import math
from pathlib import Path

from peace_world_report import DOCUMENTED_RATES
from native_run import read_log

FIELDS = ("map", "seed", "profile", "hostile", "meet", "seconds")


def summarize(log, require_pairs=True):
    if not log.endswith("exit=0\n") or "C# remake-hostile-world: PASS (" not in log:
        raise ValueError("native collection did not finish cleanly")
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
        start, end = starts[0]["data"], ends[0]
        rate = start["rate"]
        if rate not in DOCUMENTED_RATES:
            raise ValueError("undocumented world rate")
        if start.get("top_ai") is not True or start.get("long_peace") is not True:
            raise ValueError("missing full policy")
        if start["peace"] != 60 * (32 - 2 * max(1, start["map_level"])):
            raise ValueError("wrong peace period")
        total, tick = end["data"]["total"], end["data"]["ticks"]
        if total != math.ceil(key[-1] * rate) or not 0 < tick <= total:
            raise ValueError("wrong update budget")
        if tick < total and not end["data"]["outcome"]:
            raise ValueError("short collection without outcome")
        if end["tick"] != tick or abs(end["time"] - tick / rate) > 0.1:
            raise ValueError("wrong final clock")
        previous = (-1, -1.0)
        for event in events:
            at = (event["tick"], event["time"])
            if not math.isfinite(at[1]) or at[0] < previous[0] or at[1] < previous[1]:
                raise ValueError("nonmonotonic event")
            if not 0 <= at[0] <= tick or abs(at[1] - at[0] / rate) > 1 / rate + 0.000001:
                raise ValueError("wrong event clock")
            previous = at
        owner = {7: 1, 9: 2}.get(key[0], 0)
        findings = []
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

            groups = [e for e in events if e["kind"] in ("squad", "wave") and e["data"]["slot"] == slot]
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
                and end["time"] >= start["peace"]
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
                ticks=tick,
                elapsed=end["time"],
                complete=tick == total,
                outcome=end["data"]["outcome"],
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
