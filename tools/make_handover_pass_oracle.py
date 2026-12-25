#!/usr/bin/env python3
"""D1BA inside the object pass 42BB: what the old record of a handed-over object does until 98DB takes it off (docs/handover-pass.md).

G87 (tools/make_handover_tail_oracle.py) calls D1BA by hand on a blank record. Here NORWIND.EXE runs the real ways to D1BA with the DAT and WRK of the armies 1 and 2:
  capture  a soldier at the entry of the building: CB77 takes him in, holds him 32h updates, CC19 hands the building over in the middle of the building's own turn;
  crew     a soldier at a catapult: 8917 takes him in and 89EA hands the machine over to his owner (to the same owner too);
  given    D1BA between two passes (11C73, B319 and 25C7 do it in the turn of another object): buildings in several states, units, and the leader with 44C0 after every pass.
Only the sound, the fog (813E) and the effect pool (9727: the calls are written down) are stubs.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from make_handover_tail_oracle import ARMIES, AX, BLOCKS, CODE, DEFAULT_GAME, FS, HEIGHT, PLANES, POOL, SI, UC_HOOK_CODE, WIDTH, Harness  # noqa: E402
from unicorn.x86_const import UC_X86_REG_EBX as BX, UC_X86_REG_ECX as CX, UC_X86_REG_EDX as DX  # noqa: E402

OUT = ROOT / "tests" / "fixtures" / "handover-pass.json"
ARMY1 = ARMIES + 0x20000
SOLDIER = 1
KEEP = 14


class World(Harness):
    def __init__(self, game: Path) -> None:
        super().__init__(game)
        self.dats = [self.army_dat, (game / "ARMY__01.DAT").read_bytes()[2:]]
        wrk = (game / "ARMY__01.WRK").read_bytes()
        self.cpu.mem_write(ARMY1, self.dats[1]); self.cpu.mem_write(ARMY1 + 0x8000, wrk)
        self.w32(0x6CA + 0x56 + 4, ARMY1); self.w32(0x6CA + 0x56 + 9, ARMY1 + 0x8000)
        self.calls: list[list[int]] = []; self.handed: list[int] = []; self.messages: list[list[int]] = []; self.seen: list[list[int]] = []
        self.pass_no = 0
        reg = self.cpu.reg_read
        self.cpu.hook_add(UC_HOOK_CODE, lambda *_: self.calls.append([self.pass_no, reg(AX) & 0xFF, reg(BX) & 0xFFFF, reg(CX), reg(DX), reg(SI) - POOL]), begin=CODE + 0x9727, end=CODE + 0x9727)
        self.cpu.hook_add(UC_HOOK_CODE, lambda *_: self.handed.append(self.pass_no), begin=CODE + 0xD1BA, end=CODE + 0xD1BA)
        self.cpu.hook_add(UC_HOOK_CODE, lambda *_: self.messages.append([self.pass_no, reg(AX) & 0xFFFF, reg(BX) & 0xFF]), begin=CODE + 0xEDD5, end=CODE + 0xEDD5)
        self.cpu.hook_add(UC_HOOK_CODE, lambda *_: self.seen.append([self.pass_no, reg(AX), reg(BX)]), begin=CODE + 0xA320, end=CODE + 0xA320)
        for stub in (0xEDD5, 0xA320):
            self.cpu.mem_write(CODE + stub, b"\xc3")

    def template(self, army: int, index: int) -> bytes:
        return self.dats[army][index * 0xAB:(index + 1) * 0xAB]

    def put(self, owner: int, army: int, index: int, x: int, y: int, **fields: int) -> int:
        """A finished object: the record A758 leaves (8815 frame, condition, mask +20), its footprint by 43E5 itself."""
        t = self.template(army, index); size = t[0]; part = 0x97A + 0xF5 * owner; off = self.r32(part + 9)
        self.w32(part + 9, off + size)
        r = bytearray(size)
        building = t[0x40] & 8
        r[0] = army; r[3] = owner; r[0x0E] = index
        struct.pack_into("<H", r, 1, struct.unpack_from("<H", t, 0x48)[0] + (t[0x4A] if building else 0))
        struct.pack_into("<I", r, 4, x); struct.pack_into("<I", r, 8, y); struct.pack_into("<I", r, 0x10, size)
        r[0x19] = r[0x1A] = t[0x45]
        if size > 0x20:
            r[0x20] = 0xFF
        for name, value in fields.items():
            at = int(name[1:], 16); width = 4 if at in (0x1C, 0x24) and building else 2 if at == 0x17 else 1
            r[at:at + width] = value.to_bytes(width, "little")
        self.cpu.mem_write(POOL + off, bytes(r))
        self.w32(0x1C49, self.table(army) + index * 0xAB); self.cpu.mem_write(0x273F, t[3:5])
        self.call(0x43E5, eax=off, esi=POOL + off, edi=self.table(army) + index * 0xAB)
        return off

    def entry(self, army: int, index: int, x: int, y: int) -> tuple[int, int]:
        """The point where a visitor stands (C4CD): the cell of DAT[53], DAT[54], or one left of the footprint when they are 0."""
        t = self.template(army, index); dx, dy = struct.unpack_from("bb", t, 0x53)
        if not dx and not dy:
            dx, dy = -(t[3] * 16 + 16), 0
        return ((x + dx) >> 5) * 32 + 16, ((y + dy) >> 5) * 32 + 16

    @staticmethod
    def table(army: int) -> int:
        return ARMY1 if army else ARMIES

    def step(self) -> None:
        self.pass_no += 1
        self.cpu.mem_write(0x1C4F, b"\x01"); self.call(0x42BB)

    def give(self, off: int, owner: int) -> int:
        r = bytes(self.cpu.mem_read(POOL + off, 0x10)); at = self.table(r[0]) + r[0x0E] * 0xAB
        self.w32(0x1C49, at); self.cpu.mem_write(0x273F, bytes(self.cpu.mem_read(at + 3, 2)))
        self.call(0xD1BA, eax=owner, esi=POOL + off, edi=at)
        return self.cpu.reg_read(SI) - POOL

    def knock(self, off: int, man: int) -> None:
        """8D47: the visitor who has come marks himself and the object he enters with 40h (C5D0 looks for the mark when the object has no entry cell)."""
        for at in (off, man):
            flags = struct.unpack("<H", bytes(self.cpu.mem_read(POOL + at + 0x17, 2)))[0]
            self.cpu.mem_write(POOL + at + 0x17, struct.pack("<H", flags | 0x40))

    def record(self, off: int, size: int) -> str:
        return bytes(self.cpu.mem_read(POOL + off, size)).hex()

    def stats(self, owner: int) -> list[int]:
        b = BLOCKS + 0x1A35 * owner
        return [self.r32(b + 0x19F5), self.r32(b + 0x19F9)]

    def refs(self, off: int) -> int:
        raw = struct.unpack(f"<{WIDTH * HEIGHT * 3}I", bytes(self.cpu.mem_read(PLANES, WIDTH * HEIGHT * 12)))
        return raw.count(off)


def follow(w: World, off: int, size: int, old_owner: int, new_owner: int, passes: int, after=None) -> list[dict]:
    rows = []
    def row() -> None:
        chains = [w.chain_offsets(p) for p in range(2)]
        rows.append({"pass": w.pass_no, "old": w.record(off, size), "in_chain": off in chains[old_owner], "chains": chains, "refs": w.refs(off), "stats": w.stats(old_owner), "new_stats": w.stats(new_owner)})
    row()
    for _ in range(passes):
        w.step()
        if after:
            after()
        row()
    return rows


def finish(w: World, name: str, army: int, index: int, old_owner: int, new_owner: int, off: int, new: int, rows: list[dict], first: int) -> dict:
    return {"name": name, "army": army, "template": index, "old_owner": old_owner, "new_owner": new_owner, "old_place": off, "new_place": new, "handed": w.handed, "first_pass": first,
            "effects": [c for c in w.calls if c[0] >= first], "messages": w.messages, "views": w.seen, "rows": rows}


def capture(game: Path, army: int, index: int, old_owner: int, new_owner: int) -> dict:
    w = World(game); t = w.template(army, index); x, y = 12 * 32 + t[3] * 16, 12 * 32 + t[4] * 16
    off = w.put(old_owner, army, index, x, y, **({"_24": 5 << 11, "_23": 1} if (army, index) == (0, 6) else {}))
    man = w.put(new_owner, 0, SOLDIER, *w.entry(army, index, x, y))
    size = t[0]; rows: list[dict] = []; before = w.record(off, size)
    while not w.handed:
        if w.pass_no == 0:
            w.knock(off, man)
        before = w.record(off, size); w.step()
        if w.pass_no > 0x50:
            raise RuntimeError(f"{army}/{index}: no capture, {w.record(off, size)}")
    first = w.pass_no; new = w.chain_offsets(new_owner)[-1]
    rows = follow(w, off, size, old_owner, new_owner, KEEP)
    out = finish(w, f"capture {army}/{index} {old_owner}->{new_owner}", army, index, old_owner, new_owner, off, new, rows, first)
    out |= {"kind": "capture", "before": before, "man": man, "copy": w.record(new, size)}
    return out


def crew(game: Path, old_owner: int, new_owner: int) -> dict:
    w = World(game); index = 16; t = w.template(0, index)
    off = w.put(old_owner, 0, index, 12 * 32 + 16, 12 * 32 + 16, _31=0xFF, _0f=7)
    man = w.put(new_owner, 0, SOLDIER, 13 * 32 + 16, 12 * 32 + 16)
    size = t[0]; before = w.record(off, size)
    while not w.handed:
        w.knock(off, man); before = w.record(off, size); w.step()
        if w.pass_no > 0x20:
            raise RuntimeError(f"no crew: {w.record(off, size)}")
    first = w.pass_no; new = w.chain_offsets(new_owner)[-1]
    rows = follow(w, off, size, old_owner, new_owner, KEEP)
    out = finish(w, f"crew {old_owner}->{new_owner}", 0, index, old_owner, new_owner, off, new, rows, first)
    return out | {"kind": "crew", "before": before, "man": man, "copy": w.record(new, size)}


def given(game: Path, name: str, army: int, index: int, old_owner: int, new_owner: int, leader: bool = False, visitor: bool = False, **fields: int) -> dict:
    w = World(game); t = w.template(army, index); x, y = 12 * 32 + t[3] * 16, 12 * 32 + t[4] * 16
    off = w.put(old_owner, army, index, x, y, **fields); size = t[0]
    if visitor:
        w.put(old_owner, 0, SOLDIER, *w.entry(army, index, x, y))
    if leader:
        w.w32(0x1974, POOL + off); w.cpu.mem_write(0x1972, bytes([old_owner])); w.w32(0x1CAD, 0xFFFFFFFF); w.cpu.mem_write(0x1EC6, b"\x00")
    before = w.record(off, size); new = w.give(off, new_owner); copy = w.record(new, size); lead = []
    def after() -> None:
        if leader:
            w.call(0x44C0); lead.append([w.pass_no, w.r32(0x1974) - POOL if w.r32(0x1974) else -1, w.cpu.mem_read(0x1CCB + 0x16 * old_owner, 1)[0], w.r32(0x1CAD)])
    rows = follow(w, off, size, old_owner, new_owner, KEEP, after)
    return finish(w, f"given {name} {old_owner}->{new_owner}", army, index, old_owner, new_owner, off, new, rows, 1) | {"kind": "given", "before": before, "copy": copy, "leader": lead}


def build(game: Path) -> list[dict]:
    cases = [capture(game, a, i, o, 1 - o) for a, i in ((0, 4), (0, 6), (0, 13), (1, 10), (1, 13)) for o in (0, 1)]
    cases += [crew(game, 0, 1), crew(game, 1, 0), crew(game, 0, 0), crew(game, 1, 1)]
    for o in (0, 1):
        n = 1 - o
        cases += [given(game, "castle", 0, 2, o, n), given(game, "castle decayed", 0, 2, o, n, _19=60, _1a=60, _16=9),
                  given(game, "barracks", 0, 3, o, n), given(game, "castle recruiting", 0, 2, o, n, _14=4, _0f=1),
                  given(game, "castle demolished", 0, 2, o, n, _14=5), given(game, "sawmill built", 0, 4, o, n, _14=1, _0f=0x24, _17=0x100, _19=30, _1a=30, _16=3),
                  given(game, "sawmill repaired", 0, 4, o, n, _19=50, _1a=50, _0f=1, _16=1), given(game, "mine", 0, 6, o, n, _24=5 << 11, _23=1),
                  given(game, "mine visited", 0, 6, o, n, visitor=True, _24=5 << 11, _23=1, _17=0x40), given(game, "tower", 0, 13, o, n), given(game, "farm", 0, 5, o, n), given(game, "house", 0, 12, o, n),
                  given(game, "worker", 0, 8, o, n), given(game, "soldier", 0, SOLDIER, o, n), given(game, "soldier struck", 0, SOLDIER, o, n, _19=3, _1a=3, _17=0x10),
                  given(game, "catapult", 0, 16, o, n, _31=1, _0f=7), given(game, "catapult struck", 0, 16, o, n, _31=1, _0f=7, _17=0x10), given(game, "leader", 0, 20, o, n, leader=True)]
    return cases


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME); parser.add_argument("--write", action="store_true"); parser.add_argument("--check", action="store_true"); parser.add_argument("--show", action="store_true")
    args = parser.parse_args()
    cases = build(args.game)
    if args.show:
        for c in cases:
            signed = [struct.unpack("b", bytes.fromhex(r["old"])[0x19:0x1A])[0] for r in c["rows"]]
            gone = next((r["pass"] for r in c["rows"] if not r["in_chain"]), None)
            print(f"{c['name']:<34} handed {c['handed']} +19 {signed[:9]} gone {gone} effects {[(e[0], hex(e[1]), hex(e[2]), e[5] == c['old_place']) for e in c['effects']]} stats {c['rows'][0]['stats']}->{c['rows'][-1]['stats']} {c.get('leader', [])[:2]} {c['messages']}")
    text = json.dumps({"generator": "tools/make_handover_pass_oracle.py", "cases": cases}, separators=(",", ":")) + "\n"
    if args.check:
        ok = OUT.read_text() == text; print("OK" if ok else "DIFFERS"); return 0 if ok else 1
    if args.write:
        OUT.write_text(text)
    print(f"{len(cases)} cases, {len(text)} bytes"); return 0


if __name__ == "__main__":
    raise SystemExit(main())
