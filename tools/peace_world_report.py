"""Validate paired C155 logs before counting completed games."""

import argparse
import json
import math
from pathlib import Path
import re

TICKS_PER_SECOND = 1193182 / 65536
DOCUMENTED_RATES = (TICKS_PER_SECOND, 18.2065)  # exact PIT default and data/skirmish.json

TAG = r"map=(\d+) seed=(\d+) profile=(\d+) calm=(True|False) level=(\d+)"


def summarize(log, require_pairs=True):
    if (
        "ERROR:" in log
        or "CHECK FAILED:" in log
        or not re.search(r"^C# remake-peace-world: PASS \(\d+ checks\)$", log, re.M)
    ):
        raise ValueError("missing clean completion")
    if any(int(code) != 0 for code in re.findall(r"^exit=(-?\d+)$", log, re.M)):
        raise ValueError("nonzero process exit")
    starts, ends, samples, wars, attempts, periods, meetings, visits, entries = (
        {},
        {},
        {},
        {},
        {},
        {},
        {},
        {},
        {},
    )
    native_samples = {}
    native_ticks, rates = {}, {}
    for line in log.splitlines():
        if match := re.fullmatch(
            r"C155 start "
            + TAG
            + r" seconds=(\d+) peace=([\d.,]+)(?: meet=(-?\d+))?(?: visit=(-?\d+))?(?: rate=([\d.,]+))?",
            line,
        ):
            key = match.groups()[:5]
            if key in starts:
                raise ValueError("duplicate start")
            starts[key] = int(match[6])
            periods[key] = float(match[7].replace(",", "."))
            meetings[key] = int(match[8]) if match[8] is not None else -1
            visits[key] = int(match[9]) if match[9] is not None else -1
            rates[key] = float(match[10].replace(",", ".")) if match[10] is not None else None
        elif match := re.fullmatch(
            r"C155 end "
            + TAG
            + r" ticks=(\d+)/(\d+) elapsed=([\d.,]+) outcome=(.*?) contacts=(\d+) arrivals=(\d+)(?: actions=(\d+))?(?: entered=(True|False))?",
            line,
        ):
            key = match.groups()[:5]
            if key in ends:
                raise ValueError("duplicate end")
            ends[key] = match.groups()[5:]
        elif match := re.fullmatch(
            r"C155 sample " + TAG + r" tick=(\d+) slot=(\d+) relation=(\d+) them=([\d.,]+) player=([\d.,]+)"
            r"(?: native=(\d+) gate=(\d+) guests=(\d+) player_native=(\d+))?",
            line,
        ):
            samples.setdefault(match.groups()[:5], set()).add(int(match[7]))
            if match[11] is not None:
                native_ticks.setdefault(match.groups()[:5], []).append(int(match[6]))
                native_samples.setdefault(match.groups()[:5], []).append(
                    dict(
                        slot=int(match[7]),
                        time=int(match[6]) / TICKS_PER_SECOND,
                        strength=int(match[11]),
                        gate=int(match[12]),
                        guests=int(match[13]),
                        player_strength=int(match[14]),
                    )
                )
        elif match := re.fullmatch(
            r"C155 relation "
            + TAG
            + r" tick=(\d+) time=([\d.,]+) slot=(\d+) before=(\d+) after=(\d+) them=([\d.,]+) player=([\d.,]+)",
            line,
        ):
            if match[10] == "2":
                wars.setdefault(match.groups()[:5], []).append(
                    dict(
                        slot=int(match[8]),
                        time=float(match[7].replace(",", ".")),
                        them=float(match[11].replace(",", ".")),
                        player=float(match[12].replace(",", ".")),
                    )
                )
        elif match := re.fullmatch(
            r"C155 attempt "
            + TAG
            + r" update=(\d+) time=([\d.,]+) sender=(\d+) other=(\d+) held=(True|False) war=(True|False) since=([\d.,]+) them=([\d.,]+) player=([\d.,]+)",
            line,
        ):
            attempts.setdefault(match.groups()[:5], []).append(
                dict(
                    update=int(match[6]),
                    time=float(match[7].replace(",", ".")),
                    sender=int(match[8]),
                    other=int(match[9]),
                    held=match[10] == "True",
                    war=match[11] == "True",
                    since=float(match[12].replace(",", ".")),
                    them=float(match[13].replace(",", ".")),
                    player=float(match[14].replace(",", ".")),
                )
            )
        elif match := re.fullmatch(
            r"C155 entered " + TAG + r" tick=(\d+) time=([\d.,]+) unit=(\d+) slot=(\d+)", line
        ):
            entries.setdefault(match.groups()[:5], []).append(float(match[7].replace(",", ".")))
    if not starts or starts.keys() != ends.keys() or starts.keys() != samples.keys():
        raise ValueError("missing start, end or country samples")
    identities = re.findall(r"^C155 identity ([0-9a-f]{64})$", log, re.M)
    if identities and (len(set(identities)) != 1 or len(identities) != len(starts)):
        raise ValueError("different or missing run identities")
    rows = []
    for key, seconds in starts.items():
        opposite = (*key[:3], "False" if key[3] == "True" else "True", key[4])
        if require_pairs and (
            starts.get(opposite) != seconds
            or meetings[opposite] != meetings[key]
            or visits[opposite] != visits[key]
        ):
            raise ValueError("missing matching pair")
        tick, total, elapsed, outcome, contacts, arrivals, actions, entered = ends[key]
        tick, total, elapsed = int(tick), int(total), float(elapsed.replace(",", "."))
        # Old logs did not print the rule. Select only between the two documented
        # rates using their final clock; callback timestamps may be one update ahead.
        rate = rates[key] or min(DOCUMENTED_RATES, key=lambda r: abs(elapsed - tick / r))
        if rate not in DOCUMENTED_RATES:
            raise ValueError("undocumented update rate")
        if total != math.ceil(seconds * rate) or not 0 < tick <= total or tick < total and not outcome:
            raise ValueError("incomplete game without outcome")
        if abs(elapsed - tick / rate) > 0.1:
            raise ValueError("wrong elapsed time")
        for event in attempts.get(key, []):
            if (
                not 0 <= event["since"] <= event["time"] <= elapsed + 0.001
                or abs(event["time"] - event["update"] / rate) > 1 / rate + 0.000001
            ):
                raise ValueError("invalid attempt timeline")
        entry_times = entries.get(key, [])
        if (entered == "True") != bool(entry_times) or len(entry_times) > 1:
            raise ValueError("entry not recorded")
        if entry_times and (visits[key] < 0 or not visits[key] <= entry_times[0] <= elapsed + 0.001):
            raise ValueError("invalid entry timeline")
        if visits[key] >= 0 and tick == total and entered != "True":
            raise ValueError("visit not confirmed")
        candidate = {}
        for threshold in (1.0, 1.1, 1.5, 2.0):
            candidate[str(threshold)] = next(
                (
                    event["time"]
                    for event in attempts.get(key, [])
                    if key[3] == "True"
                    and event["other"] == ({7: 1, 9: 2}.get(int(key[0]), 0))
                    and event["sender"] != event["other"]
                    and not event["war"]
                    and event["since"] > 0
                    and event["time"] - event["since"] >= periods[key]
                    and event["them"] >= threshold * event["player"]
                ),
                None,
            )
        rows.append(
            dict(
                map=int(key[0]),
                seed=int(key[1]),
                profile=int(key[2]),
                calm=key[3] == "True",
                level=int(key[4]),
                seconds=seconds,
                ticks_per_second=rate,
                meet=meetings[key],
                visit=visits[key],
                entered=entered == "True" if entered is not None else None,
                entry_times=entries.get(key, []),
                actions=int(actions) if actions is not None else None,
                ticks=tick,
                complete=tick == total,
                contacts=int(contacts),
                arrivals=int(arrivals),
                countries=sorted(samples[key]),
                native_samples=native_samples.get(key, []),
                native_samples_actual=[
                    dict(sample, time=at / rate)
                    for sample, at in zip(native_samples.get(key, []), native_ticks.get(key, []))
                ],
                wars=wars.get(key, []),
                attempts=attempts.get(key, []),
                premature_allowed_attempts=[
                    event
                    for event in attempts.get(key, [])
                    if key[3] == "True"
                    and event["other"] == ({7: 1, 9: 2}.get(int(key[0]), 0))
                    and event["sender"] != event["other"]
                    and not event["war"]
                    and not event["held"]
                    and (event["since"] == 0 or event["time"] - event["since"] < periods[key])
                ],
                eligible_attempt=candidate,
            )
        )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize("\n".join(f.read_text() for f in args.logs)), ensure_ascii=False, indent=1))
