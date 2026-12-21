#!/usr/bin/env python3
"""G42: Unified campaign loader master audit merging remaining items from G15 (FS 285E binding)
and G27 (22 initial-memory areas: 15 mismatched + 7 partial) against live C# code.

Produces docs/campaign-loader.md with:
  - One master table covering every remaining G15 & G27 area (area, writer, status, next step).
  - Separate classification of areas derivable from mission / static EXE data without running
    the original game vs areas requiring host/runtime values (DPMI heap bases, host flags).
  - Mandatory "Что сделать Claude" section ordered by dependency tier.

Usage:
    python3 tools/campaign_loader_audit.py --write
    python3 tools/campaign_loader_audit.py --check
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
G15_FIXTURE = ROOT / "tests" / "fixtures" / "fs-loader-audit.json"
G27_FIXTURE = ROOT / "tests" / "fixtures" / "campaign-memory-gaps.json"
DOC_PATH = ROOT / "docs" / "campaign-loader.md"


def inspect_live_cs(root: Path = ROOT) -> dict[str, Any]:
    """Dynamically check live C# campaign loader state without storing brittle line numbers (G25)."""
    h285e = (root / "scripts" / "OriginalBlockH285E.cs").read_text(encoding="utf-8")
    scen_obj = (root / "scripts" / "OriginalScenarioObjects.cs").read_text(encoding="utf-8")
    scen_load = (root / "scripts" / "OriginalScenarioLoad.cs").read_text(encoding="utf-8")
    x86rt = (root / "scripts" / "X86Runtime.cs").read_text(encoding="utf-8")

    h285e_sets_seg4 = bool(re.search(r"s\.Seg\[4\]\s*=", h285e))
    h285e_sets_segbase4 = bool(re.search(r"s\.SegBase\[4\]\s*=", h285e))
    loader_calls_f285e = bool(re.search(r"F285E\(", scen_obj + "\n" + scen_load))
    loader_calls_f26f8 = bool(re.search(r"F26F8\(", scen_obj + "\n" + scen_load))
    loader_sets_segbase4_directly = bool(re.search(r"s\.SegBase\[4\]\s*=", scen_obj))
    has_dpmi_0007_in_x86rt = bool(re.search(r"0x0*7\b.*SegBase\[4\]|SegBase\[4\].*0x0*7\b", x86rt, re.DOTALL))

    return {
        "h285e_sets_seg4": h285e_sets_seg4,
        "h285e_sets_segbase4": h285e_sets_segbase4,
        "loader_calls_f285e": loader_calls_f285e,
        "loader_calls_f26f8": loader_calls_f26f8,
        "loader_sets_segbase4_directly": loader_sets_segbase4_directly,
        "has_dpmi_0007_segbase4_sync": has_dpmi_0007_in_x86rt,
    }


def _classify_offline_derivability(reg: dict[str, Any]) -> tuple[str, str]:
    """Return (derivable_label, offline_category) for a G27 region."""
    addr = reg["address"]
    # Runtime-dependent DPMI pointers or host flags
    if "0x064C" in addr or "0x0696" in addr or "0x069E" in addr:
        return ("нет (аллокатор DPMI `0501h`)", "runtime_host")
    if "0x1CAD" in addr or "0x908D" in addr:
        return ("да (политика хоста: `0` / `-1`)", "runtime_host")
    # Static tables already exported in data/original_ai.json or rng-sequence.json
    if any(k in addr for k in ("0x287E", "0x297E", "0x2A7E", "0x3D55", "0xED43", "0xF02E", "0xF0E6", "0xF0F8")):
        return ("да (экспорт `data/` / `tests/fixtures/`)", "offline_export")
    # Mission-derived (SCN / EPI / deterministic 2481->9E7D from RNG table)
    if any(k in addr for k in ("0x097A", "0x1C97", "0x19E8", "0x3CDA")):
        return ("да (`SCENA_XX.SCN` + детерминированный `2481`/`9E7D`)", "offline_mission")
    # Static LE:2 / LE:3 constants/zeros from NORWIND.EXE image
    return ("да (статические константы/нули образа `LE:2`/`LE:3`)", "offline_static")


