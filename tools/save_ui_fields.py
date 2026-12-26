"""C133: vary one UI input at a time before FAB4 and compare entire DOS containers."""

from pathlib import Path
import hashlib
import json
import sys

from campaign_runtime import L3, initializer, run
import verify_campaign_revisit as core


def capture(game):
    results = {}

    def observe(cpu, state, case, player, place):
        run(cpu, 0x1E6C2)
        run(cpu, 0x11087, eax=600, count=0)

        def u(at):
            return int.from_bytes(cpu.mem_read(at, 4), "little")

        def put(at, value):
            cpu.mem_write(at, value.to_bytes(4, "little"))

        pool = u(0x6AA)
        first = u(0x988)
        if not first < u(0x983):
            raise ValueError("empty player pool")
        if mode == "single":
            put(0x1969, pool + first)
        if mode == "group":
            cpu.mem_write(0x1C87, bytes([49]))
            cpu.mem_write(0x1C89, b"\x01")
        if mode == "window":
            cpu.mem_write(L3 + 0x7F2, bytes(cpu.mem_read(L3 + 0x1B3, 30)))
            put(L3 + 0xDCE, L3 + 0x7F2 + 30)
        if mode == "widget":
            at = L3 + 0x7F2 + 2
            cpu.mem_write(at, bytes([cpu.mem_read(at, 1)[0] ^ 1]))
        if mode == "object":
            at = pool + first + 25
            cpu.mem_write(at, bytes([cpu.mem_read(at, 1)[0] ^ 1]))
        if mode == "clock":
            cpu.mem_write(0x19EA, bytes([cpu.mem_read(0x19EA, 1)[0] ^ 1]))
        if mode == "rng":
            cpu.mem_write(0x19EB, bytes([cpu.mem_read(0x19EB, 1)[0] ^ 1]))
        fields = bytes(
            cpu.mem_read(0x1969, 4)
            + cpu.mem_read(0x1C87, 3)
            + cpu.mem_read(L3 + 0xDCE, 4)
            + cpu.mem_read(L3 + 0x7F2, 30)
        )
        run(cpu, 0xFAB4)
        saved = bytes(state["files"]["save"])
        results[mode] = {"ui": fields.hex(), "bytes": len(saved), "sha256": hashlib.sha256(saved).hexdigest()}
        return False

    for mode in ("base", "single", "group", "window", "widget", "object", "clock", "rng"):
        core.generate(game, players=(0,), route=(1,), initialize=initializer(game), observe=observe)
    return results


if __name__ == "__main__":
    print(json.dumps(capture(Path(sys.argv[1])), indent=2))
