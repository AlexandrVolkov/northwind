# G29. Рабочие орды `ARMY__01.WRK`: таблицы состояний и отличия от `ARMY__02.WRK`

Инструмент: [`tools/army01_worker_audit.py`](../tools/army01_worker_audit.py), фикстура: [`tests/fixtures/army01-worker-audit.json`](../tests/fixtures/army01-worker-audit.json), тест: [`tests/test_army01_worker_audit.py`](../tests/test_army01_worker_audit.py).

## 1. Главный вывод

- В `ARMY__01.WRK` **три** скрипта рабочего орды (полный аналог тройки `7F5 / 8FE / 9ED` в `ARMY__02.WRK`):
  - **`0x0A77`** (`ARMY__01:15`, пустой рабочий, `DAT[31]=8, DAT[9D]=10`),
  - **`0x0B4F`** (`ARMY__01:16`, рабочий с деревом),
  - **`0x0C1C`** (`ARMY__01:17`, рабочий с рудой);
  - а упомянутый в задаче адрес **`0x0896..0x0985`** (`ARMY__01:13`) — это **Лесопилка орды**, принимающая брёвна от `0x0B4F` (`+31 == 3`, `DAT[40] & 0x20000`).
- **100 % кода уже перенесено (`ported`):** все 4 скрипта `ARMY__01.WRK` (`0x0A77`, `0x0B4F`, `0x0C1C`, `0x0896`) уже переведены в [`scripts/OriginalObjectScripts.cs`](../scripts/OriginalObjectScripts.cs) (`OriginalUnitScript.Worker`, `OriginalBuildingScripts`), и все **39** вызовов `FS`-служб/обработчиков `LE:1` имеют статус `ported`.
- **Состояния 0..4 пустого рабочего `0x0A77` вызывают ровно те же `LE:1`-обработчики, что и `7F5` (`82C3, 8273, 839F, 84AA, 86B6`)!** Единственное отличие таблицы `0x0A77` от `7F5` — состояние 5 (стройка) пустое (`xor al, al; ret`), так как рабочий орды не строит.

## 2. Таблицы состояний `ARMY__01.WRK` (`0x0A77 / 0x0B4F / 0x0C1C`) против `ARMY__02.WRK` (`0x07F5 / 0x08FE / 0x09ED`)

| Скрипт | Роль | State 0 | State 1 | State 2 | State 3 | State 4 | State 5 | Статус WRK |
|---|---|---|---|---|---|---|---|---|
| `ARMY__01.WRK 0x0A77` (t=15) | Рабочий (пустой, орда) | `0xED→0x82C3` | `0xE9→0x8273` | `0xF1→0x839F` | `0xF9→0x84AA` | `0x11D→0x86B6` | `empty` | `ported` |
| `ARMY__01.WRK 0x0B4F` (t=16) | Рабочий (с деревом, орда) | `inline 0x0BD1` | `0xE9→0x8273` | `0xF1→0x839F` | `empty` | `0xFD→0x8659` | `empty` | `ported` |
| `ARMY__01.WRK 0x0C1C` (t=17) | Рабочий (с рудой, орда) | `inline 0x0C9E` | `0xE9→0x8273` | `empty` | `empty` | `0x11D→0x86B6` | `empty` | `ported` |
| `ARMY__02.WRK 0x07F5` (t=10) | Рабочий (пустой, княжество) | `0xED→0x82C3` | `0xE9→0x8273` | `0xF1→0x839F` | `0xF9→0x84AA` | `0x11D→0x86B6` | `0x101→0x877F` | `ported` |
| `ARMY__02.WRK 0x08FE` (t=11) | Рабочий (с деревом, княжество) | `inline 0x0986` | `0xE9→0x8273` | `0xF1→0x839F` | `empty` | `0xFD→0x8659` | `empty` | `ported` |
| `ARMY__02.WRK 0x09ED` (t=8) | Рабочий (с рудой, княжество) | `inline 0x0A75` | `0xE9→0x8273` | `empty` | `empty` | `0x11D→0x86B6` | `empty` | `ported` |

## 3. Все отличия рабочего орды `ARMY__01` от рабочего княжества `ARMY__02`

