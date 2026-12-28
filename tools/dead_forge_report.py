"""C150/C151. Read a native dead-forge report; exit 1 when the invariant is violated."""

import argparse
import json
from pathlib import Path
import re


def summarize(log):
    if "ERROR:" in log or "CHECK FAILED:" in log or not log.endswith("exit=0\n"):
        raise ValueError("report did not complete cleanly")
    passed = re.search(r"^C# remake-dead-forge-report: PASS \((\d+) checks\)$", log, re.M)
    if passed is None or int(passed[1]) < 9:
        raise ValueError("native setup checks did not pass")
    rows = [
        json.loads(line.removeprefix("C150 dead-forge "))
        for line in log.splitlines()
        if line.startswith("C150 dead-forge ")
    ]
    if len(rows) != 2 or {row["save"] for row in rows} != {False, True}:
        raise ValueError("both image and direct cases are required")
    for row in rows:
        if (
            type(row["save"]) is not bool
            or row.get("Removed") is not True
            or type(row["retained"]) is not bool
            or type(row["canceled"]) is not bool
            or not 0 < row.get("setup_ticks", 0) <= 4000
            or row.get("id", 0) <= 0
            or row["after_death"] != 500
            or len(row["delta"]) != 4
            or any(type(value) is not int for value in row["delta"])
        ):
            raise ValueError("incomplete observation")
        queue = bytes.fromhex(row["queue"])
        if len(queue) not in (0, 5) or row["retained"] != any(kind != 0xFF for kind in queue):
            raise ValueError("inconsistent queue observation")
        row["violation"] = bool(row["retained"] or row["canceled"] or any(row["delta"]))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    rows = summarize(args.log.read_text())
    print(json.dumps(rows, indent=2, ensure_ascii=False))
    raise SystemExit(int(any(row["violation"] for row in rows)))