def _next_step_for_region(reg: dict[str, Any]) -> str:
    addr = reg["address"]
    tier = reg["tier"]
    if tier == 1:
        if "0x018C" in addr:
            return "Записать подлинный 69-байтовый шаблон окна (`mode=0x64`, `cb=0xE65A`, виджеты `0x11150`/`0xEBD8`) в `LE:3 0x018C` вместо синтетики `mode=0x07`."
        if "0x297E" in addr:
            return "Скопировать 256 Б таблицы ГПСЧ (`OriginalRandom` / `rng-sequence.json`) в `LE:2 0x297E` до запуска `2D9E`/`9E7D`."
        if any(k in addr for k in ("0x287E", "0x2A7E", "0x3D55", "0xED43", "0xF02E", "0xF0E6", "0xF0F8")):
            return "Скопировать таблицу из уже готового `OriginalAiData` (`data/original_ai.json`) в `LE:2`/`LE:3` вместо синтетического паттерна."
        if "0x0168" in addr:
            return "Записать полные шаблоны имён файлов `LE:2 0x0168..0x02C7` (включая `save\\game_00 .sav` и `game    .epi`), цифры правят `2DF8`/`307F`."
        if "0x272D" in addr:
            return "Обнулить `LE:2 0x272D..0x279B` и выставить `0x2730=0xFF, 0x2735=0xFF`."
        if "0x4168" in addr:
            return "Обнулить `LE:3 0x4168..0x4169 = 0` (иначе `A10B` выходит сразу как на паузе)."
        if "0x908E" in addr:
            return "Задать `LE:3 0x908E = 0xFD` (штатная скорость 2 тика в `A10B`)."
        if "0x9099" in addr:
            return "Заполнить `LE:3 0x9099..0x90AB` девятнадцатью байтами `0xFF` (попадают в заголовок `.sav` в `FAB4`)."
        if "0x6BC6" in addr:
            return "Записать `\"MAP_1.FX\\0\"` в `LE:3 0x6BC6`."
        return "Загрузить статическую область образа `LE:2`/`LE:3` (нули/константы)."
    if tier == 2:
        return "Вызвать портированный `OriginalBlockG26F8.F26F8(s)` перед `F285E(s)` (выделит `[0x696]`, `[0x69E]`, `[0x64C]` через DPMI `0501h`)."
    if tier == 3:
        if "0x097A" in addr:
            return "Обнулить всю таблицу `097A..18C9` перед `2DF8` (чтобы неактивные слоты `8..15` были нулями, а `0..7` заполнил `2DF8` из `SCENA_XX.SCN`)."
        if "0x1C97" in addr:
            return "Пропустить `2D9E → 2481 → 9E7D` на реальной таблице ГПСЧ `297E` (заполнит ветер `1C97..1C9E` автоматически)."
        return "Вызвать портированный `OriginalBlockG2481.F2481` в составе `2D9E` (явно обнулит `19EB/19EC/19ED` и `3CDA..3CDD`)."
    if "0x1CAD" in addr:
        return "Задать `LE:2 0x1CAD = 0` (или `0xFFFFFFFF` при поддержке DPMI `0500h` в `36A2`)."
    return "Задать `LE:3 0x908D = 0` (headless без звуковой карты) либо `1` с подключённым `14771`/`1509A`."


