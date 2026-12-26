"""C130. Fresh loads via 3396 and 2D9E with C124 presentation boundaries."""

import hashlib
import json
from pathlib import Path
import struct
import sys

from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
import verify_campaign_revisit as core
from campaign_runtime import initializer, run
from verify_start_phantom import BASE, BOUNDARIES

PLAYERS = {2: 0, 3: 0, 4: 0, 5: 1, 6: 2, 7: 1, 8: 1, 9: 2, 10: 2, 21: 0, 22: 0}


def capture(game, mission, updates=300, observer=None, install=None):
    rows = []
    setup = initializer(game)

    def initialize(cpu, case):
        # 2E35 reads only 400h. Map 5 has a ninth record extending past it.
        # Clear scratch before the DOS read, retaining every byte actually read.
        setup(cpu, case)
        cpu.mem_write(0x180, case["episode"].encode() + b"\0")
        cpu.mem_write(0x30000, bytes(0x1000))
        cpu.mem_write(0x1972, bytes([PLAYERS[mission]]))

    def observe(cpu, state, case, player, place):
        run(cpu, 0x1E6C2)
        read = cpu.mem_read

        def u(a):
            return struct.unpack("<I", read(a, 4))[0]

        width = u(0x18DE)
        if read(0x1EC5, 1)[0] != mission:
            raise ValueError(("mission", mission))

        def snapshot():
            if observer is not None:
                observer(read, u, width)
            return dict(
                time=u(0x1CA9),
                rng=list(read(0x19EB, 3)),
                fog=hashlib.sha256(read(u(0x18DA), width**2)).hexdigest(),
            )

        if install is not None:
            install(cpu,u)
        row = dict(
            map=mission,
            player=player,
            episode=case["episode"],
            place=place,
            width=width,
            voice=[(u(0x6AA) - u(0x6CE + 86 * i)) & 255 for i in range(read(0x6C7, 1)[0])],
            loaded=snapshot(),
            frames=[],
        )
        for at in BOUNDARIES:
            cpu.mem_write(BASE + at, b"\xc3")
        cpu.ctl_remove_cache(BASE, BASE + 0x40000)
        for frame in range(updates * 2):
            cpu.mem_write(0x19E4, bytes([((frame + 1) * 2) & 255]))
            cpu.mem_write(0x1C35, bytes(4))
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            try:
                cpu.emu_start(BASE + 0x319F, BASE + 0x3221, count=5000000)
            except Exception as exc:
                raise ValueError(
                    (
                        mission,
                        frame,
                        hex(cpu.reg_read(UC_X86_REG_EIP)),
                        read(cpu.reg_read(UC_X86_REG_ESP), 12).hex(),
                    )
                ) from exc
            if cpu.reg_read(UC_X86_REG_EIP) != BASE + 0x3221 or cpu.reg_read(UC_X86_REG_ESP) != 0x80000:
                raise ValueError((mission, frame, hex(cpu.reg_read(UC_X86_REG_EIP))))
            if frame % 2:
                row["frames"].append(snapshot())
        rows.append(row)
        return False

    core.generate(
        game,
        players=(PLAYERS[mission],),
        route=(mission,),
        initialize=initialize,
        observe=observe,
        episode_for_map=lambda m: "demo.epi" if m >= 21 else "game.epi",
    )
    return rows[0]


if __name__ == "__main__":
    rows = []
    for mission in PLAYERS:
        row = capture(Path(sys.argv[1]), mission)
        print(mission, row["loaded"]["rng"], row["frames"][-1]["time"], flush=True)
        rows.append(row)
    Path(sys.argv[2]).write_text(json.dumps(rows, separators=(",", ":")) + "\n")
