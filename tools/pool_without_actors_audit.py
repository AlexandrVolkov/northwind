#!/usr/bin/env python3
"""G102: Audit all 12 maps / slots 0..8 for pool records without a SkirmishActor in port."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import scenario_load_audit as sla  # noqa: E402

DOC_PATH = ROOT / "docs" / "pool-without-actors.md"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "pool-without-actors.json"

# Exact templates that create a non-actor record (no SkirmishActor in Actors list).
NON_ACTOR_BUCKETS = {
    ("ARMY__00.DAT", 23): ("_camps", "Лагерь орды (SkirmishHorde.cs:43)"),
    ("ARMY__00.DAT", 24): ("_rockfalls", "Выход карты 10 (SkirmishRockfall.cs)"),
    ("ARMY__03.DAT", 2): ("_rockfalls", "Триггер камнепада (SkirmishRockfall.cs:27)"),
    ("ARMY__03.DAT", 12): ("_pits", "Яма-ловушка (SkirmishPits.cs:26)"),
    ("ARMY__03.DAT", 28): ("_ravenGenerators", "Генератор воронов (SkirmishBirds.cs)"),
    ("ARMY__03.DAT", 31): ("_pits", "Мульти-яма (SkirmishPits.cs:26)"),
    ("ARMY__03.DAT", 34): ("_rockfalls", "Квестовый камнепад (SkirmishRockfall.cs)"),
    ("ARMY__03.DAT", 36): ("_rockfalls", "Триггер/западня (SkirmishRockfall.cs)"),
    ("ARMY__05.DAT", 1): ("_generators", "Генератор птиц (SkirmishBirds.cs)"),
}

TEMPLATES_PATH = ROOT / "assets" / "imported" / "templates.json"

# Every instruction `add reg, [reg + 10h]` (the step along a chain of a participant) of LE:1, and what keeps the records without an actor out of the walk.
#   mask:  the walk takes DAT[40] & mask == value                     hp:    the walk takes +19 > DAT[46]
#   any:   the walk takes DAT[40] & mask != 0                         none:  the walk skips DAT[40] & mask != 0
#   zero:  the walk adds the named bytes of the template, all zero    group: the walk takes one +1B of a group; only 5A60.. and the AI set it, by their own masks
#   type:  the walk looks for the army and type the caller names      all:   the walk takes every record; how the port answers is in the note
CHAIN_WALKS = {
    0x26AA: ("zero", (0x78, 0x88), "перепись населения и припасов"),
    0x4394: ("all", None, "`42BB`, проход объектов: в порте записи без актёра идут через таблицу `_scripts`"),
    0x5A60: ("group", None, "панель группы"), 0x5F80: ("group", None, "жизнь группы"), 0x602C: ("group", None, "опыт группы"), 0x6123: ("group", None, "снятие типа с группы"),
    0xA7EC: ("all", None, "`A758`, место для новой записи: порт держит место каждой записи (`PoolOrder`)"),
    0xB26C: ("any0", (0x60,), "ближайшее здание"), 0xB308: ("mask", (0xF08, 0x508), "ближайшая мастерская"),
    0xB38C: ("byte", (0x4E, 0xFF), "`B319`, передача построек по близости"),
    0xB60C: ("group", None, "свободный номер группы"), 0xB721: ("group", None, "следующий в группе"),
    0xB7B1: ("group", None, "приказ группе"), 0xB849: ("group", None, "приказ группе"), 0xB89A: ("group", None, "приказ группе"), 0xB8E6: ("group", None, "приказ группе"),
    0xB93A: ("group", None, "приказ группе"), 0xB96F: ("group", None, "приказ группе"), 0xB9D0: ("group", None, "границы группы"), 0xBA26: ("group", None, "состав группы"),
    0xBA51: ("group", None, "первый в группе"), 0xBAD7: ("group", None, "ближайший в группе"),
    0xC4C3: ("masks", ((0xF00, 0x200), (0xF08, 0x508), (0xF08, 0x208)), "`C439`, ближайшее здание для рабочего"),
    0xC602: ("all", None, "запись участника в файл: порт пишет свои сохранения"), 0xC678: ("all", None, "то же, снятие метки"),
    0xD25A: ("all", None, "`D1BA`, место для копии (как `A758`)"),
    0xD51B: ("mask", (0x68, 0x8), "`D453`, перепись участника"),
    0xF23C: ("none", (0xC8024,), "`F1F8`, сдача: передача объектов"),
    0x10256: ("group", None, "ближайший в отряде"), 0x10BAA: ("mask", (0xF00, 0xF00), "предводитель"),
    0x1107C: ("mask", (0x28, 0x8), "перепись для карты кампании; первая ветка требует `DAT[76] <> 0`, у этих записей 0"), 0x11872: ("any0", (0x8,), "выбор случайного юнита"),
    0x11B41: ("type", None, "Руфин: свои заговорённые"), 0x11C12: ("type", None, "Руфин: n-й объект типа"),
    0x11FAD: ("any0", (0x8,), "юниты участника"), 0x12007: ("any0", (0x8,), "юниты участника"),
    0x1D2E5: ("any0", (0x80000,), "список рисования: рисуются только ямы, у порта они рисуются своим списком `_pits`"),
    0x1EA34: ("masks", ((0x808, 0x800), (0x28, 0x8), (0xF08, 0x408), (0xF08, 0x208), (0xF08, 0xB08), (0xF08, 0xC08)), "`1E87A`, перепись ИИ"),
    0x1ECEA: ("masks", ((0xF08, 0x508), (0x200000, 0x200000), (0xF08, 0xF00), (0x38, 0x0), (0xF08, 0x808)), "`1ECA0`, первый живой по маске"),
    0x1EF0B: ("group", None, "цели отряда ИИ"), 0x201E9: ("group", None, "роспуск отряда ИИ"), 0x20225: ("group", None, "слияние отрядов ИИ"), 0x20350: ("group", None, "часть отряда ИИ"),
    0x203F8: ("masks", ((0x808, 0x800), (0xF08, 0x300), (0x68, 0x8), (0xA08, 0x800), (0x8, 0x0)), "`2035C`, набор в отряд ИИ"),
    0x206A9: ("group", None, "перепись отряда ИИ"), 0x20724: ("group", None, "отставшие отряда"), 0x20766: ("group", None, "приказ отряда"), 0x207A4: ("group", None, "раненый отряда"),
    0x20873: ("group", None, "сбор отряда"), 0x2094E: ("masks", ((0x808, 0x800),), "`208AA`: прямых вызовов в `LE:1` нет"),
    0x20B13: ("any0", (0x20,), "защита построек ИИ"), 0x20CBA: ("any0", (0x8,), "сбор юнитов ИИ в области"), 0x20D4B: ("any0", (0x8,), "все боевые в атаку"),
    0x20DC2: ("any0", (0x8,), "праздные юниты ИИ"), 0x21545: ("any0", (0x20,), "цель набега"), 0x215E1: ("mask", (0xF01, 0x401), "цель набега: шахта"),
    0x2189A: ("any0", (0x20,), "угроза постройке"), 0x21AFB: ("any0", (0x20,), "место стройки"),
    0x21E88: ("masks", ((0x808, 0x800), (0xF08, 0x300), (0x68, 0x8), (0xA08, 0x800), (0x8, 0x0)), "`21DD4`, ближайший для отряда"),
    0x22060: ("mask", (0xF08, 0x408), "ремонт"), 0x2214D: ("mask", (0xF08, 0x208), "охрана производства"),
    0x224AA: ("masks", ((0x808, 0x800), (0xF08, 0x300), (0x68, 0x8)), "набор рабочих"), 0x2276D: ("mask", (0x28, 0x8), "постройки ИИ"), 0x227BB: ("mask", (0x4800C, 0x8), "постройки ИИ"),
    0x22F3D: ("type", None, "ИИ: здание нужного типа"), 0x2316B: ("mask", (0x68, 0x8), "границы построек"),
    0x23BFA: ("heal", None, "ИИ лечит постройки на 1"),
}
WRK_WALKS = {
    "ARMY__03.WRK": (0x2A31, "генератор воронов считает воронов (8) и генераторы (28): порт считает `_ravenGenerators`"),
    "ARMY__05.WRK": (0xB0, "генератор птиц считает птиц (0) и генераторы (1): порт считает `_generators`"),
}


def loose_templates() -> dict[tuple[str, int], bytes]:
    armies = json.loads(TEMPLATES_PATH.read_text(encoding="utf-8"))["armies"]
    return {k: bytes.fromhex(armies[k[0]]["templates"][k[1]]["raw_record_hex"]) for k in NON_ACTOR_BUCKETS}


def loose_records() -> list[tuple[tuple[str, int], bytes]]:
    """The records of the scenarios without an actor."""
    out = []
    for _, rel_path in sla.discover_maps():
        for slot in json.loads((ROOT / rel_path).read_text(encoding="utf-8"))["slots"]:
            out += [((o["template_file"], o["template_index"]), bytes.fromhex(o["raw_record_hex"])) for o in slot["objects"] if not has_skirmish_actor(o)]
    return out


def passes(kind: str, arg, record: bytes) -> bool | None:
    """Can a record of the template get through the walk? None: the template alone does not tell (group, type, heal, all)."""
    flags = int.from_bytes(record[0x40:0x44], "little")
    if kind == "mask":
        return flags & arg[0] == arg[1]
    if kind == "masks":
        return any(flags & m == v for m, v in arg)
    if kind in ("none", "any0"):
        return flags & arg[0] == 0
    if kind == "zero":
        return any(int.from_bytes(record[o:o + 4], "little") for o in arg)
    if kind == "byte":
        return record[arg[0]] != arg[1]
    return None


def leaks() -> list[tuple[int, tuple[str, int]]]:
    """The walks a record without an actor gets through."""
    return [(site, key) for site, (kind, arg, _) in CHAIN_WALKS.items() for key, record in loose_templates().items() if passes(kind, arg, record)]


def walk_condition(kind: str, arg) -> str:
    if kind == "mask":
        return f"`DAT[40] & {arg[0]:X}h = {arg[1]:X}h`"
    if kind == "masks":
        return "`DAT[40]`: " + ", ".join(f"`& {m:X}h = {v:X}h`" for m, v in arg)
    if kind in ("none", "any0"):
        return f"`DAT[40] & {arg[0]:X}h = 0`"
    if kind == "zero":
        return "складывает " + ", ".join(f"`DAT[{o:X}]`" for o in arg) + " (нули)"
    if kind == "byte":
        return f"`DAT[{arg[0]:X}] <> {arg[1]:X}h`"
    return {"group": "номер группы `+1B`", "type": "армия и тип", "all": "все записи", "heal": "`+19 > DAT[46]` и `+19 <> DAT[45]`"}[kind]


def has_skirmish_actor(obj: dict) -> bool:
    key = (obj["template_file"], obj["template_index"])
    return key not in NON_ACTOR_BUCKETS


def audit_maps() -> dict:
    maps = []
    totals = Counter()
    by_template: dict[tuple[str, int], int] = Counter()
    for map_num, rel_path in sla.discover_maps():
        p = Path(rel_path) if Path(rel_path).is_absolute() else (ROOT / rel_path)
        rel_str = str(p.relative_to(ROOT))
        data = json.loads(p.read_text(encoding="utf-8"))
        slots_out = {}
        map_total = 0
        map_without = 0
        for slot in data["slots"]:
            si = slot["slot_index"]
            if si > 8:
                continue
            for obj in slot["objects"]:
                map_total += 1
                if not has_skirmish_actor(obj):
                    key = (obj["template_file"], obj["template_index"])
                    map_without += 1
                    by_template[key] += 1
                    slots_out.setdefault(str(si), Counter())
                    slots_out[str(si)][f"{key[0]}:{key[1]}"] += 1
        totals["objects"] += map_total
        totals["without_actor"] += map_without
        maps.append({
            "map": map_num,
            "path": rel_str,
            "total_objects": map_total,
            "without_actor": map_without,
            "slots": {k: dict(sorted(v.items())) for k, v in sorted(slots_out.items(), key=lambda x: int(x[0]))},
        })
    return {
        "source": "assets/imported/**/scenario.json + Skirmish*.cs Actors.Add rules",
        "total_maps": len(maps),
        "total_objects": totals["objects"],
        "total_without_actor": totals["without_actor"],
        "by_template": {
            f"{k[0]}:{k[1]}": {
                "count": cnt,
                "collection": NON_ACTOR_BUCKETS[k][0],
                "reason": NON_ACTOR_BUCKETS[k][1],
            }
            for k, cnt in sorted(by_template.items())
        },
        "maps": maps,
    }


def render_doc(data: dict) -> str:
    lines = [
        "# Записи цепочек пула без `SkirmishActor` (G102)",
        "",
        f"Инструмент: [`tools/pool_without_actors_audit.py`](../tools/pool_without_actors_audit.py) → [`tests/fixtures/pool-without-actors.json`](../tests/fixtures/pool-without-actors.json).",
        "",
        f"- Проверено карт: **{data['total_maps']}** (участники `0..8`).",
        f"- Всего объектов в сценариях: **{data['total_objects']}**.",
        f"- Записей пула без `SkirmishActor`: **{data['total_without_actor']}** ({len(data['by_template'])} шаблонов).",
        "",
        "> Примечание: пленники `ARMY__01:20, 21` ([`SkirmishCaptives.cs:32`](../scripts/SkirmishCaptives.cs)) и предметы на земле `ARMY__00:15, 28, 29` ([`SkirmishGroundItems.cs:58`](../scripts/SkirmishGroundItems.cs)) **имеют** `SkirmishActor` и поэтому в этот список не входят.",
        "",
        "## 1. Сводка по шаблонам без `SkirmishActor`",
        "",
        "| Шаблон | Кол-во | Коллекция порта | Где создаётся |",
        "| --- | ---: | --- | --- |",
    ]
    for tpl, info in data["by_template"].items():
        lines.append(f"| `{tpl}` | {info['count']} | `{info['collection']}` | {info['reason']} |")
    lines.extend([
        "",
        "## 2. Таблица по картам (участники `0..8`)",
        "",
        "| Карта | Объектов | Без `SkirmishActor` | По слотам (`слот: шаблон×кол-во`) |",
        "| --- | ---: | ---: | --- |",
    ])
    for m in data["maps"]:
        parts = []
        for si, counts in m["slots"].items():
            inner = ", ".join(f"`{t}`×{c}" for t, c in counts.items())
            parts.append(f"p{si}: {inner}")
        detail = "; ".join(parts) if parts else "—"
        lines.append(f"| `{m['map']:02d}` | {m['total_objects']} | **{m['without_actor']}** | {detail} |")
    lines.extend([
        "",
        "## 3. Обходы цепочек в оригинале",
        "",
        f"Все {len(CHAIN_WALKS)} мест `LE:1`, где код шагает по цепочке (`add reg, [reg+10h]`), и условие, по которому обход берёт запись. "
        "Условия с `DAT` тест проверяет по байтам шаблонов, `+1B` и `+19` — по записям сценариев.",
        "",
        "| Шаг | Что делает | Берёт запись, если | Записи без актёра |",
        "| --- | --- | --- | --- |",
    ])
    loose = loose_templates()
    for site, (kind, arg, note) in CHAIN_WALKS.items():
        through = [f"`{k[0]}:{k[1]}`" for k, record in loose.items() if passes(kind, arg, record)]
        verdict = "см. слева" if kind == "all" else "вызывающий их не ищет" if kind == "type" else "`+1B` = 0" if kind == "group" else "`+19` ям = `DAT[45]`" if kind == "heal" else ", ".join(through) or "не проходят"
        lines.append(f"| `{site:X}` | {note} | {walk_condition(kind, arg)} | {verdict} |")
    for wrk, (site, note) in WRK_WALKS.items():
        lines.append(f"| `{wrk}` `{site:X}` | {note} | тип `+0E` | см. слева |")
    lines.extend([
        "",
        "## Итог (25.12)",
        "",
        "- Сдача (`F1F8`), перепись (`D453`), `B319` и `C439` эти записи пропускают сами: класс `DAT[41] & 0Fh` у всех 0, флаги `C807Ch` или `807Eh`, `DAT[4E] = FFh`.",
        "  `Surrender` порта по `Actors` передаёт то же, что оригинал. Риска, о котором предупреждала первая версия отчёта, нет.",
        "- Записи без актёра видят только проход объектов, поиск места в пуле, рисование ям и запись файла. Для всех четырёх у порта свои списки.",
        "- Не проверено: вызывают ли обходы группы с номером 0 (тогда подошли бы и эти записи) и лечит ли `23BFA` яму с неполной жизнью (в сценариях у всех ям она полная).",
        "- Тест [`tests/test_pool_without_actors.py`](../tests/test_pool_without_actors.py) сверяет перечень мест с распечаткой `LE:1`, а условия — с байтами шаблонов.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = audit_maps()
    if args.write:
        FIXTURE_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_doc(data), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} and {DOC_PATH} ({data['total_without_actor']} without actor)")
        return 0
    if args.check:
        saved = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        if saved != data:
            print("ERROR: pool-without-actors.json differs from live scenarios", file=sys.stderr)
            return 1
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(data):
            print("ERROR: docs/pool-without-actors.md out of date", file=sys.stderr)
            return 1
        print(f"OK: pool-without-actors ({data['total_without_actor']} records)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
