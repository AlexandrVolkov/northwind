"""C132. Reject a closing gate resolving its own record as the obstacle."""
from pathlib import Path
import sys


def self_hits(lines):
    steps = []
    complete = False
    for line in lines:
        if line.startswith("C# siege-world: PASS"):
            complete = True
        fields = line.split()
        if fields[:2] != ["TRACE", "2"]:
            continue
        if fields[5] == "gate" and fields[7:9] == ["1", "True"]:
            steps.append(int(fields[2]))
    if not complete or not any(line.startswith("TRACE 2 31 ") for line in lines):
        raise ValueError("missing siege probe or incomplete run")
    return steps


if __name__ == "__main__":
    steps = self_hits(Path(sys.argv[1]).read_text().splitlines())
    print(steps)
    sys.exit(bool(steps))
