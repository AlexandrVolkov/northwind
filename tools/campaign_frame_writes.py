"""Replay to first C130 differences, report the last x86 write to each differing byte."""

from pathlib import Path
import sys
import json
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.x86_const import UC_X86_REG_EIP
from campaign_frame_trace import capture, PLAYERS, BASE
from campaign_group_report import compare


def trace(game, mission):
    found = compare(mission)
    targets = {k: (n, d.split()[0]) for k, (n, d) in found.items() if n and "+" in d}
    step = [0]
    result = {}

    def observe(read, u, width):
        step[0] += 1

    def install(cpu, u):
        for key, (end, loc) in targets.items():
            ref, offset = loc.split("+")
            i = int(ref)
            starts = {
                "units": u(0x6AA) + i,
                "buildings": u(0x6AA) + i,
                "effects": u(0x6B2) + 34 * i,
                "participants": 0x97A + 245 * i,
                "squads": u(0x6BA) + i * 0x1A35 + 0x9DF,
                "fog": u(0x18DA),
            }
            at = starts[key] + int(offset, 16)
            result[key] = [0, "loaded", cpu.mem_read(at, 1)[0]]

            def write(c, t, address, size, value, data, key=key, end=end, at=at):
                if step[0] <= end:
                    pc = c.reg_read(UC_X86_REG_EIP)
                    label = f"LE1:{pc-BASE:X}" if BASE <= pc < BASE + 0x40000 else hex(pc)
                    result[key] = [step[0], label, (value >> (8 * (at - address))) & 255]

            cpu.hook_add(UC_HOOK_MEM_WRITE, write, begin=at, end=at)

    capture(game, mission, max(n for n, d in targets.values()), observe, install)
    for k, (stepno, pc, value) in result.items():
        expected = int(found[k][1].split()[1].split("/")[0], 16)
        if expected != value:
            raise ValueError((mission, k, expected, value))
    return result


if __name__ == "__main__":
    for m in PLAYERS:
        print(json.dumps([m, trace(Path(sys.argv[1]), m)]), flush=True)
