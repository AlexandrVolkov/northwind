#!/usr/bin/env python3
"""G49: Generate a dynamic adapter replacement plan from adapter_registry.py + annotations.json.

Covers all entries from docs/adapter-registry.md (including all 7 G44 pseudo-handlers in
SkirmishActionWorld.cs) and derives for each:
- Original LE:1/WRK address
- Whether original code is ported (live status from data/reverse_engineering/annotations.json)
- Whether verification fixture/test exists (live check on evidence paths)
- What blocks replacement
- One concrete next step

Supports --write and --check.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import adapter_registry as ar  # noqa: E402

PLAN_PATH = REPO / "docs/adapter-replacement-plan.md"
ANNOTATIONS_PATH = REPO / "data/reverse_engineering/annotations.json"

HEX_ADDR_RE = re.compile(r"\b(?:0x)?([0-9A-Fa-f]{4,5})h?\b")

# Subsystem-level replacement guidance when an adapter comment doesn't carry a direct LE:1 address
FILE_DEFAULTS: dict[str, dict[str, str]] = {
    "scripts/SkirmishFlow.cs": {
        "addr": "исключение пользователя (`docs/flow.md`)",
        "blocker": "улучшенный ИИ / flow-режим по просьбе пользователя",
        "step": "оставить за флагом `FlowAdapters`/`ImprovedAi`; при выключенном флаге работает оригинал",
    },
    "scripts/SkirmishEffects.cs": {
        "addr": "`LE:1 9727`/`96CD` (`FS:19`)",
        "blocker": "часть скриптов пула ещё вне `Pure` (см. G43/G48)",
        "step": "подключить пакеты A–C из `docs/missing-pool-effects.md` (G48)",
    },
    "scripts/SkirmishAi.cs": {
        "addr": "`LE:1 1E7EA`/`1F464`/`20232`",
        "blocker": "мосты к `SkirmishActor`, пулу объектов и группам игрока `[1C87]`/`[1C89]`",
        "step": "подключить реальные базы `DAT` (G41/G42) и отряды игрока (G39)",
    },
    "scripts/SkirmishProduction.cs": {
        "addr": "`LE:1 62EF`/`AC63`/`123D3`",
        "blocker": "мост создания/выхода юнитов и таблиц очередей зданий",
        "step": "обернуть `ProduceByScript` в `OriginalUnitScript.Run` (G40 п. 7)",
    },
    "scripts/SkirmishEconomy.cs": {
        "addr": "`LE:1 C8E0`/`D5B1`/`84AA`",
        "blocker": "ветка разрушения ворот `E53..E62` и `BuildIndex(14)` (G40)",
        "step": "инициализировать ворота через `OriginalBuildingScripts.Run(ah=0, k=15)` и тикать `Collapsing`",
    },
    "scripts/SkirmishBuildingScripts.cs": {
        "addr": "`ARMY__01/02.WRK` (`C8E0`)",
        "blocker": "в `ConstructionScriptKind` закрыт `k=28` (тюрьма), нет `case 0x45` (G40)",
        "step": "открыть `k=28` и добавить `case 0x45` в `ScriptWorld.Service`",
    },
    "scripts/SkirmishBirds.cs": {
        "addr": "`ARMY__03.WRK 06BA` / `ARMY__05.WRK 0000`",
        "blocker": "ворон `ARMY__03:8` идёт мимо `OriginalObjectScripts.Raven` (G40)",
        "step": "вызвать `OriginalObjectScripts.Raven(world, record, 0/1)` в `AddBird`/`OriginalBrainUpdate`",
    },
    "scripts/SkirmishCampaign.cs": {
        "addr": "`LE:1 2D9E`/`3396`/`FC63`",
        "blocker": "неподключённый `F26F8→F285E` и реальная база `LE:2`/`LE:3` (G42)",
        "step": "перевести на `OriginalCampaignMemory` и DPMI `0000`/`0007`/`0008` (Tier 1–2 `docs/campaign-loader.md`)",
    },
    "scripts/SkirmishContainers.cs": {
        "addr": "`LE:1 902F`/`12406`/`11EE6..122D6`",
        "blocker": "эффекты камней/посохов/свитков `11F5B..122D6` не подключены",
        "step": "подключить `Fx1105`/`OriginalArmy00Effects` (`0x1A/0x1E..0x20`, G48 пакет A)",
    },
    "scripts/SkirmishFauna.cs": {
        "addr": "`ARMY__05.WRK 00EA`/`01A8`/`02A2`",
        "blocker": "останки `ARMY__05:0x00` (`0313`) вне пула эффектов",
        "step": "поднять предел `SkirmishEffects.Kind` до 5 (G48 пакет C)",
    },
    "scripts/SkirmishHorde.cs": {
        "addr": "`ARMY__00.WRK 0000` / `LE:1 11943`",
        "blocker": "прямой вызов `OriginalCamp.Step` в обход `OriginalObjectScripts.Camp` (G40)",
        "step": "обернуть `TickCamps` через `CampScriptWorld` → `OriginalObjectScripts.Camp(w, camp, 1)`",
    },
    "scripts/SkirmishScenery.cs": {
        "addr": "`ARMY__01.WRK 0907`/`0F64`",
        "blocker": "шаблоны `ARMY__01:20` (закованный) и `21` (тюрьма) не в `SceneryTemplates`",
        "step": "добавить `(ARMY__01.DAT, 20/21)` в `SceneryTemplates` (G40 п. 5–6)",
    },
    "scripts/SkirmishMain.cs": {
        "addr": "`LE:1 4560`/`4B12`/`52A6`/`1D3A4`",
        "blocker": "интерфейсный мост Godot, группы игрока (G39), курсор (C106), примитивы `DrawBody` (G37)",
        "step": "подключить `SelectBox`/`SelectSingle` (G39), анимацию курсора 35–44/45–54 (C106) и убрать сдвиги примитивов (G37)",
    },
    "scripts/SkirmishMining.cs": {
        "addr": "`LE:1 86B6`/`123D3` (`ARMY__01 C1C`)",
        "blocker": "`WorkerVariant`/`MineExtract` ограничены `ARMY__02` (C108/G38)",
        "step": "параметризовать `WorkerVariant`/`MineExtract` для `ARMY__01` (`15/16/17`, C108)",
    },
    "scripts/SkirmishWalkWorld.cs": {
        "addr": "`LE:1 70B0`/`7C63`/`7FA7`",
        "blocker": "адаптер синхронизации маршрута `SkirmishRoute`",
        "step": "убрать планировщик порта `Skirmish.Plan`: маршрут создаёт только 7FA7 (`GiveBackEarlyRoute` уйдёт вместе с ним)",
    },
    "scripts/SkirmishRoute.cs": {
        "addr": "`LE:1 7310`/`7FA7`/`8071`",
        "blocker": "общий пул блоков маршрута ещё частично зеркалится",
        "step": "сверить владельца `+28` на сценариях перестроения (G9/G17)",
    },
    "scripts/SkirmishRockfall.cs": {
        "addr": "`ARMY__03.WRK 0189`/`ARMY__00.WRK 1012`",
        "blocker": "мост `RockfallWorld` над актёрами и общим пулом `Stones`",
        "step": "перевести `Fx1012` в `SkirmishEffects` после унификации пула",
    },
    "scripts/SkirmishRufin.cs": {
        "addr": "`ARMY__03.WRK 08EC`/`2E4C`/`30D1`",
        "blocker": "маг/вспышки `MageFlashes` живут отдельно от `SkirmishEffects`",
        "step": "сохранять направление `AL` в мосте `AE3A` (C107) и перенести `2E4C`/`30D1` в пул",
    },
    "scripts/SkirmishRevisit.cs": {
        "addr": "`LE:1 3282`/`FAB4`/`3353`/`FC63`/`10E19`",
        "blocker": "покинутая карта хранится как объект схватки и журнал, а не образ `(место, 0x11)`; 1E740(игрок, 1) не выполняется",
        "step": "подключить ИИ поселения игрока на догоняющих шагах (C125), образ 0x11 — вместе с побайтовыми сохранениями",
    },
    "scripts/SkirmishRival.cs": {
        "addr": "`LE:1` слот соперника",
        "blocker": "наблюдательный адаптер `CreateRival`/`RivalShiftX`",
        "step": "сохранить как диагностический флаг схватки до подключения полного загрузчика кампании",
    },
    "scripts/SkirmishStepShadow.cs": {
        "addr": "`LE:1 7FA7`",
        "blocker": "теневая диагностическая сверка `F7FA7` рядом с `SkirmishWalkWorld.NextStep`",
        "step": "удалить после перевода `SkirmishWalkWorld.NextStep` на чистый `F7FA7`",
    },
    "scripts/SkirmishObjectPool.cs": {
        "addr": "`LE:1 9A8E`",
        "blocker": "зеркало пула объектов между `Actors` и байтовым массивом",
        "step": "завершить перевод `9A8E` при подключении загрузчика `2481` (G42)",
    },
    "scripts/SkirmishPopulation.cs": {
        "addr": "`LE:1` лимит населения",
        "blocker": "обёртка над таблицами участников `0x97A`",
        "step": "сверить инициализацию `PopulationStep` с загрузчиком кампании (G42)",
    },
    "scripts/SkirmishBridge.cs": {
        "addr": "`LE:1` мост",
        "blocker": "мост постройки/проходимости",
        "step": "сверить крайние точки моста `BridgeEnd` с `AFDB`/`AF07`",
    },
    "scripts/StubActionWorld.cs": {
        "addr": "тестовая заглушка мира `IUnitActionWorld`",
        "blocker": "базовый класс бросает `NotSupportedException` для неподключённых служб",
        "step": "не заменять: служит базовым контрактом для частичных миров и тестов",
    },
    "scripts/StubObjectScriptWorld.cs": {
        "addr": "тестовая заглушка мира `IObjectScriptWorld`",
        "blocker": "базовый класс бросает `NotSupportedException` для ненужных скрипту служб",
        "step": "не заменять: служит базовым контрактом для WRK-обёрток (включая `CampScriptWorld`)",
    },
    "scripts/SkirmishActionWorld.cs": {
        "addr": "`LE:1 8227` (`FS:E1`)",
        "blocker": "флаги переключения на старые адаптеры (`CARRIER_BRAIN`, `ORE_BRAIN`, `BIRD_BRAIN`, `FAUNA_BRAIN`, `MAGE_BRAIN`)",
        "step": "открыть `OreLed` для `ARMY__01` (C108) и удалить legacy-ветки после полного покрытия тестов",
    },
    "scripts/Skirmish.cs": {
        "addr": "`LE:1 31D6`/`9727`/`D895`/`EEBB`",
        "blocker": "корневой адаптер цикла схватки, ручных опций `TestMode`/`RivalSlot` и прологов",
        "step": "подключить `EEBB` (G45), пролог `9ED` (C103), `DeathWorld.Corpse` (G43) и `SelectBox` (G39)",
    },
    "scripts/CampaignMapWindow.cs": {
        "addr": "`LE:1 1864D`",
        "blocker": "оконный мост Godot для карты кампании (упрощённая отрисовка спрайтов)",
        "step": "свести вывод спрайтов окна карты кампании к общему `OriginalSpriteRenderer`",
    },
    "scripts/CampaignWindowFont.cs": {
        "addr": "`LE:1 6C66`/`1D02`",
        "blocker": "адаптер растрового шрифта окна кампании в Godot",
        "step": "сохранить как UI-мост Godot либо сверить ширины глифов с `scroll.fnt`",
    },
    "scripts/OriginalAiSquads.cs": {
        "addr": "`LE:1 20DD0`",
        "blocker": "интерфейсный контракт `IAiMilitaryWorld` (нереализованные методы в заглушках миров)",
        "step": "подключить блок отрядов игрока `+9DF` (G39) через `IAiMilitaryWorld`",
    },
    "scripts/OriginalHud.cs": {
        "addr": "`LE:1` HUD-полоски",
        "blocker": "графический мост полоски здоровья/ресурсов в HUD",
        "step": "сверить формулу длины полосы с оригинальной процедурой отрисовки HUD",
    },
    "scripts/OriginalUnitActions.cs": {
        "addr": "`LE:1 C74C`",
        "blocker": "отдельный метод `FC74C` с адаптерной заглушкой ненужной подслужбы",
        "step": "доснять/проверить оставшиеся `partial`-ветви `C74C` по `docs/partial-after21.md`",
    },
    "scripts/OriginalWorldStep.cs": {
        "addr": "`LE:1 31D6`/`D401`",
        "blocker": "мост внешнего цикла шага мира (заглушки подсистем вне схватки)",
        "step": "подключить очистку `EEBB` (G45) и расширить профили шага мира (C115)",
    },
}


def _load_annotations() -> list[dict[str, Any]]:
    return json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8")).get("regions", [])


def _match_annotations_for_entry(
    file_path: str,
    summary: str,
    regions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    # Prefer direct hex address hits in LE:1
    addrs: list[int] = []
    for m in HEX_ADDR_RE.finditer(summary):
        raw = m.group(1)
        if not any(c in "ABCDEFabcdef" for c in raw) and not m.group(0).startswith("0x") and not m.group(0).endswith("h"):
            continue
        val = int(raw, 16)
        if val >= 0x100:
            addrs.append(val)

    hits: list[dict[str, Any]] = []
    seen: set[str] = set()
    for a in addrs:
        for r in regions:
            if r.get("module") == "LE:1" and int(r.get("start", -1)) <= a < int(r.get("end", -1)):
                if r["id"] not in seen:
                    seen.add(r["id"])
                    hits.append(r)

    if not hits:
        for r in regions:
            if file_path in (r.get("implementation") or []):
                if r["id"] not in seen:
                    seen.add(r["id"])
                    hits.append(r)
    return hits[:4]


def _has_fixture_or_test(hits: list[dict[str, Any]], repo: Path) -> str:
    ev_files: list[str] = []
    for h in hits:
        for ev in h.get("evidence") or []:
            if (ev.startswith("tests/") or ev.startswith("tools/verify_")) and (repo / ev).exists():
                if ev not in ev_files:
                    ev_files.append(ev)
    if ev_files:
        return "да: " + ", ".join(f"`{Path(x).name}`" for x in ev_files[:2])
    return "нет прямой фикстуры"


def _status_of_hits(hits: list[dict[str, Any]]) -> str:
    if not hits:
        return "не привязано к пометке"
    sts = {h.get("status", "?") for h in hits}
    if "partial" in sts and "ported" in sts:
        return "partial + ported"
    if "partial" in sts:
        return "partial"
    if "ported" in sts or "verified" in sts:
        return "ported"
    return ", ".join(sorted(sts))


def build_plan_rows(repo: Path = REPO) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    regions = _load_annotations()
    entries = ar.scan_scripts(repo / "scripts", repo, repo / "docs/continuation.md", ANNOTATIONS_PATH)
    pseudos = ar.scan_pseudo_handlers(repo / "scripts", repo, ANNOTATIONS_PATH)

    adapter_rows: list[dict[str, str]] = []
    for e in entries:
        hits = _match_annotations_for_entry(e.file_path, e.summary, regions)
        defaults = FILE_DEFAULTS.get(e.file_path, {
            "addr": "не указан в комментарии",
            "blocker": "требуется сопоставление с `LE:1`/`WRK`",
            "step": "уточнить адрес оригинала и добавить пометку в `annotations.json`",
        })
        if hits:
            addr = ", ".join(f"`{h.get('module', 'LE:1')} 0x{h['start']:X}`" for h in hits[:2])
        else:
            addr = defaults["addr"]

        ported_str = _status_of_hits(hits)
        ver_str = _has_fixture_or_test(hits, repo)
        if e.kind == ar.KIND_USER:
            blocker = "исключение пользователя (сохраняется намеренно)"
            step = "не удалять; держать изолированным от оригинальной ветки"
        elif e.symbol in ("StubActionWorld", "StubObjectScriptWorld"):
            blocker = defaults["blocker"]
            step = defaults["step"]
        elif ported_str == "ported" and ver_str.startswith("да:"):
            blocker = defaults["blocker"]
            step = defaults["step"]
        elif ported_str in ("partial", "partial + ported"):
            blocker = "пометка `partial` (" + defaults["blocker"] + ")"
            step = defaults["step"]
        else:
            blocker = defaults["blocker"]
            step = defaults["step"]

        adapter_rows.append({
            "location": e.location,
            "file": e.file_path,
            "symbol": e.symbol,
            "kind": e.kind,
            "addr": addr,
            "ported": ported_str,
            "verification": ver_str,
            "blocker": blocker,
            "next_step": step,
        })

    pseudo_rows: list[dict[str, str]] = []
    for p in pseudos:
        if p.name == "LeaderBuildHandler":
            blocker = "инлайн-хвост `record[0x0f] &= 0xef; g.Al = 0; g.Zf = true`"
            step = "опционально унифицировать с `OriginalObjectScripts.Leader10f1`"
        elif p.name == "OreHandler":
            blocker = "`OreLed` всё ещё ограничен `ARMY__02` (C108/G38)"
            step = "открыть `OreLed` и `WorkerVariant`/`MineExtract` для `ARMY__01` (C108)"
        else:
            blocker = "нет — уже побайтный порт за псевдоадресом `0xf000xxxx`"
            step = "сохранять псевдоадрес и сверку в `PSEUDO_HANDLER_SPECS`"
        pseudo_rows.append({
            "pseudo": p.pseudo_hex,
            "name": p.name,
            "file": p.file_path,
            "addr": "; ".join(p.original_targets),
            "ported": "ported" if p.annotations else "unclassified",
            "verification": p.verification,
            "blocker": blocker,
            "next_step": step,
        })

    return adapter_rows, pseudo_rows


def _esc(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().replace("|", "\\|")


def render_markdown(adapter_rows: list[dict[str, str]], pseudo_rows: list[dict[str, str]]) -> str:
    total_a = len(adapter_rows)
    user_exc = sum(1 for r in adapter_rows if r["kind"] == ar.KIND_USER)
    ported_cnt = sum(1 for r in adapter_rows if r["ported"] == "ported")
    partial_cnt = sum(1 for r in adapter_rows if "partial" in r["ported"])
    unmapped_cnt = sum(1 for r in adapter_rows if r["ported"] == "не привязано к пометке")
    verified_cnt = sum(1 for r in adapter_rows if r["verification"].startswith("да:"))

    lines = [
        "# G49: План замены адаптеров и псевдообработчиков",
        "",
        "Сгенерировано автоматически инструментом [`tools/adapter_replacement_plan.py`](../tools/adapter_replacement_plan.py)",
        "из живого скана [`tools/adapter_registry.py`](../tools/adapter_registry.py) (`docs/adapter-registry.md`, включая G44)",
        "и [`data/reverse_engineering/annotations.json`](../data/reverse_engineering/annotations.json). Код игры не менялся.",
        "",
        "## 1. Сводка",
        "",
        f"- Записей адаптеров/заглушек/исключений: **{total_a}** (из них `{ar.KIND_USER}`: **{user_exc}**)",
        f"  - статус `ported` по привязанной пометке: **{ported_cnt}**",
        f"  - статус `partial` / `partial + ported`: **{partial_cnt}**",
        f"  - без прямой пометки: **{unmapped_cnt}**",
        f"  - с существующей фикстурой/тестом `tests/`: **{verified_cnt}**",
        f"- Псевдообработчиков `0xf000xxxx` в `SkirmishActionWorld.cs` (G44): **{len(pseudo_rows)}**",
        "",
        "## 2. План замены адаптеров из `docs/adapter-registry.md`",
        "",
        "| Файл | Символ | Вид | Адрес оригинала | Код перенесён? | Сверка | Что мешает замене | Один следующий шаг |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in adapter_rows:
        lines.append(
            f"| `{r['file']}` | `{r['symbol']}` | {r['kind']} | {_esc(r['addr'])} | "
            f"{_esc(r['ported'])} | {_esc(r['verification'])} | {_esc(r['blocker'])} | {_esc(r['next_step'])} |"
        )

    lines.extend([
        "",
        "## 3. Псевдообработчики `SkirmishActionWorld` (G44)",
        "",
        "| Псевдоадрес | Константа | Адрес оригинала | Код перенесён? | Сверка | Что мешает замене | Один следующий шаг |",
        "|---|---|---|---|---|---|---|",
    ])
    for p in pseudo_rows:
        lines.append(
            f"| `{p['pseudo']}` | `{p['name']}` | {_esc(p['addr'])} | {p['ported']} | "
            f"{_esc(p['verification'])} | {_esc(p['blocker'])} | {_esc(p['next_step'])} |"
        )

    lines.extend([
        "",
        "## 4. Команды воспроизведения",
        "",
        "```bash",
        "python3 tools/adapter_replacement_plan.py --write",
        "python3 tools/adapter_replacement_plan.py --check",
        "python3 -m unittest tests/test_adapter_replacement_plan.py",
        "```",
        "",
        "## Что сделать Claude",
        "",
        "1. **Снять два последних реальных блокера в псевдообработчиках G44:** открыть `OreLed` и `SkirmishMining.WorkerVariant`/`MineExtract` для `ARMY__01` (`OreHandler` `0xf00086b6`, см. C108/G38) и при желании унифицировать инлайн-хвост `LeaderBuildHandler` (`0xf0001197`) с `OriginalObjectScripts.Leader10f1`.",
        "   - Проверка: `dotnet run --project tests/Northwind.Tests.csproj -- wrk-worker` и `python3 tools/adapter_replacement_plan.py --check`.",
        "2. **Закрывать адаптеры пачками по приоритету из [`docs/claude-wiring-queue.md`](claude-wiring-queue.md):** `EEBB` (`Skirmish.cs`) → `9ED` (`Skirmish.cs`) → `Pure[0]`/`7FE`/`AEB` (`SkirmishEffects.cs`) → `WRK`-обёртки (`SkirmishEconomy.cs`, `SkirmishHorde.cs`, `SkirmishBirds.cs`, `SkirmishScenery.cs`).",
        "   - Проверка: `python3 tools/adapter_registry.py --write && python3 tools/adapter_replacement_plan.py --write && python3 -m unittest tests/test_adapter_registry.py tests/test_adapter_replacement_plan.py`.",
        "3. **Привязать записи со статусом «не привязано к пометке»** к конкретным id в `data/reverse_engineering/annotations.json` (если они относятся к портированным процедурам) либо пометить как тестовые/пользовательские исключения.",
        "   - Проверка: `python3 tools/adapter_replacement_plan.py --check`.",
        "",
    ])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if not args.write and not args.check:
        args.check = True

    adapter_rows, pseudo_rows = build_plan_rows(REPO)
    md = render_markdown(adapter_rows, pseudo_rows)

    if args.write:
        PLAN_PATH.write_text(md, encoding="utf-8")
        print(f"Wrote {PLAN_PATH.relative_to(REPO)} ({len(adapter_rows)} adapters, {len(pseudo_rows)} pseudo-handlers)")
        return 0

    if not PLAN_PATH.exists() or PLAN_PATH.read_text(encoding="utf-8") != md:
        print(f"OUT OF DATE: {PLAN_PATH.relative_to(REPO)} (re-run with --write)", file=sys.stderr)
        return 1
    print(f"OK: {PLAN_PATH.relative_to(REPO)} up to date ({len(adapter_rows)} adapters, {len(pseudo_rows)} pseudo-handlers)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
