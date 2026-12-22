"""C119: synthetic campaign ending contracts, using existing original implementations.

Regions: native 10BD4 -> 110C8 at CampaignState.Advance's scheduling boundary.
This is a coordinator contract, not evidence of the original caller's cadence.
Leader: 44C0..4543 only; camera/message are recorded boundaries, no turn timer tick.
Exit: both real map-10 records, WRK 3A9 -> real FS:1A3/11D2E; area is an input.
"""

import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import struct

from unicorn.x86_const import *
from analyze_executable import analyze
from forestry_source import source_constants
from verify_campaign_marks import machine, BASE
from verify_campaign_regions import RegionOracle, REGION, RECORD
from verify_unit_scripts import UnitOracle

ROOT = Path(__file__).resolve().parents[1]
PROFILES = [
    "six",
    "seven",
    "eight",
    "enemy",
    "allied3",
    "allied4",
    "neutral5",
    "settled",
    "self",
    "third2000",
    "thirdAbsent",
    "enemy1999",
    "war",
    "prior2",
    "prior3",
]
# Valid operand mutations; each must change a returned result, never merely crash.
MUTATIONS = [
    ("LE:1", 0x11128, 7, 8),
    ("LE:1", 0x11142, 0xCF, 0xCE),
    ("LE:1", 0x44D7, 0x7F, 0x77),  # signed JG -> unsigned JA
    ("LE:1", 0x4542, 2, 3),
    ("ARMY__00.WRK", 0x3C1, 0x3F, 0x7F),
    ("ARMY__00.WRK", 0x3E8, 3, 2),
]


def region_input(profile, player):
    b = bytearray(12 * REGION)
    active = 6 if profile == "six" else 8 if profile == "eight" else 7
    for r in range(active):
        b[r * REGION] = 1
        for a in range(8):
            at = r * REGION + 1 + a * RECORD
            b[at] = a
    at = 1 + ((player + 1) % 8) * RECORD
    if profile in ["enemy", "allied3", "allied4", "neutral5", "settled", "self", "enemy1999", "war"]:
        struct.pack_into("<II", b, at + 0x11, 10000, 0)  # strength; preserve field gap
        struct.pack_into("<I", b, at + 0x17, 1999 if profile == "enemy1999" else 2000)
        b[at + 1 + player] = {"allied3": 3, "allied4": 4, "neutral5": 5}.get(profile, 2)
        if profile == "settled":
            b[at + 0x59] = 1
        if profile == "self":
            b[at] = player
        if profile == "war":
            b[at + 0x57] = b[at + 0x58] = 1
            other = 1 + player * RECORD
            struct.pack_into("<I", b, other + 0x11, 50000)
            struct.pack_into("<I", b, other + 0x17, 5000)
            b[other + 1 + ((player + 1) % 8)] = 2
    struct.pack_into("<I", b, 2 * REGION + 1 + 0x17, 2000 if profile == "third2000" else 1999)
    if profile == "thirdAbsent":
        b[2 * REGION] = 0
    return b


def exit_sources(game=None):
    scenario = json.loads((ROOT / "assets/imported/maps/10/scenario.json").read_text())
    out = []
    for slot in scenario["slots"]:
        for index, obj in enumerate(slot["objects"]):
            if obj["template_file"] == "ARMY__00.DAT" and obj["template_index"] == 24:
                raw = bytes.fromhex(obj["raw_record_hex"])
                if game:
                    blob = (game / slot["object_file"]).read_bytes()
                    assert blob[obj["file_offset"] : obj["file_offset"] + len(raw)] == raw
                out.append(dict(slot=slot["slot_index"], index=index, sha256=hashlib.sha256(raw).hexdigest()))
    if len(out) != 2:
        raise ValueError("Expected the two original map-10 exits")
    return out


def exit_record(source):
    scenario = json.loads((ROOT / "assets/imported/maps/10/scenario.json").read_text())
    slot = next(s for s in scenario["slots"] if s["slot_index"] == source["slot"])
    raw = bytes.fromhex(slot["objects"][source["index"]]["raw_record_hex"])
    return raw + bytes(80 - len(raw))


class ExitOracle(UnitOracle):
    RANGES = {"unit": ([(0x11D2E, 0x11D34)], [(0x3A9, 0x3F0)])}


