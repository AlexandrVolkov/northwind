"""Compare C130 local dumps. Keep missing actors separate from matching pool records."""

import json
import sys
from pathlib import Path

GROUPS = ("units", "buildings", "effects", "participants", "squads", "fog")


def groups(row):
    result = {k: {} for k in GROUPS}
    for actor in row["actors"]:
        record = bytes.fromhex(actor["raw"])
        key = actor["at"]
        result["buildings" if actor["building"] else "units"][key] = record
    for key, raw in row["effects"].items():
        result["effects"][int(key)] = bytes.fromhex(raw)
    for key in ("participants", "squads"):
        result[key] = {i: bytes.fromhex(raw) for i, raw in enumerate(row[key])}
    result["fog"][0] = bytes.fromhex(row["fog"])
    return result


def first(a, b, key):
    for ref in sorted(a.keys() | b.keys()):
        if ref not in a or ref not in b:
            return f"{ref} {'C#' if ref in b else 'x86'}"
        x, y = a[ref], b[ref]
        if x == y:
            continue
        for offset, (l, r) in enumerate(zip(x, y)):
            if key in ("units", "buildings") and (16 <= offset < 20 or 40 <= offset < 44 and key == "units"):
                continue
            if key == "participants" and not (24 <= offset < 40 or 205 <= offset < 225):
                continue
            if l != r:
                return f"{ref}+{offset:X} {l:02X}/{r:02X}"
        if (
            len(x) != len(y)
            and key != "participants"
            and not (key in ("units", "buildings") and len(y) > len(x))
        ):
            return f"{ref} len {len(x)}/{len(y)}"


def compare(mission):
    found = {}
    with open(f"build/c130-native-{mission}.jsonl") as original, open(
        f"build/c130-port-{mission}.jsonl"
    ) as port:
        count = 0
        for n, p in zip(original, port, strict=True):
            x, y = groups(json.loads(n)), groups(json.loads(p))
            for k in GROUPS:
                if k not in found and (diff := first(x[k], y[k], k)):
                    found[k] = (count, diff)
            count += 1
    if count != 301:
        raise ValueError((mission, count))
    return found


def check_floors():
    path = Path(__file__).resolve().parents[1] / "tests/fixtures/campaign-group-floors.json"
    baseline = json.loads(path.read_text())
    for m in [*range(2, 11), 21, 22]:
        found = compare(m)
        for key, minimum in zip(GROUPS, baseline[str(m)], strict=True):
            if key in found and found[key][0] < minimum:
                raise ValueError((m, key, minimum, found[key]))


def render():
    lines = [
        "| Карта | Юниты | Здания | Эффекты | Участники | Отряды | Туман |",
        "|---|---|---|---|---|---|---|",
    ]
    for m in [*range(2, 11), 21, 22]:
        found = compare(m)
        cells = [f"{found[k][0]} · {found[k][1]}" if k in found else "—" for k in GROUPS]
        lines.append("| " + str(m) + " | " + " | ".join(cells) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    if "--check" in sys.argv:
        check_floors()
    else:
        print(render())
