"""C132. Real F000, A758 and 1500 steps of 11087 in small defended settlements."""

from pathlib import Path
import json
import sys
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.x86_const import *
from campaign_runtime import initializer, run
from verify_campaign_marks import BASE, STOP
import verify_campaign_revisit as core


def capture(game, mission, steps=1500, *, assault=False, hits=None, paths=None, arrows=None, aims=None):
    owner = {2: 0, 7: 1, 9: 2}[mission]
    result = dict(map=mission, owner=owner, actors=[], frames=[], events=[])

    def observe(cpu, state, case, player, place):
        run(cpu, 0x1E6C2)
        read = cpu.mem_read

        def u(at):
            return int.from_bytes(read(at, 4), "little")

        pool = u(0x6AA)
        width = u(0x18DE)
        planes = u(0x18CE) + 4 * width * width

        def call(entry, **regs):
            for name in ("EAX", "EBX", "ECX", "EDX", "ESI", "EDI", "EBP"):
                cpu.reg_write(globals()["UC_X86_REG_" + name], regs.get(name, 0))
            cpu.mem_write(0x80000, STOP.to_bytes(4, "little"))
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.reg_write(UC_X86_REG_EFLAGS, 2)
            cpu.emu_start(BASE + entry, STOP, count=10000000)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
                raise ValueError(("call", mission, entry))
            return cpu.reg_read(UC_X86_REG_EDI)

        msg = 0x50000
        cpu.mem_write(msg, b"\x05" + bytes(8) + b"\x03" + bytes(22))
        call(0xF000, EBX=owner, EDI=msg)
        result["relations"] = [read(0x97A + 245 * i + 0xB9 + j, 1)[0] for i, j in ((3, owner), (owner, 3))]
        if result["relations"] != [2, 2]:
            raise ValueError(result["relations"])

        def template(k):
            return u(0x6CE + 2 * 86) + 171 * k

        def spawn(k, slot, x, y):
            t = template(k)
            w, h = read(t + 3, 2)
            a = call(
                0xA758, EAX=2 + 256 * slot, EBX=k + 256, ECX=x * 32 + (w % 2) * 16, EDX=y * 32 + (h % 2) * 16
            )
            if (
                not pool <= a < pool + 65536 * 9
                or read(a, 1)[0] != 2
                or read(a + 3, 1)[0] != slot
                or read(a + 14, 1)[0] != k
            ):
                raise ValueError(("spawn", k, x, y))
            return a

        def free(x, y, k):
            w, h = read(template(k) + 3, 2)
            return all(
                u(planes + 4 * (j * width + i)) == 0
                for i in range(x - w // 2, x - w // 2 + w)
                for j in range(y - h // 2, y - h // 2 + h)
            )

        if mission == 2:
            x, y = next((i, j) for i in range(40, 80) for j in range(40, 80) if free(i, j, 2))
            castle = spawn(2, owner, x, y)
        else:
            castle = pool + u(0x988 + owner * 245)
            while castle < pool + u(0x983 + owner * 245) and read(castle + 14, 1)[0] != 2:
                castle += u(castle + 16)
            if castle >= pool + u(0x983 + owner * 245):
                raise ValueError("castle")
            x, y = u(castle + 4) // 32, u(castle + 8) // 32

        def add(a, k, slot, cx, cy):
            result["actors"].append(
                dict(ref=a - pool, k=k, slot=slot, x=cx, y=cy, size=read(template(k), 1)[0])
            )

        add(castle, 2, owner, x, y)
        for k, slot, dx, dy in [
            (14, owner, 0, 4),
            (13, owner, -3, 4),
            (0, 3, 0, 6),
            (0, 3, 1, 6),
            (1, 3, -1, 7),
            (1, 3, 2, 7),
            (16, 3, 0, 9),
        ]:
            choices = sorted(
                (abs(i - x - dx) + abs(j - y - dy), i, j)
                for i in range(x - 6, x + 7)
                for j in range(y + 3, y + 12)
            )
            _, i, j = next(c for c in choices if free(c[1], c[2], k))
            add(spawn(k, slot, i, j), k, slot, i, j)
        result["detached"] = [None] * len(result["actors"])

        def records():
            return [
                None if result["detached"][i] is not None else read(pool + a["ref"], a["size"]).hex()
                for i, a in enumerate(result["actors"])
            ]

        if assault:
            # Seed the order bytes from 485D..4864, without simulating a player click.
            gate = result["actors"][1]["ref"]
            for attacker in result["actors"][3:]:
                addr = pool + attacker["ref"]
                cpu.mem_write(addr + 0x1C, gate.to_bytes(4, "little"))
                cpu.mem_write(addr + 0x14, bytes([(read(addr + 0x14, 1)[0] & 7) | 0x50]))
        result["loaded"] = records()
        result["rng"] = list(read(0x19EB, 2))
        step = 0

        def tick(*args):
            nonlocal step
            step += 1

        cpu.hook_add(UC_HOOK_CODE, tick, begin=BASE + 0x42BB, end=BASE + 0x42BB)

        if paths is not None or arrows is not None:

            def sample(*args):
                if step > 50:
                    return
                if arrows is not None:
                    for a in range(u(0x6B2), u(0x19E0), 34):
                        if read(a, 2) == bytes([2, 0]):
                            arrows.append(
                                [
                                    mission,
                                    step,
                                    u(a + 7),
                                    u(a + 12),
                                    int.from_bytes(read(a + 24, 4), "little", signed=True),
                                    int.from_bytes(read(a + 28, 4), "little", signed=True),
                                ]
                            )
                if paths is not None:
                    xy = [
                        (
                            [u(pool + a["ref"] + 4), u(pool + a["ref"] + 8)]
                            if result["detached"][i] is None
                            else None
                        )
                        for i, a in enumerate(result["actors"][3:], 3)
                    ]
                    paths.append(dict(map=mission, step=step, xy=xy))

            cpu.hook_add(UC_HOOK_CODE, sample, begin=BASE + 0x110BD, end=BASE + 0x110BD)

        if aims is not None:

            def aim(c, pc, size, data):
                if step > 50:
                    return
                origin = c.reg_read(UC_X86_REG_ESI)
                aims.append(
                    [
                        mission,
                        step,
                        pc - BASE,
                        origin - pool,
                        u(origin + 4),
                        u(origin + 8),
                        c.reg_read(UC_X86_REG_ECX),
                        c.reg_read(UC_X86_REG_EDX),
                        *read(0x19EB, 2),
                    ]
                )

            for address in (0x9A1B, 0x9A8D):
                cpu.hook_add(UC_HOOK_CODE, aim, begin=BASE + address, end=BASE + address)

        def detach(c, pc, size, data):
            ref = c.reg_read(UC_X86_REG_ESI) - pool
            for i, a in enumerate(result["actors"]):
                if a["ref"] == ref and result["detached"][i] is None:
                    result["detached"][i] = step

        cpu.hook_add(UC_HOOK_CODE, detach, begin=BASE + 0x98DB, end=BASE + 0x98DB)

        def write(c, t, addr, size, v, data):
            idx, a = data
            if result["detached"][idx] is not None:
                return
            off = addr - a
            if off not in (3, 20, 25, 28) or size not in (1, 4):
                return
            old = int.from_bytes(read(addr, size), "little")
            if v == old:
                return
            pc = c.reg_read(UC_X86_REG_EIP)
            if hits is not None and off == 25 and pc == BASE + 0xBFFE:
                # 97A4..97AD saves ESI before EDI. Only trust the known
                # nested WRK call frame, not the scratch ESI at BFFE.
                sp = c.reg_read(UC_X86_REG_ESP)
                source = u(sp + 12) - pool if u(sp + 4) == BASE + 0x97AC else None
                attacker = next(
                    (
                        i
                        for i, actor in enumerate(result["actors"])
                        if actor["ref"] == source and result["detached"][i] is None
                    ),
                    None,
                )
                hits.append([mission, step, attacker, idx, old, v])
            result["events"].append(
                [step, idx, off, old, v, hex(pc - BASE if BASE <= pc < BASE + 0x40000 else pc)]
            )

        for idx, a in enumerate(result["actors"]):
            addr = pool + a["ref"]
            cpu.hook_add(UC_HOOK_MEM_WRITE, write, (idx, addr), begin=addr, end=addr + a["size"] - 1)
        for n in range(50, steps + 1, 50):
            run(cpu, 0x11087, eax=50, count=0)
            if step != n:
                raise ValueError(step)
            result["frames"].append(records())
        return False

    core.generate(game, players=(owner,), route=(mission,), initialize=initializer(game), observe=observe)
    return result


if __name__ == "__main__":
    print(
        json.dumps(
            [capture(Path(sys.argv[1]), m, assault="--assault" in sys.argv) for m in (2, 7, 9)],
            separators=(",", ":"),
        )
    )