| Аспект | `ARMY__01` (орда) | `ARMY__02` (княжество) |
|---|---|---|
| Индексы шаблонов в .DAT | 15 (`0x0F` пустой), 16 (`0x10` дерево), 17 (`0x11` руда) | 10 (`0x0A` пустой), 11 (`0x0B` дерево), 8 (`0x08` руда) |
| Состояние 5 пустого рабочего (стройка) | **Пустое (`xor al, al; ret`)** — рабочий орды не строит (`+0F = 0x1F`, без `AH=6`) | `FS:[0x101] → LE:1 0x877F` (стройка, `+0F = 0x3F`, есть таблица `AH=6` на `0x841`) |
| Состояния 0..4 пустого рабочего | `[82C3, 8273, 839F, 84AA, 86B6]` — **100 % те же FS-службы!** | `[82C3, 8273, 839F, 84AA, 86B6]` |
| Состояние 0 носильщиков (`0xB4F`/`0xC1C` vs `0x8FE`/`0x9ED`) | Только проверка удара `test [esi+0x17], 1 → BE9/CB0` и `cmp bl, 0x40`; **НЕ** перезапрашивает состояние 4 (`0x60`) по `+31`/`+2E` | После проверки `+17 & 1` при `+31 != 0 && +2E == 0` самопроизвольно выставляет запрос `0x60` (`+14 |= 0x60`) |
| Возврат носильщика дерева в пустого (`0xBE9` vs `0x9B2`) | `+0E = 0x0F`, эффект сброса **`0x1B`**, **НЕ** пишет `+14 = 0x58` | `+0E = 0x0A`, эффект сброса **`0x1A`**, пишет `+14 = 0x58, +15 = 0` |
| Возврат носильщика руды в пустого (`0xCB0` vs `0xA9B`) | `+0E = 0x0F`, эффект сброса **`0x1C`** | `+0E = 0x0A`, эффект сброса **`0x26`** |
| Голос носильщика (`AH = 2`) | Только `FS:[0xD1]` (без `FS:[0x1BB]`) | `FS:[0x1BB]` затем `FS:[0xD1]` |
| Лесопилка (`ARMY__01:13 0x0896` vs `ARMY__02:1 0x0354`) | `0x0896` (`army__01-building-896`, `ported`): принимает `DAT[40]&0x20000`, `+31==3` (`ARMY__01:16`), `+10` дерева через `FS:[0x6D]` | `0x0354` (в `BuildingKinds` подключена только `ARMY__02.DAT:0x354`, `ARMY__01.DAT:0x896` не добавлена) |

## 4. Все FS-службы, вызываемые `ARMY__01.WRK` (`0x0896`, `0x0A77`, `0x0B4F`, `0x0C1C`)

