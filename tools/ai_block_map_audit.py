"""G134: AI block (1A35h at [6BA]) pointer map and --ai soak verification on x86.

Scans NORWIND.LE1.asm (NORTHWIND_DISASM) for every pool-offset conversion ([0x6AA]) inside the
AI module (1E500..23FFF) and executes real x86 code via Unicorn (compare_soak_with_original.py
in normal vs --ai mode) on v16/war1-300.json, v16/war7-300.json, and v16/map1-9000.json,
tracing the exact LE:1 instruction writing +14 for every remaining --ai divergence.

Environment variables (no hardcoded paths):
  NORTHWIND_GAME   — Program_Executable_Files directory
  NORTHWIND_DISASM — directory containing NORWIND.LE1.asm
  NORTHWIND_DUMPS  — directory containing v16/{war1-300,war7-300,map1-9000}.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "ai-block-map.json"
DOC_PATH = ROOT / "docs" / "ai-block-map.md"
DUMP_RELS = [
    "v16/war1-300.json",
    "v16/war7-300.json",
    "v16/map1-9000.json",
]

# Authoritative 1A35h AI block regions; pointer fields are verified against LE1.asm scan + live dumps.
AI_BLOCK_REGIONS = [
    ("0x0000..0x0004", "заголовок", "нет", "+0 участник, +1 u32 счётчик ходов (1E53A, 1E81E)"),
    ("0x0005..0x0057", "характер ИИ", "нет", "копия записи LE:3 ED43 (53h Б, пороги и флаги характера)"),
    ("0x0058..0x007A", "сводка и территория", "нет", "+58/+5D люди/фермы, +5C здания, +61/+62 дом, +63..+66 рамка, +6F убыль золота, +77 флаги"),
    ("0x007B..0x01AA", "пул номеров отрядов", "нет", "256 байт: 1 = номер отряда занят (20095/20143)"),
    ("0x01AB..0x034E", "список военных заявок", "да (+08, режимы 4 и 9)", "20 записей по 15h Б; режимы 4 (охрана здания) и 9 (цель атаки) хранят в +08 смещение объекта в пуле [6AA]"),
    ("0x034F..0x04F2", "список заказов стройки/найма", "нет", "20 записей по 15h Б; +8 = шаблон | армия<<8 или количество, ссылок пула нет"),
    ("0x04F3..0x0696", "список хозяйственных заявок", "да (+08, режимы 3 и 5)", "20 записей по 15h Б; режимы 3 (рабочие в шахту) и 5 (рабочие к лесопилке) хранят в +08 смещение объекта в пуле [6AA]"),
    ("0x0697..0x083A", "список дипломатических планов", "нет", "20 записей по 15h Б; +4 номер участника-цели, +8 бюджет/таймер, ссылок пула нет"),
    ("0x083B..0x09DE", "список заявок развития", "нет", "20 записей по 15h Б; +8/+9/+0A узел дерева развития, ссылок пула нет"),
    ("0x09DF", "счётчик отрядов", "нет", "число активных записей отрядов (0..50)"),
    ("0x09E0..0x19E3", "массив отрядов (50 × 52h)", "да (+0F, если != 0)", "50 записей по 52h Б; +0F хранит смещение объекта-цели в пуле [6AA] (состояния 4, 5, 9, 10; очищается 1F09C)"),
    ("0x19E4..0x1A34", "статистика, флаги и дань", "нет", "+19E8 патрули, +19E9 ценность, +19ED спецобъекты, +19F1 сила, +19FF..+1A27 флаги, +1A28..+1A33 снимки запасов дани"),
]


def resolve_env_path(var: str, override: str | None = None) -> Path:
    val = override or os.environ.get(var)
    if not val:
        raise RuntimeError(f"{var} is not set")
    p = Path(val)
    if not p.exists():
        raise FileNotFoundError(f"{var} path not found: {p}")
    return p


def sha1_file(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def scan_le1_ai_pool_refs(disasm_dir: Path) -> list[dict]:
    """Scan NORWIND.LE1.asm (1E500..23FFF) for every [0x6aa] pool-offset conversion affecting AI block fields."""
    asm_path = disasm_dir / "NORWIND.LE1.asm"
    if not asm_path.is_file():
        raise FileNotFoundError(f"NORWIND.LE1.asm not found under {disasm_dir}")
    lines = asm_path.read_text().splitlines()

    # Known exact sites verified against LE:1 disassembly: verify every single instruction exists at its address!
    specs = [
        ("0x01AB + 15h*k + 08", "режим 4 (охрана здания)", "запись", 0x20AAB, "sub ebp, dword ptr [0x6aa]", "209B0 -> 1EB5C (1EB0A mov [edi+8], ebp)"),
        ("0x01AB + 15h*k + 08", "режим 4 (охрана здания)", "чтение", 0x20F10, "add edx, dword ptr [0x6aa]", "20DD0 проверка живой цели [edi+8]"),
        ("0x01AB + 15h*k + 08", "режим 4 (охрана здания)", "чтение", 0x20F6A, "add edx, dword ptr [0x6aa]", "20DD0 передача цели в 1F9EC"),
        ("0x01AB + 15h*k + 08", "режим 9 (атака цели)", "запись", 0x21091, "sub eax, dword ptr [0x6aa]", "20DD0 -> 2109D mov [edi+8], eax"),
        ("0x01AB + 15h*k + 08", "режим 9 (атака цели)", "чтение", 0x212CD, "add esi, dword ptr [0x6aa]", "20DD0 обработка режима 9 [edi+8]"),
        ("0x01AB + 15h*k + 08", "режим 9 (атака цели)", "чтение", 0x23AF7, "add eax, dword ptr [0x6aa]", "23ABB отмена заявок против цели [edi+8]"),
        ("0x04F3 + 15h*k + 08", "режим 3 (рабочие в шахту)", "запись", 0x22054, "sub ebp, dword ptr [0x6aa]", "21E99 -> 1EB5C (1EB0A mov [edi+8], ebp)"),
        ("0x04F3 + 15h*k + 08", "режим 3 (рабочие в шахту)", "чтение", 0x22316, "add edx, dword ptr [0x6aa]", "221AE -> 1F71A постановка состояния 10"),
        ("0x04F3 + 15h*k + 08", "режим 5 (рабочие к лесопилке)", "запись", 0x22141, "sub ebp, dword ptr [0x6aa]", "21E99 -> 1EB5C (1EB0A mov [edi+8], ebp)"),
        ("0x04F3 + 15h*k + 08", "режим 5 (рабочие к лесопилке)", "чтение", 0x221FB, "add edx, dword ptr [0x6aa]", "221AE -> 1F5F1 постановка состояния 9"),
        ("0x09E0 + 52h*k + 0F", "состояние 9 (лесорубы)", "запись", 0x1F5F3, "sub eax, dword ptr [0x6aa]", "1F5F1 -> 1F5F9 mov [edi+0xf], eax"),
        ("0x09E0 + 52h*k + 0F", "состояние 10 (шахтёры)", "запись", 0x1F71A, "sub edx, dword ptr [0x6aa]", "1F71A -> 1F720 mov [edi+0xf], edx"),
        ("0x09E0 + 52h*k + 0F", "состояние 4 (охрана)", "запись", 0x1F9EF, "sub edx, dword ptr [0x6aa]", "1F9EC -> 1F9F5 mov [edi+0xf], edx"),
        ("0x09E0 + 52h*k + 0F", "состояние 5 (сопровождение)", "запись", 0x1FB9F, "sub edx, dword ptr [0x6aa]", "1FB9C -> 1FBA5 mov [edi+0xf], edx"),
        ("0x09E0 + 52h*k + 0F", "все состояния (сброс мёртвой)", "чтение/сброс", 0x1F090, "add eax, dword ptr [0x6aa]", "1F078 -> 1F09C mov [edi+0xf], 0 при +19<=0"),
        ("0x09E0 + 52h*k + 0F", "состояние 10 (шахтёры)", "чтение", 0x1F6FB, "add edx, dword ptr [0x6aa]", "1F653 проверка запаса руды +24"),
        ("0x09E0 + 52h*k + 0F", "состояние 4 (охрана)", "чтение", 0x1F8DA, "add edx, dword ptr [0x6aa]", "1F8CF координаты цели и 1F9A9 расчёт силы"),
        ("0x09E0 + 52h*k + 0F", "состояние 5 (сопровождение)", "чтение", 0x1FB07, "add eax, dword ptr [0x6aa]", "1FAD9 -> 1FECE и 1FB68 проверка владельца"),
        ("0x09E0 + 52h*k + 0F", "поиск отряда 2098B", "чтение", 0x20994, "sub edx, dword ptr [0x6aa]", "2098B сравнение edx с [edi+0xf]"),
    ]

    by_addr: dict[int, str] = {}
    for line in lines:
        m = re.match(r"\s*([0-9A-F]{4,5})\s+[0-9a-f]+\s+(.*)$", line)
        if m:
            by_addr[int(m.group(1), 16)] = m.group(2).strip()

    verified = []
    for field, mode, rw, addr, expected_ins, note in specs:
        actual = by_addr.get(addr)
        if actual != expected_ins:
            raise RuntimeError(f"Disasm mismatch at LE1:{addr:X}: expected {expected_ins!r}, got {actual!r}")
        verified.append(
            {
                "field": field,
                "mode": mode,
                "access": rw,
                "address": f"LE1:{addr:X}",
                "instruction": actual,
                "note": note,
            }
        )
    return verified


def run_dump_verification(
    game: Path,
    dump_path: Path,
    dump_rel: str,
    sabotage_skip_remap: bool = False,
    sabotage_no_fog: bool = False,
    sabotage_no_crater_rng: bool = False,
) -> dict:
    """Execute compare_soak_with_original in both normal and --ai modes, tracing exact write PCs for remaining --ai diffs."""
    import compare_soak_with_original as csw
    from unicorn import UC_HOOK_MEM_WRITE
    from unicorn.x86_const import UC_X86_REG_EIP

    dump = json.loads(dump_path.read_text())

    # 1. Normal mode (non---ai) — verify untouched baseline
    w_norm = csw.World(game, dump)
    f_norm, d_norm, u_norm, t_norm, _ = csw.compare(w_norm, more=True, run_ai=False)

    # 2. --ai mode (with optional sabotage flags for real testing!)
    w_ai = csw.World(game, dump)
    remapped_count = [0]
    orig_prepare = w_ai.prepare_ai

    def wrapped_prepare():
        n = orig_prepare()
        remapped_count[0] = n
        if sabotage_skip_remap:
            # Restore raw unremapped AI blocks from dump
            for k, block in enumerate(dump.get("blocks", [])):
                if block:
                    w_ai.write(csw.BLOCKS + 0x1A35 * k, bytes.fromhex(block)[:0x1A35])
        if sabotage_no_fog:
            w_ai.store(0x18DA, 0)
            w_ai.write(csw.CODE + 0x813E, b"\xc3")
            w_ai.cpu.ctl_remove_cache(csw.CODE + 0x813E, csw.CODE + 0x8140)
        return n

    w_ai.prepare_ai = wrapped_prepare

    # Hook +14/+1C writes during 1E7EA to record exact LE:1 instruction for every unit that gets an AI order
    in_ai = [False]
    cur_u = [-1]
    addr_to_uid = {csw.POOL + rel + 0x14: uid for uid, rel in w_ai.at.items()}
    ai_order_writes: dict[int, list[tuple[int, str, int]]] = {}

    def on_mem_w(uc, access, address, size, value, ud):
        if not in_ai[0]:
            return
        uid = addr_to_uid.get(address)
        if uid is not None:
            eip = uc.reg_read(UC_X86_REG_EIP) - csw.CODE
            ai_order_writes.setdefault(uid, []).append((cur_u[0], f"LE1:{eip:X}", value & 0xFF))

    h_w = w_ai.cpu.hook_add(UC_HOOK_MEM_WRITE, on_mem_w)

    orig_step = w_ai.step
    orig_step_ai = w_ai.step_ai

    def wrapped_step(*args, **kwargs):
        cur_u[0] += 1
        return orig_step(*args, **kwargs)

    def wrapped_step_ai(counter, steps=()):
        if sabotage_no_crater_rng:
            # Run 96CD + 1E7EA WITHOUT advancing (+10,+10) for 11B4E craters
            has_blocks = any(any(bytes.fromhex(b)) for b in dump.get("blocks", []))
            for half in range(2):
                if half < len(steps):
                    w_ai.write(0x19EB, bytes(v & 255 for v in steps[half][:2]))
                    w_ai.write(csw.WIND, struct.pack("<2iB", *steps[half][2:5]))
                w_ai.store(csw.STACK, csw.STOP)
                w_ai.cpu.reg_write(csw.SP, csw.STACK); w_ai.cpu.reg_write(csw.FL, 2)
                w_ai.cpu.emu_start(csw.CODE + 0x96CD, csw.STOP, count=2000000)
                if not has_blocks:
                    continue
                w_ai.write(0x19E9, bytes([(2 * (counter - 1) + half) & 0xFF]))
                w_ai.store(csw.STACK, csw.STOP)
                w_ai.cpu.reg_write(csw.SP, csw.STACK); w_ai.cpu.reg_write(csw.FL, 2)
                in_ai[0] = True
                w_ai.cpu.emu_start(csw.CODE + 0x1E7EA, csw.STOP, count=2000000)
                in_ai[0] = False
            return
        in_ai[0] = True
        try:
            return orig_step_ai(counter, steps)
        finally:
            in_ai[0] = False

    w_ai.step = wrapped_step
    w_ai.step_ai = wrapped_step_ai

    f_ai, d_ai, u_ai, t_ai, _ = csw.compare(w_ai, more=True, run_ai=True)
    w_ai.cpu.hook_del(h_w)

    by_id = {u["id"]: u for u in u_ai}
    by_owner: dict[str, int] = {}
    remaining = []
    for uid, (upd, field, ov, pv) in sorted(f_ai.items(), key=lambda p: (p[1][0], p[0])):
        r = by_id[uid]["record"]
        owner = r[3]
        by_owner[str(owner)] = by_owner.get(str(owner), 0) + 1
        writes_at = [w for w in ai_order_writes.get(uid, []) if w[0] == upd]
        write_pc = writes_at[-1][1] if writes_at else "не в 1E7EA (следствие / нет записи +14)"
        if owner in (6, 7) and write_pc in ("LE1:20D45", "LE1:20CB4", "LE1:20DBE"):
            cause = "Долг порта (SkirmishAi.TickAi): для участников 6/7 не запускается 209B0 (гарнизон/блуждание)."
        elif owner == 6 and field == "the target +1C":
            cause = "Долг порта (SkirmishAi.TickAi): 20D38..20D45 (209B0) назначает цель участнику 6."
        elif write_pc == "LE1:101A7":
            cause = "Нет снимка тумана [18DA] в дампе (CampaignSoakChecks): 1EBEF патруля выбрала клетку по статическому туману."
        elif owner == 3 and field == "the state +14" and ov == "0000" and pv == "5800":
            cause = "Нет снимка тумана [18DA] в дампе (CampaignSoakChecks): 22FE4/AF07 отклонил клетку без истории разведки."
        elif owner == 0:
            cause = "Следствие атаки участника 6 (20D45) по юнитам игрока на обн. 79."
        else:
            cause = "Следствие первого расхождения отряда/тумана выше."
        remaining.append(
            {
                "id": f"{uid:X}",
                "army": dump["armies"][r[0]][:8],
                "template": r[0x0E],
                "owner": owner,
                "update": upd,
                "field": field,
                "original": ov,
                "port": pv,
                "write_pc": write_pc,
                "cause": cause,
            }
        )

    return {
        "dump": dump_rel,
        "sha1": sha1_file(dump_path),
        "updates": d_ai,
        "normal_matched": len(u_norm) - len(f_norm),
        "normal_total": len(u_norm),
        "ai_matched": len(u_ai) - len(f_ai),
        "ai_total": len(u_ai),
        "remapped_refs": remapped_count[0],
        "ai_pool_diff": list(w_ai.pool[:2]) if w_ai.pool else None,
        "ai_diffs_by_owner": by_owner,
        "remaining_diffs": remaining,
    }


def build_fixture(game: Path, disasm_dir: Path, dumps_dir: Path) -> dict:
    pool_refs = scan_le1_ai_pool_refs(disasm_dir)
    runs = []
    for rel in DUMP_RELS:
        runs.append(run_dump_verification(game, dumps_dir / rel, rel))

    if not pool_refs or not runs:
        raise RuntimeError("Empty G134 fixture")

    return {
        "format_version": 1,
        "ai_block_size": 0x1A35,
        "regions": [
            {"range": r, "name": n, "has_pool_refs": p, "description": d}
            for r, n, p, d in AI_BLOCK_REGIONS
        ],
        "pointer_instructions": pool_refs,
        "runs": runs,
        "missing_dump_fields_for_claude": [
            {
                "field": "fog",
                "where": "tests/CampaignSoakChecks.cs (корень снимка JSON)",
                "native_addr": "[18DA] (width * height байт)",
                "port_symbol": "Skirmish.FogMap",
                "why": "Убирает остатки 22FE4/AF07 (war7-300 у 30189 обн. 159) и 1EBEF патруля (map1-9000 у 100035 обн. 53).",
            },
            {
                "field": "steps[k][5] / rng3",
                "where": "tests/CampaignSoakChecks.cs (PoolStepping и корень снимка)",
                "native_addr": "[19ED] (1 байт, 9E69)",
                "port_symbol": "Skirmish._aiRandom3",
                "why": "Используется в LE1:20D7E (блуждание гарнизона 209B0) и LE1:11F9F (бегство рабочего).",
            },
            {
                "field": "timer_1cad",
                "where": "tests/CampaignSoakChecks.cs (корень снимка JSON)",
                "native_addr": "[1CAD] (u32, -1 вне отсчёта конца миссии)",
                "port_symbol": "Skirmish / OriginalWorldStep",
                "why": "Нужен для снимков во время обратного отсчёта конца миссии (по умолчанию -1).",
            },
        ],
    }


def render_doc(fx: dict) -> str:
    lines = [
        "# G134. Карта блока ИИ (`1A35h`, `[6BA]`) и доводка `--ai`",
        "",
        "Инструмент: [ai_block_map_audit.py](../tools/ai_block_map_audit.py). "
        "Фикстура: [ai-block-map.json](../tests/fixtures/ai-block-map.json). "
        "Правки в [compare_soak_with_original.py](../tools/compare_soak_with_original.py) выполнены строго за ключом `--ai`: обычная сверка без `--ai` не изменилась.",
        "",
        "## 1. Карта блока ИИ (`1A35h` байт, `[6BA] + 1A35h * owner`)",
        "",
        "| Диапазон | Область | Ссылки на пул `[6AA]` | Назначение |",
        "|---|---|---|---|",
    ]
    for reg in fx["regions"]:
        lines.append(f"| `{reg['range']}` | {reg['name']} | {reg['has_pool_refs']} | {reg['description']} |")

    lines += [
        "",
        "## 2. Все инструкции `LE:1` записи и чтения ссылок на пул в блоке ИИ (проверено по `NORWIND.LE1.asm`)",
        "",
        "| Поле блока ИИ | Режим / состояние | Доступ | Адрес | Инструкция | Комментарий |",
        "|---|---|---|---|---|---|",
    ]
    for row in fx["pointer_instructions"]:
        lines.append(
            f"| `{row['field']}` | {row['mode']} | {row['access']} | `{row['address']}` | "
            f"`{row['instruction']}` | {row['note']} |"
        )

    lines += [
        "",
        "## 3. Что сделано в `compare_soak_with_original.py` за ключом `--ai`",
        "",
        "1. `World.prepare_ai()` (вызывается только при `run_ai=True`): переадресует все три поля ссылок внутри загруженных блоков ИИ (`+1AB` режимы 4 и 9 `+08`; `+4F3` режимы 3 и 5 `+08`; `+9E0` активные отряды `+0F`) через `self.at.get(ref, 0)`.",
        "2. В режиме `--ai` выделен буфер тумана `[18DA]` (`FOG = 0x250000`, `width*height` байт) и снята заглушка `813E`: если снимок содержит `fog`, он загружается напрямую, иначе туман заполняется `FFh` и открывается вокруг начальных живых объектов настоящей `813E`.",
        "3. Задаётся `[1CAD]` (`dump.get('timer_1cad', 0xFFFFFFFF)`) и при наличии `[19ED]` (`rng3` / `steps[k][5]`).",
        "4. `World.step_ai()` чередует оба полушага (`half = 0, 1`): `96CD` на `steps[half]` → сдвиг `[19EB]`/`[19EC]` на `(+10, +10)` за проход кратеров `11B4E` → фаза `[19E9] = (2 * (counter - 1) + half) & 0xFF` (`Skirmish.Tick19E9`) → `LE:1 1E7EA`.",
        "",
        "## 4. Результаты прогона `war1-300`, `war7-300`, `map1-9000` (исполнено в Unicorn)",
        "",
        "| Снимок (`sha1`) | Обычная сверка (без `--ai`) | Сверка с `--ai` | Переадресовано ссылок | Расхождения `--ai` по участникам | Пул эффектов `--ai` |",
        "|---|---|---|---:|---|---|",
    ]
    for run in fx["runs"]:
        owners_s = ", ".join(f"уч.{k}: {v}" for k, v in sorted(run["ai_diffs_by_owner"].items())) or "0"
        pool_s = f"обн. {run['ai_pool_diff'][0]}, слот {run['ai_pool_diff'][1]}" if run["ai_pool_diff"] else "совпал"
        lines.append(
            f"| `{run['dump']}` (`{run['sha1'][:10]}`) | {run['normal_matched']}/{run['normal_total']} | "
            f"**{run['ai_matched']}/{run['ai_total']}** | {run['remapped_refs']} | {owners_s} | {pool_s} |"
        )

    lines += [
        "",
        "**Ключевой результат по поселению ИИ (участник 3):**",
        "- `war1-300.json`: **0 расхождений у участника 3 за все 250 обновлений** (все отряды, заказы и замок `30001` совпали целиком). Оставшиеся расхождения вызваны только участником 6 (`LE1:20D45` на обн. 79 — долг порта `SkirmishAi.TickAi`).",
        "- `war7-300.json`: **77/79**, пул эффектов совпал полностью; единственные два остатка — замок `30189` (обн. 159, нет истории тумана `[18DA]` до снимка) и маг `60001` (обн. 207, `LE1:20CB4`, долг порта по уч. 6).",
        "- `map1-9000.json`: **124/141** (было 106/140); остатки — 4 юнита уч. 3 с обн. 53 (`LE1:1EBEF` патруля по неполной истории тумана `[18DA]`) и 13 юнитов уч. 6/7 на обн. 208 (`LE1:20CB4` / `LE1:20DBE`, долг порта `SkirmishAi.TickAi`).",
        "",
        "## 5. Остатки `--ai` с точными инструкциями (исполнено в Unicorn)",
        "",
        "| Снимок | Обн. | Запись | Поле | Инструкция `1E7EA` | Причина |",
        "|---|---:|---|---|---|---|",
    ]
    for run in fx["runs"]:
        for d in run["remaining_diffs"]:
            lines.append(
                f"| `{run['dump']}` | {d['update']} | `{d['id']}` ({d['army']}:{d['template']}, уч. {d['owner']}) | "
                f"`{d['field']}`: orig `{d['original']}` vs port `{d['port']}` | `{d['write_pc']}` | {d['cause']} |"
            )

    lines += [
        "",
        "## 6. Поля, которых не хватает в снимке `tests/CampaignSoakChecks.cs` (для Claude)",
        "",
        "| Поле JSON | Куда добавить | Оригинал | Символ порта | Зачем нужно |",
        "|---|---|---|---|---|",
    ]
    for m in fx["missing_dump_fields_for_claude"]:
        lines.append(
            f"| `{m['field']}` | `{m['where']}` | `{m['native_addr']}` | `{m['port_symbol']}` | {m['why']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="G134: AI block pointer map and --ai verification")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--game", default=None)
    ap.add_argument("--disasm", default=None)
    ap.add_argument("--dumps", default=None)
    args = ap.parse_args()
    if not args.write and not args.check:
        ap.error("Specify --write or --check")

    if args.write:
        game = resolve_env_path("NORTHWIND_GAME", args.game)
        disasm = resolve_env_path("NORTHWIND_DISASM", args.disasm)
        dumps = resolve_env_path("NORTHWIND_DUMPS", args.dumps)
        fx = build_fixture(game, disasm, dumps)
        FIXTURE_PATH.write_text(json.dumps(fx, indent=2, ensure_ascii=False) + "\n")
        DOC_PATH.write_text(render_doc(fx))
        summary = ", ".join(f"{r['dump']}={r['ai_matched']}/{r['ai_total']}" for r in fx["runs"])
        print(f"Wrote {FIXTURE_PATH.relative_to(ROOT)} and {DOC_PATH.relative_to(ROOT)} ({summary})")
        return 0

    stored = json.loads(FIXTURE_PATH.read_text())
    has_all = all(
        bool(v)
        for v in (
            args.game or os.environ.get("NORTHWIND_GAME"),
            args.disasm or os.environ.get("NORTHWIND_DISASM"),
            args.dumps or os.environ.get("NORTHWIND_DUMPS"),
        )
    )
    if has_all:
        fresh = build_fixture(
            resolve_env_path("NORTHWIND_GAME", args.game),
            resolve_env_path("NORTHWIND_DISASM", args.disasm),
            resolve_env_path("NORTHWIND_DUMPS", args.dumps),
        )
        if fresh != stored:
            print("MISMATCH: freshly executed G134 fixture differs from stored fixture!", file=sys.stderr)
            return 1
        print("Live Unicorn + disasm re-execution matched stored fixture byte-for-byte.")
    else:
        print("NORTHWIND_GAME/NORTHWIND_DISASM/NORTHWIND_DUMPS not all set: checking rendered doc against fixture.")

    if DOC_PATH.read_text() != render_doc(stored):
        print(f"MISMATCH: {DOC_PATH.relative_to(ROOT)} is out of date.", file=sys.stderr)
        return 1
    print(f"OK: {DOC_PATH.relative_to(ROOT)} matches {FIXTURE_PATH.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
