# G33. Подключение перенесённых скриптов WRK (продолжение G11)

Отчёт сгенерирован автоматически инструментом [wrk_wiring_candidates_audit.py](../tools/wrk_wiring_candidates_audit.py) по бинарным `ARMY__00..03.WRK` (дизассемблирование Capstone), [templates.json](../assets/imported/templates.json), [fs-initialization-audit.json](../tests/fixtures/fs-initialization-audit.json) (G8), [annotations.json](../data/reverse_engineering/annotations.json), данным G1/G11 ([wrk-wiring-audit.md](wrk-wiring-audit.md)) и проверке живых якорей в `scripts/*.cs` и [TestRunner.cs](../tests/TestRunner.cs). Фикстура: [wrk-wiring-candidates.json](../tests/fixtures/wrk-wiring-candidates.json).

## 1. Сводка

- Разобрано **10 основных кандидатов** из [wrk-wiring-audit.md](wrk-wiring-audit.md) (§2.1 — все 3 полностью не подключённых на картах; §2.2 — все 7 специализированных частично подключённых) + отдельно сведены **8 общих боевых обёрток** из §2.2 (итого покрыты все **18** не полностью подключённых шаблонов на 12 картах).
- **Новых переводов x86 → C# не требуется: `0`.** Все 10 скриптов WRK, все `75` прямых вызовов служб FS (неперенесённых: `0`), все подвызовы `LE:1` (`8917`, `89F1`, `8A54`, `4473`, `12588`, `AFDB`, `1ECA0`, `22E46`, `BE2E`, `9064`, `A758` и др.) и все транзитивно порождаемые скрипты (`ARMY__01:16/17`, `ARMY__01:19`, `ARMY__03:32`) уже имеют статус `ported` в `annotations.json`.
- **Готовы к подключению прямо сейчас (без новых коллбэков в `SkirmishActionWorld` и без расширения загрузчика G1):** **4** из 10 (`ARMY__00:0` Лагерь, `ARMY__02:14` Ворота, `ARMY__03:8` Ворон, `ARMY__03:33` Кувшин+фантом).
- Проверка якорей C# (`all_cs_anchors_resolved`): **True**; проверка режимов `TestRunner.cs` (`all_test_runner_modes_exist`): **True**.

## 2. Как оригинал запускает скрипты WRK (`LE:1` → таблица шаблона → `AH`)

Каждый объект хранит номер армии `[ESI+0]` и индекс шаблона `[ESI+0E]`. Таблица армий лежит в `DS:0x6CA` (шаг `0x56` байт): `+4` — база `ARMY__0x.DAT` (шаг шаблона `0xAB` байт), `+9` — база `ARMY__0x.WRK`. Точка входа скрипта шаблона вычисляется как **`WRK_base + DAT[tpl * 0xAB + 0x3B]`** (записывается в `[0x19C3]`).

| Событие `AH` | Назначение | Кто вызывает в `LE:1` | Механизм диспетчеризации | Регистры |
|---:|---|---|---|---|
| `AH=0` | Инициализация записи (создание объекта) | `LE:1 0xA758 → 0xA864..0xA866 (A758: xor ah, ah; call [19C3])` | Таблица армий [0x6CA + army*0x56]: WRK_base=[+9], DAT_base=[+4]; шаблон = DAT + tpl*0xAB; вход = WRK_base + DAT[+3B]. Загрузчик сценария 2EA0 событие AH=0 не вызывает. | EDI = новая запись, BL = вариант/армия, AH = 0 |
| `AH=1` | Основной тик объекта (каждые 2 мировых шага) | `LE:1 0x42BB → 0x430E..0x4346 (обход цепочек всех участников 0..[6C6]-1)` | Кладёт tpl в [0x1C49], [tpl+3..+4] в [0x273F], WRK_base+DAT[+3B] в [0x19C3], AH=1, call [19C3]; после возврата копирует +19 → +1A. | ESI = текущая запись, AH = 1 |
| `AH=2` | Выделение игроком (голос / виджет) | `LE:1 0x6AAA → 0x6ABB..0x6ABD (mov ah, 2; call D182)` | Трамплин D182: 6885 по [ESI] и [ESI+0E] → [EBX+9] + [EDI+3B] → jmp [19C3]. | ESI = выбранный объект [1969], AH = 2 |
| `AH=5` | Проверка допуска посетителя / погрузки | `LE:1 0x8A7F → 0x8A89..0x8A93 (mov ah, 5; call D182)` | Трамплин D182 на целевом объекте (+1C посетителя). | ESI = цель, EDX = посетитель, AH = 5; выход: ZF=1 допущен |
| `AH=6` | Таблица команд / производства / постройки | `LE:1 0x51AC, 0x54B4, 0x58CA (D182) и ИИ 0x22E9E (D19C)` | Трамплин D182 (по записи ESI) или D19C (по паре армия/шаблон в EBX). | ESI = объект, AH = 6; выход: EDX = адрес таблицы в WRK |
| `AH=7` | Передача груза рабочему (древесина / руда) | `LE:1 0x123D3 (worker-grant-timber / выдача мешка руды шахтой)` | Прямой вызов скрипта рабочего через [19C3] / D182 с кодом груза в AL (3=лес, 1/2=руда). | ESI = рабочий, AL = код груза, AH = 7 |
| `AH=8` | Визит контейнера / предмета на земле | `LE:1 0x12406 (вызывается из 902F при подходе юнита к объекту с DAT[+40] & 20000h)` | Трамплин D182 на контейнере/предмете; выход AL = код предмета, ZF = успех. | ESI = контейнер, AH = 8 |

## 3. Сводная таблица 10 кандидатов

| # | Армия:шаблон | Имя | Вход WRK (`DAT[+3B]`) | События `AH` | Службы FS (`ported`/всего) | Объектов на картах (G1) | Место в порте | Готовность |
|---:|---|---|---|---|---|---:|---|---|
| 1 | `ARMY__01.DAT:15` | Рабочий | `0x0A77` (216 B) | `0, 1, 2, 7` | **11/11** | 5 (5) | `SkirmishActionWorld.cs`, `SkirmishMining.cs` | Готов по переводу (параметризация 3 файлов схватки под ARMY__01) |
| 2 | `ARMY__01.DAT:20` | Закованный воин | `0x0F64` (109 B) | `0, 1` | **3/3** | 2 (0) | `SkirmishScenery.cs`, `Skirmish.cs`, `SkirmishRockfall.cs` | Готов по переводу (нужна загрузка G1 в SceneryTemplates + замена ручной анимации) |
| 3 | `ARMY__01.DAT:21` | Тюрьма | `0x0FD1` (92 B) | `0, 1` | **4/4** | 1 (0) | `SkirmishScenery.cs`, `SkirmishBuildingScripts.cs` | Готов по переводу (загрузка G1 + разрешить k=28 и FS:45 в ScriptWorld) |
| 4 | `ARMY__00.DAT:0` | Лагерь | `0x0000` (82 B) | `0, 1` | **2/2** | 44 (44) | `SkirmishHorde.cs` | Готов к подключению сразу (тривиальная обёртка ~5 строк) |
| 5 | `ARMY__02.DAT:14` | Ворота | `0x0D85` (246 B) | `0, 1` | **7/7** | 12 (12) | `SkirmishGates.cs`, `SkirmishEconomy.cs`, `SkirmishBuildingScripts.cs` | Готов к подключению сразу (2 точечные правки: AH=0 и Collapsing) |
| 6 | `ARMY__03.DAT:8` | Ворон | `0x06BA` (96 B) | `0, 1` | **6/6** | 11 (11) | `SkirmishBirds.cs`, `SkirmishActionWorld.cs` | Готов к подключению сразу (чистая обёртка над BirdHandlers) |
| 7 | `ARMY__03.DAT:33` | Кувшин+фантом | `0x2C6D` (155 B) | `0, 1` | **6/6** | 6 (6) | `SkirmishContainers.cs`, `SkirmishRufin.cs`, `SkirmishActionWorld.cs` | Готов к подключению сразу (реальный баг логики: спавн фантома 32 вместо предмета) |
| 8 | `ARMY__02.DAT:20` | Предводитель | `0x10F1` (195 B) | `0, 1, 2, 6` | **12/12** | 4 (4) | `SkirmishActionWorld.cs` | Готов по переводу (подключить 6 готовых коллбэков в SkirmishActionWorld) |
| 9 | `ARMY__02.DAT:16` | Катапульта | `0x0F86` (242 B) | `0, 1, 2, 5` | **12/12** | 17 (17) | `SkirmishActionWorld.cs` | Готов по переводу (подключить 9064 и A758 в SkirmishActionWorld; общий срез с Балистой) |
| 10 | `ARMY__02.DAT:26` | Балиста | `0x1462` (236 B) | `0, 1, 2, 5` | **12/12** | 4 (4) | `SkirmishActionWorld.cs` | Готов по переводу (общий срез с Катапультой, ballista: true) |

