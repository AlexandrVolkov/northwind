"""The three random indices [19EB..19ED] of the original at the start of every turn 1E807 of the absent player's settlement.

The worlds are those of verify_absent_player_world.py (C125) with the temporary AI. The port draws its random bytes in another
order in some object scripts, so its check (mode absent-player) sets these indices before each turn: then the decisions of the
AI must be the ones recorded in absent-player-world.json.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_ESI
import verify_absent_player_world as oracle
from verify_campaign_marks import BASE

ROOT = Path(__file__).resolve().parents[1]


def record(args):
    game, case = args
    turns, armed, native_run = bytearray(), [False], oracle.run

    def run(cpu, address, **registers):
        if address == 0x11087 and not armed[0]:
            armed[0] = True
            block = struct.unpack("<I", cpu.mem_read(0x6BA, 4))[0] + case["player"] * 0x1A35

            def turn(uc, pc, size, _):
                if uc.reg_read(UC_X86_REG_ESI) == block:
                    turns.extend(uc.mem_read(0x19EB, 3))

            cpu.hook_add(UC_HOOK_CODE, turn, begin=BASE + 0x1E807, end=BASE + 0x1E807)
        return native_run(cpu, address, **registers)

    oracle.run = run
    try:
        row = oracle.generate(game, [case])["rows"][0]
    finally:
        oracle.run = native_run
    return dict(case=case, random=turns.hex(), orders=row["orders"], allocations=row["allocations"])


def generate(game, workers=4):
    cases = [c for c in oracle.cases() if c["temporary_ai"]]
    with ProcessPoolExecutor(workers) as pool:
        rows = list(pool.map(record, [(game, c) for c in cases]))
    world = json.loads((ROOT / "tests/fixtures/absent-player-world.json").read_text())["rows"]
    for row in rows:
        expected = next(r for r in world if r["case"] == row["case"])
        if len(row["random"]) != 2048 * 6 or any(expected[k] != row.pop(k) for k in ("orders", "allocations")):
            raise ValueError(f"the run differs from absent-player-world.json: {row['case']}")
    return dict(format_version=1, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    options = parser.parse_args()
    options.fixture.write_text(json.dumps(generate(options.game), separators=(",", ":")) + "\n")
