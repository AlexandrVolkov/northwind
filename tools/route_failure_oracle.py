"""C155: execute original 73F5 on a captured Boolean admission map and detect exact state cycles."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_MEM_WRITE
from unicorn.x86_const import *
from analyze_executable import analyze, read_le_objects, INNER_MZ
from verify_route_search import SearchOracle

REGISTERS = (
    UC_X86_REG_EAX,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDX,
    UC_X86_REG_ESI,
    UC_X86_REG_EDI,
    UC_X86_REG_EBP,
    UC_X86_REG_ESP,
    UC_X86_REG_EFLAGS,
)


class CycleOracle(SearchOracle):
    def __init__(self, code, assignments):
        self.dirty = set()
        self.seen = {}
        self.instructions = 0
        self.cycle = None
        super().__init__(code, assignments)
        self.cpu.hook_add(UC_HOOK_MEM_WRITE, self.write)

    def write(self, cpu, access, address, size, value, user_data):
        self.dirty.update(range(address // 4096, (address + size - 1) // 4096 + 1))

    def guard(self, cpu, address, size, user_data):
        self.instructions += 1
        super().guard(cpu, address, size, user_data)
        if address != self.CODE + 0x75A5:
            return
        digest = hashlib.sha256(struct.pack("<9I", *(cpu.reg_read(r) for r in REGISTERS)))
        for page in sorted(self.dirty):
            digest.update(struct.pack("<I", page))
            digest.update(cpu.mem_read(page * 4096, 4096))
        state = digest.hexdigest()
        point = dict(instructions=self.instructions, probes=len(self.trace) // 3)
        if state in self.seen:
            self.cycle = dict(
                address="LE:1:75A5",
                first=self.seen[state],
                repeated=point,
                state_sha256=state,
                written_pages=len(self.dirty),
                position=list(cpu.mem_read(0x274E, 2)),
            )
            cpu.emu_stop()
        else:
            self.seen[state] = point


def run(game, capture):
    grid = base64.b64decode(capture["admission"], validate=True)
    width, height = capture["width"], capture["height"]
    if len(grid) != width * height or set(grid) - {0, 1}:
        raise ValueError("invalid Boolean admission map")
    if hashlib.sha256(grid).hexdigest() != capture["admission_sha256"]:
        raise ValueError("admission checksum mismatch")
    # This fixture is 1x1: each captured permitted top-left is exactly one free terrain cell.
    # The original 7D4C is executed, not replaced by a callback or a route implementation.
    if capture["footprint"] != [1, 1] or capture["windowed"] is not True:
        raise ValueError("this oracle requires a windowed 1x1 fixture")
    source, code = analyze(game)
    oracle = CycleOracle(code, source["fs_assignments"])
    _, objects = read_le_objects((game / "NORWIND.EXE").read_bytes(), INNER_MZ)
    oracle.cpu.mem_write(0x19C7, objects[1]["payload"][0x19C7:0x19E0])
    case = dict(
        name="captured-contour",
        size=[width, height],
        footprint=[1, 1],
        start=capture["start"],
        target=capture["target"],
        blocked=bytes(0 if value else 1 for value in grid).hex(),
    )
    returned = None
    try:
        _, route, found = oracle.search(case)
        returned = dict(found=found, length=len(route))
    except ValueError:
        if oracle.cycle is None:
            raise
    return dict(
        source_sha256=source["source_sha256"]["NORWIND.EXE"],
        admission_sha256=capture["admission_sha256"],
        start=case["start"],
        target=case["target"],
        cycle=oracle.cycle,
        returned=returned,
        instructions=oracle.instructions,
        probes=len(oracle.trace) // 3,
        scope="original 73F5 + 7D4C on the captured Boolean map, not an x86 verification of the live movement adapter",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", required=True, type=Path)
    parser.add_argument("--capture", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = run(args.game, json.loads(args.capture.read_text()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
