# G20 (C81). Аудит остатка `partial` в `LE:1`

Отчёт и фикстура [c81-partial-audit.json](../tests/fixtures/c81-partial-audit.json) сгенерированы инструментом [c81_partial_audit.py](../tools/c81_partial_audit.py) по актуальному состоянию [annotations.json](../data/reverse_engineering/annotations.json), текущего C#-кода в `scripts/` и фикстур сверки Unicorn (исходные [c81-le1.md](c81-le1.md) и [annotation-audit.md](annotation-audit.md) не изменялись).

## 1. Сводка текущего остатка `partial` в `LE:1`

- Всего в `annotations.json` сейчас **80** записей `LE:1` со статусом `partial`:
  - **16** содержательных участков: **11** уже имеют полный перенос C#, сверенный с x86 в Unicorn (добавлены пометки `gm-c81-…` со статусом `verified`, без изменения чужих записей), и **5** сохраняют реальные ограничения интеграции (2 маршрутных + 3 загрузчика C101).
  - **64** микро-записей `cx-c75-*` (329 Б суммарно, 1–7 Б каждая) — это одиночные инструкции косвенных `CALL`/`JMP`; все 64/64 (`c75_all_covered_by_ported = True`) уже полностью перекрыты `ported` процедурами, статус `partial` у них означает лишь «достижимость всех статических целей не проверена».
- Независимые живые прогоны Unicorn в [c81_partial_audit.py](../tools/c81_partial_audit.py):
  - `63CB_health_gauge`: **23** кейсов, `SHA-256 = 5d075b8301ad1fdc…`
  - `8227_action_dispatch`: **20** кейсов, `SHA-256 = ccb8d048ce0b45c7…`
  - `878D_vanish_action`: **27** кейсов, `SHA-256 = 48e68333e2901384…`

## 2. Все 16 содержательных участков `partial` в `LE:1`

| `LE:1` | Байт | Исходная запись | Перевод полон? | Пометка `gm-…` | Что осталось / объём работы |
|---|---:|---|---|---|---|
| `0x02480..0x02646` | 454 | `cx-c101-empty-world-init` | нет (интеграция) | — (остаётся `partial`) | Малый (1–2 ч): блок 2481..2646 перенесён в OriginalBlockG2481.cs (байт 2480 — одиночный RET перед ним); осталось подключить FS-базу из 285E (G15) и заменить синтетическую начальную память на реальную (G16). |
| `0x02D9E..0x02DF8` | 90 | `cx-c101-full-map-load` | нет (интеграция) | — (остаётся `partial`) | Средний (3–5 ч): сама 2D9E..2DF8 перенесена в OriginalBlockRest.cs, но подключение в сцену кампании требует подлинных LE:2/LE:3 (G16) и привязки FS (G15). |
| `0x063CB..0x063F7` | 44 | `health-gauge-color` | да | `gm-c81-063cb-health-gauge` (`verified`) | Нет (OriginalUnitActions.F63CB целиком повторяет 63CB..63F7; HUD использует OriginalStatusBarRules без runtime-виджета). |
| `0x06EC1..0x06F18` | 87 | `single-command-panel` | да | `gm-c81-06ec1-single-panel` (`verified`) | Нет (OriginalUnitActions.F6EC1 целиком переносит 6EC1..6F18; диспетчер кликов проверен в C98/G19). |
| `0x073F5..0x07497` | 162 | `route-prepare` | нет (интеграция) | — (остаётся `partial`) | Малый (1–2 ч): перевод x86 полон (OriginalBlockG73F5 + OriginalRoutePreparation), но в Skirmish.SearchPath маска владельца и допуск клеток всё ещё идут через консервативный CanStand вместо полной игровой занятости. |
| `0x07497..0x079C0` | 1321 | `route-search-state-machine` | нет (интеграция) | — (остаётся `partial`) | Средний (2–4 ч): x86-перевод полон и сверен с ProbeArea на 294 картах и в G17; осталось переключить Skirmish.SearchPath с CanStand на OriginalMovementAdmission.ProbeArea и задокументировать 64 Б недостижимого мёртвого кода 7976..79B5. |
| `0x08227..0x0824F` | 40 | `worker-action-dispatch` | да | `gm-c81-08227-action-dispatch` (`verified`) | Нет (OriginalUnitActions.F8227 переносит полный диспетчер состояний 8227..8272). |
| `0x08585..0x085CC` | 71 | `forestry-work` | да | `gm-c81-08585-forestry-work` (`verified`) | Нет (84AA..86B5 полностью перенесена в OriginalUnitActions.F84AA + OriginalForestryRules; внешние 8AF4/8C89/123D3 также перенесены). |
| `0x0878D..0x0881B` | 142 | `le1-vanish-action-878d` | да | `gm-c81-0878d-vanish-action` (`verified`) | Нет (OriginalUnitActions.F878D целиком повторяет 878D..881A и сверена в Unicorn). |
| `0x08F70..0x0902F` | 191 | `worker-approach` | да | `gm-c81-08f70-worker-approach` (`verified`) | Нет (OriginalUnitActions.F8F70 и OriginalWorkerApproach полностью переносят 8F70..902E; проверено на шахте и лесопилке). |
| `0x090E9..0x09124` | 59 | `worker-common-update` | да | `gm-c81-090e9-unit-vitals` (`verified`) | Нет (вся 90E9..920F перенесена в OriginalCombatRules / OriginalWorkerCycle.Update и сверена в combat.json + world-step). |
| `0x09210..0x092FC` | 236 | `worker-animation-dispatch` | да | `gm-c81-09210-motion-dispatch` (`verified`) | Нет (вся 9210..92FC перенесена в OriginalUnitMotion.F9210 и сверена в unit-motion.json). |
| `0x093AD..0x09429` | 124 | `worker-strike-init` | да | `gm-c81-093ad-strike-init` (`verified`) | Нет (вся 93AD..9429, включая цель-объект 93DF..9406, перенесена в OriginalUnitMotion и сверена в unit-motion + G17 squad-combat). |
| `0x0945C..0x09498` | 60 | `worker-strike-effect-args` | да | `gm-c81-0945c-strike-effect-args` (`verified`) | Нет (945C..9498 и вызываемый 9727 полностью перенесены в OriginalUnitMotion + OriginalEffectPool и сквозно сверены в G17). |
| `0x0B72D..0x0B764` | 55 | `group-command-panel-filter` | да | `gm-c81-0b72d-group-panel-filter` (`verified`) | Нет (OriginalUnitActions.FB6F1 целиком переносит B6F1..B764; групповая выборка проверена также в C98). |
| `0x0FC63..0x0FEC6` | 611 | `cx-c101-real-map-read` | нет (интеграция) | — (остаётся `partial`) | Средний (3–5 ч): FC63..FEC6 перенесена в OriginalBlockSave.cs; осталось перевести сцену кампании с SeedFullScenario на подлинную память LE:2/LE:3 (G16) и реальную FS-таблицу (G15). |

