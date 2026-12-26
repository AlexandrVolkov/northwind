"""C140. Collect every G144 send and arrival without changing the G144 generator."""

import json
from pathlib import Path
import sys
from unittest.mock import patch


def generate(game):
    import squad_transfer_audit as audit
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_ESI
    from verify_campaign_marks import BASE

    boot = audit._boot_map
    rows = []
    sent = []

    def setup(*args, **kwargs):
        vm = boot(*args, **kwargs)
        c, player, run = vm["cpu"], vm["player"], vm["run"]

        def send(cpu, pc, size, data):
            a, b, d, ptr = [
                cpu.reg_read(r) for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_ESI)
            ]
            raw = cpu.mem_read(ptr, audit._u32(cpu, ptr + 16))
            sent.append(dict(raw=raw.hex(), place=[d & 255, (d >> 8) & 255], point=[a, b]))

        c.hook_add(UC_HOOK_CODE, send, begin=BASE + 0x103EC, end=BASE + 0x103EC)

        def execute(entry, *params, **kw):
            if entry != 0x10802:
                return run(entry, *params, **kw)
            before = {r["pool_off"] for r in audit._walk_owner_chain(c, player)}
            row = dict(player=player, place=list(vm["place"]), sent=list(sent), seed=list(c.mem_read(0x19EB, 2)))
            sent.clear()
            result = run(entry, *params, **kw)
            row["arrivals"] = [r for r in audit._walk_owner_chain(c, player) if r["pool_off"] not in before]
            rows.append(row)
            return result

        vm["run"] = execute
        return vm

    with patch.object(audit, "_boot_map", setup):
        cases = audit.run_all_transitions(game)["transitions"]
    for row, case in zip(rows, cases, strict=True):
        if len(row["sent"]) != case["attempted_total"] or len(row["arrivals"]) != case["arrived_count"]:
            raise ValueError(case["id"])
        row["id"] = case["id"]
    return rows


if __name__ == "__main__":
    print(json.dumps(generate(Path(sys.argv[1])), separators=(",", ":")))