## 4. Подробный разбор каждого из 10 кандидатов

### 1. `ARMY__01.DAT:15` — Рабочий (`ARMY__01.WRK 0x0A77..0x0B4F`)

- **G11:** 2.1 (полностью не подключён); пометка `army__01-worker-a77` (`ported`); на картах: **5** (загружено G1: **5**, карты: 3).
- **Таблица шаблона (`DAT`):** `DAT[+3B] = 0x0A77` (совпадает с `templates.json`: `True`), флаги `DAT[+40] = 0x00020300`, запись `54` B, HP `5`, кадр `0x0643`.
- **События `AH`:** `AH=0, AH=1, AH=2, AH=7`.
- **Перевод в порте:** [`OriginalUnitScript.Worker`](../scripts/OriginalObjectScripts.cs) — Обрабатывает все три шаблона рабочего орды: kind=0 (0x0A77, шаблон 15), kind=1 (0x0B4F, шаблон 16, лес), kind=2 (0x0C1C, шаблон 17, руда).
- **Где в порте подключать:** [`BrainHandlers`](../scripts/SkirmishActionWorld.cs); [`AiFellerLed / AiMinerLed / WorkerLed / CarrierLed / OreLed / IdleLed`](../scripts/SkirmishActionWorld.cs); [`ReturnToWorker`](../scripts/SkirmishActionWorld.cs); [`ApplyWorkerTemplate`](../scripts/SkirmishMining.cs).
- **Вызываемые службы `FS`:**

| Слот `FS` | Цель | Статус | Пометка `annotations.json` | Реализация C# |
|---|---|---|---|---|
| `0xD1` | `LE:1:0xBEA7` | `ported` | `le1-widget-follow-bea7` | `OriginalUnitActions.cs` |
| `0x4D` | `LE:1:0xAE3A` | `ported` | `le1-unit-actions-ae3a` | `OriginalUnitActions.cs` |
| `0x109` | `LE:1:0x9E41` | `ported` | `random-streams` | `OriginalAiSquads.cs`, `OriginalForestryRules.cs` |
| `0x1D` | `LE:1:0x81D9` | `ported` | `le1-unit-actions-81d9` | `OriginalUnitActions.cs` |
| `0xDD` | `LE:1:0x90E9` | `ported` | `cx-c71-vitals` | `OriginalCombatRules.cs`, `OriginalWorkerCycle.cs` |
| `0xE1` | `LE:1:0x8227` | `ported` | `le1-unit-actions-8227` | `OriginalUnitActions.cs` |
| `0xED` | `LE:1:0x82C3` | `ported` | `le1-unit-actions-82c3` | `OriginalUnitActions.cs` |
| `0xF1` | `LE:1:0x839F` | `ported` | `le1-unit-actions-839f` | `OriginalUnitActions.cs` |
| `0xF9` | `LE:1:0x84AA` | `ported` | `le1-unit-actions-84aa` | `OriginalUnitActions.cs` |
| `0x11D` | `LE:1:0x86B6` | `ported` | `ore-carrier-controller` | `OriginalOreRules.cs`, `SkirmishMining.cs` |
| `0xE9` | `LE:1:0x8273` | `ported` | `le1-unit-actions-8273` | `OriginalUnitActions.cs` |

- **Ключевые подвызовы `LE:1` / таблицы состояний:** `0x82C3` (`ported`: `le1-unit-actions-82c3`), `0x8273` (`ported`: `le1-unit-actions-8273`), `0x839F` (`ported`: `le1-unit-actions-839f`), `0x84AA` (`ported`: `le1-unit-actions-84aa`), `0x86B6` (`ported`: `ore-carrier-controller`), `0x8659` (`ported`: `le1-unit-actions-8659`), `0x123D3` (`ported`: `worker-grant-timber`).

- **Транзитивно порождаемые скрипты WRK:** `ARMY__01.DAT:16` Носильщик леса орды (0x0B4F) (`0x0B4F..0x0C1C`, `AH=[0, 1, 2]`, все 10 FS-служб `ported`: `True`); `ARMY__01.DAT:17` Носильщик руды орды (0x0C1C) (`0x0C1C..0x0CE3`, `AH=[0, 1, 2]`, все 9 FS-служб `ported`: `True`).

- **Чего не хватает для вызова:** Переводить x86 не нужно (все 11 FS-служб и оба парных носильщика 0x0B4F/0x0C1C уже ported). Нужна параметризация в Skirmish*: (1) снять жёсткий фильтр `ARMY__02.DAT` в предикатах `OreLed`/`AiMinerLed`/`CarrierLed`/`IdleLed`/`WorkerLed`/`AiFellerLed` в `SkirmishActionWorld.cs` и добавить `HordeWorkerHandlers` (`[82C3, 8273, 839F, 84AA, OreHandler]` без 877F) + ветки `0x0B4F`/`0x0C1C` в `BrainHandlers`; (2) при `AH=7` (`123D3`) и возврате носильщика (`ReturnToWorker`, `Skirmish.cs`, `SkirmishMining.cs`) переключать шаблоны `15↔16/17` через `OriginalUnitScript.Worker` (с учётом отличий G29: `+0F=0x1F`, эффекты `0x1B`/`0x1C`, отсутствие `+14=58h/+15=0` при возврате из `0x0B4F`). Для отрисовки также добавить шаблоны 15..17 `ARMY__01` в `tools/prepare_skirmish_frames.py` (G4).
- **Проверка:** `dotnet run --project tests/Northwind.Tests.csproj -- wrk-worker` ; `dotnet run --project tests/Northwind.Tests.csproj -- ai-workers` ; `dotnet run --project tests/Northwind.Tests.csproj -- horde-shot` ; `python3 tools/army01_worker_audit.py --check`.

### 2. `ARMY__01.DAT:20` — Закованный воин (`ARMY__01.WRK 0x0F64..0x0FD1`)

- **G11:** 2.1 (полностью не подключён); пометка `army__01-shackled-f64` (`ported`); на картах: **2** (загружено G1: **0**, карты: 2, 22).
- **Таблица шаблона (`DAT`):** `DAT[+3B] = 0x0F64` (совпадает с `templates.json`: `True`), флаги `DAT[+40] = 0x0000007C`, запись `34` B, HP `20`, кадр `0x0907`.
- **События `AH`:** `AH=0, AH=1`.
- **Перевод в порте:** [`OriginalObjectScripts.Shackled`](../scripts/OriginalObjectScripts.cs) — Также продублирован в OriginalBuildingScripts.Breeder (k=27).
- **Где в порте подключать:** [`SceneryTemplates / InitializeScenery`](../scripts/SkirmishScenery.cs); [`UpdateUnit (ручная ветка 0xf64)`](../scripts/Skirmish.cs); [`TickRockfalls / RockfallWorld`](../scripts/SkirmishRockfall.cs).
- **Чтение полей `FS`:** `FS[0x10]` (счётчик тиков объектов [0x19EA] (обновляется в LE:1 42E1)).
- **Вызываемые службы `FS`:**

| Слот `FS` | Цель | Статус | Пометка `annotations.json` | Реализация C# |
|---|---|---|---|---|
| `0x1D` | `LE:1:0x81D9` | `ported` | `le1-unit-actions-81d9` | `OriginalUnitActions.cs` |
| `0x15` | `LE:1:0x98CC` | `ported` | `object-detach` | `OriginalSpatialRules.cs` |
| `0x45` | `LE:1:0xA758` | `ported` | `castle-create-outer` | `OriginalBuildingLifecycle.cs`, `OriginalObjectAllocator.cs`, `OriginalPoolAllocator.cs` |

