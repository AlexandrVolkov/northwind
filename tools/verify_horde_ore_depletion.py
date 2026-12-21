#!/usr/bin/env python3
"""C111: six short depletion scenarios; real 8F70, receiver validation and handoff.

Movement completion is an explicit harness input (one-tick move to the requested
cell). A native 9653 step completes the harness turn request. 8B0F is recorded;
its route-side effect and the full motion/tick scheduler are outside this proof.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESI
from verify_horde_ore_cycle import HordeOreOracle, WORKER, MINE, CASTLE
from analyze_executable import read_le_objects, INNER_MZ


class DepletionOracle(HordeOreOracle):
    def guard(self, cpu, address, size, user_data):
        if address == self.CODE + 0x8F70:
            self.approaches += 1
        if address == self.CODE + 0x8FFD:
            self.handoffs += 1
        super().guard(cpu, address, size, user_data)

    RANGES = {
        "cycle": (
            HordeOreOracle.RANGES["cycle"][0]
            + [
                (0x8F70, 0x902F),
                (0x8A7F, 0x8A9F),
                (0x8DB0, 0x8E0E),
                (0x8BEA, 0x8C1E),
                (0x8C98, 0x8CBB),
                (0x960B, 0x9688),
                (0x9B86, 0x9BF9),
                (0xD182, 0xD19C),
                (0xB3F7, 0xB47F),
                (0xB502, 0xB5AB),
                (0xCE9D, 0xCF07),
            ],
            [(0xA77, 0xCE3), (0x8000, 0x8620)],
        )
    }

    def __init__(self, game, mutation=None):
        super().__init__(game, mutation)
        del self.stubs[0x8F70]
        self.asides = 0

        def aside():
            self.asides += 1
            self.ret()

        self.stubs[0x8B0F] = aside
        self.cpu.mem_write(self.WRK + 0x8000, (game / "ARMY__02.WRK").read_bytes())
        self.put(0x6D3 + 2 * 0x56, self.WRK + 0x8000)
        _, objs = read_le_objects((game / "NORWIND.EXE").read_bytes(), INNER_MZ)
        self.cpu.mem_write(0x19D7, objs[1]["payload"][0x19D7:0x19E0])
        m = json.loads((Path(__file__).resolve().parents[1] / "assets/imported/map.json").read_text())
        self.props = bytes.fromhex(m["segment_properties_hex"])

    def initialize(self, c):
        super().initialize(c)
        self.approaches = self.handoffs = self.asides = 0
        self.put(0x18E6, 512, 512)
        self.put(self.POOL + MINE + 0x24, c["stock"])
        self.cpu.mem_write(self.POOL + MINE + 0x15, b"\x02")
        cells = [0] * 256
        for x, y in [(5, 5), (6, 5), (7, 5), (6, 6)]:
            cells[y * 16 + x] = c["cargo"] << 16
        self.terrain(16, 16, cells, self.props)

    def tick(self, c, tick):
        self.cpu.mem_write(0x19EA, bytes([tick & 255]))
        r = bytearray(self.raw(WORKER, 80))
        req = r[0x2D] >> 4
        if req == 2:
            struct.pack_into("<II", r, 4, (r[0x22] << 5) + 16, (r[0x23] << 5) + 16)
            r[0x2D] = 0
        elif req == 1:
            # native turn worker rather than a caller-supplied completion of 8F70
            self.cpu.mem_write(self.POOL + WORKER, bytes(r))
            self.put(0x1C49, self.pointer(1, r[0xE]))
            self.cpu.reg_write(UC_X86_REG_EAX, ((r[0x25] >> 3) & 7) << 8)
            self.call(0x9653, WORKER)
            r = bytearray(self.raw(WORKER, 80))
            r[0x2D] = 0
        self.cpu.mem_write(self.POOL + WORKER, bytes(r))
        self.put(0x1C49, self.pointer(1, r[0xE]))
        self.cpu.reg_write(UC_X86_REG_ESI, self.POOL + WORKER)
        self.cpu.reg_write(UC_X86_REG_EAX, 0x100)
        self.run(self.WRK + (0xA77 if r[0xE] == 15 else 0xC1C))
        r = self.raw(WORKER, 80)
        wx, wy = struct.unpack_from("<II", r, 4)
        self.cpu.mem_write(self.GRID, bytes(16 * 16 * 12))
        self.put(self.GRID + (256 + (wy >> 5) * 16 + (wx >> 5)) * 4, WORKER)
        for ref, k, entry in [(MINE, 6, 0xB47F), (CASTLE, 2, 0xCC7B)]:
            self.put(0x1C49, self.pointer(2, k))
            self.call(entry, ref)
        return (
            self.snapshot()
            + bytes(self.cpu.mem_read(self.MAP, 1024))
            + struct.pack("<III", self.approaches, self.handoffs, self.asides)
        )


def cases():
    return [
        dict(cargo=cargo, owner=owner, seed=seed, stock=stock, ticks=300)
        for cargo in [1, 2]
        for stock, owner, seed in [(1, 0, 0), (2048, 1, 255), (2148, 7, 0)]
    ]


def generate(game, mutation=None):
    o = DepletionOracle(game, mutation)
    outputs = []
    for c in cases():
        o.initialize(c)
        frames = [hashlib.sha256(o.tick(c, t)).hexdigest() for t in range(c["ticks"])]
        mine = o.raw(MINE, 40)
        part = 0x97A + o.owner * 0xF5
        outputs.append(
            dict(
                case=c,
                frames=frames,
                final=dict(
                    stock=struct.unpack_from("<I", mine, 0x24)[0],
                    health=mine[0x19],
                    cells=list(struct.unpack("<256I", bytes(o.cpu.mem_read(o.MAP, 1024)))),
                    approaches=o.approaches,
                    handoffs=o.handoffs,
                    asides=o.asides,
                    gold=struct.unpack("<I", bytes(o.cpu.mem_read(part + 0x20, 4)))[0],
                    metal=struct.unpack("<I", bytes(o.cpu.mem_read(part + 0x18, 4)))[0],
                ),
            )
        )
    tables = {
        name: [o.WRK + at + struct.unpack_from("<i", o.wrk, at + i * 4)[0] for i in range(6)]
        for name, at in [("worker", 0xAE6), ("carrier", 0xC7D)]
    }
    return dict(
        format_version=1,
        tables=tables,
        random_values=o.constants["random_values"],
        cases=outputs,
        source_sha256={
            name: hashlib.sha256((game / name).read_bytes()).hexdigest()
            for name in ["NORWIND.EXE", "ARMY__01.DAT", "ARMY__01.WRK", "ARMY__02.DAT", "ARMY__02.WRK"]
        },
        properties_sha256=hashlib.sha256(o.props).hexdigest(),
        templates_sha256={
            f"{a}:{i}": hashlib.sha256(o.template(a, i)).hexdigest()
            for a, i in [(1, 15), (1, 17), (2, 6), (2, 2)]
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    f = generate(a.game)
    a.fixture.write_text(json.dumps(f) + "\n", encoding="utf-8")
    print(
        json.dumps(
            [
                dict(case=r["case"], final={k: v for k, v in r["final"].items() if k != "cells"})
                for r in f["cases"]
            ]
        )
    )
