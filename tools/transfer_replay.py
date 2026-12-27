"""C140. Every send of G144 (tools/squad_transfer_audit.py) and its arrival as in the game (docs/squad-transfer.md).

The records at the entry of 103EC and the file it writes come from the runs of G144. Its arrivals leave out the five steps 11087 that run
between the loading and 10802 (3376..3389), so its maps have no footprints. Here the map is loaded, stepped and entered in one machine. The
returns enter the map as it is loaded: the catch-up of an absence has its own check (tools/verify_absent_player_world.py).
"""

import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch


def generate(game):
    import squad_transfer_audit as audit
    import verify_campaign_revisit as core
    from campaign_runtime import initializer, run as call
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_ESI
    from verify_campaign_marks import BASE

    boot, rows, sent, saves = audit._boot_map, [], [], []

    def setup(*args, **kwargs):
        vm = boot(*args, **kwargs)
        c, player, run = vm["cpu"], vm["player"], vm["run"]

        def send(cpu, pc, size, data):
            a, b, d, ptr = [cpu.reg_read(r) for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_ESI)]
            raw = cpu.mem_read(ptr, audit._u32(cpu, ptr + 16))
            sent.append(dict(raw=raw.hex(), place=[d & 255, (d >> 8) & 255], point=[a, b]))

        c.hook_add(UC_HOOK_CODE, send, begin=BASE + 0x103EC, end=BASE + 0x103EC)

        def execute(entry, *params, **kw):
            if entry == 0x10802:
                rows.append(dict(player=player, place=list(vm["place"]), sent=list(sent)))
                saves.append((vm["mission"], bytes(vm["state"]["files"]["save"])))
                sent.clear()
            return run(entry, *params, **kw)

        vm["run"] = execute
        return vm

    with patch.object(audit, "_boot_map", setup):
        cases = audit.run_all_transitions(game)["transitions"]
    boxes = {"T08": (0, 38, 4, 42), "T09": (0, 28, 18, 52)}  # block_box of the two cases
    for row, case, (mission, save) in zip(rows, cases, saves, strict=True):
        row["id"] = case["id"]
        player = row["player"]

        def observe(cpu, state, *_):
            state["files"]["save"] = bytearray(save)
            call(cpu, 0x1E6C2)
            call(cpu, 0x11087, eax=5, count=100_000_000)
            cpu.mem_write(0x97A + 0xF5 * player + 0x18, struct.pack("<3I", *case["dst_res_before"]))
            if box := boxes.get(case["id"][:3]):
                audit._block_cells_rect(cpu, *box)
            cpu.mem_write(0x19EB, b"\0\0")
            before = {r["pool_off"] for r in audit._walk_owner_chain(cpu, player)}
            call(cpu, 0x10802, count=100_000_000)
            row["arrivals"] = [r for r in audit._walk_owner_chain(cpu, player) if r["pool_off"] not in before]
            row["indices"] = list(cpu.mem_read(0x19EB, 2))
            return False

        core.generate(game, players=(player,), route=(mission,), initialize=initializer(game), observe=observe)
        if len(row["sent"]) != case["attempted_total"] or len(row["arrivals"]) != case["arrived_count"]:
            raise ValueError((case["id"], len(row["arrivals"])))
    return rows


if __name__ == "__main__":
    print(json.dumps(generate(Path(sys.argv[1])), separators=(",", ":")))
