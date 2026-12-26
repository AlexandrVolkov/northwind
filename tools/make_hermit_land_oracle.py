#!/usr/bin/env python3
"""FS:163 = 11C1A: the objects on the land of a hermit, and what his script makes of them (docs/hermit-land.md).

The land is the territory of his participant, the corners +63..+66 of its block (1EAA5..1EABE); D7B1 lists everything that stands on the three planes there. NORWIND.EXE runs 11C1A over objects of several participants, then the tail of
the hermit's script (ARMY__03.WRK, at [19EA] = 0) writes the mask of the trespassers into +4B: Rufin, Onis and Irvil count buildings, Kevin, Garik, Magus and Kochet everything but the buildings with the bit 20h.
"""
from __future__ import annotations

import argparse
import json
import random
import struct
from pathlib import Path

from make_handover_pass_oracle import ARMIES, BLOCKS, DEFAULT_GAME, HEIGHT, POOL, ROOT, SI, WIDTH, World
from make_handover_tail_oracle import FS, STACK
from unicorn.x86_const import UC_X86_REG_EDI as DI, UC_X86_REG_ESP as SP

OUT = ROOT / "tests" / "fixtures" / "hermit-land.json"
ARMY3 = ARMIES + 0x40000
# The scripts that look at the land: the template, the test of [19EA] and the place after the tail. Miron (16) and Efil (20) have no such tail.
BUILDINGS = {13: (0xCC2, 0xD19), 14: (0x119A, 0x11F1), 15: (0x15CB, 0x1622)}
EVERYTHING = {17: (0x1C7C, 0x1CCC), 18: (0x1E77, 0x1EC7), 19: (0x201B, 0x206B), 21: (0x261A, 0x266A)}
KINDS = ((0, 1), (0, 8), (0, 4), (0, 5), (0, 7), (0, 9), (0, 13), (0, 14), (0, 20), (1, 7), (1, 10), (1, 11))


def case(game: Path, seed: int) -> dict:
    rnd = random.Random(seed); w = World(game); objects = []; taken: set[tuple[int, int]] = set(); hermit = seed % 2
    left, top = rnd.randrange(2, 14), rnd.randrange(2, 14); right, bottom = left + rnd.randrange(3, 16), top + rnd.randrange(3, 16)
    if seed == 0:
        left = top = right = bottom = 0
    w.cpu.mem_write(BLOCKS + 0x1A35 * hermit + 0x63, bytes([left, top, right, bottom]))
    for _ in range(14):
        army, index = rnd.choice(KINDS); t = w.template(army, index); cw, ch = t[3], t[4]; cx, cy = rnd.randrange(1, WIDTH - 1 - cw), rnd.randrange(1, HEIGHT - 1 - ch)
        cells = {(x, y) for x in range(cx - 1, cx + cw + 1) for y in range(cy - 1, cy + ch + 1)}
        if cells & taken:
            continue
        taken |= cells; low = struct.unpack("b", t[0x46:0x47])[0]
        health = rnd.choice([t[0x45], t[0x45], max(low, 0), max(low, 0) + 1]); owner = rnd.randrange(2)
        building = t[0x40] & 8
        x, y = (cx * 32 + (cw // 2) * 32 + 16, cy * 32 + (ch // 2) * 32 + 16) if building else (cx * 32 + 16, cy * 32 + 16)
        off = w.put(owner, army, index, x, y, _19=health, _1a=health)
        objects.append({"army": army, "template": index, "owner": owner, "x": x, "y": y, "health": health, "off": off})
    # The hermit himself stands nowhere on the planes: his record lies behind the chains.
    script = ARMY3 + 0x8000; w.cpu.mem_write(script, (game / "ARMY__03.WRK").read_bytes()); at = POOL + 0x38000; w.cpu.mem_write(at, bytes(77)); w.cpu.mem_write(at + 3, bytes([hermit]))
    w.call(0x11C1A, esi=at); edi = w.cpu.reg_read(DI); listed = []
    while (v := w.r32(edi)) != 0:
        listed.append(next(k for k, o in enumerate(objects) if POOL + o["off"] == v)); edi += 4
    w.cpu.mem_write(0x19EA, b"\0"); w.cpu.mem_write(FS + 0x10, b"\0"); masks = {}
    for template, (begin, end) in (BUILDINGS | EVERYTHING).items():
        w.cpu.mem_write(at + 0x4B, b"\xff\xff"); w.cpu.reg_write(SI, at); w.cpu.reg_write(SP, STACK); w.cpu.emu_start(script + begin, script + end, count=200000)
        if w.cpu.reg_read(SI) != at:
            raise RuntimeError(f"{template}: the tail did not end")
        masks[template] = w.cpu.mem_read(at + 0x4B, 1)[0]
    if len({masks[t] for t in BUILDINGS}) != 1 or len({masks[t] for t in EVERYTHING}) != 1:
        raise RuntimeError(f"the scripts of one kind differ: {masks}")
    return {"hermit": hermit, "land": [left, top, right, bottom], "objects": [{k: v for k, v in o.items() if k != "off"} for o in objects], "listed": listed, "buildings": masks[13], "everything": masks[19]}


def build(game: Path) -> list[dict]:
    return [case(game, seed) for seed in range(40)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME); parser.add_argument("--write", action="store_true"); parser.add_argument("--check", action="store_true"); parser.add_argument("--show", action="store_true")
    args = parser.parse_args(); cases = build(args.game)
    if args.show:
        for c in cases:
            print(c["hermit"], c["land"], len(c["objects"]), c["listed"], c["buildings"], c["everything"])
    text = json.dumps({"generator": "tools/make_hermit_land_oracle.py", "cases": cases}, separators=(",", ":")) + "\n"
    if args.check:
        ok = OUT.read_text() == text; print("OK" if ok else "DIFFERS"); return 0 if ok else 1
    if args.write:
        OUT.write_text(text)
    print(f"{len(cases)} cases, {len(text)} bytes"); return 0


if __name__ == "__main__":
    raise SystemExit(main())