- **Транзитивно порождаемые скрипты WRK:** `ARMY__01.DAT:19` Заговоренный (0x0DEF, спавнится при гибели с owner=4, +31=8) (`0x0DEF..0x0F64`, `AH=[0, 1]`, все 13 FS-служб `ported`: `True`).

- **Чего не хватает для вызова:** Переводить x86 не нужно (все 3 FS-службы 81D9/98CC/A758 и порождаемый скрипт ARMY__01:19 0x0DEF полностью ported). Не хватает: (1) добавить `("ARMY__01.DAT", 20)` в `SkirmishScenery.SceneryTemplates` (сейчас 2 объекта в слоте 6 карт 2 и 22 не загружаются по G1); (2) заменить ручной блок анимации `0x907..0x911` в `Skirmish.cs` (строка с `== 0xf64`, который не делает спавн при `+19 <= 0`) на вызов `OriginalObjectScripts.Shackled(world, actor.Record, 1)`; (3) поддержать в `IObjectScriptWorld.Create` создание `ARMY__01:19` (владелец 4, `freed[0x31]=8`). Примечание G4: кадры `0x907..0x911` отсутствуют в атласе (`prepare_skirmish_frames.py` пропустил индекс 20).
- **Проверка:** `dotnet run --project tests/Northwind.Tests.csproj -- scenery-shot` ; `dotnet run --project tests/Northwind.Tests.csproj -- script-kinds` ; `python3 tools/scenario_load_audit.py --check` ; `python3 tools/wrk_wiring_audit.py --check`.

### 3. `ARMY__01.DAT:21` — Тюрьма (`ARMY__01.WRK 0x0FD1..0x102D`)

- **G11:** 2.1 (полностью не подключён); пометка `army__01-spawner-def` (`ported`); на картах: **1** (загружено G1: **0**, карты: 6).
- **Таблица шаблона (`DAT`):** `DAT[+3B] = 0x0FD1` (совпадает с `templates.json`: `True`), флаги `DAT[+40] = 0x0000007C`, запись `34` B, HP `20`, кадр `0x0912`.
- **События `AH`:** `AH=0, AH=1`.
- **Перевод в порте:** [`OriginalBuildingScripts.Run (k=28, Breeder)`](../scripts/OriginalBuildingScripts.cs) — Общий метод Breeder с k=27 (Shackled); при разрушении (+19<=0 → 0xFA) создаёт ARMY__01:19 (owner=4, +31=0x14). Кадры 0x912 (4 шт.) уже есть в атласе (G4).
- **Где в порте подключать:** [`SceneryTemplates / InitializeScenery`](../scripts/SkirmishScenery.cs); [`ConstructionScriptKind`](../scripts/SkirmishBuildingScripts.cs); [`ScriptWorld.Service`](../scripts/SkirmishBuildingScripts.cs).
- **Вызываемые службы `FS`:**

| Слот `FS` | Цель | Статус | Пометка `annotations.json` | Реализация C# |
|---|---|---|---|---|
| `0x1D` | `LE:1:0x81D9` | `ported` | `le1-unit-actions-81d9` | `OriginalUnitActions.cs` |
| `0x8D` | `LE:1:0xCA49` | `ported` | `le1-health-frame-ca49` | `OriginalUnitActions.cs` |
| `0x15` | `LE:1:0x98CC` | `ported` | `object-detach` | `OriginalSpatialRules.cs` |
| `0x45` | `LE:1:0xA758` | `ported` | `castle-create-outer` | `OriginalBuildingLifecycle.cs`, `OriginalObjectAllocator.cs`, `OriginalPoolAllocator.cs` |

- **Транзитивно порождаемые скрипты WRK:** `ARMY__01.DAT:19` Заговоренный (0x0DEF, спавнится при гибели с owner=4, +31=0x14) (`0x0DEF..0x0F64`, `AH=[0, 1]`, все 13 FS-служб `ported`: `True`).

- **Чего не хватает для вызова:** Переводить x86 не нужно (все 4 FS-службы 81D9/CA49/98CC/A758 и порождаемый скрипт ARMY__01:19 0x0DEF полностью ported; кадры Тюрьмы уже есть в атласе). Не хватает: (1) добавить `("ARMY__01.DAT", 21)` в `SkirmishScenery.SceneryTemplates` (1 объект в слоте 6 карты 6 не грузится по G1); (2) разрешить `k == 28` в `SkirmishBuildingScripts.ConstructionScriptKind` (сейчас `k >= 20 and < 29` отсекает `k=28`); (3) добавить `case 0x45:` и свойство `Created` в `SkirmishBuildingScripts.ScriptWorld` (общий спавнер `ARMY__01:19` с `Shackled`).
- **Проверка:** `dotnet run --project tests/Northwind.Tests.csproj -- building-services` ; `dotnet run --project tests/Northwind.Tests.csproj -- script-kinds` ; `python3 tools/scenario_load_audit.py --check` ; `python3 tools/wrk_wiring_audit.py --check`.

### 4. `ARMY__00.DAT:0` — Лагерь (`ARMY__00.WRK 0x0000..0x0052`)

- **G11:** 2.2 (частично подключён); пометка `army00-camp-0` (`ported`); на картах: **44** (загружено G1: **44**, карты: 1, 2, 3, 4, 5, 6, 7, 8, 9, 22).
- **Таблица шаблона (`DAT`):** `DAT[+3B] = 0x0000` (совпадает с `templates.json`: `True`), флаги `DAT[+40] = 0x000C807C`, запись `40` B, HP `1`, кадр `0x0000`.
- **События `AH`:** `AH=0, AH=1`.
- **Перевод в порте:** [`OriginalObjectScripts.Camp / CampInit`](../scripts/OriginalObjectScripts.cs) — AH=0 вызывает CampInit (FS:109 = 9E41), AH=1 — прямой переход jmp FS:131 (LE:1 11943 = OriginalCamp.Step).
- **Где в порте подключать:** [`TickCamps`](../scripts/SkirmishHorde.cs); [`SkirmishCampWorld.Create`](../scripts/SkirmishHorde.cs).
- **Вызываемые службы `FS`:**

| Слот `FS` | Цель | Статус | Пометка `annotations.json` | Реализация C# |
|---|---|---|---|---|
| `0x109` | `LE:1:0x9E41` | `ported` | `random-streams` | `OriginalAiSquads.cs`, `OriginalForestryRules.cs` |
| `0x131` | `LE:1:0x11943` | `ported` | `horde-camp-11943` | `OriginalCamp.cs` |

- **Чего не хватает для вызова:** Ничего переводить не нужно — логика `AH=0` (`CampInit`) и `AH=1` (`OriginalCamp.Step` = `LE:1 11943`) уже работает в `SkirmishHorde.cs`! Единственное расхождение с G11: `TickCamps()` зовёт `OriginalCamp.Step(_campWorld, camp)` напрямую вместо единого входа `OriginalObjectScripts.Camp(w, camp, 1)`. Достаточно добавить 4-строчный `CampScriptWorld : StubObjectScriptWorld` с `Jump131() => OriginalCamp.Step(_campWorld!, camp)` и `Random()`.
- **Проверка:** `dotnet run --project tests/Northwind.Tests.csproj -- horde-shot` ; `dotnet run --project tests/Northwind.Tests.csproj -- original-campaign` ; `python3 tools/wrk_wiring_audit.py --check`.

### 5. `ARMY__02.DAT:14` — Ворота (`ARMY__02.WRK 0x0D85..0x0E7B`)

- **G11:** 2.2 (частично подключён); пометка `wrk2-gate-d85` (`ported`); на картах: **12** (загружено G1: **12**, карты: 3, 5, 6, 8).
- **Таблица шаблона (`DAT`):** `DAT[+3B] = 0x0D85` (совпадает с `templates.json`: `True`), флаги `DAT[+40] = 0x00000778`, запись `36` B, HP `50`, кадр `0x065D`.
- **События `AH`:** `AH=0, AH=1`.
- **Перевод в порте:** [`OriginalBuildingScripts.Run (k=15, Script7A0)`](../scripts/OriginalBuildingScripts.cs) — Покрывает и ARMY__01:11 (k=5, 0x07A0), и ARMY__02:14 (k=15, 0x0D85). Все 7 FS-служб уже подключены в SkirmishBuildingScripts.ScriptWorld.
- **Где в порте подключать:** [`TickGate`](../scripts/SkirmishGates.cs); [`TickGates`](../scripts/SkirmishEconomy.cs); [`BuildIndex`](../scripts/SkirmishEconomy.cs); [`TailLed`](../scripts/SkirmishBuildingScripts.cs).
- **Вызываемые службы `FS`:**

