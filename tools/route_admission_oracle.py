"""Execute original 7D4C for the local 1x1 admission inputs of a guarded route capture."""

import argparse
import json
from pathlib import Path
import struct

from unicorn.x86_const import *
from analyze_executable import analyze, read_le_objects, INNER_MZ
from verify_movement_admission import AdmissionOracle
from verify_route_search import DELTAS


def run(game, capture):
    if capture["footprint"] != [1, 1]:
        raise ValueError("only captured 1x1 footprints are supported")
    width, height = capture["width"], capture["height"]
    details = capture["admission_details"]
    template = bytes.fromhex(details["parameters"])
    record = bytearray.fromhex(capture["actor"]["record"])
    layer = record[0x0D] & 3
    if layer >= 3 or template[3:5] != b"\x01\x01":
        raise ValueError("invalid mover footprint or layer")
    source, code = analyze(game)
    oracle = AdmissionOracle(code, source["fs_assignments"])
    _, objects = read_le_objects((game / "NORWIND.EXE").read_bytes(), INNER_MZ)
    oracle.cpu.mem_write(0x19C7, objects[1]["payload"][0x19C7:0x19E0])
    oracle.prepare(width, height)
    # References and template selectors are relocated, not their admission fields.
    own_reference = capture["actor"]["Id"]
    references = {o["reference"]: (i + 1) * 256 for i, o in enumerate(details["objects"])}
    for i, obj in enumerate(details["objects"]):
        raw = bytearray.fromhex(obj["record"])
        raw[0], raw[0x0E] = 2, i + 1
        oracle.cpu.mem_write(oracle.POOL + references[obj["reference"]], bytes(raw))
        oracle.cpu.mem_write(oracle.DAT + (i + 1) * 171, bytes.fromhex(obj["template"])[:171])
    record[0], record[0x0E] = 2, 0
    oracle.cpu.mem_write(oracle.POOL + 1, bytes(record))
    oracle.cpu.mem_write(oracle.DAT, template[:171])
    oracle.cpu.mem_write(0x6CE + 2 * 0x56, struct.pack("<I", oracle.DAT))
    oracle.cpu.mem_write(0x1C49, struct.pack("<I", oracle.DAT))
    oracle.cpu.mem_write(0x2741, template[0x3F:0x40])
    oracle.cpu.mem_write(0x2750, bytes([layer]))
    oracle.cpu.mem_write(0x2794, struct.pack("<I", oracle.GRID + layer * width * height * 4))
    oracle.cpu.mem_write(0x273F, b"\x01\x01")
    oracle.cpu.mem_write(0x2748, bytes([height - 1, width - 1]))
    oracle.cpu.mem_write(0x18EE, struct.pack("<I", oracle.MAP))
    oracle.cpu.mem_write(0x18FE, struct.pack("<I", oracle.SEG))
    # Only the supplied candidate cells are read. Uncaptured map cells are never probed.
    for i, cell in enumerate(details["cells"]):
        x, y = cell["cell"]
        index = y * width + x
        oracle.cpu.mem_write(oracle.MAP + index * 4, struct.pack("<I", i))
        oracle.cpu.mem_write(oracle.SEG + i * 8, bytes.fromhex(cell["property"]))
        for plane, reference in enumerate(cell["occupied"]):
            if reference == own_reference and plane == layer:
                reference = 0  # The port ignores self; the original caller removes its footprint.
            relocated = references[reference] if reference else 0
            oracle.cpu.mem_write(
                oracle.GRID + (plane * width * height + index) * 4, struct.pack("<I", relocated)
            )
    results = []
    for cell in details["cells"]:
        x, y = cell["cell"]
        direction = cell["direction"]
        dx, dy = DELTAS[direction]
        oracle.cpu.mem_write(0x274E, bytes([(x - dx) & 255, (y - dy) & 255]))
        oracle.cpu.mem_write(0x2753, bytes([direction]))
        oracle.cpu.mem_write(0x2798, struct.pack("<I", cell["mask"]))
        oracle.cpu.mem_write(0x1F0A, b"\x00")
        oracle.cpu.reg_write(UC_X86_REG_ESI, oracle.POOL + 1)
        oracle.cpu.reg_write(UC_X86_REG_EAX, direction)
        oracle.cpu.reg_write(UC_X86_REG_EBX, 0)
        oracle.cpu.reg_write(UC_X86_REG_ECX, 0)
        oracle.execute(0x7D4C)
        flags = oracle.cpu.reg_read(UC_X86_REG_EFLAGS)
        actual = dict(
            cell=cell["cell"],
            code=oracle.cpu.reg_read(UC_X86_REG_EBX) & 255,
            hard_object=bool(flags & 1),
            allowed=bool(flags & 64),
        )
        if (
            actual["code"] != cell["probe_code"]
            or actual["hard_object"] != cell["hard_object"]
            or actual["allowed"] != (cell["probe_code"] != 255)
        ):
            raise ValueError(f"captured ProbeArea differs from x86: {actual}, expected {cell}")
        results.append(actual)
    return dict(
        source_sha256=source["source_sha256"]["NORWIND.EXE"],
        cells=results,
        scope="original 7D4C on captured local terrain/occupants; relocated references; self ignored; fire gate is outside this kernel",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.game, json.loads(args.capture.read_text()))
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(f"matched {len(result['cells'])} original admission probes")