def collect(root: Path = ROOT) -> dict[str, Any]:
    g15 = json.loads((root / "tests" / "fixtures" / "fs-loader-audit.json").read_text(encoding="utf-8"))
    g27 = json.loads((root / "tests" / "fixtures" / "campaign-memory-gaps.json").read_text(encoding="utf-8"))
    cs = inspect_live_cs(root)
    g15_cmp = g15["cs_port_comparison"]

    g15_rows: list[dict[str, Any]] = [
        {
            "source": "G15",
            "tier": 2,
            "area": "Дескрипторы `DPMI 0000/0007/0008` и синхронизация `Seg[4] → SegBase[4]`",
            "writer": "`LE:1 0x285E` (`INT 31h`: `0000` alloc, `0007` base=`DS:[0x69E]`, `0008` limit=`0x01C3`, `MOV FS, EBX`)",
            "status": (
                "открыто (`OriginalBlockH285E.cs` пишет `Seg[4]`, но **не** обновляет `SegBase[4]`)"
                if (cs["h285e_sets_seg4"] and not cs["h285e_sets_segbase4"])
                else "подключено"
            ),
            "derivable_without_run": "нет (линейная база `DS:[0x69E]` от аллокатора хоста)",
            "offline_category": "runtime_host",
            "next_step": "В DPMI-хосте `X86State` обработать `INT 31h` `0000`/`0007`/`0008` (таблица `sel → (base, limit)`) и синхронизировать `s.SegBase[4]` при установке `Seg[4]` / `0007h`.",
        },
        {
            "source": "G15",
            "tier": 2,
            "area": f"Статическая таблица `FS` (`0x00C..0x1C3`, {g15_cmp['orig_static_count']} записей: 105 служб `LE:1` + 2 указателя `LE:2` `0x00C`/`0x135`)",
            "writer": "`LE:1 0x285E..0x2CDA` (`OriginalBlockH285E.F285E`)",
            "status": (
                f"перенесено ({g15_cmp['exact_match_count']}/{g15_cmp['orig_static_count']} побайтно), **не вызывается** загрузчиком (`OriginalScenarioObjects` ставит `SegBase[4]=fsBase` вручную)"
                if not cs["loader_calls_f285e"]
                else "подключено"
            ),
            "derivable_without_run": "да (107 фиксированных смещений `LE:1`/`LE:2` из `OriginalBlockH285E.cs`)",
            "offline_category": "offline_static",
            "next_step": "Вызвать `OriginalBlockH285E.F285E(s)` один раз после `F26F8(s)` перед `LoadEpisode` (`3396`), проверив `EAX == 0 && !CF`.",
        },
        {
            "source": "G15",
            "tier": 3,
            "area": "Динамические слоты `FS` (7 шт.: `0x000`, `0x004`, `0x008`, `0x010`, `0x13D`, `0x142`, `0x17F`)",
            "writer": "`2480/2481` (`000/004/008/010/142`), `42BB` (`010`), `A10B` (`13D`), `9BF9` (`17F`)",
            "status": "частично (`OriginalBlockG2481.cs` пишет 5 слотов; `0x13D` ждёт `A10B`, `0x17F` ждёт `9BF9`)",
            "derivable_without_run": "частично (`000`/`004`/`010`/`142` из `SCENA_XX.SCN`; `008`=`[6AA]` пул, `13D`/`17F` тиковые)",
            "offline_category": "offline_mission",
            "next_step": "Вызывать `2D9E → 2480/2481` и `A10B` перед первым тактом `42BB`; после `FC63` повторно обновлять `FS:[0x008] = DS:[0x6AA]`.",
        },
        {
            "source": "G15",
            "tier": 4,
            "area": f"Диспетчеризация `WRK → FS:[slot] → LE:1` ({sum(1 for x in g15['observed_fs_reads_summary'] if x['kind']=='service_ptr')} реально вызванных служб в `42BB`/`96CD`) и раздельный `DS`/`LE:3` в `OriginalStateWriter`",
            "writer": "`LE:1 0x42BB` / `0x96CD` (вызов скриптов `ARMY__00..05.WRK` через `call fs:[slot]`)",
            "status": "открыто (в тестах используется мост `ScenarioCampaignWriterBridge`; вызовы WRK → FS не замкнуты на `F285E`)",
            "derivable_without_run": "нет (исполнение тиков `42BB`/`96CD` и запись `.sav`)",
            "offline_category": "runtime_host",
            "next_step": "Замкнуть косвенные вызовы `FS:[slot]` на таблицу из `F285E` (object-relative `LE:1`) и перевести `OriginalStateWriter` на раздельный `DS`/`LE:3`.",
        },
    ]

    g27_rows: list[dict[str, Any]] = []
    for reg in g27["regions"]:
        deriv_label, offline_cat = _classify_offline_derivability(reg)
        g27_rows.append({
            "source": f"G27 (T{reg['tier']})",
            "tier": reg["tier"],
            "area": f"`{reg['address']}` ({reg['length']} Б) — {reg['name']}",
            "writer": f"`{reg['primary_proc']}` ({reg['call_path']})",
            "status": f"G16: {reg['g16_match']}; код: `{reg['primary_status']}` (`{reg['primary_annotation_id']}`)",
            "derivable_without_run": deriv_label,
            "offline_category": offline_cat,
            "next_step": _next_step_for_region(reg),
            "g27_address": reg["address"],
            "g27_length": reg["length"],
            "g27_g16_match": reg["g16_match"],
        })

    all_rows = sorted(g15_rows + g27_rows, key=lambda r: (r["tier"], 0 if r["source"] == "G15" else 1))

    offline_export = [r for r in all_rows if r["offline_category"] == "offline_export"]
    offline_static = [r for r in all_rows if r["offline_category"] == "offline_static"]
    offline_mission = [r for r in all_rows if r["offline_category"] == "offline_mission"]
    runtime_host = [r for r in all_rows if r["offline_category"] == "runtime_host"]

    return {
        "summary": {
            "total_items": len(all_rows),
            "g15_items": len(g15_rows),
            "g27_items": len(g27_rows),
            "g27_non_matching": g27["summary"]["non_matching_count"],
            "g27_partial": g27["summary"]["partial_count"],
            "offline_derivable_total": len(offline_export) + len(offline_static) + len(offline_mission),
            "offline_export_count": len(offline_export),
            "offline_static_count": len(offline_static),
            "offline_mission_count": len(offline_mission),
            "runtime_host_count": len(runtime_host),
        },
        "live_cs": cs,
        "all_rows": all_rows,
        "offline_export": offline_export,
        "offline_static": offline_static,
        "offline_mission": offline_mission,
        "runtime_host": runtime_host,
    }