| Слот `FS` | Цель | Статус | Пометка `annotations.json` | Реализация C# |
|---|---|---|---|---|
| `0x8D` | `LE:1:0xCA49` | `ported` | `le1-health-frame-ca49` | `OriginalUnitActions.cs` |
| `0x1D` | `LE:1:0x81D9` | `ported` | `le1-unit-actions-81d9` | `OriginalUnitActions.cs` |
| `0x19` | `LE:1:0x9727` | `ported` | `le1-effect-pool-96cd` | `OriginalEffectPool.cs` |
| `0x91` | `LE:1:0xD5B1` | `ported` | `le1-gate-d5b1` | `OriginalGateMotion.cs`, `SkirmishGates.cs` |
| `0x95` | `LE:1:0xD61D` | `ported` | `le1-gate-d5b1` | `OriginalGateMotion.cs`, `SkirmishGates.cs` |
| `0xC1` | `LE:1:0xD689` | `ported` | `le1-gate-d5b1` | `OriginalGateMotion.cs`, `SkirmishGates.cs` |
| `0x15` | `LE:1:0x98CC` | `ported` | `object-detach` | `OriginalSpatialRules.cs` |

- **Чего не хватает для вызова:** Переводить x86 не нужно — `TickGate` уже вызывает `OriginalBuildingScripts.Run(..., 1, 0, kind, ...)` для живых ворот! Остались два реальных пробела: (1) `SkirmishEconomy.TickGates` фильтрует `a.Alive` без `|| a.Collapsing`, поэтому при `+19 <= 0` разрушенные ворота не доходят до ветки `0xE53..0xE62` (отсчёт `FF..FA → FS:15` удаление) и `TailLed` исключает `k is 5 or 15`; (2) `SkirmishEconomy.BuildIndex` для `index == 14` зовёт `MarkConstruction` (`+14=0x81`), а не `OriginalBuildingScripts.Run(..., ah: 0, ..., 15, ...)` (`+0F=4, +0C=0x0A, +14=0x84`).
- **Проверка:** `dotnet run --project tests/Northwind.Tests.csproj -- building-services` ; `dotnet run --project tests/Northwind.Tests.csproj -- original-buildings` ; `python3 tools/wrk_wiring_audit.py --check`.

### 6. `ARMY__03.DAT:8` — Ворон (`ARMY__03.WRK 0x06BA..0x071A`)

- **G11:** 2.2 (частично подключён); пометка `army03-raven-6ba` (`ported`); на картах: **11** (загружено G1: **11**, карты: 4, 7, 8, 9).
- **Таблица шаблона (`DAT`):** `DAT[+3B] = 0x06BA` (совпадает с `templates.json`: `True`), флаги `DAT[+40] = 0x00100000`, запись `50` B, HP `7`, кадр `0x01B7`.
- **События `AH`:** `AH=0, AH=1`.
- **Перевод в порте:** [`OriginalObjectScripts.Raven`](../scripts/OriginalObjectScripts.cs) — AH=0: +0F=7, +2D=(+2D & 0x0F)|0x60; AH=1: Redraw (81D9), Vitals (90E9), Actions (8227 с [12B29, 12AE1, 12BA3]).
- **Где в порте подключать:** [`AddBird`](../scripts/SkirmishBirds.cs); [`OriginalBrainUpdate / BirdHandlers`](../scripts/SkirmishActionWorld.cs).
- **Вызываемые службы `FS`:**

| Слот `FS` | Цель | Статус | Пометка `annotations.json` | Реализация C# |
|---|---|---|---|---|
| `0x1D` | `LE:1:0x81D9` | `ported` | `le1-unit-actions-81d9` | `OriginalUnitActions.cs` |
| `0xDD` | `LE:1:0x90E9` | `ported` | `cx-c71-vitals` | `OriginalCombatRules.cs`, `OriginalWorkerCycle.cs` |
| `0xE1` | `LE:1:0x8227` | `ported` | `le1-unit-actions-8227` | `OriginalUnitActions.cs` |
| `0x15F` | `LE:1:0x12AE1` | `ported` | `le1-animal-12ae1` | `OriginalUnitActions.cs` |
| `0x173` | `LE:1:0x12BA3` | `ported` | `le1-animal-12ba3` | `OriginalUnitActions.cs` |
| `0x177` | `LE:1:0x12B29` | `ported` | `le1-animal-12b29` | `OriginalUnitActions.cs` |

- **Ключевые подвызовы `LE:1` / таблицы состояний:** `0x12B29` (`ported`: `le1-animal-12b29`), `0x12AE1` (`ported`: `le1-animal-12ae1`), `0x12BA3` (`ported`: `le1-animal-12ba3`).

- **Чего не хватает для вызова:** Переводить x86 не нужно — все 6 FS-служб (`81D9, 90E9, 8227, 12B29, 12AE1, 12BA3`) уже работают через `BirdHandlers`. Не хватает только замены дублирующих строк на вызов обёртки: в `SkirmishBirds.AddBird` заменить ручное `record[0x0f]=7; record[0x2d]|=0x60` на `OriginalObjectScripts.Raven(world, record, 0)`, а в `OriginalBrainUpdate` для `IsRaven(actor)` прогонять `Redraw`/`Vitals`/`Actions` через `OriginalObjectScripts.Raven(..., 1)`.
- **Проверка:** `dotnet run --project tests/Northwind.Tests.csproj -- bird-shot` ; `python3 tools/wrk_wiring_audit.py --check`.

### 7. `ARMY__03.DAT:33` — Кувшин+фантом (`ARMY__03.WRK 0x2C6D..0x2D08`)

- **G11:** 2.2 (частично подключён); пометка `army03-jugphantom-2c6d` (`ported`); на картах: **6** (загружено G1: **6**, карты: 1, 2, 4, 7, 8, 9).
- **Таблица шаблона (`DAT`):** `DAT[+3B] = 0x2C6D` (совпадает с `templates.json`: `True`), флаги `DAT[+40] = 0x0002007C`, запись `50` B, HP `1`, кадр `0x0110`.
- **События `AH`:** `AH=0, AH=1`.
- **Перевод в порте:** [`OriginalObjectScripts.JugPhantom (+ Phantom32 / Phantom32Idle)`](../scripts/OriginalObjectScripts.cs) — Разбитый кувшин 33 не выдаёт предмет (AH=8 → AL=1), а освобождает скрытого фантома ARMY__03:32 (WRK 0x2BA7) последнего участника и кидает эффект пыли 7.
- **Где в порте подключать:** [`IsContainer / TickContainers / VisitWorld`](../scripts/SkirmishContainers.cs); [`SpawnPhantom`](../scripts/SkirmishRufin.cs); [`BrainHandlers / 12406`](../scripts/SkirmishActionWorld.cs).
- **Чтение полей `FS`:** `FS[0x142]` (число участников сценария [0x6C6]).
- **Вызываемые службы `FS`:**

| Слот `FS` | Цель | Статус | Пометка `annotations.json` | Реализация C# |
|---|---|---|---|---|
| `0x1D` | `LE:1:0x81D9` | `ported` | `le1-unit-actions-81d9` | `OriginalUnitActions.cs` |
| `0x19B` | `LE:1:0x43E5` | `ported` | `occupancy-write-wrapper` | `OriginalOccupancyMap.cs` |
| `0x187` | `LE:1:0x10AD2` | `ported` | `free-spot-10ad2` | `OriginalCreationPlacement.cs`, `SkirmishAi.cs` |
| `0x45` | `LE:1:0xA758` | `ported` | `castle-create-outer` | `OriginalBuildingLifecycle.cs`, `OriginalObjectAllocator.cs`, `OriginalPoolAllocator.cs` |
| `0x19` | `LE:1:0x9727` | `ported` | `le1-effect-pool-96cd` | `OriginalEffectPool.cs` |
| `0x15` | `LE:1:0x98CC` | `ported` | `object-detach` | `OriginalSpatialRules.cs` |

