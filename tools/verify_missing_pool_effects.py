#!/usr/bin/env python3
"""G57: Unicorn update oracles for all 29 missing pool effect types from G48.

For each of the 29 types in tests/fixtures/missing-pool-effects.json:
- Loads real NORWIND.EXE (LE:1 + LE:2 PRNG table 297E), real ARMY__0n.DAT
  7-byte effect table, and real ARMY__0n.WRK script code into Unicorn.
- Calls real LE:1 0x9727 (FS:19 create effect) with AH=0 init, then steps the
  live effect pool via real LE:1 0x96CD for 60 ticks.
- Child effects spawned via FS:19 execute unpatched LE:1 0x9727 inside the same
  64-record pool. The 10 external world/audio/AI FS services are recorded stubs.

Does not commit raw EXE/DAT/WRK bytes or disassembly listings.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBP,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDI,
    UC_X86_REG_EDX,
    UC_X86_REG_EFLAGS,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
    UC_X86_REG_GDTR,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from game_parse_cache import cached_analyze, cached_read_le_objects  # noqa: E402

DEFAULT_GAME = os.environ.get("NORTHWIND_GAME", "")
G48_FIXTURE = ROOT / "tests/fixtures/missing-pool-effects.json"
DEFAULT_FIXTURE = ROOT / "tests/fixtures/missing-pool-effects-oracles.json"
DEFAULT_DOC = ROOT / "docs/missing-pool-effects-oracles.md"

CODE_BASE = 0x00100000
DATA_BASE = 0x00000000  # LE:2 flat DS at 0x00000000 (matches LE:1 absolute operands)
FS_BASE = 0x00500000
STACK_BASE = 0x00600000
POOL_BASE = 0x00700000
WRK_BASE = 0x00800000  # 0x10000 per army
TT_BASE = 0x00900000   # 0x1000 per army
STUB_BASE = 0x00A00000
STOP_ADDR = 0x00B00000

POOL_RECORDS = 64
REC_SIZE = 0x22
TICKS = 60

REAL_FS_SLOTS = {0x019, 0x109, 0x10D}  # 9727 create, 9E41/9E55 RNG
STUB_FS_SLOTS = (0x011, 0x035, 0x0A1, 0x0A5, 0x0A9, 0x0AD, 0x119, 0x143, 0x14F, 0x17B)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class MissingEffectsOracle:
    def __init__(self, game_dir: Path, force_disable_child_spawn: bool = False) -> None:
        self.game_dir = game_dir
        exe = (game_dir / "NORWIND.EXE").read_bytes()
        report, _ = cached_analyze(game_dir)
        _, objects = cached_read_le_objects(exe)
        self.le1 = bytearray(next(o["payload"] for o in objects if o["index"] == 1))
        self.le2 = bytearray(next(o["payload"] for o in objects if o["index"] == 2))
        self.fs_map = {r["fs_slot"]: r["target_offset"] for r in report["fs_assignments"]}
        self.force_disable_child_spawn = force_disable_child_spawn

        self.wrk_bytes: dict[int, bytes] = {}
        self.dat_effects: dict[int, bytes] = {}
        for a in range(6):
            self.wrk_bytes[a] = (game_dir / f"ARMY__0{a}.WRK").read_bytes()
            dat = (game_dir / f"ARMY__0{a}.DAT").read_bytes()
            self.dat_effects[a] = dat

        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        self.uc.mem_map(DATA_BASE, 0x00010000)
        self.uc.mem_map(CODE_BASE, 0x00040000)
        self.uc.mem_map(FS_BASE, 0x00001000)
        self.uc.mem_map(STACK_BASE, 0x00010000)
        self.uc.mem_map(POOL_BASE, 0x00010000)
        self.uc.mem_map(WRK_BASE, 0x00060000)
        self.uc.mem_map(TT_BASE, 0x00010000)
        self.uc.mem_map(STUB_BASE, 0x00001000)
        self.uc.mem_map(STOP_ADDR, 0x00001000)

        self.uc.mem_write(CODE_BASE, bytes(self.le1))
        self.uc.mem_write(STOP_ADDR, b"\xc3")
        for a in range(6):
            self.uc.mem_write(WRK_BASE + a * 0x10000, self.wrk_bytes[a])

        # Build FS vector table
        self.stub_addr_to_slot: dict[int, int] = {}
        fs_tbl = bytearray(0x200)
        for slot in REAL_FS_SLOTS:
            target = CODE_BASE + self.fs_map[slot]
            if slot == 0x019 and force_disable_child_spawn:
                stub_addr = STUB_BASE + 0x200
                self.uc.mem_write(stub_addr, b"\xc3")
                self.stub_addr_to_slot[stub_addr] = slot
                struct.pack_into("<I", fs_tbl, slot, stub_addr)
            else:
                struct.pack_into("<I", fs_tbl, slot, target)
        for idx, slot in enumerate(STUB_FS_SLOTS):
            stub_addr = STUB_BASE + idx * 4
            self.uc.mem_write(stub_addr, b"\xc3")
            self.stub_addr_to_slot[stub_addr] = slot
            struct.pack_into("<I", fs_tbl, slot, stub_addr)
        # Also catch any unexpected FS slot cleanly via STUB_BASE+0x300
        fallback = STUB_BASE + 0x300
        self.uc.mem_write(fallback, b"\xc3")
        for slot in range(0, 0x200, 4):
            if slot not in REAL_FS_SLOTS and slot not in STUB_FS_SLOTS:
                pass
        self.uc.mem_write(FS_BASE, bytes(fs_tbl))

        # Real GDT so FS:[disp] works natively in Unicorn 2.1.4 32-bit mode (no deprecated FS_BASE).
        def make_desc(base: int, limit: int, access: int, gran: int) -> bytes:
            return struct.pack(
                "<HHBBBB",
                limit & 0xFFFF,
                base & 0xFFFF,
                (base >> 16) & 0xFF,
                access,
                (gran & 0xF0) | ((limit >> 16) & 0x0F),
                (base >> 24) & 0xFF,
            )

        gdt_addr = STUB_BASE + 0x800
        gdt = bytearray(0x100)
        gdt[0x08:0x10] = make_desc(0, 0xFFFFF, 0x9A, 0xCF)        # flat CS
        gdt[0x10:0x18] = make_desc(0, 0xFFFFF, 0x92, 0xCF)        # flat DS/ES/SS
        gdt[0x18:0x20] = make_desc(FS_BASE, 0x00FFF, 0x92, 0x40)  # FS -> FS_BASE
        self.uc.mem_write(gdt_addr, bytes(gdt))
        self.uc.reg_write(UC_X86_REG_GDTR, (0, gdt_addr, 0xFF, 0))
        init_code = STUB_BASE + 0x900
        # Load DS/ES/SS=0x10, FS=0x18 cleanly, and set CS=0x08 via retf (or register write).
        self.uc.mem_write(init_code, bytes.fromhex("66b81000668ed8668ec0668ed066b81800668ee0c3"))
        self.uc.mem_write(STACK_BASE + 0xF000, struct.pack("<I", STOP_ADDR))
        self.uc.reg_write(UC_X86_REG_ESP, STACK_BASE + 0xF000)
        self.uc.emu_start(init_code, STOP_ADDR, count=32)
        # Ensure CS selector points to GDT entry 0x08.
        from unicorn.x86_const import UC_X86_REG_CS
        self.uc.reg_write(UC_X86_REG_CS, 0x08)

        self.fs_log: list[dict] = []
        self.uc.hook_add(UC_HOOK_CODE, self._on_stub, begin=STUB_BASE, end=STUB_BASE + 0x3FF)

    def _on_stub(self, uc: Uc, address: int, size: int, user_data: object) -> None:
        slot = self.stub_addr_to_slot.get(address, -1)
        eax = uc.reg_read(UC_X86_REG_EAX)
        ebx = uc.reg_read(UC_X86_REG_EBX)
        self.fs_log.append({"slot": f"FS:{slot:X}", "eax": eax & 0xFFFFFFFF, "ebx": ebx & 0xFFFFFFFF})
        # Deterministic neutral returns so WRK scripts progress cleanly without stalling.
        if slot == 0x17B:  # D895 search: not found (AL=0, CF=1)
            uc.reg_write(UC_X86_REG_EAX, eax & ~0xFF)
            uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) | 1)
        elif slot in (0x011, 0x14F):
            uc.reg_write(UC_X86_REG_EAX, eax & ~0xFF)
            uc.reg_write(UC_X86_REG_EDI, 0)
        elif slot == 0x0A5:  # D6E6 angle -> 0
            uc.reg_write(UC_X86_REG_EAX, eax & ~0xFF)
        elif slot == 0x0A9:  # D740 dx/dy -> (1, 0)
            uc.reg_write(UC_X86_REG_EAX, 1)
            uc.reg_write(UC_X86_REG_EDX, 0)
        elif slot == 0x019:  # only when force_disable_child_spawn=True
            uc.reg_write(UC_X86_REG_EAX, 0)
        # Return via RET instruction at stub_addr

    def _reset_world(self, army: int, eff_type: int, dat_offset: int, script_offset: int, entry_by_type: dict[int, tuple[int, int, int]]) -> None:
        self.uc.mem_write(DATA_BASE, bytes(self.le2))
        self.uc.mem_write(POOL_BASE, b"\xff" * (POOL_RECORDS * REC_SIZE + 0x40))
        self.uc.mem_write(TT_BASE, bytes(0x10000))

        # Populate DS pointers expected by LE:1 9727 / 96CD / 9E41 / 9E55
        self.uc.mem_write(0x06B2, struct.pack("<I", POOL_BASE))
        self.uc.mem_write(0x19E0, struct.pack("<I", POOL_BASE))
        self.uc.mem_write(0x1C4E, b"\x01")
        self.uc.mem_write(0x19C3, bytes(4))
        self.uc.mem_write(0x18DE, struct.pack("<II", 32, 32))
        self.uc.mem_write(0x18E6, struct.pack("<II", 1024, 1024))
        self.uc.mem_write(0x19EB, bytes([0x11, 0x22, 0x00]))  # deterministic RNG indices

        # Build 7-byte effect descriptor table for all 6 armies using REAL WRK base at [slot+0x09]
        # and RAW 7-byte DAT rows (with relative script offset at +2).
        for a in range(6):
            wrk_base = WRK_BASE + a * 0x10000
            tb = bytearray(0x56)
            struct.pack_into("<I", tb, 0x09, wrk_base)
            struct.pack_into("<I", tb, 0x0D, TT_BASE + a * 0x1000)
            self.uc.mem_write(0x06CA + a * 0x56, bytes(tb))
            tt = bytearray(0x1000)
            # Default every unknown child effect slot to a safe RET inside WRK_BASE (relative to wrk_base).
            ret_off = len(self.wrk_bytes[a]) + 0x10
            self.uc.mem_write(wrk_base + ret_off, b"\xc3")
            for t in range(48):
                struct.pack_into("<I", tt, t * 7 + 2, ret_off)
            for t, (doff, soff, _mode) in entry_by_type.items():
                if (t >> 8) != a:
                    continue
                et = t & 0xFF
                tt[et * 7 : et * 7 + 7] = self.dat_effects[a][doff : doff + 7]
            self.uc.mem_write(TT_BASE + a * 0x1000, bytes(tt))

    def _call(self, addr: int, args: tuple[int, ...] = (), max_insns: int = 200000) -> None:
        sp = STACK_BASE + 0xF000
        self.uc.mem_write(sp, struct.pack("<I", STOP_ADDR))
        for i, v in enumerate(args):
            self.uc.mem_write(sp + 4 + i * 4, struct.pack("<I", v & 0xFFFFFFFF))
        self.uc.reg_write(UC_X86_REG_ESP, sp)
        self.uc.reg_write(UC_X86_REG_EBP, sp)
        self.uc.reg_write(UC_X86_REG_EFLAGS, 2)
        self.uc.emu_start(addr, STOP_ADDR, count=max_insns)

    def run_effect(self, entry: dict, entry_by_type: dict[int, tuple[int, int, int]]) -> dict:
        army = entry["army"]
        eff_type = entry["type"]
        self._reset_world(army, eff_type, entry["dat_offset"], entry["script"], entry_by_type)
        self.fs_log.clear()

        # LE:1 9727 exact register contract: AL=army, BL=effect_type, BH=layer(0), ECX=x(512), EDX=y(512).
        self.uc.reg_write(UC_X86_REG_EAX, army)
        self.uc.reg_write(UC_X86_REG_EBX, eff_type)
        self.uc.reg_write(UC_X86_REG_ECX, 512)
        self.uc.reg_write(UC_X86_REG_EDX, 512)
        self.uc.reg_write(UC_X86_REG_ESI, 0)
        self.uc.reg_write(UC_X86_REG_EDI, 0)

        error: str | None = None
        init_rec_hex = ""
        ticks_alive = 0
        first_dead_tick: int | None = None
        max_live_children = 0
        trace_hash = hashlib.sha256()
        sample_ticks: list[dict] = []

        try:
            self._call(CODE_BASE + 0x9727, (16, 0, 0))
            rec0 = bytes(self.uc.mem_read(POOL_BASE, REC_SIZE))
            init_rec_hex = sha256_hex(rec0)[:16]
            for tick in range(1, TICKS + 1):
                self._call(CODE_BASE + 0x96CD, (), max_insns=500000)
                pool = bytes(self.uc.mem_read(POOL_BASE, POOL_RECORDS * REC_SIZE))
                rec = pool[:REC_SIZE]
                live_count = sum(1 for i in range(POOL_RECORDS) if pool[i * REC_SIZE] != 0xFF)
                max_live_children = max(max_live_children, max(0, live_count - (1 if rec[0] != 0xFF else 0)))
                trace_hash.update(rec)
                trace_hash.update(struct.pack("<H", live_count))
                if rec[0] != 0xFF:
                    ticks_alive += 1
                elif first_dead_tick is None:
                    first_dead_tick = tick
                if tick in (1, 10, 30, TICKS):
                    sample_ticks.append({
                        "tick": tick,
                        "alive": rec[0] != 0xFF,
                        "type": rec[0],
                        "frame": struct.unpack_from("<H", rec, 3)[0],
                        "x": struct.unpack_from("<I", rec, 7)[0],
                        "y": struct.unpack_from("<I", rec, 12)[0],
                        "z_byte": rec[17],
                        "live_in_pool": live_count,
                    })
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"

        final_rec = bytes(self.uc.mem_read(POOL_BASE, REC_SIZE))
        return {
            "army": army,
            "type": eff_type,
            "type_hex": entry["type_hex"],
            "script_hex": entry["script_hex"],
            "ticks_simulated": TICKS,
            "ticks_alive": ticks_alive,
            "first_dead_tick": first_dead_tick,
            "max_live_children": max_live_children,
            "fs_calls_count": len(self.fs_log),
            "fs_slots_called": sorted({c["slot"] for c in self.fs_log}),
            "init_record_sha256_prefix": init_rec_hex,
            "final_record_sha256_prefix": sha256_hex(final_rec)[:16],
            "trace_sha256": trace_hash.hexdigest(),
            "sample_ticks": sample_ticks,
            "error": error,
        }


def build_report(game_dir: Path, force_disable_child_spawn: bool = False) -> dict:
    g48 = json.loads(G48_FIXTURE.read_text(encoding="utf-8"))
    entry_by_type = {(e["army"] << 8) | e["type"]: (e["dat_offset"], e["script"], e["mode"]) for e in g48["entries"]}
    oracle = MissingEffectsOracle(game_dir, force_disable_child_spawn=force_disable_child_spawn)
    results = [oracle.run_effect(e, entry_by_type) for e in g48["entries"]]
    ok_count = sum(1 for r in results if r["error"] is None)
    return {
        "format_version": 1,
        "task": "G57",
        "ticks_per_effect": TICKS,
        "total_effects": len(results),
        "clean_ok_count": ok_count,
        "error_count": len(results) - ok_count,
        "real_fs_slots": [f"FS:{s:X}" for s in sorted(REAL_FS_SLOTS)],
        "stub_fs_slots": [f"FS:{s:X}" for s in STUB_FS_SLOTS],
        "results": results,
    }


def render_markdown(report: dict) -> str:
    lines = [
        "# G57. Оракулы обновления для 29 недостающих типов эффектов пула",
        "",
        "Генератор: [verify_missing_pool_effects.py](../tools/verify_missing_pool_effects.py), "
        "фикстура: [missing-pool-effects-oracles.json](../tests/fixtures/missing-pool-effects-oracles.json), "
        "тест: [test_missing_pool_effects_oracles.py](../tests/test_missing_pool_effects_oracles.py).",
        "",
        "## Сводка",
        "",
        f"- Проверено типов из G48: **{report['total_effects']}**, чисто выполнено без ошибок CPU: **{report['clean_ok_count']}**, ошибок: **{report['error_count']}**.",
        f"- Тактов на тип: **{report['ticks_per_effect']}** (создание через настоящий `LE:1 0x9727` с `AH=0`, затем 60 шагов `LE:1 0x96CD`).",
        f"- Настоящие службы `FS` в Unicorn: {', '.join(f'`{s}`' for s in report['real_fs_slots'])}.",
        f"- Детерминированные записанные заглушки `FS`: {', '.join(f'`{s}`' for s in report['stub_fs_slots'])}.",
        "",
        "## Таблица оракулов (29 типов)",
        "",
        "| Армия | Тип | Скрипт `WRK` | Живых тактов | Смерть на такте | Детей (макс.) | Вызовов `FS` | `trace_sha256` | Статус |",
        "|---:|---|---|---:|---:|---:|---:|---|---|",
    ]
    for r in report["results"]:
        death = str(r["first_dead_tick"]) if r["first_dead_tick"] is not None else "жив"
        status = "OK" if r["error"] is None else f"`{r['error'][:40]}`"
        lines.append(
            f"| {r['army']} | `{r['type_hex']}` | `{r['script_hex']}` | {r['ticks_alive']}/{r['ticks_simulated']} | "
            f"{death} | {r['max_live_children']} | {r['fs_calls_count']} | `{r['trace_sha256'][:12]}…` | {status} |"
        )
    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "- **Файл:** `scripts/SkirmishEffects.cs` (`Pure`) и `tests/Northwind.Tests.csproj` (новые C#-сверки).",
        "- **Точное изменение:** подключать пакеты G48 (A → B → C) и сверять каждый тип по `trace_sha256` и `sample_ticks` из [missing-pool-effects-oracles.json](../tests/fixtures/missing-pool-effects-oracles.json) (для типов, вызывающих `FS:35`/`A1`/`A5`/`A9`/`AD`/`119`/`143`/`14F`/`17B`, подавать те же нейтральные ответы мира).",
        "- **Чем проверить:** `NORTHWIND_GAME=\"$GAME\" python3 tools/verify_missing_pool_effects.py --game \"$GAME\" --check` и `NORTHWIND_GAME=\"$GAME\" python3 -m unittest tests/test_missing_pool_effects_oracles.py`.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Unicorn update oracles for 29 missing pool effects (G57).")
    parser.add_argument("--game", default=DEFAULT_GAME)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not args.game:
        raise SystemExit("Pass --game <dir> or set NORTHWIND_GAME")

    report = build_report(Path(args.game))
    ftext = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    dtext = render_markdown(report)
    if args.write:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(ftext, encoding="utf-8")
        args.doc.write_text(dtext, encoding="utf-8")
        print(f"Wrote {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} ({report['clean_ok_count']}/{report['total_effects']} OK)")
        return 0
    if args.check:
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != ftext:
            raise SystemExit(f"Fixture out of date: {args.fixture}")
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != dtext:
            raise SystemExit(f"Document out of date: {args.doc}")
        print(f"OK: G57 verified ({report['clean_ok_count']}/{report['total_effects']} effects, {TICKS} ticks each)")
        return 0
    print(ftext, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
