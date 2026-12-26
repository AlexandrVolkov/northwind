"""C128: reuse Claude's matched-input object-pass comparator on four worker arenas.

Generate the local dumps with C128_SOAK=1 and worker-squad-world-scene first.
Never commit those dumps; this tool writes only their hashes and comparison results.
"""

import argparse
import contextlib
import hashlib
import io
import importlib.util
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def generate(game, directory, comparator=ROOT / "tools/compare_soak_with_original.py"):
    spec = importlib.util.spec_from_file_location("c128_object_pass", comparator)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    World, compare = module.World, module.compare
    production = json.loads((ROOT / "tests/fixtures/worker-squad-world-scene.json").read_text())
    rows = []
    for row in production["rows"]:
        if row["stress"]:
            continue
        path = directory / f"c128-wrk-{row['army']}-{row['job']}.json"
        raw = path.read_bytes()
        dump = json.loads(raw)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            world = World(game, dump)
            # Player-squad requests may be consumed in the next pass before a
            # post-pass dump sees them. Apply only those external writes, never
            # the worker's phase, motion, health, position or random counter.
            native_step = world.step
            cursor = [0]
            supplied = [0]

            def step(*args, **kwargs):
                frame = dump["frames"][cursor[0]]
                cursor[0] += 1
                if "pre_commands" not in frame:
                    raise ValueError("C128 dump lacks pre-pass player-squad requests")
                for key, encoded in frame["pre_commands"].items():
                    ref, raw = int(key), bytes.fromhex(encoded)
                    if raw[0x14] & 0x40 == 0:
                        continue
                    at = module.POOL + world.at[ref]
                    current = world.read(at + 0x14, 1)[0]
                    world.write(at + 0x14, bytes([(current & 7) | (raw[0x14] & 0xF8)]))
                    command = raw[0x14] & 0x78
                    if command == 0x48:
                        world.write(at + 0x22, raw[0x22:0x24])
                    elif command == 0x58:
                        world.write(at + 0x32, raw[0x32:0x34])
                    elif command == 0x60 and row["job"] == "ore" and raw[0x31] == 0:
                        target = int.from_bytes(raw[0x1C:0x20], "little")
                        # State 10 writes +1C only for an empty worker sent to
                        # this mine. A loaded worker finds its own receiver.
                        if target == row["references"][6]:
                            world.write(at + 0x1C, struct.pack("<I", world.at[target]))
                    supplied[0] += 1
                return native_step(*args, **kwargs)

            world.step = step
            first, done, units, taken, orders = compare(world, (42, 43, 12), True)
        if done != 149:
            raise ValueError(("C128 matched-input comparison stopped", done, output.getvalue()))
        workers = row["references"][:4]
        compared = {u["id"] for u in units}
        if not set(workers) <= compared:
            raise ValueError("C128 missing worker in object-pass comparison")
        rows.append(
            dict(
                army=row["army"],
                job=row["job"],
                dump_sha256=hashlib.sha256(raw).hexdigest(),
                updates=done,
                pre_commands=supplied[0],
                compared_ids=sorted(compared),
                taken=taken,
                workers=[
                    dict(
                        id=ref,
                        first=first.get(ref),
                        rng_differences=[list(v) for v in world.parted if v[1] == ref],
                        orders=orders.get(ref, []),
                    )
                    for ref in workers
                ],
                receivers=[dict(id=ref, first=first.get(ref)) for ref in row["references"][4:]],
                effects_first=None if world.pool is None else list(world.pool[:2]),
                stores=world.stores,
            )
        )
    return json.loads(
        json.dumps(
            dict(
                format_version=1,
                game_commit=production["game_commit"],
                comparator_sha256=hashlib.sha256(comparator.read_bytes()).hexdigest(),
                rows=rows,
            )
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--dumps", type=Path, default=ROOT / "build")
    parser.add_argument("--fixture", type=Path, default=ROOT / "tests/fixtures/worker-squad-wrk.json")
    parser.add_argument("--comparator", type=Path, default=ROOT / "tools/compare_soak_with_original.py")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = generate(args.game, args.dumps, args.comparator)
    if args.check:
        assert result == json.loads(args.fixture.read_text()), "C128 matched-input WRK results changed"
    else:
        args.fixture.write_text(json.dumps(result, indent=2) + "\n")
    for row in result["rows"]:
        print(
            row["army"],
            row["job"],
            row["updates"],
            "worker differences",
            [w["first"] for w in row["workers"]],
            "rng differences",
            [len(w["rng_differences"]) for w in row["workers"]],
        )
