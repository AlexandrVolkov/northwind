#!/usr/bin/env python3
"""G33: Deep wiring audit for the first 10 WRK script candidates from G11 (docs/wrk-wiring-audit.md).

Inspects the real ARMY__00..03.WRK binaries (Capstone 32-bit x86), template metadata
(assets/imported/templates.json), FS service table (tests/fixtures/fs-initialization-audit.json),
reverse-engineering annotations (data/reverse_engineering/annotations.json), G1/G11 map counts
(tools/wrk_wiring_audit.py), and live C# port anchors (scripts/*.cs, tests/TestRunner.cs).

No C# line numbers are stored in the fixture or report (G25 rule); every C# anchor and
TestRunner verification mode is verified dynamically against the current repository.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from capstone import CS_ARCH_X86, CS_MODE_32, Cs

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import army01_worker_audit as a01
import wrk_wiring_audit as wwa

ROOT = TOOLS_DIR.parent
DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
TEMPLATES_PATH = ROOT / "assets" / "imported" / "templates.json"
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"
FS_FIXTURE_PATH = ROOT / "tests" / "fixtures" / "fs-initialization-audit.json"
TEST_RUNNER_PATH = ROOT / "tests" / "TestRunner.cs"
DEFAULT_JSON = ROOT / "tests" / "fixtures" / "wrk-wiring-candidates.json"
DEFAULT_DOC = ROOT / "docs" / "wrk-wiring-candidates.md"

PSEUDO_CONST_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(0xf000[0-9a-fA-F]{4})\b")
HANDLER_TABLE_RE = re.compile(r"public static readonly uint\[\]\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\[([^\]]+)\];")


def parse_skirmish_action_world(root: Path = ROOT) -> tuple[dict[str, str], dict[str, list[str]]]:
    """Extract all 0xf000xxxx pseudo-address constants and public handler tables from SkirmishActionWorld.cs."""
    saw = (root / "scripts" / "SkirmishActionWorld.cs").read_text(encoding="utf-8")
    pseudo_consts: dict[str, str] = {}
    for m in PSEUDO_CONST_RE.finditer(saw):
        pseudo_consts[m.group(1)] = m.group(2).lower()
    tables: dict[str, list[str]] = {}
    for m in HANDLER_TABLE_RE.finditer(saw):
        entries = [tok.strip() for tok in m.group(2).split(",") if tok.strip()]
        tables[m.group(1)] = entries
    return pseudo_consts, tables

FS_REF_RE = re.compile(r"fs:\[0x([0-9a-fA-F]+)\]")
FS_DATA_FIELDS: dict[int, str] = {
    0x08: "база пула объектов [0x6AA]",
    0x0C: "указатель на таблицу ветра/состояния LE:2:0x1C8E",
    0x10: "счётчик тиков объектов [0x19EA] (обновляется в LE:1 42E1)",
    0x142: "число участников сценария [0x6C6]",
}

# LE:1 original launch points for WRK events (AH values)
WRK_EVENT_LAUNCHERS: list[dict[str, Any]] = [
    {
        "ah": 0,
        "name": "Инициализация записи (создание объекта)",
        "le1_caller": "LE:1 0xA758 → 0xA864..0xA866 (A758: xor ah, ah; call [19C3])",
        "dispatch_mechanism": "Таблица армий [0x6CA + army*0x56]: WRK_base=[+9], DAT_base=[+4]; шаблон = DAT + tpl*0xAB; вход = WRK_base + DAT[+3B]. Загрузчик сценария 2EA0 событие AH=0 не вызывает.",
        "registers": "EDI = новая запись, BL = вариант/армия, AH = 0",
    },
    {
        "ah": 1,
        "name": "Основной тик объекта (каждые 2 мировых шага)",
        "le1_caller": "LE:1 0x42BB → 0x430E..0x4346 (обход цепочек всех участников 0..[6C6]-1)",
        "dispatch_mechanism": "Кладёт tpl в [0x1C49], [tpl+3..+4] в [0x273F], WRK_base+DAT[+3B] в [0x19C3], AH=1, call [19C3]; после возврата копирует +19 → +1A.",
        "registers": "ESI = текущая запись, AH = 1",
    },
    {
        "ah": 2,
        "name": "Выделение игроком (голос / виджет)",
        "le1_caller": "LE:1 0x6AAA → 0x6ABB..0x6ABD (mov ah, 2; call D182)",
        "dispatch_mechanism": "Трамплин D182: 6885 по [ESI] и [ESI+0E] → [EBX+9] + [EDI+3B] → jmp [19C3].",
        "registers": "ESI = выбранный объект [1969], AH = 2",
    },
    {
        "ah": 5,
        "name": "Проверка допуска посетителя / погрузки",
        "le1_caller": "LE:1 0x8A7F → 0x8A89..0x8A93 (mov ah, 5; call D182)",
        "dispatch_mechanism": "Трамплин D182 на целевом объекте (+1C посетителя).",
        "registers": "ESI = цель, EDX = посетитель, AH = 5; выход: ZF=1 допущен",
    },
    {
        "ah": 6,
        "name": "Таблица команд / производства / постройки",
        "le1_caller": "LE:1 0x51AC, 0x54B4, 0x58CA (D182) и ИИ 0x22E9E (D19C)",
        "dispatch_mechanism": "Трамплин D182 (по записи ESI) или D19C (по паре армия/шаблон в EBX).",
        "registers": "ESI = объект, AH = 6; выход: EDX = адрес таблицы в WRK",
    },
    {
        "ah": 7,
        "name": "Передача груза рабочему (древесина / руда)",
        "le1_caller": "LE:1 0x123D3 (worker-grant-timber / выдача мешка руды шахтой)",
        "dispatch_mechanism": "Прямой вызов скрипта рабочего через [19C3] / D182 с кодом груза в AL (3=лес, 1/2=руда).",
        "registers": "ESI = рабочий, AL = код груза, AH = 7",
    },
    {
        "ah": 8,
        "name": "Визит контейнера / предмета на земле",
        "le1_caller": "LE:1 0x12406 (вызывается из 902F при подходе юнита к объекту с DAT[+40] & 20000h)",
        "dispatch_mechanism": "Трамплин D182 на контейнере/предмете; выход AL = код предмета, ZF = успех.",
        "registers": "ESI = контейнер, AH = 8",
    },
]

# Exact 10 primary candidates from G11 (3 fully unconnected in §2.1 + 7 specialized partial in §2.2),
# ordered from G11 §2.1 then G11 §2.2 specialized scripts.
PRIMARY_CANDIDATES: list[dict[str, Any]] = [
    {
        "rank": 1,
        "army_dat": "ARMY__01.DAT",
        "template_index": 15,
        "wrk_file": "ARMY__01.WRK",
        "wrk_end": 0x0B4F,
        "g11_section": "2.2 (частично подключён — дерево 21.12, руда открыта)",
        "skirmish_handler_tables": ["HordeWorkerHandlers", "HordeCarrierHandlers", "HordeOreCarrierHandlers"],
        "readiness": "wired_wood_ore_open",
        "readiness_label": "Частично: дерево подключено (21.12), руда C1C/86B6 открыта",
        "port_translation": {
            "file": "scripts/OriginalObjectScripts.cs",
            "symbol": "OriginalUnitScript.Worker",
            "anchor_regex": r"public static void Worker\(IUnitScriptWorld w",
            "notes": "Обрабатывает все три шаблона рабочего орды: kind=0 (0x0A77, шаблон 15), kind=1 (0x0B4F, шаблон 16, лес), kind=2 (0x0C1C, шаблон 17, руда).",
        },
        "skirmish_hooks": [
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "HordeWorkerHandlers / HordeCarrierHandlers / HordeOreCarrierHandlers", "anchor_regex": r"public static readonly uint\[\] HordeWorkerHandlers"},
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "BrainHandlers", "anchor_regex": r"private uint\[\]\? BrainHandlers\("},
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "OreLed / AiMinerLed / OreScript / EmptyWorkerScript", "anchor_regex": r"private bool OreScript\("},
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "ReturnToWorker", "anchor_regex": r"void ReturnToWorker\("},
            {"file": "scripts/SkirmishMining.cs", "symbol": "WorkerVariant / MineExtract", "anchor_regex": r"private byte\[\] WorkerVariant\("},
            {"file": "scripts/Skirmish.cs", "symbol": "OreLed || aiMiner (A9B / CB0)", "anchor_regex": r"OriginalOreRules\.ReturnEmpty\("},
        ],
        "extra_subcalls": [0x82C3, 0x8273, 0x839F, 0x84AA, 0x86B6, 0x8659, 0x123D3],
        "spawned_scripts": [
            {"army_dat": "ARMY__01.DAT", "template_index": 16, "wrk_file": "ARMY__01.WRK", "wrk_start": 0x0B4F, "wrk_end": 0x0C1C, "name": "Носильщик леса орды (0x0B4F, таблица 0x0BB0 — подключён 21.12)"},
            {"army_dat": "ARMY__01.DAT", "template_index": 17, "wrk_file": "ARMY__01.WRK", "wrk_start": 0x0C1C, "wrk_end": 0x0CE3, "name": "Носильщик руды орды (0x0C1C, таблица 0x0C7D — руда C1C/86B6 открыта)"},
        ],
        "missing_for_call": (
            "**Подключено (21.12, G29 — дерево):** таблицы `HordeWorkerHandlers`/`HordeCarrierHandlers`/`HordeOreCarrierHandlers`, "
            "состояние 0 `HordeCarrierZero = 0xf0000bd1` (`0x0BD1`/`0x0C9E`), возврат `BE9`/`CB0` в `OriginalCarrierRules`, "
            "`123D3` через `OriginalUnitScript.Worker`, лесопилка `0x0896` (`k=6`) в `BuildingKinds`, предикаты `EmptyWorkerScript`/`TimberCarrierScript`/`AiFellerLed`/`WorkerLed`/`CarrierLed`/`IdleLed` и `AiMinerLed` (`OreScript`). "
            "**Осталось открытым (руда орды `C1C`/`86B6`):** "
            "(1) `SkirmishActionWorld.OreLed` всё ещё ограничен `ARMY__02.DAT` (нужно перевести на `OreScript(actor)`); "
            "(2) `SkirmishMining.WorkerVariant` и `MineExtract` жёстко индексируют `_templates.Armies[\"ARMY__02.DAT\"]` (шаблоны `10`/`11`/`8` вместо `15`/`16`/`17` для `ARMY__01`); "
            "(3) ветка `A9B` в `Skirmish.cs` (`OriginalOreRules.ReturnEmpty`) завязана на `WorkerVariant(OriginalOreRules.EmptyWorker)` (`ARMY__02`). "
            "Также в `tools/prepare_skirmish_frames.py` (G4) проверить кадры шаблонов `ARMY__01:15..17`."
        ),
        "verify_modes": ["wrk-worker", "ai-workers", "horde-shot"],
        "verify_python": ["python3 tools/army01_worker_audit.py --check", "python3 tools/wrk_wiring_audit.py --check"],
        "claude_action": {
            "files": "scripts/SkirmishActionWorld.cs, scripts/SkirmishMining.cs, scripts/Skirmish.cs",
            "methods": "OreLed, WorkerVariant, MineExtract, UpdateUnit (ветка A9B/CB0)",
            "change": "Дерево уже подключено (21.12). Для руды орды (C1C/86B6): перевести OreLed на OreScript(actor), параметризовать SkirmishMining.WorkerVariant/MineExtract и ветку A9B в Skirmish.cs по армии рабочего (ARMY__01: 15/16/17; ARMY__02: 10/11/8; см. docs/army01-worker-audit.md).",
        },
    },
    {
        "rank": 2,
        "army_dat": "ARMY__01.DAT",
        "template_index": 20,
        "wrk_file": "ARMY__01.WRK",
        "wrk_end": 0x0FD1,
        "g11_section": "2.1 (полностью не подключён)",
        "skirmish_handler_tables": [],
        "readiness": "ready_with_loader",
        "readiness_label": "Нет — готов по переводу (нужна загрузка G1 в SceneryTemplates + замена ручной анимации)",
        "port_translation": {
            "file": "scripts/OriginalObjectScripts.cs",
            "symbol": "OriginalObjectScripts.Shackled",
            "anchor_regex": r"public static void Shackled\(IObjectScriptWorld w",
            "notes": "Также продублирован в OriginalBuildingScripts.Breeder (k=27).",
        },
        "skirmish_hooks": [
            {"file": "scripts/SkirmishScenery.cs", "symbol": "SceneryTemplates / InitializeScenery", "anchor_regex": r"SceneryTemplates\s*="},
            {"file": "scripts/Skirmish.cs", "symbol": "UpdateUnit (ручная ветка 0xf64)", "anchor_regex": r"0xf64"},
            {"file": "scripts/SkirmishRockfall.cs", "symbol": "TickRockfalls / RockfallWorld", "anchor_regex": r"private void TickRockfalls\("},
        ],
        "extra_subcalls": [],
        "spawned_scripts": [
            {"army_dat": "ARMY__01.DAT", "template_index": 19, "wrk_file": "ARMY__01.WRK", "wrk_start": 0x0DEF, "wrk_end": 0x0F64, "name": "Заговоренный (0x0DEF, спавнится при гибели с owner=4, +31=8)"},
        ],
        "missing_for_call": (
            "Переводить x86 не нужно (все 3 FS-службы 81D9/98CC/A758 и порождаемый скрипт ARMY__01:19 0x0DEF полностью ported). "
            "Не хватает: (1) добавить `(\"ARMY__01.DAT\", 20)` в `SkirmishScenery.SceneryTemplates` (сейчас 2 объекта в слоте 6 карт 2 и 22 не загружаются по G1); "
            "(2) заменить ручной блок анимации `0x907..0x911` в `Skirmish.cs` (ветка `== 0xf64`, которая не делает спавн при `+19 <= 0`) на вызов `OriginalObjectScripts.Shackled(world, actor.Record, 1)`; "
            "(3) поддержать в `IObjectScriptWorld.Create` создание `ARMY__01:19` (владелец 4, `freed[0x31]=8`). "
            "Примечание G4: кадры `0x907..0x911` отсутствуют в атласе (`prepare_skirmish_frames.py` пропустил индекс 20)."
        ),
        "verify_modes": ["scenery-shot", "script-kinds"],
        "verify_python": ["python3 tools/scenario_load_audit.py --check", "python3 tools/wrk_wiring_audit.py --check"],
        "claude_action": {
            "files": "scripts/SkirmishScenery.cs, scripts/Skirmish.cs",
            "methods": "SceneryTemplates, UpdateUnit (ветка 0xf64)",
            "change": "Добавить (\"ARMY__01.DAT\", 20) в SceneryTemplates (разрешить атаку и таймер разрушения); заменить ручное листание 0x907..0x911 в Skirmish.cs на OriginalObjectScripts.Shackled(world, actor.Record, 1) со спавном ARMY__01:19 (owner=4, +31=8).",
        },
    },
    {
        "rank": 3,
        "army_dat": "ARMY__01.DAT",
        "template_index": 21,
        "wrk_file": "ARMY__01.WRK",
        "wrk_end": 0x102D,
        "g11_section": "2.1 (полностью не подключён)",
        "skirmish_handler_tables": [],
        "readiness": "ready_with_loader",
        "readiness_label": "Нет — готов по переводу (загрузка G1 + разрешить k=28 и FS:45 в ScriptWorld)",
        "port_translation": {
            "file": "scripts/OriginalBuildingScripts.cs",
            "symbol": "OriginalBuildingScripts.Run (k=28, Breeder)",
            "anchor_regex": r"private static uint Breeder\(IBuildingScriptWorld w",
            "notes": "Общий метод Breeder с k=27 (Shackled); при разрушении (+19<=0 → 0xFA) создаёт ARMY__01:19 (owner=4, +31=0x14). Кадры 0x912 (4 шт.) уже есть в атласе (G4).",
        },
        "skirmish_hooks": [
            {"file": "scripts/SkirmishScenery.cs", "symbol": "SceneryTemplates / InitializeScenery", "anchor_regex": r"SceneryTemplates\s*="},
            {"file": "scripts/SkirmishBuildingScripts.cs", "symbol": "ConstructionScriptKind", "anchor_regex": r"internal int ConstructionScriptKind\("},
            {"file": "scripts/SkirmishBuildingScripts.cs", "symbol": "ScriptWorld.Service", "anchor_regex": r"public void Service\(int slot, BuildingRegs g\)"},
        ],
        "extra_subcalls": [],
        "spawned_scripts": [
            {"army_dat": "ARMY__01.DAT", "template_index": 19, "wrk_file": "ARMY__01.WRK", "wrk_start": 0x0DEF, "wrk_end": 0x0F64, "name": "Заговоренный (0x0DEF, спавнится при гибели с owner=4, +31=0x14)"},
        ],
        "missing_for_call": (
            "Переводить x86 не нужно (все 4 FS-службы 81D9/CA49/98CC/A758 и порождаемый скрипт ARMY__01:19 0x0DEF полностью ported; кадры Тюрьмы уже есть в атласе). "
            "Не хватает: (1) добавить `(\"ARMY__01.DAT\", 21)` в `SkirmishScenery.SceneryTemplates` (1 объект в слоте 6 карты 6 не грузится по G1); "
            "(2) разрешить `k == 28` в `SkirmishBuildingScripts.ConstructionScriptKind` (сейчас `k >= 20 and < 29` отсекает `k=28`); "
            "(3) добавить `case 0x45:` и свойство `Created` в `SkirmishBuildingScripts.ScriptWorld` (общий спавнер `ARMY__01:19` с `Shackled`)."
        ),
        "verify_modes": ["building-services", "script-kinds"],
        "verify_python": ["python3 tools/scenario_load_audit.py --check", "python3 tools/wrk_wiring_audit.py --check"],
        "claude_action": {
            "files": "scripts/SkirmishScenery.cs, scripts/SkirmishBuildingScripts.cs",
            "methods": "SceneryTemplates, ConstructionScriptKind, ScriptWorld.Service, ScriptWorld.Created",
            "change": "Добавить (\"ARMY__01.DAT\", 21) в SceneryTemplates; в ConstructionScriptKind разрешить k=28 (и тикать в TickBuildingScripts, вкл. Collapsing); добавить case 0x45 в ScriptWorld.Service для создания ARMY__01:19 (owner=4, +31=0x14).",
        },
    },
    {
        "rank": 4,
        "army_dat": "ARMY__00.DAT",
        "template_index": 0,
        "wrk_file": "ARMY__00.WRK",
        "wrk_end": 0x0052,
        "g11_section": "2.2 (частично подключён)",
        "skirmish_handler_tables": [],
        "readiness": "ready_now",
        "readiness_label": "Частично — готов к доподключению сразу (тривиальная обёртка ~5 строк)",
        "port_translation": {
            "file": "scripts/OriginalObjectScripts.cs",
            "symbol": "OriginalObjectScripts.Camp / CampInit",
            "anchor_regex": r"public static void Camp\(IObjectScriptWorld w",
            "notes": "AH=0 вызывает CampInit (FS:109 = 9E41), AH=1 — прямой переход jmp FS:131 (LE:1 11943 = OriginalCamp.Step).",
        },
        "skirmish_hooks": [
            {"file": "scripts/SkirmishHorde.cs", "symbol": "TickCamps", "anchor_regex": r"private void TickCamps\("},
            {"file": "scripts/SkirmishHorde.cs", "symbol": "SkirmishCampWorld.Create", "anchor_regex": r"OriginalObjectScripts\.CampInit\("},
        ],
        "extra_subcalls": [],
        "spawned_scripts": [],
        "missing_for_call": (
            "Ничего переводить не нужно — логика `AH=0` (`CampInit`) и `AH=1` (`OriginalCamp.Step` = `LE:1 11943`) уже работает в `SkirmishHorde.cs`! "
            "Единственное расхождение с G11: `TickCamps()` зовёт `OriginalCamp.Step(_campWorld, camp)` напрямую вместо единого входа `OriginalObjectScripts.Camp(w, camp, 1)`. "
            "Достаточно добавить 4-строчный `CampScriptWorld : StubObjectScriptWorld` с `Jump131() => OriginalCamp.Step(_campWorld!, camp)` и `Random()`."
        ),
        "verify_modes": ["horde-shot", "original-campaign"],
        "verify_python": ["python3 tools/wrk_wiring_audit.py --check"],
        "claude_action": {
            "files": "scripts/SkirmishHorde.cs",
            "methods": "TickCamps, SkirmishCampWorld.Create",
            "change": "Добавить CampScriptWorld : StubObjectScriptWorld (Jump131 → OriginalCamp.Step, Random → NextRandomByte) и вызывать OriginalObjectScripts.Camp(w, camp, 1) в TickCamps (и ah=0 при создании маяка).",
        },
    },
    {
        "rank": 5,
        "army_dat": "ARMY__02.DAT",
        "template_index": 14,
        "wrk_file": "ARMY__02.WRK",
        "wrk_end": 0x0E7B,
        "g11_section": "2.2 (частично подключён)",
        "skirmish_handler_tables": [],
        "readiness": "ready_now",
        "readiness_label": "Частично — готов к доподключению сразу (2 точечные правки: AH=0 и Collapsing)",
        "port_translation": {
            "file": "scripts/OriginalBuildingScripts.cs",
            "symbol": "OriginalBuildingScripts.Run (k=15, Script7A0)",
            "anchor_regex": r"private static uint Script7A0\(IBuildingScriptWorld w",
            "notes": "Покрывает и ARMY__01:11 (k=5, 0x07A0), и ARMY__02:14 (k=15, 0x0D85). Все 7 FS-служб уже подключены в SkirmishBuildingScripts.ScriptWorld.",
        },
        "skirmish_hooks": [
            {"file": "scripts/SkirmishGates.cs", "symbol": "TickGate", "anchor_regex": r"private void TickGate\(SkirmishActor gate\)"},
            {"file": "scripts/SkirmishEconomy.cs", "symbol": "TickGates", "anchor_regex": r"private void TickGates\("},
            {"file": "scripts/SkirmishEconomy.cs", "symbol": "BuildIndex", "anchor_regex": r"public SkirmishActor\? BuildIndex\("},
            {"file": "scripts/SkirmishBuildingScripts.cs", "symbol": "TailLed", "anchor_regex": r"internal bool TailLed\("},
        ],
        "extra_subcalls": [],
        "spawned_scripts": [],
        "missing_for_call": (
            "Переводить x86 не нужно — `TickGate` уже вызывает `OriginalBuildingScripts.Run(..., 1, 0, kind, ...)` для живых ворот! "
            "Остались два реальных пробела: (1) `SkirmishEconomy.TickGates` фильтрует `a.Alive` без `|| a.Collapsing`, поэтому при `+19 <= 0` "
            "разрушенные ворота не доходят до ветки `0xE53..0xE62` (отсчёт `FF..FA → FS:15` удаление) и `TailLed` исключает `k is 5 or 15`; "
            "(2) `SkirmishEconomy.BuildIndex` для `index == 14` зовёт `MarkConstruction` (`+14=0x81`), а не `OriginalBuildingScripts.Run(..., ah: 0, ..., 15, ...)` (`+0F=4, +0C=0x0A, +14=0x84`)."
        ),
        "verify_modes": ["building-services", "original-buildings"],
        "verify_python": ["python3 tools/wrk_wiring_audit.py --check"],
        "claude_action": {
            "files": "scripts/SkirmishEconomy.cs, scripts/SkirmishGates.cs, scripts/SkirmishBuildingScripts.cs",
            "methods": "BuildIndex, TickGates, TickGate, TailLed",
            "change": "Для index==14 в BuildIndex инициализировать запись через OriginalBuildingScripts.Run(..., ah: 0, ..., 15, ...); в TickGates тикать (a.Alive || a.Collapsing) с вызовом ObjectUpdated(gate) и разрешить k=5/15 в TailLed.",
        },
    },
    {
        "rank": 6,
        "army_dat": "ARMY__03.DAT",
        "template_index": 8,
        "wrk_file": "ARMY__03.WRK",
        "wrk_end": 0x071A,
        "g11_section": "2.2 (частично подключён)",
        "skirmish_handler_tables": ["BirdHandlers"],
        "readiness": "ready_now",
        "readiness_label": "Частично — готов к доподключению сразу (чистая обёртка над BirdHandlers)",
        "port_translation": {
            "file": "scripts/OriginalObjectScripts.cs",
            "symbol": "OriginalObjectScripts.Raven",
            "anchor_regex": r"public static void Raven\(IObjectScriptWorld w",
            "notes": "AH=0: +0F=7, +2D=(+2D & 0x0F)|0x60; AH=1: Redraw (81D9), Vitals (90E9), Actions (8227 с [12B29, 12AE1, 12BA3]).",
        },
        "skirmish_hooks": [
            {"file": "scripts/SkirmishBirds.cs", "symbol": "AddBird", "anchor_regex": r"private SkirmishActor AddBird\("},
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "OriginalBrainUpdate / BirdHandlers", "anchor_regex": r"public static readonly uint\[\] BirdHandlers"},
        ],
        "extra_subcalls": [0x12B29, 0x12AE1, 0x12BA3],
        "spawned_scripts": [],
        "missing_for_call": (
            "Переводить x86 не нужно — все 6 FS-служб (`81D9, 90E9, 8227, 12B29, 12AE1, 12BA3`) уже работают через `BirdHandlers` (таблица `0x06ED`, псевдоадресов `0xf000…` нет). "
            "Не хватает только замены дублирующих строк на вызов обёртки: в `SkirmishBirds.AddBird` заменить ручное `record[0x0f]=7; record[0x2d]|=0x60` "
            "на `OriginalObjectScripts.Raven(world, record, 0)`, а в `OriginalBrainUpdate` для `IsRaven(actor)` прогонять `Redraw`/`Vitals`/`Actions` через `OriginalObjectScripts.Raven(..., 1)`."
        ),
        "verify_modes": ["bird-shot"],
        "verify_python": ["python3 tools/wrk_wiring_audit.py --check"],
        "claude_action": {
            "files": "scripts/SkirmishBirds.cs, scripts/SkirmishActionWorld.cs",
            "methods": "AddBird, OriginalBrainUpdate",
            "change": "Для IsRaven вызывать OriginalObjectScripts.Raven(world, record, 0) в AddBird и OriginalObjectScripts.Raven(ravenWorld, actor.Record, 1) в OriginalBrainUpdate (где Actions() вызывает F8227(..., BirdHandlers)).",
        },
    },
    {
        "rank": 7,
        "army_dat": "ARMY__03.DAT",
        "template_index": 33,
        "wrk_file": "ARMY__03.WRK",
        "wrk_end": 0x2D08,
        "g11_section": "подключён (21.12)",
        "skirmish_handler_tables": ["Phantom32Handlers"],
        "readiness": "wired",
        "readiness_label": "Подключён (21.12): JugPhantom (2C6D) + Phantom32 (2BA7, таблица 2BFC)",
        "port_translation": {
            "file": "scripts/OriginalObjectScripts.cs",
            "symbol": "OriginalObjectScripts.JugPhantom (+ Phantom32 / Phantom32Idle)",
            "anchor_regex": r"public static void JugPhantom\(IObjectScriptWorld w",
            "notes": "Разбитый кувшин 33 не выдаёт предмет (AH=8 → AL=1, ZF=0), а освобождает скрытого фантома ARMY__03:32 (WRK 0x2BA7, таблица 0x2BFC) последнего участника и кидает эффект пыли 7.",
        },
        "skirmish_hooks": [
            {"file": "scripts/SkirmishContainers.cs", "symbol": "IsPhantomJug / TickContainers / PhantomJugWorld", "anchor_regex": r"OriginalObjectScripts\.JugPhantom\("},
            {"file": "scripts/SkirmishRufin.cs", "symbol": "IsHiddenPhantom / SpawnPhantom", "anchor_regex": r"public static bool IsHiddenPhantom\("},
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "Phantom32Handlers / Phantom32Handler (0xf0002c1d)", "anchor_regex": r"Phantom32Handler\s*=\s*0xf0002c1d"},
        ],
        "extra_subcalls": [],
        "spawned_scripts": [
            {"army_dat": "ARMY__03.DAT", "template_index": 32, "wrk_file": "ARMY__03.WRK", "wrk_start": 0x2BA7, "wrk_end": 0x2C6D, "name": "Скрытый фантом (0x2BA7, таблица 0x2BFC — подключён 21.12 через Phantom32Handlers)"},
        ],
        "missing_for_call": (
            "**Подключено (21.12):** `SkirmishContainers.TickContainers` вызывает `OriginalObjectScripts.JugPhantom(..., 1)` через `PhantomJugWorld` "
            "(43E5, 10AD2, A758 → `SpawnPhantom`, 9727 пыль 7, удаление), `VisitWorld` возвращает `(1, false)`, а порождаемый `ARMY__03:32` (`2BA7`, таблица `2BFC`) "
            "ведётся `Phantom32Handlers` (`Phantom32Handler = 0xf0002c1d` → `OriginalObjectScripts.Phantom32Idle`). "
            "Замечание-мелочь: `SpawnPhantom` вызывает `OriginalPhantom.Initialize` (устанавливает `+0F=7`, `Appearance`, `+2E=random`), что идентично `OriginalObjectScripts.Phantom32(..., 0)`."
        ),
        "verify_modes": ["scenery-shot"],
        "verify_python": ["python3 tools/wrk_wiring_audit.py --check"],
        "claude_action": {
            "files": "scripts/SkirmishContainers.cs, scripts/SkirmishActionWorld.cs",
            "methods": "TickContainers, Phantom32Handlers",
            "change": "Уже подключён 21.12 (JugPhantom 2C6D + Phantom32 2BA7 / Phantom32Handler 0xf0002c1d); новых действий не требуется.",
        },
    },
    {
        "rank": 8,
        "army_dat": "ARMY__02.DAT",
        "template_index": 20,
        "wrk_file": "ARMY__02.WRK",
        "wrk_end": 0x11B4,
        "g11_section": "подключён (21.12)",
        "skirmish_handler_tables": ["LeaderHandlers"],
        "readiness": "wired",
        "readiness_label": "Подключён (21.12): LeaderHandlers (таблица 1156) + 89F1 + 8A54 + 1197",
        "port_translation": {
            "file": "scripts/OriginalObjectScripts.cs",
            "symbol": "OriginalObjectScripts.Leader / LeaderContinuation",
            "anchor_regex": r"public static uint Leader\(IObjectScriptWorld w",
            "notes": "Перед 8227 зовёт FS:13E (89F1); таблица состояний 0x1156 [82C3, 8273, 839F, empty, 1197(FS:51=AFDB, EDX=6)]; продолжение 116E → FS:1AF=8A54.",
        },
        "skirmish_hooks": [
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "LeaderHandlers / LeaderBuildHandler (0xf0001197)", "anchor_regex": r"LeaderBuildHandler\s*=\s*0xf0001197"},
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "Leader89F1 / SetG1CCB", "anchor_regex": r"public void Leader89F1\("},
            {"file": "scripts/Skirmish.cs", "symbol": "LeaderContinuation (F8A54)", "anchor_regex": r"private void LeaderContinuation\("},
        ],
        "extra_subcalls": [0x89F1, 0x1ECA0, 0x22E46, 0xBE2E, 0x8A54, 0x12588, 0x4473, 0xAFDB, 0x8273, 0x839F],
        "spawned_scripts": [],
        "missing_for_call": (
            "**Подключено (21.12):** `LeaderHandlers` (таблица `0x1156`, `LeaderBuildHandler = 0xf0001197` → `LeaderBuild` + `+0F &= 0xEF`), "
            "`world.Leader89F1()` перед `F8227` (`1ECA0`, `22E46`, `BE2E`), продолжение `LeaderContinuation` → `OriginalUnitActions.F8A54` (`12588`, `4473`, `SetG1CCB`), "
            "кнопка основания замка (`51AC`/`520B`). Остатков нет."
        ),
        "verify_modes": ["campaign-leaders", "campaign-roles"],
        "verify_python": ["python3 tools/wrk_wiring_audit.py --check"],
        "claude_action": {
            "files": "scripts/SkirmishActionWorld.cs, scripts/Skirmish.cs",
            "methods": "LeaderHandlers, Leader89F1, LeaderContinuation",
            "change": "Уже подключён 21.12 (LeaderHandlers, LeaderBuildHandler=0xf0001197, Leader89F1, F8A54); новых действий не требуется.",
        },
    },
    {
        "rank": 9,
        "army_dat": "ARMY__02.DAT",
        "template_index": 16,
        "wrk_file": "ARMY__02.WRK",
        "wrk_end": 0x1078,
        "g11_section": "подключён (21.12)",
        "skirmish_handler_tables": ["CavalryUnitHandlers"],
        "readiness": "wired",
        "readiness_label": "Подключён (21.12): SiegeScript + SiegeCrew (8917) + SiegeDebris + AH=5",
        "port_translation": {
            "file": "scripts/OriginalObjectScripts.cs",
            "symbol": "OriginalObjectScripts.Siege (ballista: false)",
            "anchor_regex": r"public static bool Siege\(IObjectScriptWorld w",
            "notes": "Также продублирован в OriginalBuildingScripts.Unit20 (k=20), через который AH=5 подключён в SkirmishActionWorld.ScriptCall.",
        },
        "skirmish_hooks": [
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "SiegeScript / SiegeCrew / SiegeDebris", "anchor_regex": r"private bool SiegeCrew\("},
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "BrainHandlers (0xf86 → CavalryUnitHandlers)", "anchor_regex": r"0xf86"},
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "ScriptCall (AH=5, BuildingKinds)", "anchor_regex": r"BuildingKinds\s*="},
        ],
        "extra_subcalls": [0x8917, 0x8C98, 0xC4CD, 0xCAEE, 0xD1BA, 0x9064, 0xA758, 0x82C3, 0x8273, 0x839F],
        "spawned_scripts": [],
        "missing_for_call": (
            "**Подключено (21.12):** `SiegeScript`, `SiegeCrew` (`OriginalUnitActions.F8917` с `case 0x9064`, `case 0xa758`, `case 0xd1ba`, `C4CD`, `CAEE`, пропуск `8227` при `+31 == 0xFF`), "
            "`SiegeDebris` (`16h/17h/18h` в `Kill`), `AH=5` в `BuildingKinds` и `CavalryUnitHandlers` (таблица `0x104B`). "
            "Замечание (G43): обломки `17h`/`18h` передаются в `RequestEffect`, но их полная отрисовка зависит от `SkirmishEffects.Pure`."
        ),
        "verify_modes": ["script-kinds", "brain-perf"],
        "verify_python": ["python3 tools/wrk_wiring_audit.py --check"],
        "claude_action": {
            "files": "scripts/SkirmishActionWorld.cs",
            "methods": "SiegeScript, SiegeCrew, SiegeDebris",
            "change": "Уже подключён 21.12 (F8917, 9064, A758, D1BA, SiegeDebris, AH=5); новых действий по подключению WRK не требуется.",
        },
    },
    {
        "rank": 10,
        "army_dat": "ARMY__02.DAT",
        "template_index": 26,
        "wrk_file": "ARMY__02.WRK",
        "wrk_end": 0x154E,
        "g11_section": "подключён (21.12)",
        "skirmish_handler_tables": ["CavalryUnitHandlers"],
        "readiness": "wired",
        "readiness_label": "Подключён (21.12): SiegeScript + SiegeCrew (8917) + SiegeDebris + AH=5",
        "port_translation": {
            "file": "scripts/OriginalObjectScripts.cs",
            "symbol": "OriginalObjectScripts.Siege (ballista: true)",
            "anchor_regex": r"public static bool Siege\(IObjectScriptWorld w",
            "notes": "Также продублирован в OriginalBuildingScripts.Unit20 (k=21, noMiddle: true). Воспроизводит баг оригинала 14D7..14E0 (пропущен call fs:[0x19] для эффекта 0x17). AH=5 подключён в ScriptCall.",
        },
        "skirmish_hooks": [
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "SiegeScript / SiegeCrew / SiegeDebris", "anchor_regex": r"private bool SiegeCrew\("},
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "BrainHandlers (0x1462 → CavalryUnitHandlers)", "anchor_regex": r"0x1462"},
            {"file": "scripts/SkirmishActionWorld.cs", "symbol": "ScriptCall (AH=5, BuildingKinds)", "anchor_regex": r"BuildingKinds\s*="},
        ],
        "extra_subcalls": [0x8917, 0x8C98, 0xC4CD, 0xCAEE, 0xD1BA, 0x9064, 0xA758, 0x82C3, 0x8273, 0x839F],
        "spawned_scripts": [],
        "missing_for_call": (
            "**Подключено (21.12):** вместе с Катапультой через `SiegeScript` (`0x1462`), `SiegeCrew` (`F8917`), `SiegeDebris` (`16h`, `18h` — воспроизведён пропуск `17h`), "
            "`AH=5` в `BuildingKinds` и `CavalryUnitHandlers` (таблица `0x1521`)."
        ),
        "verify_modes": ["script-kinds", "brain-perf"],
        "verify_python": ["python3 tools/wrk_wiring_audit.py --check"],
        "claude_action": {
            "files": "scripts/SkirmishActionWorld.cs",
            "methods": "SiegeScript, SiegeCrew, SiegeDebris",
            "change": "Уже подключён 21.12 вместе с Катапультой (0x0F86); новых действий по подключению WRK не требуется.",
        },
    },
]

# Remaining 8 generic combat unit templates in G11 §2.2 (all share OriginalUnitScript.Run)
GENERIC_UNIT_WRAPPERS: list[dict[str, Any]] = [
    {"army_dat": "ARMY__01.DAT", "template_index": 1, "wrk_file": "ARMY__01.WRK", "wrk_end": 0x00FE, "horseman": False},
    {"army_dat": "ARMY__01.DAT", "template_index": 5, "wrk_file": "ARMY__01.WRK", "wrk_end": 0x007F, "horseman": False},
    {"army_dat": "ARMY__01.DAT", "template_index": 7, "wrk_file": "ARMY__01.WRK", "wrk_end": 0x0569, "horseman": True},
    {"army_dat": "ARMY__01.DAT", "template_index": 12, "wrk_file": "ARMY__01.WRK", "wrk_end": 0x00FE, "horseman": False},
    {"army_dat": "ARMY__02.DAT", "template_index": 0, "wrk_file": "ARMY__02.WRK", "wrk_end": 0x007F, "horseman": False},
    {"army_dat": "ARMY__02.DAT", "template_index": 1, "wrk_file": "ARMY__02.WRK", "wrk_end": 0x00FE, "horseman": False},
    {"army_dat": "ARMY__02.DAT", "template_index": 18, "wrk_file": "ARMY__02.WRK", "wrk_end": 0x007F, "horseman": False},
    {"army_dat": "ARMY__02.DAT", "template_index": 21, "wrk_file": "ARMY__02.WRK", "wrk_end": 0x122D, "horseman": True},
]

STATUS_RANK = {"ported": 0, "verified": 1, "partial": 2, "unreviewed": 3}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_fs_service_map(path: Path = FS_FIXTURE_PATH) -> dict[int, dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {int(entry["fs_offset"], 16): entry for entry in data["service_table"]}


def find_le1_annotation(addr: int, le1_regions: list[dict[str, Any]]) -> dict[str, Any]:
    hits = [r for r in le1_regions if r["start"] <= addr < r["end"]]
    if not hits:
        return {"status": "unreviewed", "id": None, "implementation": []}
    hits.sort(key=lambda r: (STATUS_RANK.get(r["status"], 9), r["end"] - r["start"], r["id"]))
    best = hits[0]
    return {
        "status": best["status"],
        "id": best["id"],
        "implementation": sorted(best.get("implementation") or []),
    }


def analyze_wrk_slice(
    raw: bytes,
    start: int,
    end: int,
    fs_map: dict[int, dict[str, Any]],
    le1_regions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Disassemble WRK entry [start..end) and extract AH dispatch events & FS service calls."""
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    ah_events: set[int] = set()
    fs_calls_ordered: list[int] = []
    fs_data_ordered: list[int] = []

    # Only scan the initial dispatch prologue (first 32 bytes) for AH tests/cmps to avoid
    # false positives from inner helper AH checks (e.g. cmp ah, ... inside sub-branches).
    prologue_end = min(end, start + 0x24)
    for ins in md.disasm(raw[start:end], start):
        text = f"{ins.mnemonic} {ins.op_str}".strip()
        if ins.address < prologue_end:
            if text == "test ah, ah":
                ah_events.add(0)
            else:
                m_ah = re.match(r"^cmp ah,\s*(0x[0-9a-fA-F]+|\d+)$", text)
                if m_ah:
                    ah_events.add(int(m_ah.group(1), 0))
        m_fs = FS_REF_RE.search(text)
        if m_fs:
            foff = int(m_fs.group(1), 16)
            if ins.mnemonic in ("call", "jmp"):
                if foff not in fs_calls_ordered:
                    fs_calls_ordered.append(foff)
            else:
                if foff not in fs_data_ordered:
                    fs_data_ordered.append(foff)

    # Also detect 8227 inline handler jumps that sit after the 6-word/8-word relative offset table
    # (Capstone may desync over the inline data table right after `call fs:[0xE1]`, so scan raw
    # bytes for `64 67 FF 26 <u16>` = `jmp dword ptr fs:[imm16]` and `64 67 FF 16 <u16>` = `call`).
    blob = raw[start:end]
    for sig in (b"\x64\x67\xff\x16", b"\x64\x67\xff\x26"):
        idx = 0
        while True:
            pos = blob.find(sig, idx)
            if pos < 0 or pos + 6 > len(blob):
                break
            foff = int.from_bytes(blob[pos + 4 : pos + 6], "little")
            if foff not in fs_calls_ordered:
                fs_calls_ordered.append(foff)
            idx = pos + 1

    # Detect WRK handler table right after `call fs:[0xE1]` (unit step 8227) or `call fs:[0x41]` (building step)
    e1_pos = blob.find(b"\x64\x67\xff\x16\xe1\x00")
    f41_pos = blob.find(b"\x64\x67\xff\x16\x41\x00")
    if e1_pos >= 0:
        handler_table_offset = f"0x{start + e1_pos + 6:04X}"
        handler_table_kind = "FS:E1 (8227)"
    elif f41_pos >= 0:
        handler_table_offset = f"0x{start + f41_pos + 6:04X}"
        handler_table_kind = "FS:41 (building)"
    else:
        handler_table_offset = None
        handler_table_kind = "inline"

    fs_services: list[dict[str, Any]] = []
    for foff in fs_calls_ordered:
        fe = fs_map.get(foff)
        if fe and fe["target_obj"] == "LE:1":
            taddr = int(fe["target_offset"], 16)
            ann = find_le1_annotation(taddr, le1_regions)
            fs_services.append({
                "fs_offset": f"0x{foff:X}",
                "target": f"LE:1:0x{taddr:X}",
                "target_addr": taddr,
                "status": ann["status"],
                "annotation_id": ann["id"],
                "implementation": ann["implementation"],
            })
        else:
            fs_services.append({
                "fs_offset": f"0x{foff:X}",
                "target": f"{fe['target_obj']}:{fe['target_offset']}" if fe else "UNKNOWN",
                "target_addr": None,
                "status": "unknown",
                "annotation_id": None,
                "implementation": [],
            })

    fs_data = [
        {"fs_offset": f"0x{foff:X}", "meaning": FS_DATA_FIELDS.get(foff, f"FS[0x{foff:X}]")}
        for foff in fs_data_ordered
    ]

    return {
        "wrk_start": f"0x{start:04X}",
        "wrk_end": f"0x{end:04X}",
        "size_bytes": end - start,
        "handler_table_offset": handler_table_offset,
        "handler_table_kind": handler_table_kind,
        "ah_events": sorted(ah_events),
        "fs_services": fs_services,
        "fs_data_reads": fs_data,
    }


