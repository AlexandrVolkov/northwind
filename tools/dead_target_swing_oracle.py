#!/usr/bin/env python3
"""G30: Unpatched Unicorn oracle for StartSwing (LE:1 93AD/93DF) against a deleted target (98DB/A758).

Proves via live unpatched x86 execution of LE:1 98DB (unlink/delete), A758 (pool allocation/reuse),
and 9210 -> 93AD/93DF (StartSwing) what remains in freed pool memory and what gets written into
attacker +28 (u16 X), +2A (u16 Y), and +27 (layer & 3) in three regimes:
  1. Target deleted by 98DB, pool slot NOT yet reused: 93DF reads target's intact last (X, Y, layer & 3).
  2. Target deleted by 98DB, pool slot reused by A758 for a new object of the SAME owner:
     A758 rep stosb zeroes the slot and writes the new object's (X, Y, layer); 93DF reads the new object's coords.
  3. Target deleted by 98DB, new object spawned for a DIFFERENT owner: old slot untouched; 93DF reads old coords.
  4. Comparison with current C# `OriginalUnitMotion.cs:118` (`world.Resolve(reference) ?? new byte[0x40]`),
     which produces +28=0, +2A=0, +27=0 (aiming at map corner (0, 0) layer 0).

Usage:
    python3 tools/dead_target_swing_oracle.py --game "$NORTHWIND_GAME" --write
    python3 tools/dead_target_swing_oracle.py --game "$NORTHWIND_GAME" --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDI,
    UC_X86_REG_EDX,
    UC_X86_REG_EBP,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects  # noqa: E402
from verify_campaign_marks import BASE, STOP, machine  # noqa: E402

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "dead-target-swing-oracle.json"
DOC_PATH = ROOT / "docs" / "dead-target-swing-audit.md"

POOL_ADDR = 0x60000
AI_ADDR = 0x72000
DAT_ADDR = 0x52000
WRK_ADDR = 0x90000
STACK_TOP = 0x80000


def _call(cpu, entry: int, regs: dict[int, int], stop_at: int = STOP) -> None:
    cpu.mem_write(STACK_TOP, struct.pack("<I", STOP))
    cpu.reg_write(UC_X86_REG_ESP, STACK_TOP)
    for r, v in regs.items():
        cpu.reg_write(r, v & 0xFFFFFFFF)
    cpu.emu_start(BASE + entry, stop_at, count=200000)
    if cpu.reg_read(UC_X86_REG_EIP) != stop_at:
        raise RuntimeError(f"0x{entry:X} stopped at 0x{cpu.reg_read(UC_X86_REG_EIP) - BASE:X}, expected 0x{stop_at:X}")


def _setup_world(game: Path, *, target_x: int, target_y: int, target_layer: int, target_owner: int = 1):
    cpu = machine(game)
    w = cpu.mem_write
    put = lambda p, *vals: w(p, struct.pack(f"<{len(vals)}I", *vals))

    dat2 = (game / "ARMY__02.DAT").read_bytes()
    sz = struct.unpack_from("<H", dat2, 0)[0]
    put(0x6AA, POOL_ADDR)
    put(0x6BA, AI_ADDR)
    slot2 = 0x6CA + 2 * 86
    put(slot2 + 4, DAT_ADDR)
    # Minimal WRK stub at WRK_ADDR returning immediately on AH=0 (for A758's `call [0x19c3]` init callback)
    w(DAT_ADDR, dat2[2 : 2 + sz])
    w(WRK_ADDR, b"\xc3" * 0x2000)  # RET for any WRK offset during A758 AH=0 init (keeps test focused on pool bytes)
    put(slot2 + 9, WRK_ADDR)

    # Participant 0 (attacker owner): slab at POOL+0x1000..0x1800, 1 object (attacker at POOL+0x1000)
    p0 = 0x97A
    w(p0, bytes([2]))
    put(p0 + 5, POOL_ADDR + 0x1000)  # slab start linear ptr
    put(p0 + 14, 0x1000)             # chain head offset from POOL
    put(p0 + 9, 0x1040)              # chain end offset from POOL

    # Participant 1 (target owner): slab at POOL+0x2000..0x2800, 2 objects:
    #   obj A (target) at POOL+0x2000 (size 0x40), obj B (survivor) at POOL+0x2040 (size 0x40)
    p1 = 0x97A + 0xF5
    w(p1, bytes([2]))
    put(p1 + 5, POOL_ADDR + 0x2000)
    put(p1 + 14, 0x2000)
    put(p1 + 9, 0x2080)

    # Participant 2 (other owner): slab at POOL+0x3000..0x3800, empty
    p2 = 0x97A + 2 * 0xF5
    w(p2, bytes([2]))
    put(p2 + 5, POOL_ADDR + 0x3000)
    put(p2 + 14, 0x3000)
    put(p2 + 9, 0x3000)

    # Attacker (ARMY__02:0 militia) at POOL+0x1000, aiming at target_ref = 0x2000 with +22 = 0xFF (object target!)
    atk = POOL_ADDR + 0x1000
    w(atk, bytes(64))
    w(atk + 0x00, bytes([2]))           # army 2
    w(atk + 0x03, bytes([0]))           # owner 0
    put(atk + 0x04, 320, 320)
    w(atk + 0x0E, bytes([0]))           # tmpl 0 (militia)
    put(atk + 0x10, 0x40)               # stride
    w(atk + 0x19, bytes([50]))          # HP
    put(atk + 0x1C, 0x2000)             # target_ref = 0x2000!
    w(atk + 0x22, bytes([0xFF]))        # 0xFF -> object target branch (93DF)
    w(atk + 0x25, bytes([2]))           # facing dir = 2
    w(atk + 0x2D, bytes([0x30]))        # request = 3 (start swing)

    # Target (ARMY__02:0 militia) at POOL+0x2000 (offset 0x2000)
    tgt = POOL_ADDR + 0x2000
    w(tgt, bytes(64))
    w(tgt + 0x00, bytes([2]))
    w(tgt + 0x03, bytes([target_owner]))
    put(tgt + 0x04, target_x, target_y)
    w(tgt + 0x0D, bytes([target_layer]))
    w(tgt + 0x0E, bytes([0]))
    put(tgt + 0x10, 0x40)
    w(tgt + 0x19, bytes([0xFA]))        # decayed to -6 right before 98DB

    # Survivor (ARMY__02:0) at POOL+0x2040 so participant 1's list remains non-empty after unlinking 0x2000
    surv = POOL_ADDR + 0x2040
    w(surv, bytes(64))
    w(surv + 0x00, bytes([2]))
    w(surv + 0x03, bytes([target_owner]))
    put(surv + 0x04, 960, 960)
    w(surv + 0x0D, bytes([1]))
    w(surv + 0x0E, bytes([0]))
    put(surv + 0x10, 0x40)
    w(surv + 0x19, bytes([50]))

    tmpl0_addr = DAT_ADDR  # template 0 is at offset 0 of DAT_ADDR
    return cpu, atk, tgt, tmpl0_addr


def run_case(
    game: Path,
    *,
    case_id: str,
    target_x: int,
    target_y: int,
    target_layer: int,
    reuse_mode: str,
    new_x: int = 0,
    new_y: int = 0,
    new_layer: int = 0,
) -> dict[str, Any]:
    cpu, atk, tgt, tmpl0_addr = _setup_world(
        game, target_x=target_x, target_y=target_y, target_layer=target_layer
    )
    tgt_before_98db = bytes(cpu.mem_read(tgt, 64))

    # 1. Execute real unpatched LE:1 98DB to delete/unlink target at POOL+0x2000
    _call(cpu, 0x98DB, {UC_X86_REG_ESI: tgt})
    tgt_after_98db = bytes(cpu.mem_read(tgt, 64))
    bytes_changed_by_98db = [i for i in range(64) if tgt_before_98db[i] != tgt_after_98db[i]]
    p1_head_after_98db = struct.unpack("<I", bytes(cpu.mem_read(0x97A + 0xF5 + 14, 4)))[0]
    assert p1_head_after_98db == 0x2040, f"Expected head 0x2040 after 98DB, got 0x{p1_head_after_98db:X}"

    # 2. Optionally call real unpatched A758 to allocate a new object
    reused_addr = None
    if reuse_mode in ("same_owner_reuse", "other_owner_spawn"):
        spawn_owner = 1 if reuse_mode == "same_owner_reuse" else 2
        # A758 inputs: AL=army(2), AH=owner, BL=template(0), BH=layer, ECX=X, EDX=Y
        _call(
            cpu,
            0xA758,
            {
                UC_X86_REG_EAX: (spawn_owner << 8) | 2,
                UC_X86_REG_EBX: (new_layer << 8) | 0,
                UC_X86_REG_ECX: new_x,
                UC_X86_REG_EDX: new_y,
            },
        )
        reused_addr = cpu.reg_read(UC_X86_REG_EDI) - POOL_ADDR

    tgt_before_swing = bytes(cpu.mem_read(tgt, 64))

    # 3. Execute real unpatched LE:1 93AD (StartSwing -> 93DF -> 9424 jmp 934E)
    # Stop right at 0x9424 (the jump to motion epilogue 934E) so we inspect exact +28, +2A, +27, +01, +26!
    _call(
        cpu,
        0x93AD,
        {UC_X86_REG_ESI: atk, UC_X86_REG_EBP: tmpl0_addr},
        stop_at=BASE + 0x9424,
    )
    atk_after = bytes(cpu.mem_read(atk, 64))
    sw_x = struct.unpack_from("<H", atk_after, 0x28)[0]
    sw_y = struct.unpack_from("<H", atk_after, 0x2A)[0]
    sw_layer = atk_after[0x27]
    sw_frame = struct.unpack_from("<H", atk_after, 0x01)[0]
    sw_timer = atk_after[0x26]

    return {
        "id": case_id,
        "reuse_mode": reuse_mode,
        "target_initial": {"x": target_x, "y": target_y, "layer_0d": target_layer},
        "bytes_changed_by_98db": bytes_changed_by_98db,
        "p1_chain_head_after_98db": f"0x{p1_head_after_98db:X}",
        "a758_allocated_offset": f"0x{reused_addr:X}" if reused_addr is not None else None,
        "pool_slot_before_swing": {
            "x_04": struct.unpack_from("<I", tgt_before_swing, 4)[0],
            "y_08": struct.unpack_from("<I", tgt_before_swing, 8)[0],
            "layer_0d": tgt_before_swing[0x0D],
            "hp_19": tgt_before_swing[0x19],
        },
        "x86_93df_result": {
            "plus_28_u16": sw_x,
            "plus_2a_u16": sw_y,
            "plus_27_layer": sw_layer,
            "plus_01_frame": sw_frame,
            "plus_26_timer": sw_timer,
        },
        "current_csharp_empty_record": {"plus_28_u16": 0, "plus_2a_u16": 0, "plus_27_layer": 0},
        "diverges_from_current_csharp": (sw_x, sw_y, sw_layer) != (0, 0, 0),
    }


def collect(game: Path) -> dict[str, Any]:
    raw = (game / "NORWIND.EXE").read_bytes()
    exe_sha = hashlib.sha256(raw).hexdigest()
    if exe_sha != EXE_SHA256:
        raise ValueError(f"Unexpected NORWIND.EXE SHA-256: {exe_sha}")

    # Verify exact instruction bytes of 93DF..9405 and 98DB..996E
    _, objs = read_le_objects(raw, INNER_MZ)
    code = objs[0]["payload"]
    assert code[0x93F0:0x9406] == bytes.fromhex("8b4704668946288b47086689462a8a470d2403884627")

    cases = [
        run_case(
            game,
            case_id="deleted_not_reused_ground",
            target_x=448,
            target_y=608,
            target_layer=0x01,
            reuse_mode="no_reuse",
        ),
        run_case(
            game,
            case_id="deleted_not_reused_air_layer2",
            target_x=736,
            target_y=288,
            target_layer=0x82,  # bits 0..1 == 2
            reuse_mode="no_reuse",
        ),
        run_case(
            game,
            case_id="deleted_other_owner_spawn_slot_untouched",
            target_x=512,
            target_y=416,
            target_layer=0x03,
            reuse_mode="other_owner_spawn",
            new_x=128,
            new_y=160,
            new_layer=0x01,
        ),
        run_case(
            game,
            case_id="deleted_same_owner_a758_reuses_exact_slot",
            target_x=448,
            target_y=608,
            target_layer=0x01,
            reuse_mode="same_owner_reuse",
            new_x=800,
            new_y=352,
            new_layer=0x02,
        ),
    ]

    return {
        "format_version": 1,
        "task": "G30",
        "source_exe_sha256": exe_sha,
        "verified_93f0_9405_hex": code[0x93F0:0x9406].hex(),
        "cases": cases,
    }


def render_doc(data: dict[str, Any]) -> str:
    lines = [
        "# G30. Взмах по пропавшей цели: что читает `93DF` после `98DB` и `A758`",
        "",
        "Инструмент: [`tools/dead_target_swing_oracle.py`](../tools/dead_target_swing_oracle.py), "
        "фикстура: [`tests/fixtures/dead-target-swing-oracle.json`](../tests/fixtures/dead-target-swing-oracle.json), "
        "тест: [`tests/test_dead_target_swing_oracle.py`](../tests/test_dead_target_swing_oracle.py).",
        "",
        "## 1. Что остаётся в записи объекта после смерти и освобождения (`98DB` / `A758`)",
        "",
        "1. **Удаление из списка (`LE:1 98DB..996E`):** вызывается из разложения трупа (`A5B2`, `12DFF`), перестройки линий (`BC28`) и лагерей (`11AF0`, `11B48`). **`98DB` не меняет и не обнуляет ни одного байта самой записи `[ESI]` (`0` изменённых байт из 64)!** Она лишь увеличивает счётчик потерь `[AI + 0x19F5/19F9]` и вырезает `ESI` из односвязного списка участника (`[part+0x0E]` / `[part+0x09]` / `[prev+0x10]`).",
        "2. **Какие байты сохраняются:** **все 64 байта записи цели**, включая `+0x04..+0x07` (`X`), `+0x08..+0x0B` (`Y`), `+0x0D` (`layer`, биты `0..1`), `+0x19` (`HP = 0xFA`), остаются нетронутыми в плоском пуле `[0x6AA] + target_ref`.",
        "3. **Когда байты перезаписываются (`LE:1 A758..A86F`):** только если позже `A758` создаёт новый объект **того же самого владельца** (`owner = [target+3]`), чей размер `DAT[0]` помещается в освободившееся окно (`A7B4..A7C8` в начале пула или `A7EA..A817` между записями). Тогда `A81C..A81E` (`rep stosb`) обнуляет окно (сохраняя `+0x10` шаг) и `A830..A836` записывает координаты `+4/+8` и слой `+0D` нового объекта. Спавн у **другого** владельца (`p2`) использует другой участок пула и освобождённую запись не трогает.",
        "4. **Ошибка текущего порта (`OriginalUnitMotion.cs:118`):** `world.Resolve(reference) ?? new byte[0x40]` при пропавшей цели подставляет 64 нуля, из-за чего в атакующего пишется `+28 = 0, +2A = 0, +27 = 0` — взмах/снаряд летит в **левый верхний угол карты `(0, 0)` на слой `0`** вместо последней точки смерти цели!",
        "",
        "## 2. Оракул Unicorn (`98DB → [A758] → 93AD/93DF`)",
        "",
        "| Сценарий | Цель до `98DB` (`X, Y, +0D`) | Изменено `98DB` | Выделение `A758` | x86 `93DF` (`+28, +2A, +27`) | Текущий C# (`new byte[0x40]`) |",
        "|---|---|---|---|---|---|",
    ]
    for c in data["cases"]:
        ti = c["target_initial"]
        xr = c["x86_93df_result"]
        cr = c["current_csharp_empty_record"]
        alloc = f"`{c['a758_allocated_offset']}`" if c["a758_allocated_offset"] else "нет"
        lines.append(
            f"| `{c['id']}` | `({ti['x']}, {ti['y']}, 0x{ti['layer_0d']:02X})` | {len(c['bytes_changed_by_98db'])} Б | {alloc} | "
            f"**`({xr['plus_28_u16']}, {xr['plus_2a_u16']}, {xr['plus_27_layer']})`** | `({cr['plus_28_u16']}, {cr['plus_2a_u16']}, {cr['plus_27_layer']})` |"
        )

    lines.extend(
        [
            "",
            "## Состояние на 25.12",
            "",
            "С версии 16 сохранений выстрел и удар делаются и тогда, когда цель умерла уже во время замаха: точку `+28/+2A` записала `93AD` в его начале, а `945C..948B` о цели не спрашивает (проверка `battle-turn`).",
            "",
            "## Что сделать Claude",
            "",
            "1. **Не удалять последнюю запись мёртвого объекта из пула ссылок (файл [`scripts/Skirmish.cs`](../scripts/Skirmish.cs) и [`scripts/SkirmishActionWorld.cs`](../scripts/SkirmishActionWorld.cs), резолвер `Resolve(uint reference)` для `OriginalUnitMotion`):**",
            "   - Сохранять последнее состояние записи `byte[64]` удалённого/мёртвого актёра в словаре пула (`ObjectPool` / `FreedRecords[reference]`, либо оставлять мёртвый `SkirmishActor.Record` доступным по `PoolRecord` до повторного выделения того же смещения пула новым объектом того же владельца — точно как в плоском буфере `[0x6AA]` оригинала).",
            "   - Тогда в [`scripts/OriginalUnitMotion.cs`](../scripts/OriginalUnitMotion.cs), метод `StartSwing()` (строка ~118), `world.Resolve(reference)` вернёт **последнюю запись погибшей цели** (или запись нового объекта, занявшего тот же слот пула) — в `+28/+2A/+27` попадут реальные `(X, Y, layer & 3)` цели, а не нули `(0, 0, 0)`.",
            "   - Запасной `?? new byte[0x40]` оставить только на случай некорректного/никогда не существовавшего `reference` (дополнительно можно логировать/ассертить в тестах).",
            "2. **Чем проверить:**",
            "   - Python-оракул и поломка: `NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 tools/dead_target_swing_oracle.py --game \"$NORTHWIND_GAME\" --check && NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 -m unittest tests/test_dead_target_swing_oracle.py`.",
            "   - C#-проверка: тест на `OriginalUnitMotion` с целью, удалённой перед `StartSwing()`, проверяющий `+28 == (ushort)deadX`, `+2A == (ushort)deadY`, `+27 == (deadLayer & 3)` (а после переиспользования слота — координаты нового объекта) по фикстуре `tests/fixtures/dead-target-swing-oracle.json`.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH)
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    data = collect(args.game)
    fixture_text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    doc_text = render_doc(data)

    if args.write:
        args.fixture.write_text(fixture_text, encoding="utf-8")
        args.doc.write_text(doc_text, encoding="utf-8")
        print(f"Wrote {args.fixture} and {args.doc}")
        return 0
    if args.check:
        ok = True
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != fixture_text:
            print(f"OUT OF DATE: {args.fixture}", file=sys.stderr)
            ok = False
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != doc_text:
            print(f"OUT OF DATE: {args.doc}", file=sys.stderr)
            ok = False
        if ok:
            print(f"OK: {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} are up to date ({len(data['cases'])} cases)")
        return 0 if ok else 1
    print(doc_text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
