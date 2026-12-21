#!/usr/bin/env python3
"""C118: three missing mission-object schedules on real OBE records.

Shackled F64, prison FD1 and orb 488. Destruction/pickup is a deterministic
harness event. Allocator, deletion, claim and building upkeep are recorded
boundaries, not a proof of the child unit or the complete mission tick.
"""

import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import struct
from unicorn.x86_const import *
from analyze_executable import analyze
from forestry_source import source_constants
from verify_unit_scripts import UnitOracle

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [
    ("shackled", 2, 6, 3, 1, 20, 0xF64),
    ("shackled", 22, 6, 3, 1, 20, 0xF64),
    ("prison", 6, 6, 5, 1, 21, 0xFD1),
    ("orb", 5, 6, 36, 0, 28, 0x488),
]


def source(index, game=None):
    name, mission, slot, object_index, army, template, entry = SOURCES[index]
    scenario = json.loads((ROOT / f"assets/imported/maps/{mission:02}/scenario.json").read_text())
    participant = next(s for s in scenario["slots"] if s["slot_index"] == slot)
    obj = participant["objects"][object_index]
    if obj["template_file"] != f"ARMY__0{army}.DAT" or obj["template_index"] != template:
        raise ValueError("Mission source changed")
    raw = bytes.fromhex(obj["raw_record_hex"])
    if game:
        blob = (game / participant["object_file"]).read_bytes()
        at = obj["file_offset"]
        if blob[at : at + len(raw)] != raw:
            raise ValueError("Bundled OBE record differs from original file")
    return raw


def cases():
    return [
        dict(source=i, event_at=event, outcome=outcome, tick_base=phase, ticks=32)
        for i, event, outcome, phase in product(range(4), [0, 7, 15], [0, 1], [0, 125])
    ]


class MapEventOracle(UnitOracle):
    RANGES = {"unit": ([], [(0, 0x1100)])}

    def __init__(self, game, mutation=None):
        self.report, code = analyze(game)
        self.wrks = {army: (game / f"ARMY__0{army}.WRK").read_bytes() for army in [0, 1]}
        if mutation:
            army, at, old, new = mutation
            b = bytearray(self.wrks[army])
            if b[at] != old:
                raise ValueError("Mutation guard")
            b[at] = new
            self.wrks[army] = bytes(b)
        super().__init__(code, self.report["fs_assignments"], source_constants(game))
        self.mode = "unit"
        self.log = bytearray()
        self.removed = False
        self.frame = 0
        self.outcome = 0
        slots = {r["fs_slot"]: r["target_offset"] for r in self.report["fs_assignments"]}

        def remove():
            self.log.extend(b"M")
            self.removed = True
            self.ret()

        def redraw():
            self.log.extend(b"D")
            self.ret()

        def upkeep():
            self.log.extend(b"V")
            self.ret()

        def create():
            eax, ebx, ecx, edx = [
                self.cpu.reg_read(r) for r in [UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX]
            ]
            self.log.extend(
                b"C"
                + struct.pack("<BBBBII", eax & 255, (eax >> 8) & 255, ebx & 255, (ebx >> 8) & 255, ecx, edx)
            )
            flags = self.cpu.reg_read(UC_X86_REG_EFLAGS) & ~64
            self.ret(edi=self.POOL + 0x600, eflags=flags | (64 if self.outcome else 0))

        def claim():
            self.log.extend(
                b"Q"
                + struct.pack(
                    "<IIH",
                    self.cpu.reg_read(UC_X86_REG_EAX),
                    self.cpu.reg_read(UC_X86_REG_EBX),
                    self.cpu.reg_read(UC_X86_REG_ECX) & 65535,
                )
            )
            self.ret(eax=int(not self.outcome and self.frame < 2))

        self.stubs = {
            slots[0x15]: remove,
            slots[0x1D]: redraw,
            slots[0x8D]: upkeep,
            slots[0x45]: create,
            slots[0x157]: claim,
        }

    def initialize(self, c, game):
        self.case = c
        self.removed = False
        self.log.clear()
        self.outcome = c["outcome"]
        raw = source(c["source"], game)
        self.cpu.mem_write(self.POOL + 0x800, raw + bytes(80 - len(raw)))
        self.cpu.mem_write(self.POOL + 0x600, bytes([0xA5]) * 64)
        army = SOURCES[c["source"]][4]
        self.cpu.mem_write(self.WRK, self.wrks[army])
        self.cpu.ctl_flush_tb()
        self.cpu.mem_write(self.DAT, (game / f"ARMY__0{army}.DAT").read_bytes()[2:])
        self.calls = dict(remove=0, create=0, claim=0)

    def invoke(self, ah):
        self.cpu.reg_write(UC_X86_REG_ESI, self.POOL + 0x800)
        self.cpu.reg_write(UC_X86_REG_EDI, self.DAT + SOURCES[self.case["source"]][5] * 171)
        for reg in [UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX]:
            self.cpu.reg_write(reg, 0)
        self.cpu.reg_write(UC_X86_REG_EAX, ah << 8)
        self.run(self.WRK + SOURCES[self.case["source"]][6])
        if (
            self.cpu.reg_read(UC_X86_REG_EIP) != self.STOP
            or self.cpu.reg_read(UC_X86_REG_ESP) != self.STACK + 0xF04
        ):
            raise AssertionError("Mission WRK did not return cleanly")
        return self.cpu.reg_read(UC_X86_REG_EAX) & 65535

    def tick(self, tick):
        self.log.clear()
        self.frame = tick
        result = 0
        self.cpu.mem_write(self.FS + 0x10, bytes([(self.case["tick_base"] + tick) & 255]))
        if not self.removed:
            if tick == self.case["event_at"]:
                if SOURCES[self.case["source"]][0] == "orb":
                    result = self.invoke(8)
                else:
                    self.cpu.mem_write(self.POOL + 0x800 + 0x19, bytes(1))
            self.invoke(1)
        return (
            bytes(self.cpu.mem_read(self.POOL + 0x800, 80))
            + bytes(self.cpu.mem_read(self.POOL + 0x600, 64))
            + bytes([self.removed])
            + struct.pack("<H", result)
            + bytes(self.log)
        )


def generate(game, mutation=None):
    o = MapEventOracle(game, mutation)
    rows = []
    for c in cases():
        o.initialize(c, game)
        frames = [hashlib.sha256(o.tick(t)).hexdigest() for t in range(c["ticks"])]
        rows.append(
            dict(
                case=c,
                frames=frames,
                removed=o.removed,
                child31=bytes(o.cpu.mem_read(o.POOL + 0x600 + 0x31, 1))[0],
            )
        )
    return dict(
        format_version=1,
        sources=[
            dict(
                kind=n,
                map=m,
                slot=s,
                object_index=i,
                army=a,
                template=k,
                entry=e,
                record_sha256=hashlib.sha256(source(j, game)).hexdigest(),
            )
            for j, (n, m, s, i, a, k, e) in enumerate(SOURCES)
        ],
        cases=rows,
        source_sha256={
            name: hashlib.sha256((game / name).read_bytes()).hexdigest()
            for name in ["NORWIND.EXE", "ARMY__00.WRK", "ARMY__01.WRK", "ARMY__00.DAT", "ARMY__01.DAT"]
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    f = generate(a.game)
    a.fixture.write_text(json.dumps(f) + "\n", encoding="utf-8")
    print(f'{len(f["cases"])} mission cases / {sum(len(r["frames"]) for r in f["cases"])} snapshots')
