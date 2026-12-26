"""C135. Count actual decisions, successful transfers and notifications over 40,000 world steps."""

from pathlib import Path
import json
import sys
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX
from campaign_runtime import initializer, run
from verify_campaign_marks import BASE
from campaign_frame_trace import PLAYERS
import verify_campaign_revisit as core


def watch(game, mission):
    result = dict(map=mission, player=PLAYERS.get(mission, 0), checks=0, attempts=[], transfers=[])
    setup = initializer(game)

    def initialize(cpu, case):
        setup(cpu, case)
        cpu.mem_write(0x30000, bytes(4096))
        cpu.mem_write(0x1972, bytes([result["player"]]))

    def observe(cpu, state, case, player, place):
        run(cpu, 0x1E6C2)

        def clock():
            return int.from_bytes(cpu.mem_read(0x1CA9, 4), "little")

        def trace(c, pc, size, data):
            if pc == BASE + 0x1189C:
                result["checks"] += 1
            elif pc == BASE + 0x117C5:
                result["attempts"].append([clock(), c.reg_read(UC_X86_REG_EAX) & 255])
            else:
                result["transfers"].append(
                    [clock(), c.reg_read(UC_X86_REG_EAX) & 65535, c.reg_read(UC_X86_REG_EBX) & 255]
                )

        for at in (0x1189C, 0x117C5, 0x11886):
            cpu.hook_add(UC_HOOK_CODE, trace, begin=BASE + at, end=BASE + at)
        for step in range(0, 40000, 1000):
            run(cpu, 0x11087, eax=1000, count=0)
            if clock() != step + 1000:
                raise ValueError((mission, step, clock()))
        result["steps"] = clock()
        return False

    core.generate(game, players=(result["player"],), route=(mission,), initialize=initialize, observe=observe)
    return result


if __name__ == "__main__":
    for m in map(int, sys.argv[2:]):
        print(json.dumps(watch(Path(sys.argv[1]), m)), flush=True)