| WRK | Скрипт | Место | Оп | FS | LE:1 | Пометка | Статус |
|---|---|---|---|---|---|---|---|
| `ARMY__01.WRK` | `0x0A77` | `0x0A8B` | `call` | `0xD1` | `0xBEA7` | `le1-widget-follow-bea7` | `ported` |
| `ARMY__01.WRK` | `0x0A77` | `0x0A9E` | `call` | `0x4D` | `0xAE3A` | `le1-unit-actions-ae3a` | `ported` |
| `ARMY__01.WRK` | `0x0A77` | `0x0AA6` | `call` | `0x109` | `0x9E41` | `random-streams` | `ported` |
| `ARMY__01.WRK` | `0x0A77` | `0x0AD4` | `call` | `0x1D` | `0x81D9` | `le1-unit-actions-81d9` | `ported` |
| `ARMY__01.WRK` | `0x0A77` | `0x0ADA` | `call` | `0xDD` | `0x90E9` | `unit-vitals-prefix` | `ported` |
| `ARMY__01.WRK` | `0x0A77` | `0x0AE0` | `call` | `0xE1` | `0x8227` | `le1-unit-actions-8227` | `ported` |
| `ARMY__01.WRK` | `0x0A77` | `0x0B01` | `jmp` | `0xE9` | `0x8273` | `le1-unit-actions-8273` | `ported` |
| `ARMY__01.WRK` | `0x0A77` | `0x0B07` | `jmp` | `0xED` | `0x82C3` | `le1-unit-actions-82c3` | `ported` |
| `ARMY__01.WRK` | `0x0A77` | `0x0B0D` | `jmp` | `0xF1` | `0x839F` | `le1-unit-actions-839f` | `ported` |
| `ARMY__01.WRK` | `0x0A77` | `0x0B13` | `jmp` | `0xF9` | `0x84AA` | `le1-unit-actions-84aa` | `ported` |
| `ARMY__01.WRK` | `0x0A77` | `0x0B49` | `jmp` | `0x11D` | `0x86B6` | `ore-carrier-controller` | `ported` |
| `ARMY__01.WRK` | `0x0B4F` | `0x0B5E` | `call` | `0xD1` | `0xBEA7` | `le1-widget-follow-bea7` | `ported` |
| `ARMY__01.WRK` | `0x0B4F` | `0x0B71` | `call` | `0x4D` | `0xAE3A` | `le1-unit-actions-ae3a` | `ported` |
| `ARMY__01.WRK` | `0x0B4F` | `0x0B79` | `call` | `0x109` | `0x9E41` | `random-streams` | `ported` |
| `ARMY__01.WRK` | `0x0B4F` | `0x0B8D` | `call` | `0x1D` | `0x81D9` | `le1-unit-actions-81d9` | `ported` |
| `ARMY__01.WRK` | `0x0B4F` | `0x0BA4` | `call` | `0xDD` | `0x90E9` | `unit-vitals-prefix` | `ported` |
| `ARMY__01.WRK` | `0x0B4F` | `0x0BAA` | `call` | `0xE1` | `0x8227` | `le1-unit-actions-8227` | `ported` |
| `ARMY__01.WRK` | `0x0B4F` | `0x0BCB` | `jmp` | `0xE9` | `0x8273` | `le1-unit-actions-8273` | `ported` |
| `ARMY__01.WRK` | `0x0B4F` | `0x0BDD` | `jmp` | `0xF1` | `0x839F` | `le1-unit-actions-839f` | `ported` |
| `ARMY__01.WRK` | `0x0B4F` | `0x0BE3` | `jmp` | `0xFD` | `0x8659` | `le1-unit-actions-8659` | `ported` |
| `ARMY__01.WRK` | `0x0B4F` | `0x0C12` | `call` | `0x19` | `0x9727` | `le1-effect-pool-96cd` | `ported` |
| `ARMY__01.WRK` | `0x0C1C` | `0x0C2B` | `call` | `0xD1` | `0xBEA7` | `le1-widget-follow-bea7` | `ported` |
| `ARMY__01.WRK` | `0x0C1C` | `0x0C3E` | `call` | `0x4D` | `0xAE3A` | `le1-unit-actions-ae3a` | `ported` |
| `ARMY__01.WRK` | `0x0C1C` | `0x0C46` | `call` | `0x109` | `0x9E41` | `random-streams` | `ported` |
| `ARMY__01.WRK` | `0x0C1C` | `0x0C5A` | `call` | `0x1D` | `0x81D9` | `le1-unit-actions-81d9` | `ported` |
| `ARMY__01.WRK` | `0x0C1C` | `0x0C71` | `call` | `0xDD` | `0x90E9` | `unit-vitals-prefix` | `ported` |
| `ARMY__01.WRK` | `0x0C1C` | `0x0C77` | `call` | `0xE1` | `0x8227` | `le1-unit-actions-8227` | `ported` |
| `ARMY__01.WRK` | `0x0C1C` | `0x0C98` | `jmp` | `0xE9` | `0x8273` | `le1-unit-actions-8273` | `ported` |
| `ARMY__01.WRK` | `0x0C1C` | `0x0CAA` | `jmp` | `0x11D` | `0x86B6` | `ore-carrier-controller` | `ported` |
| `ARMY__01.WRK` | `0x0C1C` | `0x0CD9` | `call` | `0x19` | `0x9727` | `le1-effect-pool-96cd` | `ported` |
| `ARMY__01.WRK` | `0x0896` | `0x08A7` | `call` | `0x71` | `0x68BD` | `dat-template-lookup` | `ported` |
| `ARMY__01.WRK` | `0x0896` | `0x08D4` | `call` | `0x1D` | `0x81D9` | `le1-unit-actions-81d9` | `ported` |
| `ARMY__01.WRK` | `0x0896` | `0x08DA` | `call` | `0xBD` | `0xCB77` | `le1-unit-actions-cb77` | `ported` |
| `ARMY__01.WRK` | `0x0896` | `0x08E0` | `call` | `0x41` | `0xC88C` | `building-dispatch` | `ported` |
| `ARMY__01.WRK` | `0x0896` | `0x0903` | `jmp` | `0x3D` | `0xC80D` | `building-maintenance` | `ported` |
| `ARMY__01.WRK` | `0x0896` | `0x0920` | `call` | `0x129` | `0xA444` | `le1-wound-effect-a444` | `ported` |
| `ARMY__01.WRK` | `0x0896` | `0x093A` | `call` | `0x6D` | `0x6877` | `dat-template-lookup` | `ported` |
| `ARMY__01.WRK` | `0x0896` | `0x0945` | `call` | `0x79` | `0xC4CD` | `worker-waiting-lookup` | `ported` |
| `ARMY__01.WRK` | `0x0896` | `0x0980` | `jmp` | `0x12D` | `0xCCC4` | `le1-unit-actions-ccc4` | `ported` |

