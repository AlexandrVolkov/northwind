#!/usr/bin/env python3
"""C112: player click, boxes of 1..6, reselection and movement, using G39's native setup.

Only UI/sound/voice sinks from G39 are recorded. Squad creation, selection,
census, cleanup and movement order run as original code. No player squad tick.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
from player_group_selection_audit import (
    _load_relocated_le3,
    _setup_world,
    _call,
    AI_ADDR,
    POOL_ADDR,
)
from forestry_source import source_constants

ROOT = Path(__file__).resolve().parents[1]


def cases():
    out = []
    for count in range(1, 7):
        for layer in range(3):
            units = [dict(cx=4 + i, cy=4 + i % 2, template=i % 2, layer=layer) for i in range(count)]
            units += [
                dict(cx=4, cy=6, template=2, layer=0, workflags=31),
                dict(cx=5, cy=6, template=0, layer=layer, workflags=0),
            ]
            actions = [
                dict(kind="click", unit=0),
                dict(kind="box", rect=[3, 3, count + 5, 7]),
                dict(kind="box", rect=[3, 3, max(1, count - 1) + 3, 7]),
                dict(kind="box", rect=[20, 20, 21, 21]),
                dict(kind="box", rect=[3, 3, count + 5, 7]),
                dict(kind="move", cell=[12, 14]),
                dict(kind="click", unit=count - 1),
                dict(kind="move", cell=[9, 11]),
            ]
            out.append(dict(count=count, layer=layer, units=units, actions=actions))
    return out


def snapshot(cpu, count):
    read = lambda at, n: bytes(cpu.mem_read(at, n))
    individual = struct.unpack("<I", read(0x1969, 4))[0]
    if individual:
        individual -= POOL_ADDR
    return (
        read(0x1C87, 1)
        + read(0x1C89, 1)
        + struct.pack("<I", individual)
        + read(AI_ADDR + 0x7B, 256)
        + read(AI_ADDR + 0x9DF, 1 + 50 * 82)
        + read(POOL_ADDR + 64, count * 64)
    )


def generate(game, mutation=None, trace=None):
    raw = (game / "NORWIND.EXE").read_bytes()
    le3 = _load_relocated_le3(raw)
    dat = (game / "ARMY__02.DAT").read_bytes()
    rng = bytes(source_constants(game)["random_values"])
    result = []
    for index, c in enumerate(cases()):
        cpu, _ = _setup_world(game, le3, dat, rng, c["units"])
        if mutation:
            from verify_campaign_marks import BASE

            at, old, new = mutation
            if bytes(cpu.mem_read(BASE + at, 1)) != bytes([old]):
                raise ValueError("Mutation guard")
            cpu.mem_write(BASE + at, bytes([new]))
        frames = []
        for step, action in enumerate(c["actions"]):
            if action["kind"] == "click":
                cpu.mem_write(0, bytes(2))
                cpu.mem_write(4, bytes([8]))
                cpu.mem_write(5, struct.pack("<I", POOL_ADDR + (action["unit"] + 1) * 64))
                cpu.mem_write(13, bytes([1]))
                _call(cpu, 0x4965)
            elif action["kind"] == "box":
                x0, y0, x1, y1 = action["rect"]
                cpu.mem_write(4, bytes(1))
                cpu.mem_write(0x1C7E, struct.pack("<II", x0 * 32, y0 * 32))
                cpu.mem_write(0x1955, struct.pack("<II", x1 * 32, y1 * 32))
                _call(cpu, 0x4B12)
            else:
                x, y = action["cell"]
                cpu.mem_write(4, bytes([9]))
                cpu.mem_write(0x1955, struct.pack("<II", x * 32, y * 32))
                cpu.mem_write(0x19C0, bytes([0x48]))
                _call(cpu, 0x4D50)
            output = snapshot(cpu, len(c["units"]))
            frames.append(hashlib.sha256(output).hexdigest())
            if trace:
                (trace / f"{index}-{step}.bin").write_bytes(output)
        result.append(dict(case=c, frames=frames))
    return dict(
        format_version=1,
        cases=result,
        templates_sha256={
            str(i): hashlib.sha256(dat[2 + i * 171 : 2 + (i + 1) * 171]).hexdigest() for i in [0, 1, 2]
        },
        source_sha256={
            name: hashlib.sha256((game / name).read_bytes()).hexdigest()
            for name in ["NORWIND.EXE", "ARMY__02.DAT"]
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    p.add_argument("--trace", type=Path)
    a = p.parse_args()
    if a.trace:
        a.trace.mkdir(parents=True, exist_ok=True)
    f = generate(a.game, trace=a.trace)
    a.fixture.write_text(json.dumps(f) + "\n", encoding="utf-8")
    print(f'{len(f["cases"])} sequences / {sum(len(r["frames"]) for r in f["cases"])} snapshots')
