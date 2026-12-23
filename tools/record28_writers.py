#!/usr/bin/env python3
"""Scan LE:1 and ARMY__00..05.WRK disassembly for every write to +0x28..+0x2B and whole-record copies (G9)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"
DEFAULT_DOC = ROOT / "docs" / "record28-writers.md"
DEFAULT_DISASM = Path("/tmp/disasm")

LINE_RE = re.compile(r"^\s*([0-9A-Fa-f]+)\s+([0-9a-f]+)\s+(\S+)(?:\s+(.*))?$")
HEADER_RE = re.compile(r"^;\s*====\s*([0-9A-Fa-f]+):\s*(.+?)\s+\[([^\]]+)\]\s+\(([^)]+)\)")
DEST_28_RE = re.compile(
    r"^(dword|word|byte)\s+ptr\s+\[(e[a-z]{2})(?:\s*\+\s*e[a-z]{2}(?:\*\d+)?)?\s*\+\s*(0x2[89ab])\]$"
)
CALL_RE = re.compile(r"^(?:call|jmp|j[a-z]+)\s+0x([0-9a-fA-F]+)$")

NON_WRITE_FIRST = {"cmp", "test", "push", "call", "jmp", "mul", "imul", "div", "idiv", "bt"}
MODULE_FILES: tuple[tuple[str, str], ...] = (
    ("LE:1", "NORWIND.LE1.asm"),
    ("ARMY__00.WRK", "ARMY__00.WRK.asm"),
    ("ARMY__01.WRK", "ARMY__01.WRK.asm"),
    ("ARMY__02.WRK", "ARMY__02.WRK.asm"),
    ("ARMY__03.WRK", "ARMY__03.WRK.asm"),
    ("ARMY__04.WRK", "ARMY__04.WRK.asm"),
    ("ARMY__05.WRK", "ARMY__05.WRK.asm"),
)

# Verified domain metadata for known LE:1 and WRK functions/addresses touching +0x28..+0x2B.
# Keys: (module, address)
KNOWN_WRITER_META: dict[tuple[str, int], dict[str, str]] = {
    # --- Mobile unit (OBE) route cursor & swing writers ---
    ("LE:1", 0x70EF): {
        "func": "70B0",
        "struct": "OBE (мобильный юнит)",
        "kind": "курсор маршрута (сброс)",
        "value": "0xFFFFFFFF (состояние +24&7 == 0)",
        "calls_8120": "нет (прямая перезапись на входе в шаг)",
    },
    ("LE:1", 0x8071): {
        "func": "802C (из 7FA7)",
        "struct": "OBE (мобильный юнит)",
        "kind": "курсор маршрута (выделение)",
        "value": "(offset_in_6B6) * 2 (ниббл-курсор блока владельца)",
        "calls_8120": "да (7FA7 вызывает 8120 на 7FCC/7FF0 до пересборки 802C)",
    },
    ("LE:1", 0x811A): {
        "func": "809D (хвост 7FA7)",
        "struct": "OBE (мобильный юнит)",
        "kind": "курсор маршрута (шаг +1)",
        "value": "inc dword [esi+28] (следующий ниббл)",
        "calls_8120": "нет (продвижение активного блока)",
    },
    ("LE:1", 0x8136): {
        "func": "8120",
        "struct": "OBE (мобильный юнит)",
        "kind": "курсор маршрута (освобождение)",
        "value": "0xFFFFFFFF после записи 0xFF в заголовок блока пула",
        "calls_8120": "да (это сама 8120)",
    },
    ("LE:1", 0x93C6): {
        "func": "93AD",
        "struct": "OBE (мобильный юнит / рабочий)",
        "kind": "НЕ курсор: X цели взмаха (word)",
        "value": "word(cell_x * 32 + 16) в +28",
        "calls_8120": "НЕТ (перетирает +28 без освобождения блока)",
    },
    ("LE:1", 0x93D5): {
        "func": "93AD",
        "struct": "OBE (мобильный юнит / рабочий)",
        "kind": "НЕ курсор: Y цели взмаха (word)",
        "value": "word(cell_y * 32 + 16) в +2A",
        "calls_8120": "НЕТ (перетирает +2A без освобождения блока)",
    },
    ("LE:1", 0x93F3): {
        "func": "93DF (из 93AD)",
        "struct": "OBE (мобильный юнит)",
        "kind": "НЕ курсор: X цели-объекта взмаха (word)",
        "value": "word([target+4]) в +28 (в порте = 0 при null!)",
        "calls_8120": "НЕТ (перетирает +28 без освобождения блока)",
    },
    ("LE:1", 0x93FA): {
        "func": "93DF (из 93AD)",
        "struct": "OBE (мобильный юнит)",
        "kind": "НЕ курсор: Y цели-объекта взмаха (word)",
        "value": "word([target+8]) в +2A (в порте = 0 при null!)",
        "calls_8120": "НЕТ (перетирает +2A без освобождения блока)",
    },
    ("LE:1", 0x12958): {
        "func": "12930",
        "struct": "OBE (мобильный юнит, состояние 4)",
        "kind": "курсор маршрута (сброс)",
        "value": "0xFFFFFFFF (состояние +24&7 != 1)",
        "calls_8120": "нет (прямая перезапись на входе в шаг)",
    },
    # --- Whole-record OBE bulk writes (rep stosb / rep movsb) ---
    ("LE:1", 0xA81E): {
        "func": "A758 (FS:45)",
        "struct": "OBE (любой новый объект)",
        "kind": "НЕ курсор: обнуление всей записи (rep stosb)",
        "value": "0x00 во всю запись DAT[0] (+28 = 0x00000000!)",
        "calls_8120": "нет (свежая запись, 8120 не должна вызываться до 70B0)",
    },
    ("LE:1", 0xD28D): {
        "func": "D1BA (FS:193)",
        "struct": "OBE (передача другому владельцу)",
        "kind": "копирование всей записи (rep movsb)",
        "value": "копия всей записи старого владельца новому",
        "calls_8120": "частично: D1C9→9A8E→8120 ТОЛЬКО если (+2D&0xF)==2 и !(DAT[40]&148008h)",
    },
    # --- Building / stationary OBE writers (non-route union fields) ---
    ("LE:1", 0x5099): {
        "func": "500D",
        "struct": "OBE (здание / объект приказа области)",
        "kind": "НЕ курсор: X1 области (word +29)",
        "value": "word([0x4F0]) в +29 (участок замка/здания)",
        "calls_8120": "нет (здание, не юнит)",
    },
    ("LE:1", 0x50A2): {
        "func": "500D",
        "struct": "OBE (здание / объект приказа области)",
        "kind": "НЕ курсор: Y1 области (word +2B)",
        "value": "word([0x4F4]) в +2B (участок замка/здания)",
        "calls_8120": "нет (здание, не юнит)",
    },
    ("LE:1", 0xA914): {
        "func": "A90F",
        "struct": "OBE (здание-производитель)",
        "kind": "НЕ курсор: счётчик тиков производства (byte +28)",
        "value": "0 (сброс при старте оплаченного найма)",
        "calls_8120": "нет (здание: казарма/завод/церковь)",
    },
    ("LE:1", 0xA93C): {
        "func": "A934",
        "struct": "OBE (здание-производитель)",
        "kind": "НЕ курсор: счётчик тиков производства (byte +28)",
        "value": "inc byte [esi+28]",
        "calls_8120": "нет (здание)",
    },
    ("LE:1", 0xA948): {
        "func": "A934",
        "struct": "OBE (здание-производитель)",
        "kind": "НЕ курсор: счётчик тиков производства (byte +28)",
        "value": "0 (сброс по достижении интервала)",
        "calls_8120": "нет (здание)",
    },
    ("LE:1", 0xCCF9): {
        "func": "CCCB (FS:81)",
        "struct": "OBE (лаборатория)",
        "kind": "НЕ курсор: ID выбранного исследования (byte +28)",
        "value": "byte([1F45 + idx*16 + 1])",
        "calls_8120": "нет (лаборатория — здание)",
    },
    # --- Non-OBE structures (participant table, save header, UI widgets, AI blocks) ---
    ("LE:1", 0x26C3): {
        "func": "2646",
        "struct": "Таблица участников (LE:2 097A + p*F5h)",
        "kind": "НЕ OBE: счётчик населения [1F35] (dword +28)",
        "value": "dword([0x1F35])",
        "calls_8120": "неприменимо (не OBE)",
    },
    ("LE:1", 0xD479): {
        "func": "D453",
        "struct": "Таблица участников (LE:2 097A + p*F5h)",
        "kind": "НЕ OBE: обнуление занятого населения (dword +28)",
        "value": "0",
        "calls_8120": "неприменимо (не OBE)",
    },
    ("LE:1", 0xD4BE): {
        "func": "D453",
        "struct": "Таблица участников (LE:2 097A + p*F5h)",
        "kind": "НЕ OBE: суммирование населения (dword +28)",
        "value": "add dword [esi+28], eax",
        "calls_8120": "неприменимо (не OBE)",
    },
    ("LE:1", 0xFB13): {
        "func": "FAB4",
        "struct": "Заголовок сохранения (LE:2 1F45)",
        "kind": "НЕ OBE: координата камеры Y [1912] (dword +28)",
        "value": "dword([0x1912])",
        "calls_8120": "неприменимо (не OBE)",
    },
    ("LE:1", 0x1E66D): {
        "func": "1E53A",
        "struct": "Блок ИИ участника (LE:3 3E8B)",
        "kind": "НЕ OBE: поле инициализации блока ИИ (byte +29)",
        "value": "al",
        "calls_8120": "неприменимо (не OBE)",
    },
    ("LE:1", 0x2063D): {
        "func": "205FB",
        "struct": "Запись отряда ИИ",
        "kind": "НЕ OBE: поле переписи отряда ИИ (dword +2A)",
        "value": "ecx",
        "calls_8120": "неприменимо (не OBE)",
    },
    ("LE:1", 0x21C27): {
        "func": "21BA4",
        "struct": "Временный список 52h-записей (LE:2 1F45)",
        "kind": "НЕ OBE: поле записи списка 1F45 (dword +2A)",
        "value": "eax",
        "calls_8120": "неприменимо (не OBE)",
    },
    ("LE:1", 0x22FB2): {
        "func": "22F76",
        "struct": "OBE (здание ИИ, приказ 58h постройки)",
        "kind": "НЕ курсор: X постройки (word +29)",
        "value": "bp (координата X участка постройки)",
        "calls_8120": "нет (здание-строитель)",
    },
    ("LE:1", 0x22FD3): {
        "func": "22F76",
        "struct": "OBE (здание ИИ, приказ 58h постройки)",
        "kind": "НЕ курсор: Y постройки (word +2B)",
        "value": "bp (координата Y участка постройки)",
        "calls_8120": "нет (здание-строитель)",
    },
}


@dataclass(frozen=True)
class WriterHit:
    module: str
    address: int
    size_kind: str        # dword / word / byte / rep
    offset_hex: str       # 0x28..0x2b or bulk
    base_reg: str
    instruction: str
    header_func: str
    ann_id: str
    ann_status: str
    implementation: str
    callers: tuple[str, ...]
    struct_kind: str
    write_role: str
    value_desc: str
    calls_8120: str


def load_annotations(path: Path = ANNOTATIONS_PATH) -> dict[str, list[dict[str, Any]]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    by_mod: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ann in data.get("regions", []):
        by_mod[ann["module"]].append(ann)
    return by_mod


def lookup_annotation(by_mod: dict[str, list[dict[str, Any]]], module: str, addr: int) -> dict[str, Any] | None:
    best = None
    for ann in by_mod.get(module, []):
        if ann["start"] <= addr < ann["end"]:
            if best is None or (ann["end"] - ann["start"]) < (best["end"] - best["start"]):
                best = ann
    return best


def index_le1_direct_callers(lines: list[str]) -> dict[int, list[str]]:
    """Build {target_addr: [caller_site_hex, ...]} from direct call/jmp/jcc in LE:1 listing."""
    callers: dict[int, list[str]] = defaultdict(list)
    cur_func = "0"
    for line in lines:
        hm = HEADER_RE.match(line)
        if hm:
            cur_func = hm.group(1).upper()
            continue
        lm = LINE_RE.match(line)
        if not lm:
            continue
        site = lm.group(1).upper()
        mnem = lm.group(3)
        ops = (lm.group(4) or "").strip()
        cm = CALL_RE.match(f"{mnem} {ops}")
        if cm:
            target = int(cm.group(1), 16)
            callers[target].append(f"{site} ({cur_func})")
    return callers


def classify_writer(
    module: str,
    addr: int,
    size_kind: str,
    offset_hex: str,
    base_reg: str,
    instruction: str,
    header_func: str,
    header_title: str,
) -> tuple[str, str, str, str, str]:
    """Return (func_label, struct_kind, write_role, value_desc, calls_8120)."""
    meta = KNOWN_WRITER_META.get((module, addr))
    if meta:
        return (
            meta["func"],
            meta["struct"],
            meta["kind"],
            meta["value"],
            meta["calls_8120"],
        )

    if module == "LE:1" and 0x18C7F <= addr <= 0x1CC50:
        return (
            header_func,
            "Виджет / экран интерфейса (LE:3, регистр EDI)",
            "НЕ OBE: поле виджета/экрана (dword +28)",
            instruction.split(",", 1)[1].strip() if "," in instruction else instruction,
            "неприменимо (не OBE)",
        )

    if module == "ARMY__03.WRK":
        if addr in (0x372, 0x38F, 0x3AD, 0x3C1):
            return ("2B9 (Каменное лицо)", "OBE (декорация ARMY__03:4)", "НЕ курсор: счётчик кадров (byte +2A)", instruction, "нет (неподвижная декорация)")
        if addr in (0x424, 0x45A, 0x485, 0x4D4):
            return ("3F8 (Каменная стена)", "OBE (декорация ARMY__03:5)", "НЕ курсор: фаза подъёма/опускания (byte +2A)", instruction, "нет (неподвижная декорация)")
        if addr in (0x5A7, 0x5DD, 0x606):
            return ("522 (Голова рыцаря)", "OBE (декорация ARMY__03:6)", "НЕ курсор: таймер моргания/фазы (byte +28)", instruction, "нет (неподвижная декорация)")
        if addr in (0x807, 0x87B, 0x8CA):
            return ("7F0 (Яма-ловушка)", "OBE (ловушка ARMY__03:12)", "НЕ курсор: фаза открытия/закрытия (byte +2A)", instruction, "нет (неподвижная ловушка)")
        if addr in (0xACF, 0xFA2, 0x147A):
            who = {0xACF: "8EC (Руфин)", 0xFA2: "DBF (Онис)", 0x147A: "1297 (Ирвил)"}[addr]
            return (who, "OBE (рукопись / квестовый объект)", "НЕ курсор: битовая маска посетителей (bts dword +28)", "bts dword [edi+28], edx", "нет (отшельник пишет в маску рукописи)")

    return (
        header_func,
        f"Неразобранная структура ({base_reg})",
        f"запись {size_kind} по {offset_hex}",
        instruction,
        "требует проверки",
    )


def scan_listing(
    module: str,
    text: str,
    annotations_by_mod: dict[str, list[dict[str, Any]]] | None = None,
    include_obe_bulk_addrs: set[int] | None = None,
) -> list[WriterHit]:
    """Scan one disassembly listing (LE:1 or ARMY__0x.WRK) for all writes to +0x28..+0x2B and OBE bulk copies."""
    lines = text.splitlines()
    ann_by_mod = annotations_by_mod or {}
    bulk_addrs = include_obe_bulk_addrs if include_obe_bulk_addrs is not None else (
        {0xA81E, 0xD28D} if module == "LE:1" else set()
    )
    direct_callers = index_le1_direct_callers(lines) if module == "LE:1" else {}

    hits: list[WriterHit] = []
    cur_func = "0"
    cur_title = ""
    cur_status = ""
    cur_ann_id = ""

    for line in lines:
        hm = HEADER_RE.match(line)
        if hm:
            cur_func = hm.group(1).upper()
            cur_title = hm.group(2)
            cur_status = hm.group(3)
            cur_ann_id = hm.group(4)
            continue

        lm = LINE_RE.match(line)
        if not lm:
            continue

        addr = int(lm.group(1), 16)
        mnem = lm.group(3)
        ops = (lm.group(4) or "").strip()
        full_ins = f"{mnem} {ops}".strip()

        matched_kind: str | None = None
        offset_hex = ""
        base_reg = ""

        if mnem == "rep" and any(k in ops for k in ("movs", "stos")):
            if addr in bulk_addrs or (not annotations_by_mod and ("movsb" in ops or "stosb" in ops)):
                matched_kind = "rep"
                offset_hex = "0x00..len"
                base_reg = "edi"
        elif mnem not in NON_WRITE_FIRST:
            first_op = ops.split(",")[0].strip()
            dm = DEST_28_RE.match(first_op)
            if dm and dm.group(2) not in ("esp", "ebp"):
                matched_kind = dm.group(1)
                base_reg = dm.group(2)
                offset_hex = dm.group(3)

        if matched_kind is None:
            continue

        func_label, struct_kind, write_role, value_desc, calls_8120 = classify_writer(
            module, addr, matched_kind, offset_hex, base_reg, full_ins, cur_func, cur_title
        )

        ann = lookup_annotation(ann_by_mod, module, addr)
        ann_id = ann["id"] if ann else cur_ann_id
        ann_status = ann["status"] if ann else cur_status
        raw_impl = ann.get("implementation") if ann else None
        if isinstance(raw_impl, list):
            impl = ", ".join(raw_impl) if raw_impl else "—"
        elif isinstance(raw_impl, str) and raw_impl:
            impl = raw_impl
        else:
            impl = "—"

        # Look up direct callers for the enclosing function start (first hex token of func_label)
        func_start_match = re.match(r"([0-9A-Fa-f]+)", func_label)
        callers: tuple[str, ...] = ()
        if module == "LE:1" and func_start_match:
            fstart = int(func_start_match.group(1), 16)
            raw_callers = direct_callers.get(fstart, [])
            # Deduplicate preserving order, limit display
            seen: list[str] = []
            for c in raw_callers:
                if c not in seen:
                    seen.append(c)
            callers = tuple(seen[:8]) + (f"… (+{len(seen) - 8})",) if len(seen) > 8 else tuple(seen)

        hits.append(
            WriterHit(
                module=module,
                address=addr,
                size_kind=matched_kind,
                offset_hex=offset_hex,
                base_reg=base_reg,
                instruction=full_ins,
                header_func=func_label,
                ann_id=ann_id,
                ann_status=ann_status,
                implementation=impl,
                callers=callers,
                struct_kind=struct_kind,
                write_role=write_role,
                value_desc=value_desc,
                calls_8120=calls_8120,
            )
        )

    return hits


def scan_all(disasm_dir: Path, annotations_path: Path = ANNOTATIONS_PATH) -> list[WriterHit]:
    ann_by_mod = load_annotations(annotations_path)
    all_hits: list[WriterHit] = []
    for mod, fname in MODULE_FILES:
        path = disasm_dir / fname
        if not path.is_file():
            raise FileNotFoundError(f"Missing disassembly file: {path}")
        all_hits.extend(scan_listing(mod, path.read_text(encoding="utf-8"), ann_by_mod))
    return all_hits


def render_markdown(hits: list[WriterHit]) -> str:
    by_mod: dict[str, list[WriterHit]] = defaultdict(list)
    for h in hits:
        by_mod[h.module].append(h)

    obe_mobile = [h for h in hits if "мобильный" in h.struct_kind or "любой новый" in h.struct_kind or "передача другому" in h.struct_kind]
    obe_building_or_scenery = [
        h for h in hits
        if h.struct_kind.startswith("OBE (") and h not in obe_mobile
    ]
    non_obe = [h for h in hits if not h.struct_kind.startswith("OBE (")]

    lines: list[str] = [
        "# G9. Все писатели смещения `+28..+2B` (курсор маршрута и объединение полей)",
        "",
        "Отчёт сгенерирован автоматически инструментом [record28_writers.py](../tools/record28_writers.py) "
        "по распечаткам дизассемблера `NORWIND.LE1.asm` и `ARMY__00..05.WRK.asm` из ветки `game-files` "
        "и реестру [annotations.json](../data/reverse_engineering/annotations.json).",
        "",
        "## 1. Сводка сканирования",
        "",
        f"- Всего найдено инструкций записи по `[reg + 0x28..0x2B]` (без локальных переменных `[esp+…]`/`[ebp+…]`) и групповых записей OBE (`rep stosb`/`rep movsb`): **{len(hits)}**.",
        f"  - `LE:1`: **{len(by_mod['LE:1'])}** записей ({len([h for h in by_mod['LE:1'] if h.size_kind != 'rep'])} прямых + {len([h for h in by_mod['LE:1'] if h.size_kind == 'rep'])} групповых `A81E`/`D28D`).",
        f"  - `ARMY__00..02, 04, 05.WRK`: **0** записей.",
        f"  - `ARMY__03.WRK`: **{len(by_mod['ARMY__03.WRK'])}** записей (только неподвижные декорации, яма и битовые маски рукописей у отшельников).",
        f"- Классификация по структуре базового указателя:",
        f"  - **Мобильные юниты / жизненный цикл OBE:** **{len(obe_mobile)}** записей.",
        f"  - **Здания / неподвижные декорации / рукописи OBE (не используют пул маршрутов):** **{len(obe_building_or_scenery)}** записей.",
        f"  - **Другие структуры (НЕ OBE — таблица участников `097A`, заголовок сохранения `1F45`, виджеты `LE:3`, блоки ИИ):** **{len(non_obe)}** записей.",
        "",
        "## 2. Разбор шести ранее неразобранных кандидатов `LE:1`",
        "",
        "Ни один из шести кандидатов, указанных в [continuation.md](continuation.md) (`A914`, `A948`, `CCF9`, `26C3`, `FB13`, `18CDD`), **не пишет в `+28` мобильного юнита**:",
        "",
        "- **`A914` (`A90F`), `A93C` и `A948` (`A934`):** байтовый счётчик интервала производства в **здании-производителе** (казарма, завод, церковь).",
        "- **`CCF9` (`CCCB`, `FS:81`):** байтовый индекс выбранного исследования из `[1F45 + idx*16 + 1]` в **лаборатории** (здание).",
        "- **`26C3` (`2646`):** `esi = 0x97A + p*0xF5` — **таблица участников**, поле `+28` = счётчик населения `[1F35]` (как и `D479`/`D4BE` в `D453`), не OBE.",
        "- **`FB13` (`FAB4`):** `edx = 0x1F45` — **буфер заголовка сохранения**, поле `+28` = координата камеры Y `[1912]`, не OBE.",
        "- **`18CDD` (`18C7F`):** `edi = 0xAE1E` — **запись виджета/экрана кампании** в `LE:3` (как и вся серия `18EE6..1CBDB`), не OBE.",
        "",
        "## 3. Писатели `+28..+2B` в мобильных юнитах и при создании/передаче OBE",
        "",
        "| Модуль | Адрес | Инструкция | Функция | Вызывающие (`LE:1`) | Что пишется | Вызов `8120` до записи | Перевод (`annotations.json`) |",
        "|---|---|---|---|---|---|---|---|",
    ]

    def fmt_row(h: WriterHit) -> str:
        callers_str = ", ".join(f"`{c}`" for c in h.callers) if h.callers else "—"
        impl_str = f"`{h.implementation}` ({h.ann_status})" if h.implementation != "—" else f"— ({h.ann_status})"
        return (
            f"| `{h.module}` | `0x{h.address:X}` | `{h.instruction}` | `{h.header_func}` | "
            f"{callers_str} | {h.value_desc} | {h.calls_8120} | {impl_str} |"
        )

    for h in obe_mobile:
        lines.append(fmt_row(h))

    lines.extend([
        "",
        "## 4. Пути, пишущие в `+28` OBE НЕ курсор, и поведение `70B0` / `7FA7` / `8120`",
        "",
        "### 4.1. Все не-курсорные записи в `+28..+2B` записей OBE",
        "",
        "1. **Взмах `93AD` (`93C6`/`93D5`) и `93DF` (`93F3`/`93FA`) — единственный путь, пишущий не-курсор в `+28..+2B` мобильного юнита:**",
        "   - При `+22 != FFh` (`93AD`): пишет пиксельные координаты клетки цели `word [esi+28] = cell_x*32 + 16`, `word [esi+2A] = cell_y*32 + 16`.",
        "   - При `+22 == FFh` (`93DF`): берёт объект-цель из `[esi+1C] + [6AA]` и пишет `word [esi+28] = [edi+4]`, `word [esi+2A] = [edi+8]`.",
        "   - **Критично:** ни `93AD`, ни `93DF` не вызывают `8120` перед перезаписью `+28..+2B` (потом координаты читает удар `945C` по `9478`/`947C`).",
        "2. **Создание объекта `A758` (`0xA81E: rep stosb`, `al=0`):** обнуляет всю запись, оставляя **`+28 = 0x00000000`**, а НЕ `0xFFFFFFFF`.",
        "3. **Передача владельцу `D1BA` (`0xD28D: rep movsb`):** для мобильных юнитов вызывает `9A8E` (`D1C9`), но `9A8E` вызывает `8120` (`9B07`) **только при `(+2D & 0xF) == 2`** (ходьба). Если юнит был в другом подсостоянии `+2D`, `+28` копируется новому владельцу без изменений.",
        "4. **Здания и декорации (не ходят и не вызывают `70B0`/`7FA7`/`8120`):** `500D` (`+29`/`+2B` область), `22F76` (`+29`/`+2B` точка постройки ИИ), `A90F`/`A934` (`+28` тик найма), `CCCB` (`+28` ID исследования), `ARMY__03.WRK` (`2B9`/`3F8`/`522`/`7F0` счётчики кадров, `8EC`/`DBF`/`1297` `bts` маски посетителей).",
        "",
        "### 4.2. Как `70B0` / `7FA7` / `8120` читают `+28` после не-курсорной записи",
        "",
        "- **Нормальный путь оригинала (инвариант `+24 & 7 == 0`):** при завершении взмаха (`9446 → 9275`) или переключении режима `9289` обнуляет `byte [esi+0x24] = 0`. "
        "Когда юнит снова входит в шаг ходьбы `70B0`, проверка `70C7..70DE` (`+24 & 7`) видит `0` и попадает на **`70EF: mov dword ptr [esi+28], 0xFFFFFFFF`** (БЕЗ вызова `8120`!), "
        "затем `70F6` увеличивает `+24` до `1`, и только потом `7106` вызывает `7FA7`. Благодаря этому ни нулевой `+28` из `A758`, ни пиксельные координаты из `93AD`/`93DF` в оригинале не попадают в `7FA7` и `8120`.",
        "- **Аварийный путь при нарушении инварианта (`+28 != 0xFFFFFFFF` попадает в `7FA7` или `8120`):**",
        "  - **`7FA7` (`7FA7..7FBF`):** проверяет только `cmp ebx, -1`. Любое другое значение (включая `0x00000000` или `(Y << 16) | X`) интерпретируется как ниббл-курсор: `addr = [6B6] + (ebx >> 1)`. Для `ebx = 0` читается байт `0` пула маршрутов (блок 0 участника 0), для пиксельных координат — случайный адрес за пределами области владельца.",
        "  - **`8120` (`8120..8136`):** проверяет только `cmp eax, -1` и **не проверяет владельца `+3`**! Записывает `0xFF` в `[6B6] + ((eax >> 1) & ~0x3F)`. **При `eax = 0` `8120` безусловно освобождает блок 0 участника 0 (`Pool[0] = 0xFF`)!**",
        "",
        "### 4.3. Гипотеза причины падения ополченца игрока `295` (`+28 = 1, Count = 3`) в `SkirmishRoute.Peek`",
        "",
        "Сопоставление оригинала с чтением C#-порта ([OriginalUnitMotion.cs](../scripts/OriginalUnitMotion.cs), [SkirmishRoute.cs](../scripts/SkirmishRoute.cs), [SkirmishWalkWorld.cs](../scripts/SkirmishWalkWorld.cs)) даёт прямой механизм, объясняющий **обе** трассы из [continuation.md](continuation.md) (сначала рабочего орды `+3=4`, затем запись владельца `0` после `#926`):",
        "",
        "1. **Источник нулей в `+28` при живом зеркале маршрута — [OriginalUnitMotion.cs](../scripts/OriginalUnitMotion.cs) строки 118–119 (`StartSwing` = `93DF`):**",
        "   - Когда цель `+1C` уже исчезла из `Actors`, `world.Resolve(reference)` возвращает `null`, и строка 118 подставляет `new byte[0x40]` (с `X = 0, Y = 0`).",
        "   - Строка 119 записывает `word 0` в `+28` и `word 0` в `+2A`, т.е. **`dword +28 = 0x00000000`** — **не очищая и не забывая зеркало `actor.Route` (`Count > 0 || AtTerminator`)**!",
        "2. **Почему `#926` отсёк рабочего орды (`+3 = 4`), но оставил падение на владельце `0`:**",
        "   - В [SkirmishRoute.cs](../scripts/SkirmishRoute.cs) (строка 66) проверка `cursor / 2 / OriginalRoutePool.OwnerBytes == _record[3]` при `cursor == 0` даёт `0 / 2 / 8192 == 0`.",
        "   - Для владельца `4` (`0 != 4`) `#926` запретил освобождение блока `0`. Но для **любой записи владельца `0`**, у которой `+28` стал `0` (через `StartSwing` с пропавшей целью или обнулённую запись) при живом `Route.Count > 0 || AtTerminator`, условие `0 == 0` **проходит**!",
        "   - `SkirmishRoute.Clear()` вызывает `_pool.Release(_record)` → пишет `0xFF` в `Pool[0]` (блок 0 игрока) → активный ополченец игрока `295` с `+28 = 1, Count = 3` читает старший ниббл `0xFF >> 4 = 15` и падает в `Deltas[15]` (`IndexOutOfRangeException`) в `SkirmishRoute.Peek()`!",
        "3. **Дополнительный разрыв синхронизации зеркала:** в [SkirmishWalkWorld.cs](../scripts/SkirmishWalkWorld.cs) `ReleaseRoute` был пуст (не сбрасывал `SkirmishRoute` при `72D3 → 8120`); исправлено 23.12: без освобождения блок терялся навсегда, и у поселения кончались 128 блоков (docs/unit-motion.md). При входе в `StartSwing` (`93AD`/`93DF`) зеркало `SkirmishRoute` не уведомляется, что `+28` перестало быть курсором маршрута.",
        "",
        "## 5. Полный реестр остальных писателей `+28..+2B`",
        "",
        "### 5.1. Здания и декорации OBE (не используют пул маршрутов)",
        "",
        "| Модуль | Адрес | Инструкция | Функция | Вызывающие (`LE:1`) | Что пишется | Вызов `8120` | Перевод (`annotations.json`) |",
        "|---|---|---|---|---|---|---|---|",
    ])

    for h in obe_building_or_scenery:
        lines.append(fmt_row(h))

    lines.extend([
        "",
        "### 5.2. Другие структуры (НЕ OBE)",
        "",
        "| Модуль | Адрес | Инструкция | Функция | Структура | Что пишется | Перевод (`annotations.json`) |",
        "|---|---|---|---|---|---|---|",
    ])

    for h in non_obe:
        impl_str = f"`{h.implementation}` ({h.ann_status})" if h.implementation != "—" else f"— ({h.ann_status})"
        lines.append(
            f"| `{h.module}` | `0x{h.address:X}` | `{h.instruction}` | `{h.header_func}` | "
            f"{h.struct_kind} | {h.write_role} | {impl_str} |"
        )

    lines.extend([
        "",
        "## 6. Команды воспроизведения",
        "",
        "```sh",
        "mkdir -p /tmp/disasm && git archive origin/game-files disasm | tar -x -C /tmp",
        "python3 tools/record28_writers.py --disasm /tmp/disasm --write",
        "NORTHWIND_DISASM=/tmp/disasm python3 -m unittest tests/test_record28_writers.py -v",
        "```",
        "",
    ])

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--disasm", type=Path, default=DEFAULT_DISASM, help="Directory with NORWIND.LE1.asm and ARMY__0*.WRK.asm")
    parser.add_argument("--output", type=Path, default=DEFAULT_DOC, help="Markdown output path")
    parser.add_argument("--write", action="store_true", help="Write report to --output")
    parser.add_argument("--check", action="store_true", help="Verify --output matches byte-for-byte")
    args = parser.parse_args()

    hits = scan_all(args.disasm)
    md = render_markdown(hits)
    if args.check:
        actual = args.output.read_text(encoding="utf-8") if args.output.is_file() else ""
        if actual != md:
            print(f"OUT OF DATE: {args.output} (re-run with --write)", file=sys.stderr)
            return 1
        print(f"OK: {args.output} is up to date ({len(hits)} writers)")
        return 0
    if args.write:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(md, encoding="utf-8")
        print(f"Wrote {args.output} ({len(hits)} writers across LE:1 and ARMY__00..05.WRK)")
    else:
        print(f"Found {len(hits)} writers across LE:1 and ARMY__00..05.WRK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