def check_cs_anchor(root: Path, rel_file: str, anchor_regex: str) -> bool:
    p = root / rel_file
    if not p.is_file():
        return False
    return bool(re.search(anchor_regex, p.read_text(encoding="utf-8")))


def load_test_runner_modes(root: Path = ROOT) -> set[str]:
    txt = (root / "tests" / "TestRunner.cs").read_text(encoding="utf-8")
    return set(re.findall(r'case\s+"([^"]+)":', txt))


def build_audit(game_dir: Path = DEFAULT_GAME, root: Path = ROOT) -> dict[str, Any]:
    templates_data = json.loads((root / "assets" / "imported" / "templates.json").read_text(encoding="utf-8"))
    annotations_data = json.loads((root / "data" / "reverse_engineering" / "annotations.json").read_text(encoding="utf-8"))
    le1_regions = [r for r in annotations_data["regions"] if r.get("module") == "LE:1"]
    fs_map = load_fs_service_map(root / "tests" / "fixtures" / "fs-initialization-audit.json")
    runner_modes = load_test_runner_modes(root)
    pseudo_consts, skirmish_tables = parse_skirmish_action_world(root)
    army01_wiring = a01.inspect_skirmish_wiring(root)

    g11_rows = wwa.run_repo_audit(root)
    g11_by_key = {(r.army_dat, r.template_index): r for r in g11_rows}

    wrk_files_needed = sorted(
        {c["wrk_file"] for c in PRIMARY_CANDIDATES}
        | {s["wrk_file"] for c in PRIMARY_CANDIDATES for s in c["spawned_scripts"]}
        | {g["wrk_file"] for g in GENERIC_UNIT_WRAPPERS}
    )
    wrk_bytes: dict[str, bytes] = {}
    source_sha256: dict[str, str] = {}
    for wf in wrk_files_needed:
        p = game_dir / wf
        if not p.is_file():
            raise FileNotFoundError(f"Missing WRK binary: {p}")
        raw = p.read_bytes()
        wrk_bytes[wf] = raw
        source_sha256[wf] = hashlib.sha256(raw).hexdigest()

    def tpl_meta(army_dat: str, idx: int) -> dict[str, Any]:
        t = templates_data["armies"][army_dat]["templates"][idx]
        raw_tpl = bytes.fromhex(t["raw_record_hex"])
        dat_3b = int.from_bytes(raw_tpl[0x3B:0x3F], "little")
        dat_40 = int.from_bytes(raw_tpl[0x40:0x44], "little")
        return {
            "name": t["name"],
            "wrk_entry_offset": t["wrk_entry_offset"],
            "dat_3b_matches_wrk_entry": dat_3b == t["wrk_entry_offset"],
            "dat_flags_hex": f"0x{dat_40:08X}",
            "runtime_record_bytes": t["runtime_record_bytes"],
            "initial_condition": t["initial_condition"],
            "initial_frame_hex": f"0x{t['initial_frame']:04X}",
        }

    candidates_out: list[dict[str, Any]] = []
    all_anchors_ok = True
    all_modes_ok = True
    all_fs_ported = True

    for spec in PRIMARY_CANDIDATES:
        key = (spec["army_dat"], spec["template_index"])
        row = g11_by_key[key]
        tm = tpl_meta(spec["army_dat"], spec["template_index"])
        wrk_info = analyze_wrk_slice(
            wrk_bytes[spec["wrk_file"]],
            row.wrk_offset,
            spec["wrk_end"],
            fs_map,
            le1_regions,
        )

        # Verify extra LE:1 subcalls (inside FS:115 / FS:13E / FS:1AF / inline handlers)
        extra_subcalls = []
        for addr in spec["extra_subcalls"]:
            ann = find_le1_annotation(addr, le1_regions)
            extra_subcalls.append({
                "addr": f"0x{addr:X}",
                "status": ann["status"],
                "annotation_id": ann["id"],
                "implementation": ann["implementation"],
            })

        # Analyze transitive spawned scripts
        spawned_out = []
        for sp in spec["spawned_scripts"]:
            sp_info = analyze_wrk_slice(
                wrk_bytes[sp["wrk_file"]],
                sp["wrk_start"],
                sp["wrk_end"],
                fs_map,
                le1_regions,
            )
            sp_all_ported = all(s["status"] in ("ported", "verified") for s in sp_info["fs_services"])
            if not sp_all_ported:
                all_fs_ported = False
            spawned_out.append({
                "army_dat": sp["army_dat"],
                "template_index": sp["template_index"],
                "name": sp["name"],
                "wrk_file": sp["wrk_file"],
                "wrk_start": sp_info["wrk_start"],
                "wrk_end": sp_info["wrk_end"],
                "handler_table_offset": sp_info["handler_table_offset"],
                "ah_events": sp_info["ah_events"],
                "fs_services": sp_info["fs_services"],
                "all_fs_ported": sp_all_ported,
            })

        direct_ported = all(s["status"] in ("ported", "verified") for s in wrk_info["fs_services"])
        sub_ported = all(s["status"] in ("ported", "verified") for s in extra_subcalls)
        if not (direct_ported and sub_ported):
            all_fs_ported = False

        # Verify C# anchors (no line numbers!)
        pt = spec["port_translation"]
        pt_ok = check_cs_anchor(root, pt["file"], pt["anchor_regex"])
        if not pt_ok:
            all_anchors_ok = False
        hooks_out = []
        for h in spec["skirmish_hooks"]:
            ok = check_cs_anchor(root, h["file"], h["anchor_regex"])
            if not ok:
                all_anchors_ok = False
            hooks_out.append({
                "file": h["file"],
                "symbol": h["symbol"],
                "anchor_resolved": ok,
            })

        modes_out = []
        for m in spec["verify_modes"]:
            ok = m in runner_modes
            if not ok:
                all_modes_ok = False
            modes_out.append({"mode": m, "exists_in_test_runner": ok})

        # Resolve SkirmishActionWorld handler tables & 0xf000xxxx pseudo-addresses leading this candidate
        table_names = spec.get("skirmish_handler_tables", [])
        pseudo_used: list[dict[str, str]] = []
        seen_pseudo: set[str] = set()
        for tname in table_names:
            for tok in skirmish_tables.get(tname, []):
                if tok in pseudo_consts and tok not in seen_pseudo:
                    seen_pseudo.add(tok)
                    pseudo_used.append({"name": tok, "address": pseudo_consts[tok], "table": tname})

        # Normalize status_2112: "подключён" | "частично" | "нет"
        status_2112 = "нет" if row.wiring_status == "не подключён" else row.wiring_status

        candidates_out.append({
            "rank": spec["rank"],
            "army_dat": spec["army_dat"],
            "template_index": spec["template_index"],
            "name": row.name,
            "g11_section": spec["g11_section"],
            "g11_wiring_status": row.wiring_status,
            "status_2112": status_2112,
            "annotation_id": row.ann_id,
            "annotation_status": row.ann_status,
            "map_objects": row.map_objects,
            "map_loaded": row.map_loaded,
            "maps": list(row.maps),
            "template_meta": tm,
            "wrk_file": spec["wrk_file"],
            "wrk_analysis": wrk_info,
            "skirmish_handler_tables": table_names,
            "pseudo_addresses": pseudo_used,
            "extra_le1_subcalls": extra_subcalls,
            "spawned_scripts": spawned_out,
            "all_fs_and_subcalls_ported": direct_ported and sub_ported and all(s["all_fs_ported"] for s in spawned_out),
            "port_translation": {
                "file": pt["file"],
                "symbol": pt["symbol"],
                "anchor_resolved": pt_ok,
                "notes": pt["notes"],
            },
            "skirmish_hooks": hooks_out,
            "readiness": spec["readiness"],
            "readiness_label": spec["readiness_label"],
            "missing_for_call": spec["missing_for_call"],
            "verify_modes": modes_out,
            "verify_python": spec["verify_python"],
            "claude_action": spec["claude_action"],
        })

    generic_out: list[dict[str, Any]] = []
    run_anchor_ok = check_cs_anchor(root, "scripts/OriginalObjectScripts.cs", r"public static void Run\(IUnitScriptWorld w")
    if not run_anchor_ok:
        all_anchors_ok = False
    for g in GENERIC_UNIT_WRAPPERS:
        key = (g["army_dat"], g["template_index"])
        row = g11_by_key[key]
        wrk_info = analyze_wrk_slice(
            wrk_bytes[g["wrk_file"]],
            row.wrk_offset,
            g["wrk_end"],
            fs_map,
            le1_regions,
        )
        generic_out.append({
            "army_dat": g["army_dat"],
            "template_index": g["template_index"],
            "name": row.name,
            "wrk_file": g["wrk_file"],
            "wrk_start": wrk_info["wrk_start"],
            "handler_table_offset": wrk_info["handler_table_offset"],
            "annotation_id": row.ann_id,
            "map_objects": row.map_objects,
            "maps": list(row.maps),
            "horseman": g["horseman"],
            "ah_events": wrk_info["ah_events"],
            "fs_count": len(wrk_info["fs_services"]),
            "all_fs_ported": all(s["status"] in ("ported", "verified") for s in wrk_info["fs_services"]),
        })

    wired_count = sum(1 for c in candidates_out if c["status_2112"] == "подключён")
    partial_count = sum(1 for c in candidates_out if c["status_2112"] == "частично")
    unwired_count = sum(1 for c in candidates_out if c["status_2112"] == "нет")
    ready_now_count = sum(1 for c in candidates_out if c["readiness"] == "ready_now")
    total_fs_refs = sum(len(c["wrk_analysis"]["fs_services"]) for c in candidates_out)
    unported_fs_refs = sum(
        1
        for c in candidates_out
        for s in c["wrk_analysis"]["fs_services"]
        if s["status"] not in ("ported", "verified")
    )

    return {
        "format_version": 2,
        "task": "G33/G38/G40",
        "source_sha256": source_sha256,
        "summary": {
            "primary_candidates": len(candidates_out),
            "wired_since_2112": wired_count,
            "partial_remaining": partial_count,
            "unwired_remaining": unwired_count,
            "generic_unit_wrappers_bonus": len(generic_out),
            "g11_on_map_non_wired_total": len(candidates_out) + len(generic_out),
            "ready_now_count": ready_now_count,
            "total_direct_fs_service_refs": total_fs_refs,
            "unported_fs_service_refs": unported_fs_refs,
            "all_fs_and_subcalls_ported": all_fs_ported,
            "all_cs_anchors_resolved": all_anchors_ok,
            "all_test_runner_modes_exist": all_modes_ok,
            "new_x86_translations_required": 0 if all_fs_ported else -1,
            "army01_wood_wired": army01_wiring["wood_wired"],
            "army01_ore_wired": army01_wiring["ore_wired"],
            "army01_g29_g33_consistent": (candidates_out[0]["status_2112"] == army01_wiring["overall_status"]),
            "skirmish_pseudo_address_count": len(pseudo_consts),
        },
        "skirmish_pseudo_addresses": pseudo_consts,
        "wrk_event_launchers": WRK_EVENT_LAUNCHERS,
        "candidates": candidates_out,
        "generic_unit_wrappers": {
            "port_translation_file": "scripts/OriginalObjectScripts.cs",
            "port_translation_symbol": "OriginalUnitScript.Run",
            "anchor_resolved": run_anchor_ok,
            "skirmish_hook": "scripts/SkirmishActionWorld.cs (OriginalBrainUpdate / StandardUnitHandlers / CavalryUnitHandlers)",
            "templates": generic_out,
        },
    }