- **Транзитивно порождаемые скрипты WRK:** `ARMY__03.DAT:32` Скрытый фантом (0x2BA7, OriginalObjectScripts.Phantom32 / Phantom32Idle) (`0x2BA7..0x2C6D`, `AH=[0, 1]`, все 11 FS-служб `ported`: `True`).

- **Чего не хватает для вызова:** Переводить x86 не нужно — и `JugPhantom`, и порождаемый `Phantom32`/`Phantom32Idle`, и все их FS-службы (`81D9, 43E5, 10AD2, A758, 9727, 98CC, AE3A, 9E41, 90E9, 8227, 8273, 6877, D895, 82C3, 839F, 878D`) уже `ported`! Сейчас в `SkirmishContainers.cs` кувшин 33 ошибочно включён в `OriginalContainer.Step`, из-за чего он ведёт себя как обычный кувшин и никогда не выпускает фантома. Нужно: (1) в `TickContainers` для `TemplateIndex == 33` вызывать `OriginalObjectScripts.JugPhantom(new JugPhantomWorld(...), container.Record, 1)` (в `VisitWorld`/`12406` возвращать `(1, false)`); (2) в `SpawnPhantom` поддержать `template == 32` (вызов `OriginalObjectScripts.Phantom32(..., 0)`); (3) в `BrainHandlers` добавить таблицу `[Phantom32Idle, 8273, 839F, 878D]` для `ARMY__03:32`.
- **Проверка:** `dotnet run --project tests/Northwind.Tests.csproj -- scenery-shot` ; `python3 tools/wrk_wiring_audit.py --check`.

### 8. `ARMY__02.DAT:20` — Предводитель (`ARMY__02.WRK 0x10F1..0x11B4`)

- **G11:** 2.2 (частично подключён); пометка `army__02-leader-10f1` (`ported`); на картах: **4** (загружено G1: **4**, карты: 1, 7, 9, 21).
- **Таблица шаблона (`DAT`):** `DAT[+3B] = 0x10F1` (совпадает с `templates.json`: `True`), флаги `DAT[+40] = 0x00200F00`, запись `54` B, HP `50`, кадр `0x011E`.
- **События `AH`:** `AH=0, AH=1, AH=2, AH=6`.
- **Перевод в порте:** [`OriginalObjectScripts.Leader / LeaderContinuation`](../scripts/OriginalObjectScripts.cs) — Перед 8227 зовёт FS:13E (89F1); своя таблица состояний [LeaderContinuation(116E → FS:1AF=8A54), 8273, 839F, empty, 1197(FS:51=AFDB, EDX=6)]; AH=6 → 0x11A8.
- **Где в порте подключать:** [`BrainHandlers (сейчас 0x10f1 → StandardUnitHandlers)`](../scripts/SkirmishActionWorld.cs); [`OriginalBrainUpdate`](../scripts/SkirmishActionWorld.cs); [`SkirmishActionWorld.Call / PartOf / SetG1CCB`](../scripts/SkirmishActionWorld.cs).
- **Вызываемые службы `FS`:**

| Слот `FS` | Цель | Статус | Пометка `annotations.json` | Реализация C# |
|---|---|---|---|---|
| `0xD1` | `LE:1:0xBEA7` | `ported` | `le1-widget-follow-bea7` | `OriginalUnitActions.cs` |
| `0x4D` | `LE:1:0xAE3A` | `ported` | `le1-unit-actions-ae3a` | `OriginalUnitActions.cs` |
| `0x109` | `LE:1:0x9E41` | `ported` | `random-streams` | `OriginalAiSquads.cs`, `OriginalForestryRules.cs` |
| `0x1D` | `LE:1:0x81D9` | `ported` | `le1-unit-actions-81d9` | `OriginalUnitActions.cs` |
| `0xDD` | `LE:1:0x90E9` | `ported` | `cx-c71-vitals` | `OriginalCombatRules.cs`, `OriginalWorkerCycle.cs` |
| `0x13E` | `LE:1:0x89F1` | `ported` | `le1-unit-actions-89f1` | `OriginalUnitActions.cs` |
| `0xE1` | `LE:1:0x8227` | `ported` | `le1-unit-actions-8227` | `OriginalUnitActions.cs` |
| `0x1AF` | `LE:1:0x8A54` | `ported` | `le1-unit-actions-8a54` | `OriginalUnitActions.cs` |
| `0xE9` | `LE:1:0x8273` | `ported` | `le1-unit-actions-8273` | `OriginalUnitActions.cs` |
| `0xED` | `LE:1:0x82C3` | `ported` | `le1-unit-actions-82c3` | `OriginalUnitActions.cs` |
| `0xF1` | `LE:1:0x839F` | `ported` | `le1-unit-actions-839f` | `OriginalUnitActions.cs` |
| `0x51` | `LE:1:0xAFDB` | `ported` | `cx-c42-afdb` | `OriginalPlacementEntries.cs` |

- **Ключевые подвызовы `LE:1` / таблицы состояний:** `0x89F1` (`ported`: `le1-unit-actions-89f1`), `0x1ECA0` (`ported`: `ai-first-object-1eca0`), `0x22E46` (`ported`: `ai-22e46`), `0xBE2E` (`ported`: `le1-unit-actions-be2e`), `0x8A54` (`ported`: `le1-unit-actions-8a54`), `0x12588` (`ported`: `items-drop-all-12588`), `0x4473` (`ported`: `le1-pending-event-4473`), `0xAFDB` (`ported`: `cx-c42-afdb`), `0x8273` (`ported`: `le1-unit-actions-8273`), `0x839F` (`ported`: `le1-unit-actions-839f`).

- **Чего не хватает для вызова:** Переводить x86 не нужно — `Leader`, `LeaderContinuation`, `F89F1`, `F8A54`, `FBE2E`, `F4473`, `1ECA0`, `22E46`, `12588`, `AFDB` уже `ported`! Сейчас `SkirmishActionWorld.cs` гоняет `0x10F1` через `StandardUnitHandlers`, минуя `F89F1` (флаги кнопок замка/инвентаря `+0F`), `LeaderContinuation` → `F8A54` (сброс инвентаря `12588`, обнуление `[1CCB]` и проверка миссии `4473` при гибели предводителя) и состояние 4 (`AFDB(6)` постройка замка). В `SkirmishActionWorld` нужно подключить 6 готовых коллбэков: `PartOf(owner)` (вернуть `_participants[owner]`), `SetG1CCB`, и `case` для `0x1eca0`, `0x22e46`, `0x12588` (`battle.DropItems`), `0xafdb`.
- **Проверка:** `dotnet run --project tests/Northwind.Tests.csproj -- campaign-leaders` ; `dotnet run --project tests/Northwind.Tests.csproj -- campaign-roles` ; `python3 tools/wrk_wiring_audit.py --check`.

### 9. `ARMY__02.DAT:16` — Катапульта (`ARMY__02.WRK 0x0F86..0x1078`)

- **G11:** 2.2 (частично подключён); пометка `army__02-unit-f86` (`ported`); на картах: **17** (загружено G1: **17**, карты: 5, 6, 8).
- **Таблица шаблона (`DAT`):** `DAT[+3B] = 0x0F86` (совпадает с `templates.json`: `True`), флаги `DAT[+40] = 0x00010A11`, запись `51` B, HP `10`, кадр `0x06D2`.
- **События `AH`:** `AH=0, AH=1, AH=2, AH=5`.
- **Перевод в порте:** [`OriginalObjectScripts.Siege (ballista: false)`](../scripts/OriginalObjectScripts.cs) — Также продублирован в OriginalBuildingScripts.Unit20 (k=20), через который AH=5 уже подключён в SkirmishActionWorld.ScriptCall.
- **Где в порте подключать:** [`BrainHandlers (0xf86 → CavalryUnitHandlers)`](../scripts/SkirmishActionWorld.cs); [`OriginalBrainUpdate`](../scripts/SkirmishActionWorld.cs); [`ScriptCall (AH=5 уже подключён)`](../scripts/SkirmishActionWorld.cs).
- **Вызываемые службы `FS`:**

