#!/usr/bin/env python3
"""The first turn of a unit without health in the pass 42BB (docs/handover-pass.md, «Первый ход убитого»).

The head of the unit's script (AH = 1) comes before 90E9 and the death: a new object (killed in the update it was made in) loses the bit 80h of +14 and FS:1D = 81D9 opens the fog (813E) and puts it on the planes; a loaded carrier drops the
load and becomes an empty worker; a siege machine without a crew never reaches FS:E1, which counts +2E. Also the old record of a unit that D1BA has handed over before its first turn. Runs NORWIND.EXE on the frame of tools/make_handover_pass_oracle.py, here with the fog of the original.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from make_handover_pass_oracle import CODE, DEFAULT_GAME, HEIGHT, PLANES, POOL, ROOT, WIDTH, World

OUT = ROOT / "tests" / "fixtures" / "first-turn.json"
FOG = PLANES + 12 * WIDTH * HEIGHT + 0x100
PASSES = 9
LONG = 40   # the whole death, to 98DB
UNITS = ((0, 0), (0, 1), (0, 8), (0, 10), (0, 11), (0, 16), (0, 17), (0, 18), (0, 20), (0, 21), (0, 26), (1, 0), (1, 1), (1, 5), (1, 7), (1, 12), (1, 15), (1, 16), (1, 17))


class FogWorld(World):
    def __init__(self, game: Path) -> None:
        super().__init__(game)
        self.cpu.mem_write(CODE + 0x813E, bytes.fromhex("e842e7ffff"))   # CALL 6885: the stub of the harness goes
        self.w32(0x18DA, FOG); self.cpu.mem_write(FOG, b"\xff" * (WIDTH * HEIGHT))

    def fog(self, owner: int, x: int, y: int) -> list[int]:
        """The cells opened for the owner, as [dx, dy, width, height] around the unit."""
        raw = bytes(self.cpu.mem_read(FOG, WIDTH * HEIGHT)); open_ = [(k % WIDTH, k // WIDTH) for k, v in enumerate(raw) if not v >> owner & 1]
        if not open_:
            return []
        xs = [c[0] for c in open_]; ys = [c[1] for c in open_]; box = [min(xs) - (x >> 5), min(ys) - (y >> 5), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1]
        if len(open_) != box[2] * box[3]:
            raise RuntimeError("the opened cells are no rectangle")
        return box


def case(game: Path, army: int, index: int, owner: int, given: bool, passes: int = PASSES, **fields: int) -> dict:
    w = FogWorld(game); size = w.template(army, index)[0]; x = y = 16 * 32 + 16
    off = w.put(owner, army, index, x, y, **({"_14": 0x80} | ({} if given else {"_19": 0}) | fields)); before = w.record(off, size); rows = []
    if given:
        w.give(off, 1 - owner)
    for _ in range(passes):
        w.step(); rows.append({"record": w.record(off, size), "in_chain": off in w.chain_offsets(owner), "fog": w.fog(owner, x, y), "other": w.fog(1 - owner, x, y), "refs": w.refs(off)})
    return {"army": army, "template": index, "owner": owner, "given": given, "before": before, "effects": [c[:3] for c in w.calls], "rows": rows}


def build(game: Path) -> list[dict]:
    cases = [case(game, a, i, o, False) for a, i in UNITS for o in (0, 1)]
    cases += [case(game, a, i, 0, False, _17=k, _16=0x30) for a, i in ((0, 1), (0, 8), (1, 1)) for k in (8, 0x10, 0x18)]
    for a, i in ((0, 1), (0, 8), (0, 10), (0, 11), (1, 1), (1, 7), (1, 15), (1, 16), (1, 17)):   # killed later; the carriers with and without the load
        cases += [case(game, a, i, 0, False, LONG, _14=0x10, _17=k, _31=load, _25=d, _2e=2) for load in ((0, 5) if a * 100 + i in (8, 11, 116, 117) else (0,)) for k, d in ((0, 1), (0x10, 4))]
    cases += [case(game, 0, i, 0, False, LONG, _14=0, _17=k, _31=crew, _2e=2, _0f=7) for i in (16, 26) for crew in (1, 0xFF) for k in (0, 0x10)]
    return cases + [case(game, a, i, o, True) for a, i in ((0, 1), (0, 8), (1, 1), (1, 7)) for o in (0, 1)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME); parser.add_argument("--write", action="store_true"); parser.add_argument("--check", action="store_true"); parser.add_argument("--show", action="store_true")
    args = parser.parse_args(); cases = build(args.game)
    if args.show:
        for c in cases:
            print(c["army"], c["template"], "load", c["before"][0x62:0x64], c["owner"], c["given"], [r["record"][0x28:0x2A] for r in c["rows"]], [r["record"][0x32:0x34] for r in c["rows"]], [r["in_chain"] for r in c["rows"]].count(True), c["rows"][0]["fog"], c["rows"][0]["other"], [(e[0], hex(e[1]), hex(e[2])) for e in c["effects"]], [r["refs"] for r in c["rows"]])
    text = json.dumps({"generator": "tools/make_first_turn_oracle.py", "cases": cases}, separators=(",", ":")) + "\n"
    if args.check:
        ok = OUT.read_text() == text; print("OK" if ok else "DIFFERS"); return 0 if ok else 1
    if args.write:
        OUT.write_text(text)
    print(f"{len(cases)} cases, {len(text)} bytes"); return 0


if __name__ == "__main__":
    raise SystemExit(main())
