"""C89. Check that the C144/C145/C147 C# consumers reject altered reference fields."""

import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CASES = ("campaign-hour", "lab-world", "talk-world", "player-research")


def altered(name, document):
    result = deepcopy(document)
    if name == "player-research":
        result["cases"][0]["states"][0][0][1] ^= 1
    elif name == "lab-world":
        state = next(row for row in result["rows"][0]["research"] if row[2])
        raw = bytearray.fromhex(state[2])
        raw[3] ^= 1
        state[2] = raw.hex()
    elif name == "talk-world":
        state = next(state for tick, state in result["rows"][0]["diplomacy"] if tick >= 10)
        raw = bytearray.fromhex(state[0][1])
        raw[3] ^= 1
        state[0][1] = raw.hex()
    else:
        raw = bytearray.fromhex(result["rows"][0]["digests"][0])
        raw[0] ^= 1
        result["rows"][0]["digests"][0] = raw.hex()
    return result


def check(godot, project):
    with tempfile.TemporaryDirectory(prefix="northwind-world-mutations-") as folder:
        root = Path(folder)
        for name in ("project.godot", "scripts", "scenes", "assets", "data", "remake", ".godot"):
            (root / name).symlink_to((project / name).resolve())
        fixtures = root / "tests/fixtures"
        fixtures.mkdir(parents=True)
        for path in (ROOT / "tests").iterdir():
            if path.is_file():
                (root / "tests" / path.name).symlink_to(path)
        for path in (ROOT / "tests/fixtures").iterdir():
            (fixtures / path.name).symlink_to(path)
        for name in CASES:
            fixture = fixtures / f"{name}.json"
            original = json.loads(fixture.read_text())
            fixture.unlink()
            mode = "player-research" if name == "player-research" else "campaign-hour"
            marker = {
                "campaign-hour": "first failed record",
                "lab-world": "C144 lab",
                "talk-world": "C145",
                "player-research": "C144 A716",
            }[name]
            for broken in (False, True):
                fixture.write_text(json.dumps(altered(name, original) if broken else original))
                run = subprocess.run(
                    [str(godot), "--headless", "--path", str(root), "tests/TestRunner.tscn", "--", mode],
                    env={**os.environ, "CHECK_CONTINUE": "0", "HOUR_FILE": str(fixture)},
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    timeout=180,
                )
                if broken:
                    valid = (
                        run.returncode == 1
                        and "InvalidOperationException" in run.stdout
                        and marker in run.stdout
                        and f"C# {mode}: PASS" not in run.stdout
                    )
                else:
                    valid = (
                        run.returncode == 0
                        and f"C# {mode}: PASS" in run.stdout
                        and "ERROR:" not in run.stdout
                    )
                if not valid:
                    raise RuntimeError(f"{name} altered={broken} exit={run.returncode}\n{run.stdout}")
            fixture.unlink()
            fixture.symlink_to(ROOT / "tests/fixtures" / fixture.name)
            print(f"{name}: baseline PASS, altered reference rejected", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("godot", type=Path)
    parser.add_argument("--project", type=Path, default=ROOT)
    args = parser.parse_args()
    check(args.godot, args.project.resolve())