| Слот `FS` | Цель | Статус | Пометка `annotations.json` | Реализация C# |
|---|---|---|---|---|
| `0xD1` | `LE:1:0xBEA7` | `ported` | `le1-widget-follow-bea7` | `OriginalUnitActions.cs` |
| `0x71` | `LE:1:0x68BD` | `ported` | `dat-template-lookup` | `OriginalAiSquads.cs` |
| `0x4D` | `LE:1:0xAE3A` | `ported` | `le1-unit-actions-ae3a` | `OriginalUnitActions.cs` |
| `0x109` | `LE:1:0x9E41` | `ported` | `random-streams` | `OriginalAiSquads.cs`, `OriginalForestryRules.cs` |
| `0x19` | `LE:1:0x9727` | `ported` | `le1-effect-pool-96cd` | `OriginalEffectPool.cs` |
| `0x1D` | `LE:1:0x81D9` | `ported` | `le1-unit-actions-81d9` | `OriginalUnitActions.cs` |
| `0xDD` | `LE:1:0x90E9` | `ported` | `cx-c71-vitals` | `OriginalCombatRules.cs`, `OriginalWorkerCycle.cs` |
| `0x115` | `LE:1:0x8917` | `ported` | `le1-unit-actions-8917` | `OriginalUnitActions.cs` |
| `0xE1` | `LE:1:0x8227` | `ported` | `le1-unit-actions-8227` | `OriginalUnitActions.cs` |
| `0xED` | `LE:1:0x82C3` | `ported` | `le1-unit-actions-82c3` | `OriginalUnitActions.cs` |
| `0xF1` | `LE:1:0x839F` | `ported` | `le1-unit-actions-839f` | `OriginalUnitActions.cs` |
| `0xE9` | `LE:1:0x8273` | `ported` | `le1-unit-actions-8273` | `OriginalUnitActions.cs` |

- **Ключевые подвызовы `LE:1` / таблицы состояний:** `0x8917` (`ported`: `le1-unit-actions-8917`), `0x8C98` (`ported`: `visit-8c98`), `0xC4CD` (`ported`: `le1-unit-actions-c4cd`), `0xCAEE` (`ported`: `le1-unit-actions-caee`), `0xD1BA` (`ported`: `le1-object-transfer-d1ba`), `0x9064` (`ported`: `le1-spot-9064`), `0xA758` (`ported`: `castle-create-outer`), `0x82C3` (`ported`: `le1-unit-actions-82c3`), `0x8273` (`ported`: `le1-unit-actions-8273`), `0x839F` (`ported`: `le1-unit-actions-839f`).

- **Чего не хватает для вызова:** Переводить x86 не нужно — `Siege`, `F8917` (посадка/высадка экипажа), `FC4CD`, `FCAEE`, `D1BA`, `OriginalSpotFinder` (`9064`), `A758` и `AH=5` уже `ported` (а `AH=5` уже подключён в `ScriptCall`)! Сейчас `OriginalBrainUpdate` минует `Siege(..., 1)`: не бросаются обломки `0x16/0x17/0x18` при гибели, не вызывается `F8917` и не блокируется `8227` при `+31 == 0xFF` (пустая осадная машина). В `SkirmishActionWorld.Call` уже есть `8C98`, `D1BA` и делегаты `F8917`/`FC4CD`/`FCAEE`; нужно добавить только `case 0x9064:` (`OriginalSpotFinder.Find`) и `case 0xa758:` (создание высаженного экипажа) и вызывать `OriginalObjectScripts.Siege`.
- **Проверка:** `dotnet run --project tests/Northwind.Tests.csproj -- script-kinds` ; `dotnet run --project tests/Northwind.Tests.csproj -- brain-perf` ; `python3 tools/wrk_wiring_audit.py --check`.

### 10. `ARMY__02.DAT:26` — Балиста (`ARMY__02.WRK 0x1462..0x154E`)

- **G11:** 2.2 (частично подключён); пометка `army02-ballista-1462` (`ported`); на картах: **4** (загружено G1: **4**, карты: 5).
- **Таблица шаблона (`DAT`):** `DAT[+3B] = 0x1462` (совпадает с `templates.json`: `True`), флаги `DAT[+40] = 0x00010A11`, запись `51` B, HP `10`, кадр `0x0B34`.
- **События `AH`:** `AH=0, AH=1, AH=2, AH=5`.
- **Перевод в порте:** [`OriginalObjectScripts.Siege (ballista: true)`](../scripts/OriginalObjectScripts.cs) — Также продублирован в OriginalBuildingScripts.Unit20 (k=21, noMiddle: true). Воспроизводит баг оригинала 14D7..14E0 (пропущен call fs:[0x19] для эффекта 0x17). AH=5 уже подключён в ScriptCall.
- **Где в порте подключать:** [`BrainHandlers (0x1462 → CavalryUnitHandlers)`](../scripts/SkirmishActionWorld.cs); [`OriginalBrainUpdate`](../scripts/SkirmishActionWorld.cs); [`ScriptCall (AH=5 уже подключён)`](../scripts/SkirmishActionWorld.cs).
- **Вызываемые службы `FS`:**

| Слот `FS` | Цель | Статус | Пометка `annotations.json` | Реализация C# |
|---|---|---|---|---|
| `0xD1` | `LE:1:0xBEA7` | `ported` | `le1-widget-follow-bea7` | `OriginalUnitActions.cs` |
| `0x71` | `LE:1:0x68BD` | `ported` | `dat-template-lookup` | `OriginalAiSquads.cs` |
| `0x4D` | `LE:1:0xAE3A` | `ported` | `le1-unit-actions-ae3a` | `OriginalUnitActions.cs` |
| `0x109` | `LE:1:0x9E41` | `ported` | `random-streams` | `OriginalAiSquads.cs`, `OriginalForestryRules.cs` |
| `0x19` | `LE:1:0x9727` | `ported` | `le1-effect-pool-96cd` | `OriginalEffectPool.cs` |
| `0x1D` | `LE:1:0x81D9` | `ported` | `le1-unit-actions-81d9` | `OriginalUnitActions.cs` |
| `0xDD` | `LE:1:0x90E9` | `ported` | `cx-c71-vitals` | `OriginalCombatRules.cs`, `OriginalWorkerCycle.cs` |
| `0x115` | `LE:1:0x8917` | `ported` | `le1-unit-actions-8917` | `OriginalUnitActions.cs` |
| `0xE1` | `LE:1:0x8227` | `ported` | `le1-unit-actions-8227` | `OriginalUnitActions.cs` |
| `0xED` | `LE:1:0x82C3` | `ported` | `le1-unit-actions-82c3` | `OriginalUnitActions.cs` |
| `0xF1` | `LE:1:0x839F` | `ported` | `le1-unit-actions-839f` | `OriginalUnitActions.cs` |
| `0xE9` | `LE:1:0x8273` | `ported` | `le1-unit-actions-8273` | `OriginalUnitActions.cs` |

- **Ключевые подвызовы `LE:1` / таблицы состояний:** `0x8917` (`ported`: `le1-unit-actions-8917`), `0x8C98` (`ported`: `visit-8c98`), `0xC4CD` (`ported`: `le1-unit-actions-c4cd`), `0xCAEE` (`ported`: `le1-unit-actions-caee`), `0xD1BA` (`ported`: `le1-object-transfer-d1ba`), `0x9064` (`ported`: `le1-spot-9064`), `0xA758` (`ported`: `castle-create-outer`), `0x82C3` (`ported`: `le1-unit-actions-82c3`), `0x8273` (`ported`: `le1-unit-actions-8273`), `0x839F` (`ported`: `le1-unit-actions-839f`).

- **Чего не хватает для вызова:** Идентична Катапульте (`0x0F86`), подключается тем же срезом с флагом `ballista: true` (все FS-службы `ported`, `AH=5` уже подключён в `ScriptCall`, нужны `case 0x9064:` и `case 0xa758:` в `SkirmishActionWorld.Call`).
- **Проверка:** `dotnet run --project tests/Northwind.Tests.csproj -- script-kinds` ; `dotnet run --project tests/Northwind.Tests.csproj -- brain-perf` ; `python3 tools/wrk_wiring_audit.py --check`.

## 5. Бонус: оставшиеся 8 боевых шаблонов из G11 §2.2 (единый `OriginalUnitScript.Run`)

