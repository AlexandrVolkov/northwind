"""C135. Execute 1188F, including real failed recipient search on a populated map."""

import json
import struct
import sys
from pathlib import Path
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX
from campaign_runtime import initializer, run
from verify_campaign_marks import BASE
import verify_campaign_revisit as core


def capture(game):
    rows = []

    def observe(cpu, state, case, player, place):
        run(cpu, 0x1E6C2)

        def u(a):
            return int.from_bytes(cpu.mem_read(a, 4), "little")

        def put(a, v):
            cpu.mem_write(a, struct.pack("<I", v))

        ai = u(0x6BA)
        count = cpu.mem_read(0x6C6, 1)[0]
        table = cpu.mem_read(0x297E, 256)
        hits = []

        def enter(c, pc, size, data):
            hits.append(c.reg_read(UC_X86_REG_EAX) & 255)

        cpu.hook_add(UC_HOOK_CODE, enter, begin=BASE + 0x117C5, end=BASE + 0x117C5)
        for i in range(count):
            block = ai + i * 0x1A35
            put(block + 0x19F1, 2000)
            put(block + 0x73, 0)
            cpu.mem_write(block + 5, b"\x01")

        def trial(value, relation=0, other=2000, flag=0, counter=0, tick=0, hit=False):
            hits.clear()
            put(ai + 0x19F1, value)
            put(ai + 0x73, counter)
            put(ai + 0x1A35 + 0x19F1, other)
            cpu.mem_write(ai + 0x1A35 + 5, bytes([flag]))
            cpu.mem_write(0x97A + 0xB9, bytes([0, relation]) + bytes(14))
            index = next(i for i, b in enumerate(table) if (b & 63 == 0) == hit)
            cpu.mem_write(0x19EA, bytes([tick, index]))
            run(cpu, 0x1188F)
            rows.append(
                dict(
                    value=value,
                    relation=relation,
                    other=other,
                    flag=flag,
                    counter=counter,
                    tick=tick,
                    random=table[index],
                    result=u(ai + 0x73),
                    draws=(cpu.mem_read(0x19EB, 1)[0] - index) % 256,
                    calls=hits.copy(),
                )
            )

        for value in (24999, 25000, 25001):
            for rel in (0, 1, 2, 3, 4, 5):
                for population, flag in ((1999, 0), (2000, 0), (2000, 1)):
                    trial(value, rel, population, flag)
        for counter in (9844, 9845, 10000, 10001, 0x7FFFFFFF, 0xFFFFFFFF):
            for hit in (False, True):
                for tick in (0, 1):
                    trial(25000, counter=counter, tick=tick, hit=hit)
                trial(0, counter=counter, hit=hit)
        return False

    core.generate(game, players=(0,), route=(1,), initialize=initializer(game), observe=observe)
    return rows


def transfer(game, strength):
    from unicorn.x86_const import UC_X86_REG_EBX

    result = {}

    def observe(cpu, state, case, player, place):
        run(cpu, 0x1E6C2)

        def u(a):
            return int.from_bytes(cpu.mem_read(a, 4), "little")

        def put(a, v):
            cpu.mem_write(a, struct.pack("<I", v))

        ai = u(0x6BA)

        def snapshot():
            return [[u(0x97A + i * 245 + j) for j in (24, 28, 32, 36)] for i in (0, 3)]

        for i, v in enumerate((101, 203, 305, 7)):
            put(0x97A + 24 + 4 * i, v)
        put(ai + 0x19E9, strength)
        cpu.mem_write(0x19EB, bytes(2))
        moved = []

        def hook(c, pc, size, data):
            if pc == BASE + 0x1186B:
                moved.append(c.reg_read(UC_X86_REG_EAX) & 255)
            else:
                result["message"] = [c.reg_read(UC_X86_REG_EAX) & 65535, c.reg_read(UC_X86_REG_EBX) & 255]

        for off in (0x1186B, 0x11886):
            cpu.hook_add(UC_HOOK_CODE, hook, begin=BASE + off, end=BASE + off)
        result["before"] = snapshot()
        run(cpu, 0x117C5, eax=0)
        result.update(
            after=snapshot(),
            moves=moved,
            recipient_population=u(ai + 3 * 0x1A35 + 0x19F1),
            character=cpu.mem_read(0x97A + 3 * 245 + 22, 1)[0],
        )
        return False

    core.generate(game, players=(0,), route=(1,), initialize=initializer(game), observe=observe)
    return result


if __name__ == "__main__":
    game = Path(sys.argv[1])
    print(json.dumps(dict(pulses=capture(game), transfers=[transfer(game, v) for v in (0, 10000)]), indent=2))
