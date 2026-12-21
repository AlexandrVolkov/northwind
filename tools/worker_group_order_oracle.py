#!/usr/bin/env python3
"""G28: Unpatched Unicorn oracle for worker group orders (20232 -> 1F62B / 1F71A -> 1ED26 / 1F078).

Demonstrates the exact lifecycle when a player selects a group ([1C89] != 0, [1C87] = squadId)
and issues "chop" (50F4 -> 20232 -> 1F62B) or "mine" (53D3 -> 20232 -> 1F71A) for groups of
2, 4, and 6 workers (ARMY__02:10), running real LE:1 20232, 1F62B, 1F71A, 1ED26, and 1F078
with real LE:3 dispatch tables F06A and F083 (zero patched instructions, zero stubs).

Usage:
    python3 tools/worker_group_order_oracle.py --game "$NORTHWIND_GAME" --write
    python3 tools/worker_group_order_oracle.py --game "$NORTHWIND_GAME" --check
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
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDI,
    UC_X86_REG_EDX,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects  # noqa: E402
from forestry_source import source_constants  # noqa: E402
from verify_campaign_marks import BASE, STOP, machine  # noqa: E402

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "worker-group-order-oracle.json"
DOC_PATH = ROOT / "docs" / "worker-group-order-audit.md"

AI_ADDR = 0x72000
POOL_ADDR = 0x60000
DAT_ADDR = 0x52000
STACK_TOP = 0x80000


def _load_relocated_le3(raw: bytes) -> bytes:
    le, objs = read_le_objects(raw, INNER_MZ)
    le3 = bytearray(objs[2]["payload"])

    def u32(at: int) -> int:
        return struct.unpack_from("<I", raw, le + at)[0]

    size, pages, records = u32(0x28), u32(0x68), le + u32(0x6C)
    p0 = len(objs[0]["pages"]) + len(objs[1]["pages"])
    for lp in range(len(objs[2]["pages"])):
        pos = records + u32(pages + (p0 + lp) * 4)
        end = records + u32(pages + (p0 + lp) * 4 + 4)
        while pos < end:
            kind, flags, delta, obj = struct.unpack_from("<BBhB", raw, pos)
            pos += 5
            if kind == 2:
                continue
            target = struct.unpack_from("<I" if flags else "<H", raw, pos)[0]
            pos += 4 if flags else 2
            src = lp * size + delta
            if obj == 1 and 0 <= src <= len(le3) - 4:
                struct.pack_into("<I", le3, src, BASE + target)
            elif obj in (2, 3) and 0 <= src <= len(le3) - 4:
                struct.pack_into("<I", le3, src, target)
    return bytes(le3)


def run_scenario(
    game: Path,
    le3_reloc: bytes,
    dat2: bytes,
    rng: bytes,
    *,
    order_kind: str,
    n_workers: int,
    squad_id: int = 3,
    target_cell: tuple[int, int] = (15, 15),
    mine_ore: int = 500,
    ticks: int = 280,
) -> dict[str, Any]:
    cpu = machine(game)
    w = cpu.mem_write
    put = lambda p, *vals: w(p, struct.pack(f"<{len(vals)}I", *vals))

    w(0x0, le3_reloc)
    sz = struct.unpack_from("<H", dat2, 0)[0]
    put(0x6BA, AI_ADDR)
    put(0x6AA, POOL_ADDR)
    put(0xED20, AI_ADDR)
    put(0x6CE + 2 * 86, DAT_ADDR)
    w(DAT_ADDR, dat2[2 : 2 + sz])
    w(0x71F + 2 * 86, bytes([sz // 171]))

    # 32x32 flat explored map with forest (tile index 1 -> class 1) in (12..19, 12..19)
    put(0x18DA, 0x30000, 32, 32, 32 * 32, 32 * 32, 0x31000)
    w(0x30000, bytes(32 * 32))
    tiles = bytearray(32 * 32 * 4)
    for ty in range(12, 20):
        for tx in range(12, 20):
            struct.pack_into("<H", tiles, (ty * 32 + tx) * 4, 1)
    w(0x31000, bytes(tiles))
    put(0x18FE, 0x33000)
    w(0x33000, struct.pack("<IIII", 0, 0, 1, 0))
    put(0x18CE, 0x34000, 0x35000, 0x36000)
    for plane in (0x34000, 0x35000, 0x36000):
        w(plane, bytes(32 * 32 * 4))

    w(0x6C6, bytes([2, 0, 1]))
    w(0x1C4E, bytes([1]))
    w(0x97A, bytes([2]))  # player 0 army=2
    w(0x297E, rng)
    w(0x19EB, bytes([5]))
    w(0x19EC, bytes([11]))

    # Player 0 settlement block with 1 squad (id = squad_id)
    w(AI_ADDR, bytes(0x1A35))
    w(AI_ADDR, bytes([0]))
    w(AI_ADDR + 0x9DF, bytes([1]))
    sq = AI_ADDR + 0x9E0
    w(sq, bytes([0, squad_id]))
    w(sq + 0x4B, bytes([0xFF]))
    for j in range(20):
        for tbl in (0x1AB, 0x34F, 0x4F3, 0x697, 0x83B):
            w(AI_ADDR + tbl + 21 * j, bytes([0xFF]))

    mine_off = 64 * (n_workers + 1)
    put(0x97A + 14, 64)
    put(0x97A + 9, 64 * (n_workers + 2))
    for i in range(n_workers):
        p = POOL_ADDR + 64 * (i + 1)
        w(p, bytes([2, 0, 0, 0]))
        put(p + 4, (14 + (i % 3)) * 32, (14 + (i // 3)) * 32)
        w(p + 14, bytes([10, 0x0F]))  # ARMY__02:10 worker, +0F bit 3 = empty/can chop
        w(p + 0x14, bytes([1]))       # idle
        w(p + 0x1B, bytes([squad_id]))
        put(p + 16, 64)
        w(p + 25, bytes([50]))

    pm = POOL_ADDR + mine_off
    w(pm, bytes([2, 0, 0, 0]))
    put(pm + 4, 20 * 32, 16 * 32)
    w(pm + 14, bytes([13, 0]))
    put(pm + 16, 64)
    w(pm + 25, bytes([100]))
    put(pm + 0x24, mine_ore)

    def call(entry: int, regs: dict[int, int]) -> None:
        put(STACK_TOP, STOP)
        cpu.reg_write(UC_X86_REG_ESP, STACK_TOP)
        for reg, val in regs.items():
            cpu.reg_write(reg, val)
        cpu.emu_start(BASE + entry, STOP, count=200000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != STACK_TOP + 4:
            raise RuntimeError(f"0x{entry:X} failed to return cleanly")

    # 1. Lookup player squad via 20232
    call(0x20232, {UC_X86_REG_EDI: AI_ADDR + 0x9DF, UC_X86_REG_EBX: squad_id})
    found_sq = cpu.reg_read(UC_X86_REG_EDI)
    assert found_sq == sq

    # 2. Issue group order (1F62B for chop, 1F71A for mine)
    if order_kind == "chop":
        tx, ty = target_cell
        call(0x1F62B, {UC_X86_REG_EDI: found_sq, UC_X86_REG_ECX: (ty << 8) | tx, UC_X86_REG_ESI: AI_ADDR})
    else:
        call(0x1F71A, {UC_X86_REG_EDI: found_sq, UC_X86_REG_EDX: pm, UC_X86_REG_ESI: AI_ADDR})

    sq_after_order = bytes(cpu.mem_read(sq, 0x52))
    immediate_member_cmds = [cpu.mem_read(POOL_ADDR + 64 * (i + 1) + 0x14, 1)[0] for i in range(n_workers)]
    assert all(c == 1 for c in immediate_member_cmds), "1F62B/1F71A must not touch member records directly"

    # 3. Tick 1ED26 + 1F078 (and for chop, simulate workers completing the gather walk on tick 2 -> +14 = 1)
    timeline: list[dict[str, Any]] = []
    prev_cmds = list(immediate_member_cmds)
    gather_cleared = False
    for t in range(1, ticks + 1):
        call(0x1ED26, {UC_X86_REG_ESI: AI_ADDR})
        call(0x1F078, {UC_X86_REG_ESI: AI_ADDR})
        cur = [cpu.mem_read(POOL_ADDR + 64 * (i + 1) + 0x14, 1)[0] for i in range(n_workers)]
        if cur != prev_cmds:
            timeline.append(
                {
                    "tick": t,
                    "sq_state": cpu.mem_read(sq + 2, 1)[0],
                    "sq_sub": cpu.mem_read(sq + 5, 1)[0],
                    "sq_step4a": cpu.mem_read(sq + 0x4A, 1)[0],
                    "cmds": [f"0x{c:02X}" for c in cur],
                }
            )
            prev_cmds = cur
        # In chop, after tick 1 issues 0x49 (gather walk), simulate workers finishing walk (+14 = 0 standing idle)
        if order_kind == "chop" and not gather_cleared and all(c == 0x49 for c in cur):
            for i in range(n_workers):
                w(POOL_ADDR + 64 * (i + 1) + 0x14, bytes([0]))
            prev_cmds = [0] * n_workers
            gather_cleared = True

    sq_final = bytes(cpu.mem_read(sq, 0x52))
    members_final = []
    for i in range(n_workers):
        b = bytes(cpu.mem_read(POOL_ADDR + 64 * (i + 1), 64))
        members_final.append(
            {
                "worker": i,
                "cmd_14": f"0x{b[0x14]:02X}",
                "target_1c": f"0x{struct.unpack_from('<I', b, 0x1C)[0]:X}",
                "goal_22_23": [b[0x22], b[0x23]],
                "tree_32_33": [b[0x32], b[0x33]],
                "squad_1b": b[0x1B],
            }
        )

    return {
        "id": f"{order_kind}_{n_workers}_workers",
        "order_kind": order_kind,
        "n_workers": n_workers,
        "squad_id": squad_id,
        "mine_ref": f"0x{mine_off:X}",
        "squad_after_order": {
            "state_02": sq_after_order[2],
            "sub_05": sq_after_order[5],
            "mine_0f": f"0x{struct.unpack_from('<I', sq_after_order, 0x0F)[0]:X}",
            "search_1f": sq_after_order[0x1F],
            "step_4b": sq_after_order[0x4B],
            "step_area_4d_50": list(sq_after_order[0x4D:0x51]),
        },
        "immediate_member_cmds_unchanged": True,
        "timeline": timeline,
        "squad_final": {
            "state_02": sq_final[2],
            "sub_05": sq_final[5],
            "count_22": struct.unpack_from("<I", sq_final, 0x22)[0],
            "area_13_16": list(sq_final[0x13:0x17]),
            "step_4a": sq_final[0x4A],
        },
        "members_final": members_final,
    }


def collect(game: Path) -> dict[str, Any]:
    raw = (game / "NORWIND.EXE").read_bytes()
    exe_sha = hashlib.sha256(raw).hexdigest()
    if exe_sha != EXE_SHA256:
        raise ValueError(f"Unexpected NORWIND.EXE SHA-256: {exe_sha}")
    le3_reloc = _load_relocated_le3(raw)
    dat2 = (game / "ARMY__02.DAT").read_bytes()
    rng = bytes(source_constants(game)["random_values"])

    scenarios = []
    for n in (2, 4, 6):
        scenarios.append(run_scenario(game, le3_reloc, dat2, rng, order_kind="chop", n_workers=n))
        scenarios.append(run_scenario(game, le3_reloc, dat2, rng, order_kind="mine", n_workers=n))

    return {
        "format_version": 1,
        "task": "G28",
        "source_exe_sha256": exe_sha,
        "ported_components": [
            {"le1": "0x20232", "name": "Find squad by id", "csharp": "scripts/OriginalAiSquads.cs (OriginalAiSquads.Find)", "status": "ported"},
            {"le1": "0x1F62B", "name": "Set player worker squad chop (state 9, sub 1, step 2)", "csharp": "scripts/OriginalBlockG1F62B.cs (F1F62B) + scripts/OriginalPointerCommands.cs:747", "status": "ported"},
            {"le1": "0x1F71A", "name": "Set worker squad mine (state 10, sub 0, +0F=mine)", "csharp": "scripts/OriginalAiSquads.cs:2066 + scripts/OriginalPointerCommands.cs:761", "status": "ported"},
            {"le1": "0x1ED26", "name": "Squad census & step 2 gather (1ED87)", "csharp": "scripts/OriginalAiSquads.cs (OriginalAiSquadSteps.Run)", "status": "ported"},
            {"le1": "0x1F078", "name": "Squad state dispatcher (9 -> 1F476, 10 -> 1F653)", "csharp": "scripts/OriginalAiSquads.cs (OriginalAiWorkers.Run)", "status": "ported"},
        ],
        "scenarios": scenarios,
    }


def render_doc(data: dict[str, Any]) -> str:
    lines = [
        "# G28. Приказ группе рабочих: отряд `20232 → 1F62B / 1F71A → 1ED26 / 1F078`",
        "",
        "Инструмент: [`tools/worker_group_order_oracle.py`](../tools/worker_group_order_oracle.py), "
        "фикстура: [`tests/fixtures/worker-group-order-oracle.json`](../tests/fixtures/worker-group-order-oracle.json), "
        "тест: [`tests/test_worker_group_order_oracle.py`](../tests/test_worker_group_order_oracle.py).",
        "",
        "## 1. Как устроен групповой приказ в оригинале (в отличие от пообъектного цикла порта)",
        "",
        "При выделенной группе (`[0x1C89] != 0`, номер группы в `[0x1C87]`) инструменты `50F4` («рубить») и `53D3` («в шахту») **не пишут напрямую в записи 2–6 рабочих** — вместо этого они работают с **записью отряда игрока (`0x52` Б)** в блоке поселения `[0xED20]` (список отрядов `+0x9DF` / `+0x9E0`):",
        "",
        "1. **Поиск отряда (`LE:1 20232`, `OriginalAiSquads.Find`):**",
        "   - Вход: `EDI = [0xED20] + 0x9DF`, `BL = [0x1C87]`. Перебирает `cl = [edi]` записей по `0x52` Б, сравнивая `bl == [edi + 1]`. При `bl == 0` или отсутствии отряда возвращает `ZF = 1` (ранний выход через `4938`).",
        "2. **Приказ «рубить» (`50F4 → 1F62B`, `OriginalBlockG1F62B.F1F62B`):**",
        "   - Вход: `EDI` = запись отряда, `CL = tileX`, `CH = tileY`. **Членов группы не трогает!**",
        "   - Пишет строго в запись отряда: `[edi+0x0F] = 0` (сброс шахты), `219C3 Clip(x, y, 10, 10) → 1F004` в `s[0x4D..0x50]` (область шага), `1EDFD` → `s[0x4B] = 2` (шаг 2 = сбор `1ED87`), `s[0x02] = 9` (состояние 9 = лесорубы `1F476`), `s[0x05] = 1` (ждать завершения сбора), `s[0x1F] = 0`.",
        "   - **Кто потом раздаёт приказы рабочим:**",
        "     - На такте 1 `1ED26 → 1ED87` (шаг 2, `OriginalAiSquadSteps.Run`) рассылает **всем** членам группы команду похода к центру области `0x48` (`+14 = 0x49`, `+22/+23 = (cx, cy)`).",
        "     - Когда рабочие доходят (`< ½` движутся и все внутри `s[0x4D..0x50]`), `1ED87` завершает шаг 2 (`s[0x4A] = 0`).",
        "     - `1F078 → 1F476` (`OriginalAiWorkers.Timber`) видит `s[5] == 1` и `step != 2`, переключает **`s[5] = 2`**, выставляет рабочую область `s[0x13..0x16] = Clip(centre, 10, 10)`, и далее **каждые 32 такта** (`(s[+1B] & 0x1F) == 0`) выбирает через `206D5` (`9E41 * count >> 8`) **одного случайного свободного рабочего** (`+14 == 1` или `+14 == +15 == 0`) и пишет ему: при пустом рабочем (`+0F & 8`) — **`+32 = treeX, +33 = treeY, +14 = (+14 & 7) | 0x58`** (`224D1`); при загруженном — **`+14 = (+14 & 7) | 0x60`** (если есть лесопилка `C439(0x208)`).",
        "3. **Приказ «в шахту» (`53D3 → 1F71A`, `OriginalAiSquads.cs`):**",
        "   - Вход: `EDI` = запись отряда, `EDX` = линейный указатель шахты (`L3[5]`). **Членов группы не трогает!**",
        "   - Пишет 4 инструкциями в запись отряда: `s[0x0F] = edx - [0x6AA]` (смещение шахты в пуле), `s[0x02] = 10` (`0x0A` = шахтёры `1F653`), `s[0x05] = 0`.",
        "   - **Кто потом раздаёт приказы рабочим:** `1ED26` обновляет перепись `+22` и счётчик `+1B`, а `1F078 → 1F653` (`OriginalAiWorkers.Ore`) **каждые 32 такта** выбирает через `206D5` **одного случайного свободного рабочего** и при `DAT[0x31] == 8` (пустой) и `[mine + 0x24] > 0` пишет **`+1C = s[+0F]` (шахта)** и **`+14 = (+14 & 7) | 0x60`**; при загруженном — проверяет замок `C439(0x508)` и пишет **`+14 = (+14 & 7) | 0x60`**.",
        "",
        "## 2. Что уже перенесено в C# (всё готово к подключению)",
        "",
        "| Адрес LE:1 | Процедура | Файл C# | Статус |",
        "|---|---|---|---|",
    ]
    for c in data["ported_components"]:
        lines.append(f"| `{c['le1']}` | {c['name']} | `{c['csharp']}` | `{c['status']}` |")

    lines.extend(
        [
            "",
            "## 3. Оракул Unicorn: группы из 2, 4 и 6 рабочих (0 патчей, 0 заглушек)",
            "",
            "| Сценарий | Запись отряда сразу после `1F62B`/`1F71A` | Члены тронуты сразу? | График раздачи приказов (`tick: cmds`) | Итоговые поля рабочих (`+14`, `+1C`, `+32/+33`) |",
            "|---|---|---|---|---|",
        ]
    )
    for s in data["scenarios"]:
        so = s["squad_after_order"]
        tl = "; ".join(f"t={e['tick']}:`{','.join(e['cmds'])}`" for e in s["timeline"])
        fin = ", ".join(
            f"w{m['worker']}:`{m['cmd_14']}`" + (f"/{m['target_1c']}" if s["order_kind"] == "mine" else f"/{m['tree_32_33'][0]},{m['tree_32_33'][1]}")
            for m in s["members_final"]
        )
        lines.append(
            f"| `{s['id']}` | `state={so['state_02']}, sub={so['sub_05']}, +0F={so['mine_0f']}, step4B={so['step_4b']}` | "
            f"**нет** (все `0x01`) | {tl} | {fin} |"
        )

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. **Держать реальный блок отрядов игрока (`byte[0x1A35]`, список `+0x9DF`) в [`scripts/Skirmish.cs`](../scripts/Skirmish.cs) / [`scripts/SkirmishAi.cs`](../scripts/SkirmishAi.cs):**",
            "   - Все 5 процедур (`20232`, `1F62B`, `1F71A`, `1ED26`, `1F078/1F476/1F653`) уже перенесены в [`scripts/OriginalAiSquads.cs`](../scripts/OriginalAiSquads.cs) и [`scripts/OriginalBlockG1F62B.cs`](../scripts/OriginalBlockG1F62B.cs).",
            "   - Для отрядов игрока (`PlayerSlot`, с выключенными флагами решений ИИ `+19E4..+1A34 = 0`) вызывать на каждом такте `OriginalAiSquadSteps.Run` (`1ED26`) и `OriginalAiWorkers.Run` (`1F078` для состояний `9`/`10`) — так же, как оригинал делает для блока `[0xED20]`.",
            "2. **Перевести групповые приказы «рубить» и «в шахту» (в [`scripts/SkirmishMain.cs`](../scripts/SkirmishMain.cs) / обработчиках выделенной группы):**",
            "   - При выделенной группе рабочих вместо цикла по каждому рабочему вызывать `OriginalAiSquads.Find` (`20232`) и записывать состояние отряда: для рубки — `s[0x0F]=0; s[0x4D..0x50]=Clip(x,y,10,10); s[0x4B]=2; s[2]=9; s[5]=1; s[0x1F]=0` (`1F62B`); для шахты — `s[0x0F]=mineRef; s[2]=10; s[5]=0` (`1F71A`).",
            "   - Учитывать, что рабочие получают команду **по одному каждые 32 такта** (`206D5`) и для рубки сначала собираются шагом 2 (`1ED87`), а также что `1F653` проверяет `DAT[0x31] == 8` (пустой рабочий `ARMY__02`) и `[mine + 0x24] > 0`.",
            "3. **Чем проверить:**",
            "   - Python-оракул и поломка: `NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 tools/worker_group_order_oracle.py --game \"$NORTHWIND_GAME\" --check && NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 -m unittest tests/test_worker_group_order_oracle.py`.",
            "   - C#-проверка: прогнать 6 сценариев из `tests/fixtures/worker-group-order-oracle.json` через `OriginalAiSquads.Find` + `OriginalAiSquadSteps.Run` + `OriginalAiWorkers.Run` и сверить пошаговый `timeline` и `members_final`.",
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
            print(f"OK: {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} are up to date ({len(data['scenarios'])} scenarios)")
        return 0 if ok else 1
    print(doc_text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