Чтобы покрыть все **18** не полностью подключённых шаблонов на 12 картах из [wrk-wiring-audit.md](wrk-wiring-audit.md) §2.1–2.2, ниже сведены 8 стандартных/кавалерийских юнитов. Все 8 используют один перевод [`OriginalUnitScript.Run`](../scripts/OriginalObjectScripts.cs) (`AH=0`: `+0F=0x0F`/`0x07`, `FS:4D`, `FS:109`; `AH=1`: `FS:1D`, `FS:DD`, `FS:E1`; `AH=2`: `FS:D1`) и уже ведутся в `scripts/SkirmishActionWorld.cs (OriginalBrainUpdate / StandardUnitHandlers / CavalryUnitHandlers)`:

| Армия:шаблон | Имя | Вход WRK | Кавалерия (`horseman`) | События `AH` | FS (`ported`) | Объектов на картах |
|---|---|---|---|---|---:|---:|
| `ARMY__01.DAT:1` | Лучник | `0x007F` | `False` | `0, 1, 2` | 10/10 | 27 |
| `ARMY__01.DAT:5` | Мавр | `0x0000` | `False` | `0, 1, 2` | 10/10 | 10 |
| `ARMY__01.DAT:7` | Всадник | `0x04F0` | `True` | `0, 1, 2` | 9/9 | 6 |
| `ARMY__01.DAT:12` | Поджигатель | `0x007F` | `False` | `0, 1, 2` | 10/10 | 12 |
| `ARMY__02.DAT:0` | Ополченец | `0x0000` | `False` | `0, 1, 2` | 10/10 | 128 |
| `ARMY__02.DAT:1` | Лучник | `0x007F` | `False` | `0, 1, 2` | 10/10 | 125 |
| `ARMY__02.DAT:18` | Рыцарь | `0x0000` | `False` | `0, 1, 2` | 10/10 | 46 |
| `ARMY__02.DAT:21` | Всадник | `0x11B4` | `True` | `0, 1, 2` | 9/9 | 13 |

## 6. Готовые к подключению (отдельный список с командами проверки)

Все 10 кандидатов не требуют новых x86-переводов, но различаются объёмом обвязки в `scripts/Skirmish*.cs`. Ниже — порядок от минимальных «готовых прямо сейчас» срезов к срезам с коллбэками/загрузчиком:

### 6.1. Готовы к подключению прямо сейчас (нулевые зависимости, ~5–40 строк C#)

| Порядок | Кандидат | Суть подключения | Команды проверки |
|---:|---|---|---|
| 1 | `ARMY__00.DAT:0` Лагерь (`0x0000`) | Добавить CampScriptWorld : StubObjectScriptWorld (Jump131 → OriginalCamp.Step, Random → NextRandomByte) и вызывать OriginalObjectScripts.Camp(w, camp, 1) в TickCamps (и ah=0 при создании маяка). | `dotnet run --project tests/Northwind.Tests.csproj -- horde-shot && dotnet run --project tests/Northwind.Tests.csproj -- original-campaign && python3 tools/wrk_wiring_audit.py --check` |
| 2 | `ARMY__02.DAT:14` Ворота (`0x0D85`) | Для index==14 в BuildIndex инициализировать запись через OriginalBuildingScripts.Run(..., ah: 0, ..., 15, ...); в TickGates тикать (a.Alive || a.Collapsing) с вызовом ObjectUpdated(gate) и разрешить k=5/15 в TailLed. | `dotnet run --project tests/Northwind.Tests.csproj -- building-services && dotnet run --project tests/Northwind.Tests.csproj -- original-buildings && python3 tools/wrk_wiring_audit.py --check` |
| 3 | `ARMY__03.DAT:8` Ворон (`0x06BA`) | Для IsRaven вызывать OriginalObjectScripts.Raven(world, record, 0) в AddBird и OriginalObjectScripts.Raven(ravenWorld, actor.Record, 1) в OriginalBrainUpdate (где Actions() вызывает F8227(..., BirdHandlers)). | `dotnet run --project tests/Northwind.Tests.csproj -- bird-shot && python3 tools/wrk_wiring_audit.py --check` |
| 4 | `ARMY__03.DAT:33` Кувшин+фантом (`0x2C6D`) | Вывести ARMY__03:33 из OriginalContainer.Step на OriginalObjectScripts.JugPhantom(world, r, 1) (в AH=8 возвращать AL=1, ZF=0); поддержать спавн ARMY__03:32 через OriginalObjectScripts.Phantom32(..., 0) и добавить Phantom32Idle в BrainHandlers. | `dotnet run --project tests/Northwind.Tests.csproj -- scenery-shot && python3 tools/wrk_wiring_audit.py --check` |

### 6.2. Готовы по переводу (требуется подключение готовых коллбэков / загрузчика G1)

| Порядок | Кандидат | Что подключить в `Skirmish*.cs` | Команды проверки |
|---:|---|---|---|
| 1 | `ARMY__01.DAT:20` Закованный воин (`0x0F64`) | Добавить ("ARMY__01.DAT", 20) в SceneryTemplates (разрешить атаку и таймер разрушения); заменить ручное листание 0x907..0x911 в Skirmish.cs на OriginalObjectScripts.Shackled(world, actor.Record, 1) со спавном ARMY__01:19 (owner=4, +31=8). | `dotnet run --project tests/Northwind.Tests.csproj -- scenery-shot && dotnet run --project tests/Northwind.Tests.csproj -- script-kinds && python3 tools/scenario_load_audit.py --check && python3 tools/wrk_wiring_audit.py --check` |
| 2 | `ARMY__01.DAT:21` Тюрьма (`0x0FD1`) | Добавить ("ARMY__01.DAT", 21) в SceneryTemplates; в ConstructionScriptKind разрешить k=28 (и тикать в TickBuildingScripts, вкл. Collapsing); добавить case 0x45 в ScriptWorld.Service для создания ARMY__01:19 (owner=4, +31=0x14). | `dotnet run --project tests/Northwind.Tests.csproj -- building-services && dotnet run --project tests/Northwind.Tests.csproj -- script-kinds && python3 tools/scenario_load_audit.py --check && python3 tools/wrk_wiring_audit.py --check` |
| 3 | `ARMY__02.DAT:16` Катапульта (`0x0F86`) | Для ARMY__02 0x0F86 и 0x1462 прогонять тик через OriginalObjectScripts.Siege(world, actor.Record, 1, 0, ballista) (бросая эффекты 0x16..0x18 через RequestEffect, вызывая F8917 и не вызывая F8227 при +31==0xFF); добавить case 0x9064 и case 0xa758 в Call. | `dotnet run --project tests/Northwind.Tests.csproj -- script-kinds && dotnet run --project tests/Northwind.Tests.csproj -- brain-perf && python3 tools/wrk_wiring_audit.py --check` |
| 4 | `ARMY__02.DAT:26` Балиста (`0x1462`) | Подключается одним срезом с Катапультой (0x0F86): вызов OriginalObjectScripts.Siege(..., ballista: true) при offset == 0x1462. | `dotnet run --project tests/Northwind.Tests.csproj -- script-kinds && dotnet run --project tests/Northwind.Tests.csproj -- brain-perf && python3 tools/wrk_wiring_audit.py --check` |
| 5 | `ARMY__02.DAT:20` Предводитель (`0x10F1`) | Выделить LeaderHandlers ([LeaderZero→LeaderContinuation, 8273, 839F, empty, LeaderBuild→AFDB(6)]), прогонять 0x10F1 через OriginalObjectScripts.Leader(..., 1) (вызывая F89F1), подключить PartOf, SetG1CCB и case 0x1eca0/0x22e46/0x12588/0xafdb в Call. | `dotnet run --project tests/Northwind.Tests.csproj -- campaign-leaders && dotnet run --project tests/Northwind.Tests.csproj -- campaign-roles && python3 tools/wrk_wiring_audit.py --check` |
| 6 | `ARMY__01.DAT:15` Рабочий (`0x0A77`) | Разрешить ARMY__01.DAT (0x0A77/0x0B4F/0x0C1C) в предикатах и BrainHandlers (таблица без 877F), в ReturnToWorker и 123D3 вызывать OriginalUnitScript.Worker для ARMY__01 (шаблоны 15/16/17, эффекты 0x1B/0x1C; детали в docs/army01-worker-audit.md). | `dotnet run --project tests/Northwind.Tests.csproj -- wrk-worker && dotnet run --project tests/Northwind.Tests.csproj -- ai-workers && dotnet run --project tests/Northwind.Tests.csproj -- horde-shot && python3 tools/army01_worker_audit.py --check` |