## 3. Пять участков с реальным остатком работы (оценка объёма для Claude)

1. **`route-prepare` (`073F5..07497`, 162 Б) + `route-search-state-machine` (`07497..079C0`, 1321 Б):** сам x86-перевод в `OriginalBlockG73F5.cs` и `OriginalRouteSearch.cs` полон и сверен на 294 картах с `ProbeArea` и в G17 `world-step-route-replan.json`. Реальный остаток: переключить `Skirmish.SearchPath` с консервативного `CanStand` на `OriginalMovementAdmission.ProbeArea` (~2–4 ч) и отдельно зафиксировать 64 Б статически недостижимого кода `7976..79B5`.
2. **`cx-c101-empty-world-init` (`02480..02646`, 454 Б) + `cx-c101-full-map-load` (`02D9E..02DF8`, 90 Б) + `cx-c101-real-map-read` (`0FC63..0FEC6`, 611 Б):** все три процедуры уже переведены поинструкционно (`OriginalBlockG2481.cs`, `OriginalBlockRest.cs`, `OriginalBlockSave.cs`; байт `2480` — `RET` предыдущей процедуры). Реальный остаток: подключение настоящей таблицы FS `285E` (план в G15 [fs-loader-audit.md](fs-loader-audit.md)) и замена синтетической памяти `SeedFullScenario` на подлинные `LE:2`/`LE:3` (план в G16 [campaign-initial-memory.md](campaign-initial-memory.md)), суммарно ~1 рабочий день.

## 4. Классификация 64 микро-записей `cx-c75-*` (косвенные `CALL`/`JMP`)

| Группа косвенных переходов | Записей | Байт | Покрыто `ported` |
|---|---:|---:|---|
| Диспетчеризация WRK (`4346`, `8255`, `970A`, `97A6`, `A866`, `AF7D`, `C8C1`, `D196`, `D1B4`, `D3D2`, `123F9`, `1242A`) | 12 | 72 | да (100%) |
| Таблицы UI / инструментов / сообщений / предметов (`4930`, `DF1E`, `E561`, `EE2A`, `123B6`, `12462`, `12542`, `18ECB`, `1B5A3`) | 9 | 34 | да (100%) |
| Таблицы ИИ-отрядов (`1ED5F`, `1F0B3`) | 2 | 14 | да (100%) |
| Пиксельный блиттер / рендер `block16` и смежные (`176BE..177BD`, `1905B`, `1A8BF`, `1A8CC`, `1C6EF`) | 15 | 80 | да (100%) |
| Звуковой драйвер / микшер (`112DE`, `12FCE`, `134BC`, `134CB`, `134EC`, `1422C`, `1430D`, `1449A`) | 8 | 51 | да (100%) |
| Шрифт / DOS-старт / таймер (`5E7`, `637`, `824..9F4`, `D17`, `1256..1274`, `41DE`, `16A84`) | 18 | 78 | да (100%) |

## 5. Команды воспроизведения

```sh
python3 tools/c81_partial_audit.py --game "$NORTHWIND_GAME" --write-fixture --write-doc
python3 tools/assembly_database.py sync && python3 tools/assembly_database.py report
NORTHWIND_GAME="$NORTHWIND_GAME" python3 -m unittest tests/test_c81_partial_audit.py -v
```