def render_markdown(data: dict[str, Any]) -> str:
    s = data["summary"]
    cs = data["live_cs"]
    lines: list[str] = [
        "# G42. Загрузчик кампании: сводный остаток G15 и G27",
        "",
        "Документ сгенерирован автоматически инструментом [`tools/campaign_loader_audit.py`](../tools/campaign_loader_audit.py) "
        "из проверенных фикстур G15 ([`tests/fixtures/fs-loader-audit.json`](../tests/fixtures/fs-loader-audit.json), [fs-loader-audit.md](fs-loader-audit.md)), "
        "G27 ([`tests/fixtures/campaign-memory-gaps.json`](../tests/fixtures/campaign-memory-gaps.json), [campaign-memory-gaps.md](campaign-memory-gaps.md)) "
        "и живой проверки C#-кода (`OriginalBlockH285E.cs`, `OriginalBlockG26F8.cs`, `OriginalScenarioLoad.cs`, `OriginalScenarioObjects.cs`, `X86Runtime.cs`). "
        "Тест свежести: [`tests/test_campaign_loader_audit.py`](../tests/test_campaign_loader_audit.py).",
        "",
        "## 1. Сводка",
        "",
        f"- Всего сведено **{s['total_items']}** пунктов остатка: **{s['g15_items']}** механизма привязки FS (`285E` / DPMI / динамические слоты / WRK→FS из G15) + **{s['g27_items']}** областей начальной памяти из G27 (**{s['g27_non_matching']}** несовпадающих и **{s['g27_partial']}** частичных).",
        f"- **Можно получить без запуска оригинала (из файлов миссии и статических данных/экспортов): {s['offline_derivable_total']} из {s['total_items']}** "
        f"(готовые экспорты `data/`/`fixtures/`: **{s['offline_export_count']}**, статические константы/нули `LE:2`/`LE:3` и таблица `285E`: **{s['offline_static_count']}**, из `SCENA_XX.SCN` + детерминированный `2481`/`9E7D`: **{s['offline_mission_count']}**).",
        f"- **Требуют рантайма / аллокатора хоста: {s['runtime_host_count']}** (DPMI-аллокация буферов `[0x64C]/[0x696]/[0x69E]` + `SegBase[4]`, флаги хоста `908D`/`1CAD`, живой тик `42BB`/`96CD` и DPMI-база армий `[0x6A2]` из [G41](template-6a-snapshot-plan.md)).",
        f"- Живое состояние C#: `F285E` обновляет `Seg[4]={cs['h285e_sets_seg4']}`, `SegBase[4]={cs['h285e_sets_segbase4']}`; загрузчик вызывает `F26F8={cs['loader_calls_f26f8']}`, `F285E={cs['loader_calls_f285e']}`; `OriginalScenarioObjects` выставляет `SegBase[4]` напрямую: `{cs['loader_sets_segbase4_directly']}`.",
        "",
        "## 2. Единая сводная таблица остатка G15 + G27 (по порядку зависимостей Tier 1 → Tier 4)",
        "",
        "| # | Источник | Область / механизм | Кто пишет в оригинале | Статус сейчас | Без запуска? | Следующий шаг |",
        "|---:|---|---|---|---|---|---|",
    ]
    for idx, r in enumerate(data["all_rows"], 1):
        lines.append(
            f"| {idx} | {r['source']} | {r['area']} | {r['writer']} | {r['status']} | {r['derivable_without_run']} | {r['next_step']} |"
        )

    lines += [
        "",
        "## 3. Области, получаемые из данных миссии и образа EXE без запуска игры",
        "",
        "### 3.1. Из уже существующих экспортов репозитория (`data/original_ai.json`, `tests/fixtures/rng-sequence.json`) — " + str(s["offline_export_count"]) + " областей",
        "",
    ]
    for r in data["offline_export"]:
        lines.append(f"- {r['area']} — {r['next_step']}")

    lines += [
        "",
        "### 3.2. Статические константы/нули образа `LE:2`/`LE:3` и таблица `285E` — " + str(s["offline_static_count"]) + " областей",
        "",
    ]
    for r in data["offline_static"]:
        lines.append(f"- {r['area']} — {r['next_step']}")

    lines += [
        "",
        "### 3.3. Выводятся из файлов миссии (`GAME.EPI`, `SCENA_XX.SCN`, `ARMY__0x.*`) + детерминированного `2481`/`9E7D` — " + str(s["offline_mission_count"]) + " областей",
        "",
    ]
    for r in data["offline_mission"]:
        lines.append(f"- {r['area']} — {r['next_step']}")

    lines += [
        "",
        "### 3.4. Не выводятся из файлов миссии (зависят от хоста / аллокатора DPMI / тика) — " + str(s["runtime_host_count"]) + " пунктов",
        "",
    ]
    for r in data["runtime_host"]:
        lines.append(f"- {r['area']} — {r['derivable_without_run']}. {r['next_step']}")
    lines.append("- Примечание (G41): линейные адреса таблиц шаблонов `DS:[0x6CE..0x826]` зависят от одной базы DPMI `B = DS:[0x6A2]` и флага `[0x9090]`; относительные смещения от `B` доказаны без запуска, абсолютная `B` снимается разовым `reference_run.py peek 0x6a2 4` ([template-6a-snapshot-plan.md](template-6a-snapshot-plan.md)).")

    lines += [
        "",
        "## Что сделать Claude",
        "",
        "Подключать в 4 последовательных срезах (все 12 процедур `LE:1` уже `ported`; ни одного нового перевода x86 не требуется):",
        "",
        "1. **Tier 1 — статическая база `LE:2`/`LE:3` ([`scripts/OriginalScenarioLoad.cs`](../scripts/OriginalScenarioLoad.cs) или хелпер `OriginalCampaignMemory.SeedReal`):** заменить синтетические паттерны `(i*37+11)`/`(i*13+seed*31)` на обнуление `LE:2`/`LE:3`, загрузку 7 таблиц из `OriginalAiData` (`data/original_ai.json`), 256 Б ГПСЧ в `LE:2 0x297E`, 69-байтового шаблона `LE:3 0x018C` (`mode=0x64`), констант `2730/2735=0xFF`, `9099..90AB=0xFF`, `908E=0xFD`, `4168..4169=0`, `6BC6=\"MAP_1.FX\\0\"` и полных шаблонов имён `0168..02C7`.",
        "2. **Tier 2 — `26F8` + `285E` и DPMI `0000`/`0007`/`0008` ([`scripts/X86Runtime.cs`](../scripts/X86Runtime.cs), [`scripts/OriginalScenarioObjects.cs`](../scripts/OriginalScenarioObjects.cs)):** поддержать `INT 31h` `0000`/`0007`/`0008` с обновлением `X86State.SegBase[4]` по таблице селекторов (убрав ручное `s.SegBase[4]=fsBase`), вызывать `OriginalBlockG26F8.F26F8(s)` → `OriginalBlockH285E.F285E(s)` перед `OriginalScenarioLoad.LoadEpisode`.",
        "3. **Tier 3 — полная загрузка миссии (`3396 → 2D9E → 2480/2481 → 9E7D`):** запускать `OriginalScenarioLoad.LoadEpisode` и `Load` поверх реальной памяти (автоматически заполняют `097A..18C9`, `1C97..1C9E`, `19EB/19EC`, `3CDA` и 5 динамических слотов `FS:[000/004/008/010/142]`); перед первым тиком `42BB` прогнать `A10B` (`FS:[0x13D]`).",
        "4. **Tier 4 — флаги хоста и WRK→FS:** выставить `908D = 0` (headless) и `1CAD = 0`, перевести `OriginalStateWriter` на раздельный `DS`/`LE:3` и замкнуть вызовы `WRK → FS:[slot]` на таблицу из `F285E`.",
        "5. **Чем проверить:**",
        "   - Python-аудит G42 + G15 + G27: `python3 tools/campaign_loader_audit.py --check && python3 -m unittest tests/test_campaign_loader_audit.py tests/test_fs_loader_audit.py tests/test_campaign_memory_gaps.py`.",
        "   - C#-проверка: `dotnet run --project tests/Northwind.Tests.csproj -- complete-save`, `dotnet run --project tests/Northwind.Tests.csproj -- original-campaign`, `dotnet run --project tests/Northwind.Tests.csproj -- simulation`.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    data = collect(ROOT)
    md = render_markdown(data)

    if args.write:
        args.doc.parent.mkdir(parents=True, exist_ok=True)
        args.doc.write_text(md, encoding="utf-8")
        print(
            f"Wrote {args.doc.relative_to(ROOT)} "
            f"({data['summary']['total_items']} items: {data['summary']['g15_items']} G15 + {data['summary']['g27_items']} G27; "
            f"{data['summary']['offline_derivable_total']} offline-derivable)."
        )
        return 0
    if args.check:
        actual = args.doc.read_text(encoding="utf-8") if args.doc.is_file() else ""
        if actual != md:
            print(f"OUT OF DATE: {args.doc}", file=sys.stderr)
            return 1
        print(f"OK: {args.doc.relative_to(ROOT)} is up to date ({data['summary']['total_items']} items).")
        return 0

    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