## Что сделать Claude

Ниже — конкретные срезы подключения в рекомендуемом порядке (от самых безопасных к более крупным). Новых переводов x86 не требуется; везде вызываются уже перенесённые методы `OriginalObjectScripts`, `OriginalBuildingScripts`, `OriginalUnitScript` и `OriginalUnitActions`.

| Срез | Файл | Метод | Точное изменение | Чем проверить |
|---:|---|---|---|---|
| 1. ARMY__00.DAT:0 (Лагерь) | `scripts/SkirmishHorde.cs` | `TickCamps, SkirmishCampWorld.Create` | Добавить CampScriptWorld : StubObjectScriptWorld (Jump131 → OriginalCamp.Step, Random → NextRandomByte) и вызывать OriginalObjectScripts.Camp(w, camp, 1) в TickCamps (и ah=0 при создании маяка). | `dotnet run --project tests/Northwind.Tests.csproj -- horde-shot`; `dotnet run --project tests/Northwind.Tests.csproj -- original-campaign`; `python3 tools/wrk_wiring_audit.py --check` |
| 2. ARMY__02.DAT:14 (Ворота) | `scripts/SkirmishEconomy.cs, scripts/SkirmishGates.cs, scripts/SkirmishBuildingScripts.cs` | `BuildIndex, TickGates, TickGate, TailLed` | Для index==14 в BuildIndex инициализировать запись через OriginalBuildingScripts.Run(..., ah: 0, ..., 15, ...); в TickGates тикать (a.Alive || a.Collapsing) с вызовом ObjectUpdated(gate) и разрешить k=5/15 в TailLed. | `dotnet run --project tests/Northwind.Tests.csproj -- building-services`; `dotnet run --project tests/Northwind.Tests.csproj -- original-buildings`; `python3 tools/wrk_wiring_audit.py --check` |
| 3. ARMY__03.DAT:8 (Ворон) | `scripts/SkirmishBirds.cs, scripts/SkirmishActionWorld.cs` | `AddBird, OriginalBrainUpdate` | Для IsRaven вызывать OriginalObjectScripts.Raven(world, record, 0) в AddBird и OriginalObjectScripts.Raven(ravenWorld, actor.Record, 1) в OriginalBrainUpdate (где Actions() вызывает F8227(..., BirdHandlers)). | `dotnet run --project tests/Northwind.Tests.csproj -- bird-shot`; `python3 tools/wrk_wiring_audit.py --check` |
| 4. ARMY__03.DAT:33 (Кувшин+фантом) | `scripts/SkirmishContainers.cs, scripts/SkirmishRufin.cs, scripts/SkirmishActionWorld.cs` | `TickContainers, VisitWorld.Service, SpawnPhantom, BrainHandlers` | Вывести ARMY__03:33 из OriginalContainer.Step на OriginalObjectScripts.JugPhantom(world, r, 1) (в AH=8 возвращать AL=1, ZF=0); поддержать спавн ARMY__03:32 через OriginalObjectScripts.Phantom32(..., 0) и добавить Phantom32Idle в BrainHandlers. | `dotnet run --project tests/Northwind.Tests.csproj -- scenery-shot`; `python3 tools/wrk_wiring_audit.py --check` |
| 5. ARMY__01.DAT:20 (Закованный воин) | `scripts/SkirmishScenery.cs, scripts/Skirmish.cs` | `SceneryTemplates, UpdateUnit (ветка 0xf64)` | Добавить ("ARMY__01.DAT", 20) в SceneryTemplates (разрешить атаку и таймер разрушения); заменить ручное листание 0x907..0x911 в Skirmish.cs на OriginalObjectScripts.Shackled(world, actor.Record, 1) со спавном ARMY__01:19 (owner=4, +31=8). | `dotnet run --project tests/Northwind.Tests.csproj -- scenery-shot`; `dotnet run --project tests/Northwind.Tests.csproj -- script-kinds`; `python3 tools/scenario_load_audit.py --check`; `python3 tools/wrk_wiring_audit.py --check` |
| 6. ARMY__01.DAT:21 (Тюрьма) | `scripts/SkirmishScenery.cs, scripts/SkirmishBuildingScripts.cs` | `SceneryTemplates, ConstructionScriptKind, ScriptWorld.Service, ScriptWorld.Created` | Добавить ("ARMY__01.DAT", 21) в SceneryTemplates; в ConstructionScriptKind разрешить k=28 (и тикать в TickBuildingScripts, вкл. Collapsing); добавить case 0x45 в ScriptWorld.Service для создания ARMY__01:19 (owner=4, +31=0x14). | `dotnet run --project tests/Northwind.Tests.csproj -- building-services`; `dotnet run --project tests/Northwind.Tests.csproj -- script-kinds`; `python3 tools/scenario_load_audit.py --check`; `python3 tools/wrk_wiring_audit.py --check` |
| 7. ARMY__02.DAT:16 (Катапульта) + :26 (Балиста) | `scripts/SkirmishActionWorld.cs` | `OriginalBrainUpdate, SkirmishActionWorld.Call` | Для ARMY__02 0x0F86 и 0x1462 прогонять тик через OriginalObjectScripts.Siege(world, actor.Record, 1, 0, ballista) (бросая эффекты 0x16..0x18 через RequestEffect, вызывая F8917 и не вызывая F8227 при +31==0xFF); добавить case 0x9064 и case 0xa758 в Call. | `dotnet run --project tests/Northwind.Tests.csproj -- script-kinds`; `dotnet run --project tests/Northwind.Tests.csproj -- brain-perf`; `python3 tools/wrk_wiring_audit.py --check` |
| 8. ARMY__02.DAT:20 (Предводитель) | `scripts/SkirmishActionWorld.cs` | `BrainHandlers, OriginalBrainUpdate, SkirmishActionWorld.Call, PartOf, SetG1CCB` | Выделить LeaderHandlers ([LeaderZero→LeaderContinuation, 8273, 839F, empty, LeaderBuild→AFDB(6)]), прогонять 0x10F1 через OriginalObjectScripts.Leader(..., 1) (вызывая F89F1), подключить PartOf, SetG1CCB и case 0x1eca0/0x22e46/0x12588/0xafdb в Call. | `dotnet run --project tests/Northwind.Tests.csproj -- campaign-leaders`; `dotnet run --project tests/Northwind.Tests.csproj -- campaign-roles`; `python3 tools/wrk_wiring_audit.py --check` |
| 9. ARMY__01.DAT:15 (Рабочий) | `scripts/SkirmishActionWorld.cs, scripts/SkirmishMining.cs, scripts/Skirmish.cs` | `BrainHandlers, AiFellerLed, AiMinerLed, WorkerLed, CarrierLed, OreLed, IdleLed, ReturnToWorker, ApplyWorkerTemplate` | Разрешить ARMY__01.DAT (0x0A77/0x0B4F/0x0C1C) в предикатах и BrainHandlers (таблица без 877F), в ReturnToWorker и 123D3 вызывать OriginalUnitScript.Worker для ARMY__01 (шаблоны 15/16/17, эффекты 0x1B/0x1C; детали в docs/army01-worker-audit.md). | `dotnet run --project tests/Northwind.Tests.csproj -- wrk-worker`; `dotnet run --project tests/Northwind.Tests.csproj -- ai-workers`; `dotnet run --project tests/Northwind.Tests.csproj -- horde-shot`; `python3 tools/army01_worker_audit.py --check` |
| 10. 8 боевых шаблонов (§5) | `scripts/SkirmishActionWorld.cs`, `scripts/SkirmishProduction.cs` | `OriginalBrainUpdate`, `ProduceByScript` | Обернуть шаг стандартных/кавалерийских юнитов (`0x0000`, `0x007F`, `0x04F0`, `0x11B4`) в `OriginalUnitScript.Run(w, r, 1/0, bl, horseman)` вместо дублирования init/redraw. | `dotnet run --project tests/Northwind.Tests.csproj -- brain-perf`; `python3 tools/wrk_wiring_audit.py --check` |

## Команды воспроизведения

```sh
python3 tools/wrk_wiring_candidates_audit.py --write
python3 tools/wrk_wiring_candidates_audit.py --check
python3 -m unittest tests/test_wrk_wiring_candidates.py -v
```
