"""Compare live tower trace with the x86 9A1B entries. Exit 1 on divergence."""

import json
from pathlib import Path
import sys


def compare(lines):
    native = json.loads((Path(__file__).resolve().parents[1] / "tests/fixtures/siege-aims.json").read_text())
    expected = {r[0]: r[4:10] for r in native if r[1:3] == [31, 0x9A1B]}
    seen = {}
    for line in lines:
        fields = line.split()
        if fields[:1] != ["TRACE"] or fields[2] != "31" or fields[5] != "aim":
            continue
        m = int(fields[1])
        if m in seen:
            raise ValueError("ambiguous aim")
        seen[m] = list(map(int, fields[6:10] + fields[3:5]))
    if seen.keys() != expected.keys():
        raise ValueError("missing or extra map")
    return {m: (expected[m], seen[m]) for m in seen if expected[m] != seen[m]}


if __name__ == "__main__":
    differences = compare(Path(sys.argv[1]).read_text().splitlines())
    print(differences)
    sys.exit(bool(differences))