## Что сделать Claude

Чтобы вести рабочих орды (`ARMY__01:15/16/17`) записью по тому же пути, что и `ARMY__02` (G10):

1. **Добавить таблицу пустого рабочего орды и отдельный `HordeCarrierZero` в [`scripts/SkirmishActionWorld.cs`](../scripts/SkirmishActionWorld.cs):**
   - `HordeWorkerHandlers = [0x82c3, 0x8273, 0x839f, 0x84aa, OreHandler, 0xffff0000, 0xffff0000, 0xffff0000]` (отличается от `WorkerHandlers` только пустым состоянием 5).
   - В `BrainHandlers` (строка ~90): для `ARMY__01.DAT` возвращать `0xa77 => HordeWorkerHandlers`, `0xb4f => HordeCarrierHandlers`, `0xc1c => HordeOreCarrierHandlers`.
   - В `CarrierZero` (строка ~369): для `ARMY__01.DAT` (`0xb4f`/`0xc1c`) выполнять ветвь `0xBD1`/`0xC9E`: только проверка `(record[0x17] & 1) != 0` → возврат в шаблон `15` (`0x0F`, эффект `0x1B` дерево / `0x1C` руда, без принудительного `+14 = 0x58`), без авто-запроса `0x60` по `+31`/`+2E`.
   - В `OreLed`, `AiMinerLed`, `CarrierLed`, `IdleLed`, `WorkerLed`, `AiFellerLed` (строки 58–81): снять жёсткий фильтр `"ARMY__02.DAT"` и принимать обе армии: `("ARMY__02.DAT", 0x7f5 / 0x8fe / 0x9ed)` и `("ARMY__01.DAT", 0xa77 / 0xb4f / 0xc1c)`.
   - В `case 0x123d3` (строка ~261, `AH=7` выдача груза) и в `D182` (`standardUnit` строка ~335, `BuildingKinds` строка ~347): параметризовать шаблон носильщика по армии (`ARMY__01`: `16` дерево / `17` руда; `ARMY__02`: `11` дерево / `8` руда), добавить `0xa77` в `standardUnit` и `("ARMY__01.DAT", 0x896)` (лесопилка орды) в `BuildingKinds`.
2. **Убрать хардкод `"ARMY__02.DAT"` в [`scripts/SkirmishMining.cs`](../scripts/SkirmishMining.cs) и [`scripts/Skirmish.cs`](../scripts/Skirmish.cs):**
   - В `SkirmishMining.WorkerVariant` (строка ~13) и `Skirmish.cs` (строка ~880): выбирать шаблон пустого/рудного рабочего по `actor.Source.TemplateFile` (`ARMY__01`: `15`/`17`; `ARMY__02`: `10`/`8`).
3. **Чем проверить:**
   - Python-аудит G29: `NORTHWIND_GAME="$NORTHWIND_GAME" python3 tools/army01_worker_audit.py --game "$NORTHWIND_GAME" --check && NORTHWIND_GAME="$NORTHWIND_GAME" python3 -m unittest tests/test_army01_worker_audit.py`.
   - C#-проверка после правки: `godot --headless --path . tests/TestRunner.tscn -- skirmish-ai` (карта 03 с ордой Теймура — проверить, что `ARMY__01:15/16/17` ведут добычу дерева/руды через `OriginalBrainUpdate` без адаптеров).