def generate(game, mutation=None):
    report, code = analyze(game)
    code = bytearray(code)
    wrk = bytearray((game / "ARMY__00.WRK").read_bytes())
    if mutation:
        module, at, old, new = mutation
        payload = code if module == "LE:1" else wrk
        if payload[at] != old:
            raise ValueError(f"Mutation guard {module}:{at:X} {payload[at]:02X} != {old:02X}")
        payload[at] = new
    region = RegionOracle(bytes(code), report["fs_assignments"], source_constants(game))
    rows = []
    for player, profile, counter in product(range(3), PROFILES, [0x3FE, 0x3FF, 0xFFFFFFFF]):
        region.mode = "regions"
        region.prepare(32, 32)
        region.cpu.mem_write(region.MAP, bytes(region_input(profile, player)))
        for at, value in [
            (0x6C9, 12),
            (0x6C6, 8),
            (0x1C4E, 1),
            (0x1972, player),
            (0x1EC6, 2 if profile == "prior2" else 3 if profile == "prior3" else 0),
        ]:
            region.cpu.mem_write(at, bytes([value]))
        region.cpu.mem_write(0x3E87, struct.pack("<I", region.MAP))
        region.cpu.mem_write(0x3E8B, struct.pack("<I", counter))
        frames = []
        won = False
        for _ in range(3):
            region.run(region.CODE + 0x10BD4)
            now = struct.unpack("<I", region.cpu.mem_read(0x3E8B, 4))[0]
            if now & 0x3FF == 0 and region.cpu.mem_read(0x1EC6, 1)[0] != 3:
                region.run(region.CODE + 0x110C8)
                won = region.cpu.mem_read(0x1EC6, 1)[0] == 3
            output = (
                bytes(region.cpu.mem_read(region.MAP, 12 * REGION))
                + bytes(region.cpu.mem_read(0x3E8B, 4))
                + bytes(region.cpu.mem_read(0x1EC6, 1))
            )
            frames.append(hashlib.sha256(output).hexdigest())
        rows.append(
            dict(
                player=player,
                profile=profile,
                counter=counter,
                updates=3,
                frames=frames,
                state=region.cpu.mem_read(0x1EC6, 1)[0],
                won=won,
            )
        )
    cpu = machine(game)
    cpu.mem_write(BASE, bytes(code))
    # Boundaries already verified by C99; this slice compares mission-rule state only.
    for pc in [0xA320, 0xEDD5]:
        cpu.mem_write(BASE + pc, b"\xc3")
    leaders = []
    for player, hp, phase, timer, settlements in product(
        range(3), [None, 0, 1, 127, 128, 255], [0, 254, 255], [-1, 777], [0, 3]
    ):
        cpu.mem_write(0x1972, bytes([player]))
        cpu.mem_write(0x1974, struct.pack("<I", 0 if hp is None else 0x60000))
        cpu.mem_write(0x60000, bytes(80))
        cpu.mem_write(0x60019, bytes([hp or 0]))
        cpu.mem_write(0x1CAD, struct.pack("<i", timer))
        cpu.mem_write(0x1EC6, b"\0")
        cpu.mem_write(0x1CCB + player * 22, b"A")
        # All settlement counts are in the campaign layer, deliberately varied while 44C0 runs.
        cpu.mem_write(0x40000, bytes(region_input("seven", player)))
        cpu.mem_write(0x3E87, struct.pack("<I", 0x40000))
        for r in range(settlements):
            cpu.mem_write(0x40000 + r * REGION + 1 + player * RECORD + 0x59, b"\1")
        states = []
        for frame in range(4):
            cpu.mem_write(0x19EA, bytes([(phase + frame) & 255]))
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.emu_start(BASE + 0x44C0, BASE + 0x4543, count=1000)
            if cpu.reg_read(UC_X86_REG_EIP) != BASE + 0x4543:
                raise ValueError("Leader failed to reach boundary")
            states.append(
                [
                    bool(any(cpu.mem_read(0x1974, 4))),
                    struct.unpack("<i", cpu.mem_read(0x1CAD, 4))[0],
                    cpu.mem_read(0x1EC6, 1)[0],
                    cpu.mem_read(0x1CCB + player * 22, 1)[0] == 255,
                ]
            )
        leaders.append(
            dict(player=player, hp=hp, phase=phase, timer=timer, settlements=settlements, frames=states)
        )
    sources = exit_sources(game)
    exits = []
    oracle = ExitOracle(bytes(code), report["fs_assignments"], source_constants(game))
    oracle.mode = "unit"
    oracle.cpu.mem_write(oracle.WRK, bytes(wrk))
    oracle.cpu.ctl_flush_tb()
    area_slot = next(x["target_offset"] for x in report["fs_assignments"] if x["fs_slot"] == 0x14B)
    for player, source, phase, area, prior in product(
        range(3), range(2), [63, 64, 65, 128], [0, 1, 2], [0, 2]
    ):
        log = bytearray()

        def query():
            log.extend(
                b"A"
                + struct.pack("<II", oracle.cpu.reg_read(UC_X86_REG_ECX), oracle.cpu.reg_read(UC_X86_REG_EDX))
            )
            oracle.ret(eax=area)

        oracle.stubs = {area_slot: query}
        oracle.prepare(32, 32)
        oracle.cpu.mem_write(oracle.POOL + 0x800, exit_record(sources[source]))
        oracle.cpu.mem_write(0x1972, bytes([player]))
        oracle.cpu.mem_write(0x1EC6, bytes([prior]))
        # FS has a non-zero base in OccupancyOracle; both descriptor and real setter are exercised.
        oracle.cpu.mem_write(oracle.FS + 0x10, bytes([phase]))
        for ah in [0, 1]:
            oracle.cpu.reg_write(UC_X86_REG_ESI, oracle.POOL + 0x800)
            oracle.cpu.reg_write(UC_X86_REG_EDI, oracle.POOL + 0x800)
            oracle.cpu.reg_write(UC_X86_REG_EAX, ah << 8)
            oracle.run(oracle.WRK + 0x3A9)
            if oracle.cpu.reg_read(UC_X86_REG_EIP) != oracle.STOP:
                raise ValueError("Exit did not return")
        output = (
            bytes(oracle.cpu.mem_read(oracle.POOL + 0x800, 80)) + bytes(oracle.cpu.mem_read(0x1EC6, 1)) + log
        )
        exits.append(
            dict(
                player=player,
                source=source,
                phase=phase,
                area=area,
                prior=prior,
                state=oracle.cpu.mem_read(0x1EC6, 1)[0],
                sha256=hashlib.sha256(output).hexdigest(),
            )
        )
    return dict(
        format_version=1,
        source_sha256={
            "NORWIND.EXE": report["source_sha256"]["NORWIND.EXE"],
            "ARMY__00.WRK": hashlib.sha256((game / "ARMY__00.WRK").read_bytes()).hexdigest(),
        },
        region_profiles=PROFILES,
        regions=rows,
        leaders=leaders,
        exit_sources=sources,
        exits=exits,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    a = p.parse_args()
    a.fixture.write_text(json.dumps(generate(a.game), separators=(",", ":")) + "\n")
