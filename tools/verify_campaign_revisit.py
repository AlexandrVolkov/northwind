"""C120: three real maps kept together in one native 0x11 container and revisited.

Fresh guest per phase models discarded map memory. Only DOS/DPMI are hosted.
Lookup route 1,2,3,1,2,3 is synthetic, not a movement route or a full mission loop.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_INTR
from unicorn.x86_const import *
from analyze_executable import INNER_MZ, read_le_objects
from le3_references import references
import scenario_full_load as full
from scenario_campaign_read import FS, GDT
from scenario_services import install_services
from verify_campaign_marks import machine, BASE, STOP

MUTATIONS = [(0xFAE8, 0x50, 0x4F), (0xFCDB, 5, 4), (0x10D52, 0x4B, 0x4F)]


def blocks(read):
    u = lambda at: struct.unpack("<I", read(at, 4))[0]
    cells = u(0x18DE) ** 2
    b = [
        ("participants", 0x97A, 0xF50),
        ("fog", u(0x18DA), cells),
        ("cells", u(0x18EE), 4 * cells),
        ("planes", u(0x18CE), 12 * cells),
        ("pool", u(0x6AA), read(0x6C6, 1)[0] * 65536),
        ("routes", u(0x6B6), read(0x6C6, 1)[0] * 8192),
        ("extra", u(0x6B2), 0x8000),
        ("settlements", u(0x6BA), read(0x6C8, 1)[0] * 0x1A35),
    ]
    for a in range(read(0x6C7, 1)[0]):
        at = 0x6CA + a * 86
        start = u(at + 0x51)
        b.append((f"army-{a}", start, u(at) - start))
    return b


def probe(read, player):
    u = lambda at: struct.unpack("<I", read(at, 4))[0]
    owner = next(a for a in range(read(0x6C6, 1)[0]) if u(0x988 + a * 245) != u(0x983 + a * 245))
    obj = u(0x6AA) + u(0x988 + owner * 245)
    return dict(
        money=u(0x97A + player * 245 + 0x18),
        health=read(obj + 25, 1)[0],
        fog=read(u(0x18DA), 1)[0],
        cell=u(u(0x18EE)),
        population=u(u(0x6BA) + player * 0x1A35 + 0x19F1),
    )


def generate(
    game,
    mutation=None,
    players=(0, 1, 2),
    route=(1, 2, 3, 1, 2, 3),
    observe=None,
    module_base=0x400000,
    episode_for_map=None,
    observe_episode=None,
    initialize=None,
    initial_saved=False,
):
    original = {
        p.name.lower(): p.read_bytes()
        for p in game.iterdir()
        if p.suffix.upper()
        in (".EPI", ".DAT", ".WRK", ".SCN", ".MAP", ".SEG", ".OBE", ".TAB", ".TRE", ".SPR", ".FX")
    }
    raw = (game / "NORWIND.EXE").read_bytes()
    le, objects = read_le_objects(raw, INNER_MZ)
    fixups = references(raw, le, objects)
    rows = []
    for player in players:
        files = dict(original)
        seen = set()
        for phase, mission in enumerate(route(player) if callable(route) else route):
            case = dict(
                map=mission,
                sound=player & 1,
                seed=player + 1,
                last=0,
                fail=0,
                missing="",
                episode=episode_for_map(mission) if episode_for_map else "game.epi",
            )
            cpu = machine(game)
            cpu.mem_map(0x160000, 0x3EA0000)
            code = bytes(cpu.mem_read(BASE, 0x40000))
            cpu.mem_write(0x1000000, b"\xa5" * 0x3000000)
            prior = full.FS, full.GDT
            full.FS, full.GDT = FS, GDT
            try:
                full.prepare(cpu, case, files)
            finally:
                full.FS, full.GDT = prior
            cpu.mem_write(BASE, code)
            cpu.mem_write(0x200000, b"\xa5" * 0xE0000)
            cpu.mem_write(0x6CA, bytes((i * 37 + 11) & 255 for i in range(0x6CA, 0x6CA + 6 * 86)))
            for at, name in [
                (0x180, case["episode"]),
                (0x1A0, "army__00.spr"),
                (0x1B0, "army__00.dat"),
                (0x1C0, "army__00.wrk"),
                (0x1E0, "army__00.fx"),
                (0x1F0, "army__00.tre"),
            ]:
                cpu.mem_write(at, name.encode() + b"\0")
            for target, sites in fixups.items():
                for site in sites:
                    cpu.mem_write(BASE + site, struct.pack("<I", full.L3 + target))
            if mutation:
                at, old, new = mutation
                if cpu.mem_read(BASE + at, 1)[0] != old:
                    raise ValueError("Mutation guard")
                cpu.mem_write(BASE + at, bytes([new]))
            if initialize is not None:
                initialize(cpu, case)
            state = dict(
                case=dict(kind="real", fail_alloc=False),
                files=files,
                calls=[],
                open={},
                next=5,
                cursor=module_base,
                ordinal=0,
                writable=True,
            )

            def plan(uc, n, _):
                if n == 0x31 and cpu.reg_read(UC_X86_REG_EAX) & 65535 == 0x501:
                    size = ((cpu.reg_read(UC_X86_REG_EBX) & 65535) << 16) | (
                        cpu.reg_read(UC_X86_REG_ECX) & 65535
                    )
                    state["ordinal"] += 1
                    state["cursor"] = (state["cursor"] + 4095) & ~4095
                    state["address"] = state["cursor"]
                    state["handle"] = 0x12340000 + state["ordinal"]
                    state["cursor"] += size

            cpu.hook_add(UC_HOOK_INTR, plan)

            def opener(name):
                base, sep, ext = name.partition(".")
                return files.get(base.rstrip() + sep + ext.rstrip())  # DOS drops the trailing blank of "army__00.fx "

            state["opener"] = opener
            install_services(cpu, state, {})

            def run(entry):
                cpu.mem_write(0x80000, struct.pack("<I", STOP))
                for r in [
                    UC_X86_REG_EAX,
                    UC_X86_REG_EBX,
                    UC_X86_REG_ECX,
                    UC_X86_REG_EDX,
                    UC_X86_REG_ESI,
                    UC_X86_REG_EDI,
                    UC_X86_REG_EBP,
                ]:
                    cpu.reg_write(r, 0)
                cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                cpu.reg_write(UC_X86_REG_EFLAGS, 2)
                cpu.emu_start(BASE + entry, STOP, count=5000000)
                if (
                    cpu.reg_read(UC_X86_REG_EIP) != STOP
                    or cpu.reg_read(UC_X86_REG_ESP) != 0x80004
                    or cpu.reg_read(UC_X86_REG_EFLAGS) & 1
                ):
                    raise ValueError(("Return", entry, case))

            run(0x3396)
            if observe_episode is not None and observe_episode(cpu, state, case) is False:
                continue
            cpu.mem_write(0x1972, bytes([player]))
            cpu.mem_write(0x2B8, b"save\0")
            epi = original[case["episode"]]
            cell = list(epi[0x166 : 0x166 + epi[0] * epi[1]]).index(mission)
            place = [cell % epi[0], cell // epi[0]]
            cpu.mem_write(0x1CC7, bytes(place))
            state.update(cursor=0x2000000, ordinal=0, next=5)
            revisited = mission in seen or (initial_saved and phase == 0)
            run(0xFC63 if revisited else 0x2D9E)
            read = lambda a, n: bytes(cpu.mem_read(a, n))
            u = lambda at: struct.unpack("<I", read(at, 4))[0]
            if observe is not None:
                if observe(cpu, state, case, player, place) is False:
                    continue
            before = probe(read, player)
            if not revisited:
                cpu.mem_write(0x97A + player * 245 + 0x18, struct.pack("<I", 1000 + 100 * mission + player))
                owner = next(
                    a for a in range(cpu.mem_read(0x6C6, 1)[0]) if u(0x988 + a * 245) != u(0x983 + a * 245)
                )
                cpu.mem_write(u(0x6AA) + u(0x988 + owner * 245) + 25, bytes([37 + mission]))
                cpu.mem_write(u(0x18DA), bytes([read(u(0x18DA), 1)[0] ^ 0x5A]))
                cpu.mem_write(u(0x18EE), struct.pack("<I", u(u(0x18EE)) ^ 0x10000))
                cpu.mem_write(u(0x6BA) + player * 0x1A35 + 0x19F1, struct.pack("<I", 3333 + mission))
                cpu.mem_write(0x190E, struct.pack("<I", 96))
            after = probe(read, player)
            run(0xFAB4)
            seen.add(mission)
            table = u(full.L3 + 0x3E87)
            region = read(table + cell * 0x841, 0x841)
            rows.append(
                dict(
                    case=case,
                    player=player,
                    phase=phase,
                    place=place,
                    key=(place[1] << 24) | (place[0] << 16) | 0x11,
                    revisited=revisited,
                    before=before,
                    after=after,
                    camera=u(0x190E),
                    camera_cell=u(0x1906),
                    blocks=[
                        dict(name=name, bytes=n, sha256=hashlib.sha256(read(a, n)).hexdigest())
                        for name, a, n in blocks(read)
                    ],
                    region=hashlib.sha256(region).hexdigest(),
                    save=hashlib.sha256(files["save"]).hexdigest(),
                    calls=state["calls"],
                    open=len(state["open"]),
                )
            )
    return dict(format_version=1, source_sha256=hashlib.sha256(raw).hexdigest(), rows=rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
