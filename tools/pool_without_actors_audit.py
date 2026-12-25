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

# Known pool-walk functions in original LE:1 that scan ALL records in a slot's chain.
CHAIN_CONSUMERS = [
    ("`F1F8` (сдача / передача объектов)", "Передаёт объекты владельца, кроме `0xC8024`/класс `0xF`/разрушенных. В порте (`SkirmishMessages.Surrender`) ходит только по `Actors` — записи без актёра остаются у прежнего владельца."),
    ("`D453` (перепись ИИ)", "Считает нагрузку `+28`, поддержку ферм `+2C` и границы территории `+C9..+CC`. Не-актёры (`_pits`, `_generators`, `_rockfalls`, `_camps`) не являются зданиями с поддержкой ферм; `_camps` учитываются в `_campRecords`."),
    ("`9A8E` (поиск/обход цепочки)", "Видит записи пула без актёра; порт ищет по `Actors`."),
    ("`B319` (подсчёт юнитов/строений)", "Считает записи цепочки; не-актёры (`_camps` и невидимые триггеры) пропускаются портом."),
    ("`C439` (поиск ближайшего здания)", "Фильтрует по `DAT[40]` — невидимые генераторы и ямы отсеиваются флагами, лагерь орды `ARMY__00:23` живёт отдельно в `_campRecords`."),
    ("`42BB` (обход пула)", "В порте записи без актёра (`_camps`, `_pits`, `_rockfalls`, `_generators`, `_ravenGenerators`) идут через таблицу `_scripts` (`#997`)."),
]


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
        "## 3. Функции оригинала, которые ходят по цепочкам",
        "",
        "| Функция | Влияние пропуска для игрока |",
        "| --- | --- |",
    ])
    for fn, note in CHAIN_CONSUMERS:
        lines.append(f"| {fn} | {note} |")
    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "1. Главный риск — [`SkirmishMessages.Surrender`](../scripts/SkirmishMessages.cs) (`F1F8`): если когда-либо сдастся владелец лагеря `ARMY__00:23`, ям `ARMY__03:12,31` или генераторов, записи без `SkirmishActor` останутся у прежнего владельца (об этом уже прямо сказано в комментарии `SkirmishMessages.cs:127`).",
        "2. Тест [`tests/test_pool_without_actors.py`](../tests/test_pool_without_actors.py) фиксирует точный набор из " + str(data["total_without_actor"]) + " записей и упадёт при появлении новых таких записей.",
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
