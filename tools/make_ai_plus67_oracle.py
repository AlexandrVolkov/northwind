#!/usr/bin/env python3
"""G26: Unpatched Unicorn oracle for AI +34F bytes +6/+7 (DL/DH) divergence from G23.

Generates 4 pure, unpatched 1E7EA scenarios (following tools/make_ai_oracle.py,
with zero patched instructions and zero stubbed callees — real AF07 + ARMY__02.WRK)
where Mode 5 takes Path 5A (22A2B -> Mode 3) with non-zero +6/+7 bytes that are
read by 22940/2294A (linear cost) and 229C9/229CC -> 22F82 (Build):
  1. child_index_5_linear_tmpl7: Unlock (23D12) child_index=5 -> +6=5, +7=0; linear tmpl 7 (decision flip!)
  2. direct_mode1_linear_tmpl7: direct mode=1 in +83B after lab check -> +6=8, +7=2; linear tmpl 7 (decision flip!)
  3. child_index_5_nonlinear_tmpl3: Unlock child_index=5 -> +6=5, +7=0; non-linear tmpl 3 (builder +2Dh differs!)
  4. direct_mode1_nonlinear_tmpl3: direct mode=1 -> +6=8, +7=2; non-linear tmpl 3 (builder +2Dh/+2Fh differ!)

Usage:
    python3 tools/make_ai_plus67_oracle.py --game "$NORTHWIND_GAME" --write
    python3 tools/make_ai_plus67_oracle.py --game "$NORTHWIND_GAME" --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from forestry_source import source_constants  # noqa: E402
from verify_campaign_marks import BASE, STOP, machine  # noqa: E402

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "ai-plus67-oracle.json"
DOC_PATH = ROOT / "docs" / "ai-plus67-oracle.md"

AI_ADDR = 0x72000
POOL_ADDR = 0x60000
ME_ADDR = 0x0A6F
AI_SIZE = 0x1A35
PARTICIPANTS_SIZE = 490  # 2 * 0xF5 at 0x97A..0xB63

SCENARIO_SPECS = [
    {
        "id": "child_index_5_linear_tmpl7",
        "title": "Ветвь 5A, child_index = 5 (+6=0x05, +7=0x00), линейный шаблон 7 (смена решения ИИ)",
        "tmpl": 7,
        "producer_tmpl": 15,
        "child_index": 5,
        "direct_mode1": False,
        "gold": 300,
        "wood": 300,
        "ore": 600,
        "pop": 10,
        "turn_init": 0,
        "ai53": 0,
        "rng_start": 10,
        "turns": 4,
    },
    {
        "id": "direct_mode1_linear_tmpl7",
        "title": "Ветвь 5A, прямой mode = 1 в +83B (+6=0x08, +7=0x02), линейный шаблон 7 (смена решения ИИ)",
        "tmpl": 7,
        "producer_tmpl": 15,
        "child_index": 0,
        "direct_mode1": True,
        "gold": 300,
        "wood": 300,
        "ore": 600,
        "pop": 10,
        "turn_init": 0x7A,
        "ai53": 1,
        "rng_start": 10,
        "turns": 4,
    },
    {
        "id": "child_index_5_nonlinear_tmpl3",
        "title": "Ветвь 5A, child_index = 5 (+6=0x05, +7=0x00), нелинейный шаблон 3 (сдвиг x1 строителя +2Dh)",
        "tmpl": 3,
        "producer_tmpl": 10,
        "child_index": 5,
        "direct_mode1": False,
        "gold": 500,
        "wood": 500,
        "ore": 1000,
        "pop": 10,
        "turn_init": 0,
        "ai53": 0,
        "rng_start": 10,
        "turns": 4,
    },
    {
        "id": "direct_mode1_nonlinear_tmpl3",
        "title": "Ветвь 5A, прямой mode = 1 в +83B (+6=0x08, +7=0x02), нелинейный шаблон 3 (сдвиг x1/y1 строителя)",
        "tmpl": 3,
        "producer_tmpl": 10,
        "child_index": 0,
        "direct_mode1": True,
        "gold": 500,
        "wood": 500,
        "ore": 1000,
        "pop": 10,
        "turn_init": 0x7A,
        "ai53": 1,
        "rng_start": 10,
        "turns": 4,
    },
]


def _build_tree(tmpl: int, child_index: int) -> bytes:
    n_ch = child_index + 1
    node0 = bytearray(16 + 2 * n_ch)
    node0[0] = 1
    node0[1] = tmpl
    node0[2] = 0
    node0[15] = n_ch
    for c in range(child_index):
        node0[16 + 2 * c] = 9
        node0[17 + 2 * c] = 99 + c
    node0[16 + 2 * child_index] = 2
    node0[17 + 2 * child_index] = 9
    node1 = bytearray(16)
    node1[0] = 2
    node1[1] = 9
    node1[2] = 1
    node1[15] = 0
    return bytes(node0) + bytes(node1) + b"\xff"


def _sparse_nonzero(blob: bytes) -> list[list[int]]:
    return [[i, b] for i, b in enumerate(blob) if b != 0]


def run_scenario(
    game: Path,
    spec: dict[str, Any],
    *,
    zero_34f_after_turn1: list[int] | None = None,
) -> dict[str, Any]:
    """Run an unpatched multi-turn 1E7EA scenario (zero patched code, real AF07 + ARMY__02.WRK).

    If ``zero_34f_after_turn1`` is passed (e.g. ``[4, 5, 6, 7, 10]``), simulates current C#
    ``OriginalAiResearch.Add`` zeroing those record bytes between Turn 1 and Turn 2 to confirm
    exact divergence against native x86.
    """
    cpu = machine(game)
    w = cpu.mem_write

    def put(p: int, *values: int) -> None:
        w(p, struct.pack(f"<{len(values)}I", *values))

    dat2 = (game / "ARMY__02.DAT").read_bytes()
    wrk2 = (game / "ARMY__02.WRK").read_bytes()
    sz = struct.unpack_from("<H", dat2, 0)[0]
    n_tmpl = sz // 171
    tmpl = spec["tmpl"]

    put(0x6BA, AI_ADDR)
    put(0x6AA, POOL_ADDR)
    w(0x52000, dat2[2 : 2 + sz])
    w(0x90000, wrk2)
    slot2 = 0x6CA + 2 * 86
    put(slot2 + 4, 0x52000)
    put(slot2 + 9, 0x90000)
    w(0x71F + 2 * 86, bytes([n_tmpl]))

    # 32x32 flat explored map with terrain class accepted by tmpl (no AF07 patch needed!)
    put(0x18DA, 0x30000, 32, 32, 32 * 32, 32 * 32, 0x31000)
    w(0x30000, bytes(32 * 32))
    w(0x31000, bytes(32 * 32 * 4))
    put(0x18FE, 0x33000)
    rec_t = dat2[2 + tmpl * 171 : 2 + (tmpl + 1) * 171]
    allowed_cls = next(c for c in range(8) if rec_t[0x58 + c] != 0)
    w(0x33000, bytes([allowed_cls, 0, 0, 0, 0, 0, 0, 0]))
    put(0x18CE, 0x34000, 0x35000, 0x36000)
    for plane in (0x34000, 0x35000, 0x36000):
        w(plane, bytes(32 * 32 * 4))

    w(0x6C6, bytes([2, 0, 1]))
    w(0x1C4E, bytes([1]))
    w(ME_ADDR, bytes([2]))
    w(ME_ADDR + 0xB9, bytes([0]))
    put(ME_ADDR + 24, spec["gold"], spec["wood"], spec["ore"], spec["pop"])

    w(AI_ADDR, bytes([1]))
    put(AI_ADDR + 1, spec["turn_init"])
    w(AI_ADDR + 0x53, bytes([spec["ai53"]]))
    w(AI_ADDR + 0x1A15, bytes([1]))  # Enable 227C7 (OriginalAiOrders)
    w(AI_ADDR + 0x1A34, bytes([1]))  # Enable 23C11 (OriginalAiResearch)
    w(AI_ADDR + 0x61, bytes([10, 10]))

    objs = [
        {"owner": 0, "template": 0, "tx": 2, "ty": 2, "hp": 5},
        {"owner": 1, "template": 2, "tx": 10, "ty": 10, "hp": 120},
        {"owner": 1, "template": spec["producer_tmpl"], "tx": 12, "ty": 10, "hp": 120},
    ]
    put(0x97A + 14, 64)
    put(0x97A + 9, 128)
    put(ME_ADDR + 14, 128)
    put(ME_ADDR + 9, 64 * (len(objs) + 1))
    for idx, obj in enumerate(objs):
        p = POOL_ADDR + 64 * (idx + 1)
        w(p, bytes([2, 0, 0, obj["owner"]]))
        put(p + 4, obj["tx"] * 32, obj["ty"] * 32)
        w(p + 14, bytes([obj["template"], 4]))
        w(p + 0x14, bytes([1]))
        put(p + 16, 64)
        w(p + 25, bytes([obj["hp"]]))

    tree = _build_tree(tmpl, spec["child_index"])
    put(0x6DF + 2 * 86 + 4, 0x40000)
    w(0x40000, tree)

    for j in range(20):
        for tbl in (0x1AB, 0x34F, 0x4F3, 0x697, 0x83B):
            w(AI_ADDR + tbl + 21 * j, bytes([255]))

    if spec["direct_mode1"]:
        w(AI_ADDR + 0x83B, bytes([1]))
        w(AI_ADDR + 0x83B + 8, bytes([1, tmpl, 2]))
    else:
        w(AI_ADDR + 0x83B, bytes([2]))
        w(AI_ADDR + 0x83B + 8, bytes([2, 9, 2]))

    rng = bytes(source_constants(game)["random_values"])
    w(0x297E, rng)
    w(0x19EB, bytes([spec["rng_start"]]))
    w(0x19EC, bytes([0]))

    calls: list[list[int]] = []

    def capture(uc, pc, _size, _ud):
        i = (pc - BASE - 0x9E41) // 20
        index = uc.mem_read(0x19EB + i, 1)[0]
        caller = int.from_bytes(uc.mem_read(uc.reg_read(UC_X86_REG_ESP), 4), "little") - BASE - 5
        calls.append([pc - BASE, caller, index, rng[index]])

    for addr in (0x9E41, 0x9E55, 0x9E69):
        cpu.hook_add(UC_HOOK_CODE, capture, begin=BASE + addr, end=BASE + addr)

    obj_bytes = 64 * len(objs)

    def snapshot() -> bytes:
        return (
            bytes(cpu.mem_read(AI_ADDR, AI_SIZE))
            + bytes(cpu.mem_read(0x97A, PARTICIPANTS_SIZE))
            + bytes(cpu.mem_read(POOL_ADDR + 64, obj_bytes))
        )

    before_blob = snapshot()
    ai_before = bytes(cpu.mem_read(AI_ADDR, AI_SIZE))
    previous = before_blob
    frames: list[dict[str, Any]] = []
    rec_34f_by_turn: list[str] = []

    for turn_idx in range(spec["turns"]):
        calls.clear()
        put(0x80000, STOP)
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE + 0x1E7EA, STOP, count=200000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
            raise RuntimeError(f"1E7EA did not return cleanly on turn {turn_idx + 1} of {spec['id']}")
        if turn_idx == 0 and zero_34f_after_turn1:
            for off in zero_34f_after_turn1:
                w(AI_ADDR + 0x34F + off, bytes([0]))
        current = snapshot()
        deltas = [[p, b] for p, b in enumerate(current) if previous[p] != b]
        cmds = [current[AI_SIZE + PARTICIPANTS_SIZE + j * 64 + 0x14] for j in range(len(objs))]
        rec_34f = bytes(cpu.mem_read(AI_ADDR + 0x34F, 21))
        rec_34f_by_turn.append(rec_34f.hex())
        frames.append(
            {
                "turn": turn_idx + 1,
                "deltas": deltas,
                "commands": cmds,
                "rng_calls": [list(c) for c in calls],
                "record_34f_hex": rec_34f.hex(),
            }
        )
        previous = current

    ai_after = bytes(cpu.mem_read(AI_ADDR, AI_SIZE))
    orders_issued = []
    for idx in range(len(objs)):
        b = bytes(cpu.mem_read(POOL_ADDR + 64 * (idx + 1), 64))
        orders_issued.append(
            {
                "object_index": idx,
                "owner": b[3],
                "template": b[0x0E],
                "cmd": b[0x14],
                "cmd_hex": f"0x{b[0x14]:02X}",
                "build_template": b[0x22],
                "coords_29_2f": list(struct.unpack_from("<4H", b, 0x29)),
            }
        )

    return {
        "id": spec["id"],
        "title": spec["title"],
        "params": {k: spec[k] for k in ("tmpl", "producer_tmpl", "child_index", "direct_mode1", "gold", "wood", "ore", "pop", "turn_init", "ai53", "rng_start", "turns")},
        "allowed_terrain_class": allowed_cls,
        "objects_initial": objs,
        "tree_hex": tree.hex(),
        "ai_before_sha256": hashlib.sha256(ai_before).hexdigest(),
        "ai_after_sha256": hashlib.sha256(ai_after).hexdigest(),
        "ai_before_nonzero": _sparse_nonzero(ai_before),
        "ai_after_nonzero": _sparse_nonzero(ai_after),
        "record_34f_by_turn": rec_34f_by_turn,
        "order_completed": bytes.fromhex(rec_34f_by_turn[-1])[0] == 0xFF,
        "orders_issued": orders_issued,
        "frames": frames,
    }


def generate(game: Path) -> dict[str, Any]:
    rng = bytes(source_constants(game)["random_values"])
    scenarios = []
    for spec in SCENARIO_SPECS:
        native = run_scenario(game, spec)
        # Simulate current C# OriginalAiResearch.Add which zeroes +4, +5, +6, +7, +A, +B
        cs_zeroed = run_scenario(game, spec, zero_34f_after_turn1=[4, 5, 6, 7, 10, 11])
        rec_t1_native = bytes.fromhex(native["record_34f_by_turn"][0])
        zeroed_by_cs = {
            f"+0x{0x34F + off:03X} (rec+{off})": {
                "x86": rec_t1_native[off],
                "current_csharp": 0,
                "affects_behavior": off in (6, 7),
            }
            for off in (4, 5, 6, 7, 10, 11)
            if rec_t1_native[off] != 0
        }
        assert native["orders_issued"] != cs_zeroed["orders_issued"], (
            f"Expected native x86 to diverge from current C# in {spec['id']}"
        )
        native["csharp_current_comparison"] = {
            "bytes_zeroed_by_OriginalAiResearch_Add": zeroed_by_cs,
            "csharp_order_completed": cs_zeroed["order_completed"],
            "csharp_record_34f_after_turn4": cs_zeroed["record_34f_by_turn"][-1],
            "csharp_orders_issued": cs_zeroed["orders_issued"],
            "decision_flipped": native["order_completed"] != cs_zeroed["order_completed"],
            "builder_coords_differ": any(
                a["coords_29_2f"] != b["coords_29_2f"]
                for a, b in zip(native["orders_issued"], cs_zeroed["orders_issued"])
            ),
        }
        scenarios.append(native)

    return {
        "format_version": 1,
        "task": "G26",
        "source_exe_sha256": hashlib.sha256((game / "NORWIND.EXE").read_bytes()).hexdigest(),
        "source_army02_dat_sha256": hashlib.sha256((game / "ARMY__02.DAT").read_bytes()).hexdigest(),
        "source_army02_wrk_sha256": hashlib.sha256((game / "ARMY__02.WRK").read_bytes()).hexdigest(),
        "layout": {
            "ai_addr": f"0x{AI_ADDR:X}",
            "ai_size": AI_SIZE,
            "participants_addr": "0x97A",
            "participants_size": PARTICIPANTS_SIZE,
            "pool_addr": f"0x{POOL_ADDR:X}",
            "objects_offset": 64,
            "object_size": 64,
            "unpatched_le1": True,
            "stubbed_callees": [],
        },
        "rng_hex": rng.hex(),
        "scenarios": scenarios,
    }


def render_doc(data: dict[str, Any]) -> str:
    lines = [
        "# G26. Оракул Unicorn для исправления ИИ по G23 (`+6`/`+7` записи `+34F`)",
        "",
        "Инструмент: [`tools/make_ai_plus67_oracle.py`](../tools/make_ai_plus67_oracle.py), "
        "фикстура: [`tests/fixtures/ai-plus67-oracle.json`](../tests/fixtures/ai-plus67-oracle.json), "
        "тест: [`tests/test_ai_plus67_oracle.py`](../tests/test_ai_plus67_oracle.py). "
        "Связанный аудит: [ai-divergence-audit.md](ai-divergence-audit.md) (G23).",
        "",
        "## Чем этот оракул отличается от G23 и C95",
        "",
        "- По образцу [`tools/make_ai_oracle.py`](../tools/make_ai_oracle.py) все 4 сценария исполняют **чистый, непатченный `LE:1 1E7EA`** без единой подменённой инструкции и без заглушек (включая настоящий `AF07` и `ARMY__02.WRK AH=4` на плоской исследованной карте 32×32).",
        "- В отличие от `ai-scenario-oracle.json` (`AI+0x1A15 = 0`), здесь включён диспетчер приказов `227C7` (`AI+0x1A15 = 1`), поэтому запись режима `5`, созданная на ходе 1 (`23C11` → `1EB5C`), на ходе 2 реально проходит ветвь **5A** (`22ABA..22AF5` → `22A2B Convert` → режим `3`), где байты `+6`/`+7` (`+355h`/`+356h`) **не перезаписываются** и сразу читаются в `22940`/`2294A` (стоимость линейной постройки) и `229C9`/`229CC → 22F82` (`Build`, координаты `x1`/`y1` в `+2Dh`/`+2Fh` строителя).",
        "- Во всех 4 сценариях текущий код C# (`OriginalAiResearch.Add` в [`scripts/OriginalAiRules.cs`](../scripts/OriginalAiRules.cs), обнуляющий `+4..+7`) **гарантированно расходится** с оригиналом x86: в сценариях 1–2 меняется само решение ИИ строить или нет, в сценариях 3–4 — координаты `x1`/`y1` (`+2Dh`/`+2Fh`) в записи строителя.",
        "",
        "## Сводка 4 сценариев оракула (`1E7EA`, 4 хода)",
        "",
        "| Сценарий | Вход (`+83B` / дерево / ресурсы) | `+34F` после хода 1 (`+6`, `+7`) | x86 (`1E7EA`) после 4 ходов | Текущий C# (`OriginalAiResearch.Add` = 0) | Расхождение |",
        "|---|---|---|---|---|---|",
    ]
    for s in data["scenarios"]:
        p = s["params"]
        rec1 = bytes.fromhex(s["record_34f_by_turn"][0])
        comp = s["csharp_current_comparison"]
        x86_builders = [o for o in s["orders_issued"] if o["cmd"] == 0x59]
        cs_builders = [o for o in comp["csharp_orders_issued"] if o["cmd"] == 0x59]
        x86_desc = (
            f"Строит `obj[{x86_builders[0]['object_index']}]` (`tmpl={x86_builders[0]['template']}`): "
            f"`cmd=0x59`, `build={x86_builders[0]['build_template']}`, `coords={x86_builders[0]['coords_29_2f']}`"
            if x86_builders
            else "Отказ (`cmd=0x01`)"
        )
        cs_desc = (
            f"Строит `obj[{cs_builders[0]['object_index']}]`: "
            f"`cmd=0x59`, `coords={cs_builders[0]['coords_29_2f']}`"
            if cs_builders
            else f"Отказ (`+34F[0]=0x{bytes.fromhex(comp['csharp_record_34f_after_turn4'])[0]:02X}`, `cmd=0x01`)"
        )
        mode_str = "прямой `mode=1` (`turn=0x7A, AI+53=1`)" if p["direct_mode1"] else f"`mode=2`, `child_index={p['child_index']}`"
        diff_str = "**Смена решения ИИ!**" if comp["decision_flipped"] else "**Сдвиг `coords` (`+2Dh`/`+2Fh`)**"
        lines.append(
            f"| `{s['id']}` | `tmpl={p['tmpl']}`, {mode_str}, `res=({p['gold']},{p['wood']},{p['ore']})` | "
            f"`+6=0x{rec1[6]:02X}`, `+7=0x{rec1[7]:02X}` | {x86_desc} | {cs_desc} | {diff_str} |"
        )

    lines.extend(["", "## Подробности по сценариям (блок ИИ до/после и обнуляемые C# байты)", ""])
    for s in data["scenarios"]:
        comp = s["csharp_current_comparison"]
        lines.append(f"### `{s['id']}` — {s['title']}")
        lines.append("")
        lines.append(f"- SHA-256 блока ИИ (`0x72000`, `0x1A35` Б): до = `{s['ai_before_sha256'][:16]}…`, после 4 ходов = `{s['ai_after_sha256'][:16]}…`.")
        lines.append(f"- Запись `+34F` по ходам: ход 1 = `{s['record_34f_by_turn'][0][:24]}…`, ход 2 = `{s['record_34f_by_turn'][1][:24]}…`, ход 4 = `{s['record_34f_by_turn'][3][:24]}…`.")
        lines.append(f"- Вызовы ГПСЧ (`9E41`/`9E55`) по ходам: {[len(f['rng_calls']) for f in s['frames']]}.")
        zbytes = ", ".join(
            f"`{k}`: x86=`0x{v['x86']:02X}` vs C#=`0x00`" + (" (**влияет на логику!**)" if v["affects_behavior"] else " (мёртвый)")
            for k, v in comp["bytes_zeroed_by_OriginalAiResearch_Add"].items()
        )
        lines.append(f"- Байты, которые обнуляет текущий `OriginalAiResearch.Add`: {zbytes}.")
        lines.append(f"- Итоговые записи объектов (x86): `{[(o['object_index'], o['template'], o['cmd_hex'], o['build_template'], o['coords_29_2f']) for o in s['orders_issued']]}`.")
        lines.append(f"- Итоговые записи объектов (текущий C#): `{[(o['object_index'], o['template'], o['cmd_hex'], o['build_template'], o['coords_29_2f']) for o in comp['csharp_orders_issued']]}`.")
        lines.append("")

    lines.extend(
        [
            "## Что сделать Claude",
            "",
            "1. **Файл и метод для исправления (точное совпадение с x86 или явный `Improved`-режим):**",
            "   - [`scripts/OriginalAiRules.cs`](../scripts/OriginalAiRules.cs), класс `OriginalAiResearch`, методы `Add`, `Step` и `Unlock`:",
            "     - Для **точного побайтового совпадения с оригиналом (`!world.Improved`)**: расширить сигнатуру `Add` параметрами `byte dl = 0, byte dh = 0` и пробросить в `Step` (`23CE3`): после `Unlock` передавать `dl = (byte)childIndex` (значение `DL` из цикла `23D54..23D67`), а для прямого `mode == 1` — `dl`/`dh`, оставшиеся после проверки лаборатории (`23C82..23C91` / `22E46`). Тогда все 4 сценария `ai-plus67-oracle.json` совпадут с x86 по принятым решениям, командам строителя (`+14h`, `+22h`, `+29h..+2Fh`) и блоку ИИ (кроме трёх доказанно мёртвых байтов `+353h/+354h/+359h` из G23).",
            "     - Для **игрового режима `world.Improved`** (дополнительно в [`scripts/OriginalAiSquads.cs`](../scripts/OriginalAiSquads.cs), `OriginalAiOrders.Convert`): при переходе `5 → 3` и `8 → 3` задавать `r[6] = x; r[7] = y;`, чтобы линейная постройка строилась в выбранной точке `(x, y)`, а не тянулась до `(0, 0)` или мусорного `DL/DH`.",
            "2. **Новый C#-тест в [`tests/AiScenarioOracleChecks.cs`](../tests/AiScenarioOracleChecks.cs) (или рядом):**",
            "   - Прогнать все 4 сценария из `tests/fixtures/ai-plus67-oracle.json` через `OriginalAiTurn` + `OriginalAiResearch` + `OriginalAiOrders` (с реальным `OriginalPlacementRules` на плоской 32×32 карте, класс тайла `allowed_terrain_class`) и проверить совпадение `orders_issued`, `record_34f_by_turn` (за исключением мёртвых `+4/+5/+A` в режиме без DOS-указателей) и `rng_calls`.",
            "3. **Чем проверить:**",
            "   - Python-оракул и проверка поломки: `NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 tools/make_ai_plus67_oracle.py --game \"$NORTHWIND_GAME\" --check && NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 -m unittest tests/test_ai_plus67_oracle.py`.",
            "   - C#-проверка после правки Claude: `godot --headless --path . tests/TestRunner.tscn -- ai-scenario-oracle` (и новый прогон по `ai-plus67-oracle.json`).",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True, help="Path to original game directory with NORWIND.EXE")
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH)
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    parser.add_argument("--write", action="store_true", help="Write fixture JSON and Markdown doc")
    parser.add_argument("--check", action="store_true", help="Exit non-zero if fixture or doc differs from live generation")
    args = parser.parse_args()

    data = generate(args.game)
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
            print(f"OUT OF DATE: {args.fixture} (re-run with --write)", file=sys.stderr)
            ok = False
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != doc_text:
            print(f"OUT OF DATE: {args.doc} (re-run with --write)", file=sys.stderr)
            ok = False
        if ok:
            print(f"OK: {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} are up to date ({len(data['scenarios'])} scenarios)")
        return 0 if ok else 1
    print(doc_text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
