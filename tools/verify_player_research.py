"""C144. Player research options from A716/A6AE and targeted items from LE:3."""

import argparse
from itertools import permutations
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESI
from analyze_executable import INNER_MZ, analyze, read_le_objects
from forestry_source import source_constants
from verify_tech import TechOracle

ROOT = Path(__file__).resolve().parents[1]
EVENTS = [(2, 0), (3, 200)]


def generate(game):
    report, code = analyze(game)
    host = TechOracle(code, report["fs_assignments"], source_constants(game))
    cpu = host.cpu
    raw = (game / "ARMY__02.TRE").read_bytes()
    cases = []
    for owner in range(3):
        tree = host.WRK + 0x400 * owner
        cpu.mem_write(0x6CA + 2 * 0x56 + 0x15 + 4 * owner, struct.pack("<I", tree))
        cpu.mem_write(host.POOL + 0x100, bytes([2, 0, 0, owner]))

        def complete(kind, index):
            host.mode, host.boundary = "tech", None
            cpu.reg_write(UC_X86_REG_ESI, host.POOL + 0x100)
            cpu.reg_write(UC_X86_REG_EAX, index | kind << 8)
            host.run(host.CODE + 0xA6AE)

        def options():
            host.mode, host.boundary = "tech", None
            cpu.reg_write(UC_X86_REG_EAX, owner | 0x200)
            host.run(host.CODE + 0xA716)
            count = cpu.reg_read(UC_X86_REG_EAX) & 255
            rows = cpu.mem_read(0x1F45, count * 16)
            return [[rows[i + 1], struct.unpack_from("<I", rows, i + 7)[0]] for i in range(0, len(rows), 16)]

        for mask in range(4):
            cpu.mem_write(tree, raw)
            for bit, event in enumerate(EVENTS):
                if mask & (1 << bit):
                    complete(*event)
            initial = bytes(cpu.mem_read(tree, len(raw)))
            for order in permutations([item for item, _ in options()]):
                cpu.mem_write(tree, initial)
                states = [options()]
                for item in order:
                    complete(0, item)
                    states.append(options())
                cases.append(dict(owner=owner, mask=mask, order=list(order), states=states))

    ds = read_le_objects((game / "NORWIND.EXE").read_bytes(), INNER_MZ)[1][2]["payload"]
    items = []
    for code in range(1, 36):
        at = 0x4191 + 25 * code
        mode = ds[at + 13]
        if mode in (1, 2):
            handler, ptr = struct.unpack_from("<II", ds, at + 4)
            name = ds[ptr : ds.index(b"\xff", ptr)].decode("cp866")
            items.append(dict(code=code, mode=mode, handler=f"{handler:X}", name=name))
    return dict(events=[list(event) for event in EVENTS], cases=cases, items=items)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, default=ROOT / "tests/fixtures/player-research.json")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    data = generate(args.game)
    if args.check:
        if data != json.loads(args.fixture.read_text()):
            raise SystemExit("C144 reference changed")
    else:
        args.fixture.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(len(data["cases"]), data["cases"][:2], data["items"])
