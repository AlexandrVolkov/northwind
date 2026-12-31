#!/usr/bin/env python3
"""Record the full pre-saturation BFC9 damage byte from the original executable.

The code hook observes AL immediately before `sub byte [edi+19], al` at LE:1 BFFE.
It is read-only: no register or memory state is changed by the hook.
"""

import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EDI

from analyze_executable import analyze
from forestry_source import source_constants
from verify_combat import CombatOracle, STRIDE, unit

TRACE_OFFSET = 0xBFFE


class DamageOracle(CombatOracle):
    def __init__(self, code, assignments, constants):
        super().__init__(code, assignments, constants)
        self.damage_trace = []
        self.cpu.hook_add(UC_HOOK_CODE, self.capture_damage)

    def capture_damage(self, cpu, address, size, user_data):
        if address == self.CODE + TRACE_OFFSET:
            self.damage_trace.append(cpu.reg_read(UC_X86_REG_EAX) & 0xFF)


def generate(game: Path):
    report, code = analyze(game)
    oracle = DamageOracle(code, report["fs_assignments"], source_constants(game))
    dat = (game / "ARMY__02.DAT").read_bytes()
    wrk = (game / "ARMY__00.WRK").read_bytes()
    oracle.cpu.mem_write(oracle.DAT, dat)
    oracle.cpu.mem_write(oracle.WRK, wrk)
    oracle.cpu.mem_write(0x6CA + 2 * 0x56 + 4, struct.pack("<I", oracle.DAT + 2))

    spec = {
        "attacks": list(range(256)),
        "defences": [0, 1, 2, 3, 4, 8, 127, 255],
        "kinds": [0, 3],
        "health": [1, 127],
        "flags": [0, 65535],
        "random_indices": [0, 127, 255],
    }
    digest = hashlib.sha256()
    raw_inputs_digest = hashlib.sha256()
    count = 0
    oracle.mode = "hit"
    template = bytearray(dat[2 : 2 + STRIDE])
    template_offset = oracle.DAT + 2
    for attack, defence, kind, health, flags, random_index in product(
        spec["attacks"],
        spec["defences"],
        spec["kinds"],
        spec["health"],
        spec["flags"],
        spec["random_indices"],
    ):
        changed_template = bytearray(template)
        changed_template[0x44] = defence
        oracle.cpu.mem_write(template_offset, bytes(changed_template))
        target = unit(0, 0, health, flags)
        oracle.cpu.mem_write(oracle.POOL + 1, bytes(target))
        oracle.cpu.mem_write(0x19EB, bytes([random_index]))
        oracle.damage_trace.clear()
        oracle.cpu.reg_write(UC_X86_REG_EDI, oracle.POOL + 1)
        oracle.cpu.reg_write(UC_X86_REG_EAX, attack | (kind << 8))
        oracle.run(oracle.CODE + 0xBFC9)

        if len(oracle.damage_trace) not in (0, 1):
            raise ValueError(f"BFFE hook ran {len(oracle.damage_trace)} times for one case")
        full_damage = oracle.damage_trace[0] if oracle.damage_trace else 0
        final_target = bytes(oracle.cpu.mem_read(oracle.POOL + 1, 54))
        final_rng = oracle.cpu.mem_read(0x19EB, 1)[0]
        hit = int(not oracle.zf())
        stream = (
            bytes([full_damage, final_target[0x19]])
            + struct.pack("<H", struct.unpack_from("<H", final_target, 0x17)[0])
            + bytes([final_rng, hit])
        )
        digest.update(stream)

        raw_inputs_digest.update(struct.pack("<BBBBHB", attack, defence, kind, health, flags, random_index))
        raw_inputs_digest.update(target)
        count += 1

    expected_count = 49152
    if count != expected_count:
        raise ValueError(f"Expected {expected_count} input cases, got {count}")
    return {
        "format_version": 1,
        "source_sha256": {
            name: report["source_sha256"][name] for name in ["NORWIND.EXE", "ARMY__02.DAT", "ARMY__00.WRK"]
        },
        "spec": spec,
        "case_count": count,
        "sha256": digest.hexdigest(),
        "trace_address": f"{TRACE_OFFSET:04X}",
        "raw_inputs_trace_sha256": raw_inputs_digest.hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = generate(args.game)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"BFC9 cases={result['case_count']} trace={result['trace_address']} sha256={result['sha256']}")


if __name__ == "__main__":
    main()