def _fmt_table_col(c: dict[str, Any]) -> str:
    parts: list[str] = []
    wrk_tbl = c["wrk_analysis"].get("handler_table_offset")
    if wrk_tbl:
        parts.append(f"WRK `{wrk_tbl}`")
    for sp in c["spawned_scripts"]:
        if sp.get("handler_table_offset"):
            parts.append(f"`{sp['army_dat']}:{sp['template_index']}`→`{sp['handler_table_offset']}`")
    cs_tbls = c.get("skirmish_handler_tables") or []
    if cs_tbls:
        parts.append("C# " + ", ".join(f"`{t}`" for t in cs_tbls))
    return "; ".join(parts) if parts else "— (inline WRK)"


def _fmt_pseudo_col(c: dict[str, Any]) -> str:
    ps = c.get("pseudo_addresses") or []
    if not ps:
        return "нет"
    return ", ".join(f"`{p['name']}` (`{p['address']}`)" for p in ps)


def render_markdown(audit: dict[str, Any]) -> str:
    s = audit["summary"]
    lines: list[str] = [
        "# G33/G38/G40. Подключение перенесённых скриптов WRK (актуальный реестр после 21.12)",
        "",
        "Отчёт сгенерирован автоматически инструментом [wrk_wiring_candidates_audit.py](../tools/wrk_wiring_candidates_audit.py) "
        "по бинарным `ARMY__00..03.WRK` (дизассемблирование Capstone), [templates.json](../assets/imported/templates.json), "
        "[fs-initialization-audit.json](../tests/fixtures/fs-initialization-audit.json) (G8), "
        "[annotations.json](../data/reverse_engineering/annotations.json), данным G1/G11 ([wrk-wiring-audit.md](wrk-wiring-audit.md)), "
        "G29/G38 ([army01-worker-audit.md](army01-worker-audit.md)) "
        "и проверке живых якорей, таблиц обработчиков и псевдоадресов `0xf000…` в `scripts/Skirmish*.cs` и [TestRunner.cs](../tests/TestRunner.cs). "
        "Фикстура: [wrk-wiring-candidates.json](../tests/fixtures/wrk-wiring-candidates.json).",
        "",
        "## 1. Сводка (после подключений 21.12)",
        "",
        f"- Из **10 основных кандидатов** G33: **{s['wired_since_2112']} подключены (21.12)** (`ARMY__03:33` Кувшин+фантом `2C6D` + `ARMY__03:32` Фантом `2BA7`, `ARMY__02:20` Предводитель `10F1`, `ARMY__02:16` Катапульта `0F86`, `ARMY__02:26` Балиста `1462`), **{s['partial_remaining']} частично** (включая кандидата #1 `ARMY__01:15` — дерево орды подключено 21.12, руда `C1C/86B6` открыта; плюс `ARMY__00:0` Лагерь, `ARMY__02:14` Ворота, `ARMY__03:8` Ворон), **{s['unwired_remaining']} не подключены** (`ARMY__01:20` Прикованный воин, `ARMY__01:21` Тюрьма).",
        f"- **Согласованность G29/G38 (`army01_worker_audit.py`) и G33 (`army01_g29_g33_consistent`):** **`{s['army01_g29_g33_consistent']}`** (дерево орды подключено: `{s['army01_wood_wired']}`, руда орды подключена: `{s['army01_ore_wired']}`).",
        f"- **Новых переводов x86 → C# не требуется: `{s['new_x86_translations_required']}`.** Все 10 скриптов WRK, все `{s['total_direct_fs_service_refs']}` прямых вызовов служб FS (неперенесённых: `{s['unported_fs_service_refs']}`), все подвызовы `LE:1` и все транзитивно порождаемые скрипты (`ARMY__01:16/17`, `ARMY__01:19`, `ARMY__03:32`) имеют статус `ported` в `annotations.json`.",
        f"- **Готовы к доподключению прямо сейчас (из оставшихся 1–6):** **{s['ready_now_count']}** (`ARMY__00:0` Лагерь, `ARMY__02:14` Ворота, `ARMY__03:8` Ворон) + открытая руда орды у `ARMY__01:15/17` (`C1C/86B6`) + загрузка G1 для `ARMY__01:20/21`.",
        f"- Проверка якорей C# (`all_cs_anchors_resolved`): **{s['all_cs_anchors_resolved']}**; проверка режимов `TestRunner.cs` (`all_test_runner_modes_exist`): **{s['all_test_runner_modes_exist']}**; найдено псевдоадресов `0xf000…` в `SkirmishActionWorld.cs`: **{s['skirmish_pseudo_address_count']}**.",
        "",
        "## 2. Как оригинал запускает скрипты WRK (`LE:1` → таблица шаблона → `AH`)",
        "",
        "Каждый объект хранит номер армии `[ESI+0]` и индекс шаблона `[ESI+0E]`. Таблица армий лежит в `DS:0x6CA` (шаг `0x56` байт): "
        "`+4` — база `ARMY__0x.DAT` (шаг шаблона `0xAB` байт), `+9` — база `ARMY__0x.WRK`. "
        "Точка входа скрипта шаблона вычисляется как **`WRK_base + DAT[tpl * 0xAB + 0x3B]`** (записывается в `[0x19C3]`).",
        "",
        "| Событие `AH` | Назначение | Кто вызывает в `LE:1` | Механизм диспетчеризации | Регистры |",
        "|---:|---|---|---|---|",
    ]
    for ev in audit["wrk_event_launchers"]:
        lines.append(
            f"| `AH={ev['ah']}` | {ev['name']} | `{ev['le1_caller']}` | {ev['dispatch_mechanism']} | {ev['registers']} |"
        )

    lines += [
        "",
        "## 3. Актуальный реестр кандидатов G33 после 21.12 (G38 / G40)",
        "",
        "### 3.1. Кандидаты 1–6 (оставшиеся открытые / частичные)",
        "",
        "| # | Армия:шаблон | Имя | Вход WRK | Статус | Таблица обработчиков (WRK / C#) | Псевдоадреса `SkirmishActionWorld` (`0xf000…`) | Что осталось |",
        "|---:|---|---|---|---|---|---|---|",
    ]
    for c in audit["candidates"]:
        if c["rank"] > 6:
            continue
        w = c["wrk_analysis"]
        lines.append(
            f"| {c['rank']} | `{c['army_dat']}:{c['template_index']}` | {c['name']} | `{w['wrk_start']}` | **{c['status_2112']}** | "
            f"{_fmt_table_col(c)} | {_fmt_pseudo_col(c)} | {c['claude_action']['change']} |"
        )

    lines += [
        "",
        "### 3.2. Кандидаты 7–10 (подключённые с 21.12)",
        "",
        "| # | Армия:шаблон | Имя | Вход WRK | Статус | Таблица обработчиков (WRK / C#) | Псевдоадреса `SkirmishActionWorld` (`0xf000…`) | Подключение (21.12) |",
        "|---:|---|---|---|---|---|---|---|",
    ]
    for c in audit["candidates"]:
        if c["rank"] <= 6:
            continue
        w = c["wrk_analysis"]
        lines.append(
            f"| {c['rank']} | `{c['army_dat']}:{c['template_index']}` | {c['name']} | `{w['wrk_start']}` | **{c['status_2112']}** | "
            f"{_fmt_table_col(c)} | {_fmt_pseudo_col(c)} | {c['readiness_label']} |"
        )

    lines += ["", "## 4. Подробный разбор каждого из 10 кандидатов", ""]
    for c in audit["candidates"]:
        w = c["wrk_analysis"]
        tm = c["template_meta"]
        pt = c["port_translation"]
        maps_str = ", ".join(str(m) for m in c["maps"])
        lines += [
            f"### {c['rank']}. `{c['army_dat']}:{c['template_index']}` — {c['name']} (`{c['wrk_file']} {w['wrk_start']}..{w['wrk_end']}`)",
            "",
            f"- **Статус после 21.12:** **{c['status_2112']}** ({c['readiness_label']}); G11: {c['g11_section']}; пометка `{c['annotation_id']}` (`{c['annotation_status']}`); на картах: **{c['map_objects']}** (загружено G1: **{c['map_loaded']}**, карты: {maps_str}).",
            f"- **Таблица обработчиков:** {_fmt_table_col(c)}; **псевдоадреса `SkirmishActionWorld`:** {_fmt_pseudo_col(c)}.",
            f"- **Таблица шаблона (`DAT`):** `DAT[+3B] = {w['wrk_start']}` (совпадает с `templates.json`: `{tm['dat_3b_matches_wrk_entry']}`), флаги `DAT[+40] = {tm['dat_flags_hex']}`, запись `{tm['runtime_record_bytes']}` B, HP `{tm['initial_condition']}`, кадр `{tm['initial_frame_hex']}`.",
            f"- **События `AH`:** `{', '.join(f'AH={x}' for x in w['ah_events'])}`.",
            f"- **Перевод в порте:** [`{pt['symbol']}`](../{pt['file']}) — {pt['notes']}",
            "- **Якоря в порте:** " + "; ".join(f"[`{h['symbol']}`](../{h['file']})" for h in c["skirmish_hooks"]) + ".",
        ]
        if w["fs_data_reads"]:
            data_str = "; ".join(f"`FS[{d['fs_offset']}]` ({d['meaning']})" for d in w["fs_data_reads"])
            lines.append(f"- **Чтение полей `FS`:** {data_str}.")

        lines += [
            "- **Вызываемые службы `FS`:**",
            "",
            "| Слот `FS` | Цель | Статус | Пометка `annotations.json` | Реализация C# |",
            "|---|---|---|---|---|",
        ]
        for fs in w["fs_services"]:
            impl = ", ".join(f"`{Path(x).name}`" for x in fs["implementation"]) or "—"
            lines.append(f"| `{fs['fs_offset']}` | `{fs['target']}` | `{fs['status']}` | `{fs['annotation_id'] or '—'}` | {impl} |")

        if c["extra_le1_subcalls"]:
            sub_str = ", ".join(f"`{x['addr']}` (`{x['status']}`: `{x['annotation_id']}`)" for x in c["extra_le1_subcalls"])
            lines += ["", f"- **Ключевые подвызовы `LE:1` / таблицы состояний:** {sub_str}."]

        if c["spawned_scripts"]:
            sp_parts = []
            for sp in c["spawned_scripts"]:
                tbl_note = f", таблица `{sp['handler_table_offset']}`" if sp.get("handler_table_offset") else ""
                sp_parts.append(
                    f"`{sp['army_dat']}:{sp['template_index']}` {sp['name']} "
                    f"(`{sp['wrk_start']}..{sp['wrk_end']}`{tbl_note}, `AH={sp['ah_events']}`, все {len(sp['fs_services'])} FS-служб `ported`: `{sp['all_fs_ported']}`)"
                )
            lines += ["", "- **Транзитивно порождаемые скрипты WRK:** " + "; ".join(sp_parts) + "."]

        cmds = [f"`dotnet run --project tests/Northwind.Tests.csproj -- {m['mode']}`" for m in c["verify_modes"]]
        cmds += [f"`{p}`" for p in c["verify_python"]]
        lines += [
            "",
            f"- **Состояние / что осталось:** {c['missing_for_call']}",
            f"- **Проверка:** {' ; '.join(cmds)}.",
            "",
        ]

    # Bonus section: 8 generic combat unit wrappers
    gw = audit["generic_unit_wrappers"]
    lines += [
        "## 5. Бонус: оставшиеся 8 боевых шаблонов из G11 §2.2 (единый `OriginalUnitScript.Run`)",
        "",
        f"Ниже сведены 8 стандартных/кавалерийских юнитов из [wrk-wiring-audit.md](wrk-wiring-audit.md) §2.2. Все 8 используют один перевод [`{gw['port_translation_symbol']}`](../{gw['port_translation_file']}) "
        f"(`AH=0`: `+0F=0x0F`/`0x07`, `FS:4D`, `FS:109`; `AH=1`: `FS:1D`, `FS:DD`, `FS:E1`; `AH=2`: `FS:D1`) и уже ведутся в `{gw['skirmish_hook']}`:",
        "",
        "| Армия:шаблон | Имя | Вход WRK | Таблица WRK | Кавалерия (`horseman`) | События `AH` | FS (`ported`) | Объектов на картах |",
        "|---|---|---|---|---|---|---:|---:|",
    ]
    for t in gw["templates"]:
        ah_str = ", ".join(str(x) for x in t["ah_events"])
        ht = f"`{t['handler_table_offset']}`" if t.get("handler_table_offset") else "—"
        lines.append(
            f"| `{t['army_dat']}:{t['template_index']}` | {t['name']} | `{t['wrk_start']}` | {ht} | `{t['horseman']}` | `{ah_str}` | {t['fs_count']}/{t['fs_count']} | {t['map_objects']} |"
        )

    # Dedicated "Ready to wire" section (only still-open candidates 1-6!)
    lines += [
        "",
        "## 6. Готовые к подключению (оставшиеся кандидаты 1–6 с командами проверки)",
        "",
        "Кандидаты 7–10 (`ARMY__03:33`+`32`, `ARMY__02:20`, `ARMY__02:16`, `ARMY__02:26`) и дерево кандидата #1 (`ARMY__01:15/16` + лесопилка `0x0896`) уже подключены 21.12. "
        "Ниже — оставшиеся 6 срезов в порядке готовности:",
        "",
        "### 6.1. Готовы к доподключению прямо сейчас (нулевые зависимости, ~5–25 строк C#)",
        "",
        "| Порядок | Кандидат | Статус | Суть подключения | Команды проверки |",
        "|---:|---|---|---|---|",
    ]
    ready_now = [c for c in audit["candidates"] if c["readiness"] == "ready_now"]
    for idx, c in enumerate(ready_now, 1):
        cmds = " && ".join(
            [f"dotnet run --project tests/Northwind.Tests.csproj -- {m['mode']}" for m in c["verify_modes"]]
            + c["verify_python"]
        )
        lines.append(f"| {idx} | `{c['army_dat']}:{c['template_index']}` {c['name']} (`{c['wrk_analysis']['wrk_start']}`) | **{c['status_2112']}** | {c['claude_action']['change']} | `{cmds}` |")

    lines += [
        "",
        "### 6.2. Готовы по переводу (требуется параметризация руды орды / загрузчик G1)",
        "",
        "| Порядок | Кандидат | Статус | Что подключить в `Skirmish*.cs` | Команды проверки |",
        "|---:|---|---|---|---|",
    ]
    by_rank_all = {c["rank"]: c for c in audit["candidates"]}
    for idx, r in enumerate([1, 2, 3], 1):
        c = by_rank_all[r]
        cmds = " && ".join(
            [f"dotnet run --project tests/Northwind.Tests.csproj -- {m['mode']}" for m in c["verify_modes"]]
            + c["verify_python"]
        )
        lines.append(f"| {idx} | `{c['army_dat']}:{c['template_index']}` {c['name']} (`{c['wrk_analysis']['wrk_start']}`) | **{c['status_2112']}** | {c['claude_action']['change']} | `{cmds}` |")

    # Mandatory "Что сделать Claude" section
    lines += [
        "",
        "## Что сделать Claude",
        "",
        "Ниже — только оставшиеся открытые срезы после подключений 21.12 (кандидаты 7–10 и дерево G29 уже закрыты). "
        "Новых переводов x86 не требуется; везде вызываются уже перенесённые методы `OriginalObjectScripts`, `OriginalBuildingScripts` и `OriginalUnitScript`.",
        "",
        "| Срез | Файл | Метод | Точное изменение | Чем проверить |",
        "|---:|---|---|---|---|",
    ]
    claude_order = [4, 5, 6, 1, 2, 3]
    for step_idx, r in enumerate(claude_order, 1):
        c = by_rank_all[r]
        act = c["claude_action"]
        cmds = "; ".join(
            [f"`dotnet run --project tests/Northwind.Tests.csproj -- {m['mode']}`" for m in c["verify_modes"]]
            + [f"`{p}`" for p in c["verify_python"]]
        )
        title = f"{c['army_dat']}:{c['template_index']} ({c['name']})"
        if r == 1:
            title += " — руда C1C/86B6"
        lines.append(f"| {step_idx}. {title} | `{act['files']}` | `{act['methods']}` | {act['change']} | {cmds} |")

    lines += [
        f"| 7. 8 боевых шаблонов (§5) | `scripts/SkirmishActionWorld.cs`, `scripts/SkirmishProduction.cs` | `OriginalBrainUpdate`, `ProduceByScript` | Обернуть шаг стандартных/кавалерийских юнитов (`0x0000`, `0x007F`, `0x04F0`, `0x11B4`) в `OriginalUnitScript.Run(w, r, 1/0, bl, horseman)` вместо дублирования init/redraw. | `dotnet run --project tests/Northwind.Tests.csproj -- brain-perf`; `python3 tools/wrk_wiring_audit.py --check` |",
        "",
        "## Команды воспроизведения",
        "",
        "```sh",
        "python3 tools/wrk_wiring_candidates_audit.py --write",
        "python3 tools/wrk_wiring_candidates_audit.py --check",
        "python3 -m unittest tests/test_wrk_wiring_candidates.py -v",
        "```",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit G33/G38/G40: WRK wiring candidates after 21.12.")
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME, help="Directory with ARMY__0x.WRK files.")
    parser.add_argument("--json", type=Path, default=DEFAULT_JSON, help="Output JSON fixture path.")
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC, help="Output Markdown report path.")
    parser.add_argument("--write", action="store_true", help="Write fixture JSON and Markdown report.")
    parser.add_argument("--check", action="store_true", help="Verify tracked JSON and Markdown match fresh output.")
    args = parser.parse_args(argv)

    audit = build_audit(game_dir=args.game, root=ROOT)
    rendered_json = json.dumps(audit, ensure_ascii=False, indent=2) + "\n"
    rendered_doc = render_markdown(audit)

    if args.write:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(rendered_json, encoding="utf-8")
        args.doc.parent.mkdir(parents=True, exist_ok=True)
        args.doc.write_text(rendered_doc, encoding="utf-8")
        print(
            f"Wrote {args.json.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} "
            f"({audit['summary']['primary_candidates']} candidates, "
            f"{audit['summary']['wired_since_2112']} wired, "
            f"{audit['summary']['ready_now_count']} ready now, "
            f"{audit['summary']['unported_fs_service_refs']} unported FS refs)."
        )
        return 0

    if args.check:
        ok = True
        if not args.json.is_file() or args.json.read_text(encoding="utf-8") != rendered_json:
            print(f"MISMATCH: {args.json}", file=sys.stderr)
            ok = False
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != rendered_doc:
            print(f"MISMATCH: {args.doc}", file=sys.stderr)
            ok = False
        if not audit["summary"]["all_cs_anchors_resolved"]:
            print("ERROR: some C# anchors failed to resolve", file=sys.stderr)
            ok = False
        if not audit["summary"]["all_test_runner_modes_exist"]:
            print("ERROR: some TestRunner modes do not exist", file=sys.stderr)
            ok = False
        if ok:
            print("OK: wrk-wiring-candidates fixture and report are up to date.")
        return 0 if ok else 1

    print(rendered_doc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
