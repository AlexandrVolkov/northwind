"""C133. Compare direct and FC63 continuations on separate Unicorn machines."""

import hashlib
import json
from pathlib import Path
import sys

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX
from campaign_runtime import BASE, FS, initializer, run
import verify_campaign_revisit as core


def snapshot(cpu):
    read = cpu.mem_read
    return dict(
        fs10=read(FS + 0x10, 1)[0],
        effectEnd=int.from_bytes(read(0x19E0, 4), "little") - int.from_bytes(read(0x6B2, 4), "little"),
        rng=list(read(0x19EB, 3)),
        phase=read(0x1C4F, 1)[0],
        clock=read(0x19EA, 1)[0],
        **{
            name: hashlib.sha256(read(addr, size)).hexdigest()
            for name, addr, size in core.blocks(read)
            if not name.startswith("army")
        }
    )


def capture(game, mission, warmup=601, *, prior_ticks=()):
    player = {1: 0, 5: 1, 9: 2}[mission]
    setup = initializer(game)
    result = {"map": mission, "steps": warmup}

    def initialize(cpu, case):
        setup(cpu, case)
        cpu.mem_write(0x30000, bytes(4096))
        cpu.mem_write(0x1972, bytes([player]))

    def observe(cpu, state, case, slot, place):
        run(cpu, 0x1E6C2)
        if "direct" not in result:
            # Confirm that this is an active battle or building start, not an empty map.
            step = 0
            activity = result["activity"] = []

            def record(c, pc, size, data):
                nonlocal step
                if pc == BASE + 0x42BB:
                    step += 1
                elif pc == BASE + 0xBFFE and not activity:
                    activity.append([step, "hit"])
                elif pc == BASE + 0xA758:
                    ax = c.reg_read(UC_X86_REG_EAX) & 65535
                    kind = c.reg_read(UC_X86_REG_EBX) & 255
                    if (ax & 255) == 2 and kind in (3, 4, 12, 15):
                        activity.append([step, "create", ax >> 8, kind])

            hooks = [
                cpu.hook_add(UC_HOOK_CODE, record, begin=BASE + pc, end=BASE + pc)
                for pc in (0x42BB, 0xBFFE, 0xA758)
            ]
            run(cpu, 0x11087, eax=warmup, count=0)
            for hook in hooks:
                cpu.hook_del(hook)
            if step != warmup or not activity:
                raise ValueError((mission, step, activity))
            result["direct"] = snapshot(cpu)
            # Execute the actual writer, then restore RAM for the uninterrupted branch.
            context = cpu.context_save()
            memory = bytes(cpu.mem_read(0, 0x4000000))
            run(cpu, 0xFAB4)
            save = bytes(state["files"]["save"])
            result["bytes"] = len(save)
            cpu.mem_write(0, memory)
            cpu.context_restore(context)
            run(cpu, 0x11087, eax=600, count=0)
            result["directEnd"] = snapshot(cpu)
            result["_save"] = save
            return False
        if isinstance(repair, int):
            start = snapshot(cpu)
            run(cpu, 0x11087, eax=600, count=0)
            end = snapshot(cpu)
            result.setdefault("prior", []).append(
                dict(
                    previous=repair,
                    fs10=start["fs10"],
                    clock=start["clock"],
                    phase=start["phase"],
                    differences=[k for k, v in end.items() if v != result["directEnd"][k]],
                    rng=end["rng"],
                )
            )
            return False
        if repair in ("both", "mirror"):
            cpu.mem_write(FS + 0x10, bytes(cpu.mem_read(0x19EA, 1)))
        if repair in ("both", "repaired"):
            cpu.mem_write(0x1C4F, bytes([result["direct"]["phase"]]))
        elif repair == "loaded":
            result["loaded"] = snapshot(cpu)
        run(cpu, 0x11087, eax=600, count=0)
        result[repair + "End"] = snapshot(cpu)
        return False

    def reload(cpu, state, case):
        if "_save" in result:
            state["files"]["save"] = bytearray(result["_save"])
            if isinstance(repair, int):
                # Prior counter entering FC63. Leave the FS mirror untouched.
                cpu.mem_write(0x19EA, bytes([repair]))

    core.generate(game, players=(player,), route=(mission,), initialize=initialize, observe=observe)
    for repair in prior_ticks or ("loaded", "repaired", "mirror", "both"):
        core.generate(
            game,
            players=(player,),
            route=(mission,),
            initialize=initialize,
            observe=observe,
            observe_episode=reload,
            initial_saved=True,
        )
    del result["_save"]
    return result


if __name__ == "__main__":
    print(
        json.dumps(
            [capture(Path(sys.argv[1]), mission, steps) for mission in (1, 5, 9) for steps in (600, 601)],
            indent=2,
        )
    )
