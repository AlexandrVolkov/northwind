"""C125 follow-up: outcomes of 800h native world steps, temporary player AI vs control.

The assignment itself is established by G121. This oracle observes the real world:
allocations, balance writes, AI orders, repair candidates, and periodic positions.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.x86_const import *
import verify_campaign_revisit as core
from campaign_runtime import initializer, run
from verify_campaign_marks import BASE

MUTATIONS = [(0xB0D7, 0x29, 0x01), (0xB0E6, 0x29, 0x01), (0xB0C9, 0x87, 0x86)]


def cases():
    return [
        dict(map=m, player=p, remove_castle=remove, temporary_ai=temporary)
        for m, p in ((1, 0), (2, 0), (7, 1), (9, 2))
        for remove in ((False,) if m == 2 else (False, True))
        for temporary in (False, True)
    ]


def generate(game, case_list=None, steps=0x800, mutation=None):
    rows = []
    for profile in cases() if case_list is None else case_list:
        player = profile["player"]

        def observe(cpu, state, case, _, place):
            read = lambda at, n: bytes(cpu.mem_read(at, n))
            u = lambda at: struct.unpack("<I", read(at, 4))[0]
            put = lambda at, value: cpu.mem_write(at, struct.pack("<I", value))
            pool, ai = u(0x6AA), u(0x6BA) + player * 0x1A35
            part = 0x97A + player * 245
            run(cpu, 0x1E6C2)
            cache = {}

            def own():
                at, end, result = u(part + 14), u(part + 9), []
                while at != end:
                    address = pool + at
                    r = read(address, 26)
                    template = u(0x6CE + r[0] * 86) + r[14] * 171
                    size = read(template, 1)[0]
                    raw = read(address, size)
                    result.append(
                        dict(
                            reference=at,
                            army=r[0],
                            template=r[14],
                            structure=bool(u(template + 0x40) & 8),
                            health=r[25],
                            x=u(address + 4),
                            y=u(address + 8),
                            raw=raw.hex(),
                        )
                    )
                    cache[address + 0x14] = (address, template, "order")
                    cache[address + 0x19] = (address, template, "health")
                    stride = u(address + 16)
                    if stride == 0 or len(result) > 4096:
                        raise ValueError("C125 chain")
                    at += stride
                return result

            removed = []
            for obj in own():
                leader = obj["army"] == 2 and obj["template"] == 20
                castle = (
                    profile["remove_castle"]
                    and obj["structure"]
                    and u(u(0x6CE + obj["army"] * 86) + obj["template"] * 171 + 0x40) & 0xF08 == 0x508
                )
                if not (leader or castle):
                    continue
                address = pool + obj["reference"]
                template = u(0x6CE + obj["army"] * 86) + obj["template"] * 171
                put(0x1C49, template)
                cpu.mem_write(0x273F, read(template + 3, 2))
                # 103EC clears the footprint before setting the departed bit 80h.
                # 98CC alone deliberately skips that clear once the bit is set.
                run(cpu, 0x43B0, esi=address, eax=0)
                cpu.mem_write(address + 25, b"\0")
                flags = struct.unpack("<H", read(address + 23, 2))[0] | 0x280
                cpu.mem_write(address + 23, struct.pack("<H", flags))
                put(0x1974, 0)
                put(0x1969, 0)
                run(cpu, 0x98CC, esi=address)
                planes = read(u(0x18CE), u(0x18DE) * u(0x18E2) * 12)
                remaining = sum(v[0] == obj["reference"] for v in struct.iter_unpack("<I", planes))
                if remaining:
                    raise ValueError("C125 removed object still occupies the map")
                removed.append(
                    dict(
                        reference=obj["reference"],
                        army=obj["army"],
                        template=obj["template"],
                        leader=leader,
                        occupancy_references_after=remaining,
                    )
                )
            cache.clear()

            def snapshot(full=False):
                result = dict(
                    time=u(0x1CA9),
                    resources=[u(part + offset) for offset in (0x18, 0x1C, 0x20, 0x24)],
                    rng=list(read(0x19EB, 2)),
                    objects=own(),
                    squads=read(ai + 0x9DF, 1 + read(ai + 0x9DF, 1)[0] * 0x52).hex(),
                )
                if full:
                    result.update(ai=read(ai, 0x1A35).hex(), participant=read(part, 245).hex())
                return result

            before = snapshot(True)
            if profile["temporary_ai"]:
                run(cpu, 0x1E740, eax=(1 << 8) | player)
            start = snapshot(True)
            if mutation:
                at, old, new = mutation
                if read(BASE + at, 1)[0] != old:
                    raise ValueError("C125 world mutation guard")
                cpu.mem_write(BASE + at, bytes([new]))
            allocations, balance_writes, orders, repair_candidates, pending = [], [], [], [], []
            decreases, increases = [0] * 4, [0] * 4
            step = [0]
            handles = []

            def mark_step(uc, pc, size, _):
                step[0] += 1

            def begin_allocation(uc, pc, size, _):
                eax, ebx = uc.reg_read(UC_X86_REG_EAX), uc.reg_read(UC_X86_REG_EBX)
                pending.append(
                    dict(
                        owner=(eax >> 8) & 255,
                        army=eax & 255,
                        template=ebx & 255,
                        x=uc.reg_read(UC_X86_REG_ECX),
                        y=uc.reg_read(UC_X86_REG_EDX),
                    )
                )

            def end_allocation(uc, pc, size, _):
                request = pending.pop()
                if pc == BASE + 0xA878 or request["owner"] != player:
                    return
                address = uc.reg_read(UC_X86_REG_EDI)
                raw = read(address, 26)
                if raw[3] != player:
                    raise ValueError("C125 allocation owner")
                template = u(0x6CE + raw[0] * 86) + raw[14] * 171
                cache[address + 0x14] = (address, template, "order")
                cache[address + 0x19] = (address, template, "health")
                allocations.append(
                    dict(
                        step=step[0],
                        reference=address - pool,
                        request=request,
                        army=raw[0],
                        template=raw[14],
                        structure=bool(u(template + 0x40) & 8),
                        x=u(address + 4),
                        y=u(address + 8),
                        health=raw[25],
                    )
                )

            def pc_label(pc):
                if BASE <= pc < BASE + 0x40000:
                    return f"LE:1:{pc-BASE:X}"
                for a in range(read(0x6C7, 1)[0]):
                    base = u(0x6D3 + a * 86)
                    if base <= pc < base + 0x8000:
                        return f"WRK{a}:{pc-base:X}"
                return hex(pc)

            def balance(uc, access, address, size, value, _):
                if size != 4 or address not in (part + 0x18, part + 0x1C, part + 0x20, part + 0x24):
                    raise ValueError(("C125 unhandled balance write", address, size))
                old, value = u(address), value & 0xFFFFFFFF
                if old == value:
                    return
                field = (address - part - 0x18) // 4
                if value > old:
                    increases[field] += value - old
                else:
                    decreases[field] += old - value
                balance_writes.append(
                    dict(
                        step=step[0],
                        field=field,
                        before=old,
                        after=value,
                        pc=pc_label(uc.reg_read(UC_X86_REG_EIP)),
                    )
                )

            def target_identity(reference):
                if reference == 0:
                    return None
                if reference >= read(0x6C6, 1)[0] * 65536:
                    return {"invalid": reference}
                raw = read(pool + reference, 26)
                return dict(
                    reference=reference,
                    army=raw[0],
                    owner=raw[3],
                    template=raw[14],
                    health=raw[25],
                    x=u(pool + reference + 4),
                    y=u(pool + reference + 8),
                )

            def object_write(uc, access, address, size, value, _):
                if size != 1 or address not in cache:
                    return
                record, template, field = cache[address]
                if read(record + 3, 1)[0] != player:
                    return
                old, pc = read(address, 1)[0], uc.reg_read(UC_X86_REG_EIP)
                value &= 255
                if old == value:
                    return
                if field == "order" and BASE + 0x1E53A <= pc < BASE + 0x23DC2:
                    raw = read(record, read(template, 1)[0])
                    orders.append(
                        dict(
                            step=step[0],
                            reference=record - pool,
                            army=raw[0],
                            template=raw[14],
                            before=old,
                            after=value,
                            x=u(record + 4),
                            y=u(record + 8),
                            point=list(read(record + 0x22, 2)),
                            tree=list(raw[0x32:0x34]) if len(raw) >= 0x34 else None,
                            target=u(record + 0x1C),
                            target_identity=target_identity(u(record + 0x1C)),
                            health=raw[25],
                            pc=pc_label(pc),
                        )
                    )
                if (
                    field == "health"
                    and 0 < old < value < 128
                    and u(template + 0x40) & 8
                    and read(record + 15, 1)[0] & 1
                ):
                    repair_candidates.append(
                        dict(step=step[0], reference=record - pool, before=old, after=value, pc=pc_label(pc))
                    )

            for at, fn in (
                (0x42BB, mark_step),
                (0xA758, begin_allocation),
                (0xA86F, end_allocation),
                (0xA878, end_allocation),
            ):
                handles.append(cpu.hook_add(UC_HOOK_CODE, fn, begin=BASE + at, end=BASE + at))
            handles.append(cpu.hook_add(UC_HOOK_MEM_WRITE, balance, begin=part + 0x18, end=part + 0x27))
            handles.append(
                cpu.hook_add(
                    UC_HOOK_MEM_WRITE,
                    object_write,
                    begin=pool + player * 65536,
                    end=pool + (player + 1) * 65536 - 1,
                )
            )
            checkpoints = []
            for at in range(0, steps, 128):
                run(cpu, 0x11087, eax=min(128, steps - at), count=100_000_000)
                checkpoints.append(snapshot())
            for handle in handles:
                cpu.hook_del(handle)
            if step[0] != steps or pending:
                raise ValueError(("C125 world accounting", step[0], len(pending)))
            after = snapshot(True)
            run(cpu, 0x1E6C2)
            rows.append(
                dict(
                    case=profile,
                    steps=steps,
                    removed=removed,
                    before=before,
                    start=start,
                    checkpoints=checkpoints,
                    after=after,
                    restored=snapshot(True),
                    allocations=allocations,
                    resource_decreases=decreases,
                    resource_increases=increases,
                    balance_writes=balance_writes,
                    orders=orders,
                    repair_candidates=repair_candidates,
                )
            )
            return False

        core.generate(
            game, players=(player,), route=(profile["map"],), initialize=initializer(game), observe=observe
        )
    extensions = {
        ".EXE",
        ".EPI",
        ".DAT",
        ".WRK",
        ".SCN",
        ".MAP",
        ".SEG",
        ".OBE",
        ".TAB",
        ".TRE",
        ".SPR",
        ".FX",
    }
    return dict(
        format_version=1,
        sources={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(game.iterdir())
            if p.suffix.upper() in extensions
        },
        rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--probe", action="store_true")
    args = parser.parse_args()
    profiles = [dict(map=1, player=0, remove_castle=False, temporary_ai=True)] if args.probe else None
    result = generate(args.game, profiles)
    args.fixture.write_text(json.dumps(result, separators=(",", ":")) + "\n")
