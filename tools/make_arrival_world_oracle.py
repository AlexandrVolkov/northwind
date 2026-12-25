#!/usr/bin/env python3
"""The world of a map after an arrival, on the machine code: the real 3321 loads the map (2D9E) and runs 11087(5).

The host is the one of tools/arrival_random_trace.py (G86): no stub for the world, the WRK scripts, the AI or the effects.
The fixture tests/fixtures/arrival-world.json holds, for 1->2, 7->8 and 9->6 with the clock at 0 and for 1->2 with a clock that has run (CLOCK): the three random indices after the loading and after
every step, who drew the bytes, the wind, the fog [18DA], the distance of the pool and the army tables (A444 draws by it) and the records of all the objects
after the loading and after the five steps. The mode «arrival-world» repeats it in the port (docs/arrival-random.md).
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.x86_const import UC_X86_REG_ESI, UC_X86_REG_ESP  # noqa: E402

import verify_campaign_revisit as core  # noqa: E402
from arrival_random_trace import FS, _find_place  # noqa: E402
from campaign_runtime import initializer, run  # noqa: E402
from verify_campaign_marks import BASE  # noqa: E402

DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
OUT = ROOT / "tests" / "fixtures" / "arrival-world.json"
CLOCK = {"time": 10_000, "wind": 0xFD, "running": 0x31, "objects": 0x47, "accelerationX": 3, "accelerationY": -2, "direction": 5}
WAYS = [(0, 1, 2, None), (1, 7, 8, None), (2, 9, 6, None), (0, 1, 2, CLOCK)]


def _dword(cpu, at: int) -> int:
    return struct.unpack("<I", bytes(cpu.mem_read(at, 4)))[0]


def _pool(cpu) -> dict[str, str]:
    """Every record of the chains of all the participants, by its place in the pool."""
    base, out = _dword(cpu, 0x6AA), {}
    for owner in range(cpu.mem_read(0x6C6, 1)[0]):
        block = 0x97A + owner * 0xF5
        at, end = _dword(cpu, block + 0xE) + base, _dword(cpu, block + 9) + base
        while at != end:
            size = _dword(cpu, at + 0x10)
            if not size:
                raise ValueError(("a record without a length", hex(at - base)))
            out[f"{at - base:X}"] = bytes(cpu.mem_read(at, min(size, 0x34))).hex()
            at += size
    return out


def _wind(cpu) -> list[int]:
    """[1C8E], [1C92], [1C97], [1C9B], [1C96], [19E8]."""
    return [*struct.unpack("<ii", bytes(cpu.mem_read(0x1C8E, 8))), *struct.unpack("<ii", bytes(cpu.mem_read(0x1C97, 8))), cpu.mem_read(0x1C96, 1)[0], cpu.mem_read(0x19E8, 1)[0]]


def trace(game: Path, player: int, source: int, target: int, clock: dict[str, int] | None) -> dict[str, Any]:
    place = _find_place((game / "GAME.EPI").read_bytes(), target)
    row: dict[str, Any] = {"player": player, "from": source, "map": target, "clock": clock}

    def observe(cpu, state, _case, _a, _place):
        steps: list[dict[str, Any]] = []
        calls: Counter[str] = Counter()
        phases: dict[int, int] = {}
        openers: dict[str, list[int]] = {}

        def fog(uc) -> list[int]:
            """How many cells of [18DA] are open to every participant."""
            plane = row["fog"] = bytes(uc.mem_read(_dword(uc, 0x18DA), _dword(uc, 0x18DE) ** 2))
            return [sum(1 for v in plane if not v >> n & 1) for n in range(uc.mem_read(0x6C6, 1)[0])]

        def on_random(uc, _pc, _size, stream):
            caller = _dword(uc, uc.reg_read(UC_X86_REG_ESP)) - BASE
            calls[f"{stream} {caller:X}" if 0 <= caller < 0x40000 else f"{stream} WRK"] += 1

        def on_step(uc, pc, _size, _data):
            now = {"indices": list(uc.mem_read(0x19EB, 3)), "bytes": dict(sorted(calls.items())), "open": fog(uc), "wind": _wind(uc)}
            calls.clear()
            if "loaded" not in row:
                row["loaded"] = {**now, "records": _pool(uc)}
            else:
                steps.append(now)
            if pc == BASE + 0x110C1:
                row["records"] = _pool(uc)

        def on_voice(uc, _pc, _size, _data):
            record = bytes(uc.mem_read(uc.reg_read(UC_X86_REG_ESI), 0x10))
            phases[record[0]] = (_dword(uc, 0x6AA) - (_dword(uc, 0x1C49) - record[0xE] * 0xAB)) & 0xFF

        def on_open(uc, _pc, _size, _data):
            """813E: the object at ESI opens the fog round it (its place in the pool: the owner and the experience of that moment)."""
            at = uc.reg_read(UC_X86_REG_ESI)
            openers.setdefault(f"{at - _dword(uc, 0x6AA):X}", [uc.mem_read(at + 3, 1)[0], uc.mem_read(at + 0x16, 1)[0]])

        hooks = [cpu.hook_add(UC_HOOK_CODE, on_random, user_data=f"{a:X}", begin=BASE + a, end=BASE + a) for a in (0x9E41, 0x9E55, 0x9E69)]
        hooks += [cpu.hook_add(UC_HOOK_CODE, on_step, begin=BASE + a, end=BASE + a) for a in (0x110A4, 0x110C1)]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, on_open, begin=BASE + 0x813E, end=BASE + 0x813E))
        hooks.append(cpu.hook_add(UC_HOOK_CODE, on_voice, begin=BASE + 0xA444, end=BASE + 0xA444))
        try:
            cpu.mem_write(0x1F00, bytes(place))
            cpu.mem_write(0x1CA9, struct.pack("<I", 10_000))
            cpu.mem_write(FS + 0x17F, struct.pack("<I", 10_000))
            cpu.mem_write(0x19E8, bytes([clock["wind"], clock["running"], clock["objects"]] if clock else 3))
            cpu.mem_write(0x1C97, struct.pack("<ii", *([clock["accelerationX"], clock["accelerationY"]] if clock else (0, 0))))
            cpu.mem_write(0x1C96, bytes([clock["direction"] if clock else 0]))
            state.update(cursor=0x3000000, ordinal=0, next=5)
            run(cpu, 0x3321, 0, count=1_000_000_000)
        finally:
            for hook in hooks:
                cpu.hook_del(hook)
        row.update(steps=steps, openers=openers, voice_phase={str(k): v for k, v in sorted(phases.items())})
        return False

    core.generate(game, players=(player,), route=(source,), initialize=initializer(game), observe=observe)
    if len(row["steps"]) != 5:
        raise ValueError(("steps of 11087", len(row["steps"])))
    row["fog"] = base64.b64encode(zlib.compress(row["fog"], 9)).decode()
    return row


def build(game: Path) -> str:
    data = {"source": "NORWIND.EXE 3321 -> 2D9E -> 11087(5), Unicorn", "ways": [trace(game, *way) for way in WAYS]}
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace('{"player"', '\n{"player"') + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = build(args.game)
    if args.write:
        OUT.write_text(text, encoding="utf-8")
        print(f"wrote {OUT.relative_to(ROOT)} ({len(text)} chars)")
        return 0
    same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
    print("arrival-world is up to date" if same else "stale: tests/fixtures/arrival-world.json")
    return 0 if same else 1


if __name__ == "__main__":
    raise SystemExit(main())
