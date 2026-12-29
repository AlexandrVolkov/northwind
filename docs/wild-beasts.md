# Звери, которые размножаются (G186)

Аудит `Skirmish.TakeWildBeasts`, `Skirmish.StepWilds` и `Skirmish.Breed` (`scripts/SkirmishWilds.cs:32-95`) в сравнении с загрузчиком зверей карты `2EA0` / `InitializeFauna` (`scripts/SkirmishFauna.cs:22-37`), теневым пулом `SkirmishObjectPool` (`scripts/SkirmishObjectPool.cs`) и проверкой медвежьих жил `BearFell` (`scripts/SkirmishFauna.cs:71-78`). Чистый порт (`scenes/menus.tscn`) не затронут: `WildBeasts == false`.

---

## 1. Таблица полей: рождённый зверь (`Breed`) → зверь карты (`2EA0`)

База сравнения — `ARMY__05.DAT` шаблоны `2` («Волк», `DAT[0] = 49`, `DAT[45] = 10`, `DAT[48] = 0x00E5`) и `3` («Медведь», `DAT[0] = 49`, `DAT[45] = 20`, `DAT[48] = 0x00E6`) в `assets/imported/**/scenario.json`.

| Поле / свойство | Рождённый зверь (`NewEconomyActor` + `Breed`, `SkirmishWilds.cs:81-93`) | Зверь карты (`2EA0` / `InitializeFauna`, `SkirmishFauna.cs:22-34`) | Расходится ли и чем грозит |
| --- | --- | --- | --- |
| `Record[+00]` (армия) | `_armyFiles.IndexOf("ARMY__05.DAT")` = `4` (`0x04`). | `0x04`. | Совпадает. |
| `Record[+01..+02]` (кадр) | `template.InitialFrame`: `0x00E5` (волк) / `0x00E6` (медведь). | `0x00E5` / `0x00E6`. | Совпадает. |
| `Record[+03]` (владелец) | `parent.Record[3]` (`7` на к.1–4, 6–9; `8` на к.5). | `7` (на к.5 — `8`). | Совпадает. |
| `Record[+04..+0B]` (`X`, `Y`) | `cell.X * 32 + 16`, `cell.Y * 32 + 16` (`worker: true`). | Центр клетки `cell * 32 + 16`. | Совпадает. |
| `Record[+0C]` | `0x00`. | `0x00`. | Совпадает. |
| `Record[+0D]` (слой) | `parent.Record[0x0d]` = `0x01`. | `0x01`. | Совпадает. |
| `Record[+0E]` (шаблон) | `parent.Source.TemplateIndex` (`2` или `3`). | `2` или `3`. | Совпадает. |
| `Record[+0F]` (флаги) | В `child.Record`: `seed[0x0f]` = `0x07`. В теневом `ObjectPool._m.Pool`: **`0x00`** (до ближайшего `SyncObjectPool`). | `0x07` и в `Record`, и в `ObjectPool`. | **Расходится в теневом пуле (B02):** `Breed` не вызывает `ObjectPool.Store(...)` после копирования `seed[0x0f]`. |
| `Record[+10..+13]` (размер/шаг) | В `child.Record`: `49` (`0x31`). В `ObjectPool._m.Pool`: `keep` от `FindBlock` (`49`, либо остаток освобождённого блока/slack). | В `Record`: `49` (на к.1 у одного волка `196` с хвостовым slack). В `ObjectPool`: шаг цепочки `Append`. | Безопасно в работе (`SyncObjectPool` сохраняет `keep` пула), но без `ObjectPool.Store` содержимое пула отстаёт от `child.Record`. |
| `Record[+14]` (состояние) | `seed[0x14]` = `0x80` (флаг первого хода). | `0x80`. | Совпадает (снимается на 1-м ходе скрипта). |
| `Record[+15..+18]` | `00 00 0000` (из `seed`). | `00 00 0000`. | Совпадает. |
| **`Record[+19, +1A]` (здоровье)** | Копируется из `seed` **первого** зверя того же шаблона в `_fauna`. Для волка `10`; для медведя на к.2–9 `20`, **на карте 1 — `30` (даже если родитель имел `20 HP`)**; при этом в `ObjectPool._m.Pool` записано `20`! | Волк: `10`. Медведь на к.2–9: `20`. Медведь на к.1: `#0..#3` имеют `30`, `#4..#6` имеют `20` (`DAT[45] = 20`). | **Расходится на карте 1 (B01):** все рождённые медведи получают `30 HP > MaxHealth (20)` (на 50 % крепче обычного медведя, хотя родитель мог быть `20 HP`). В `ObjectPool` при `Place()` лежит `20`. |
| `Record[+1B..+1F]` | `0`. | `0`. | Совпадает. |
| `Record[+20]` (`VisibleTo`) | `seed[0x20]` = `0xFF`. | `0xFF`. | Совпадает. |
| `Record[+21..+2D]` | `0`. | `0`. | Совпадает. |
| `Record[+2E..+2F]` (баз. кадр) | В `child.Record`: `0x00E5` / `0x00E6`. В `ObjectPool._m.Pool`: **`0x0000`** до `SyncObjectPool()`. | `0x00E5` / `0x00E6`. | **Расходится в теневом пуле (B02).** |
| `Record[+30]` | `0x00`. | `0x00`. | Совпадает. |
| `PoolRecord` и цепочка `ObjectPool` | `NewEconomyActor` вызывает `ObjectPool.Place(owner, ...)` → `PoolRecord >= 0` (первый подходящий блок/slack, например внутри 196-байтового блока на к.1, или в конце цепочки; на к.5 `owner = 8 < Owners = 9` помещается). При смерти `DetachFromPool` освобождает блок (`98DB`). | `PoolRecord` изначально `-1` (лениво берётся через `ObjectPool.OffsetOf(Source)` в `PoolOrder` / `SyncObjectPool`). | **Риск при переполнении (B02):** `Breed` не проверяет `child.PoolRecord < 0` (в отличие от `SkirmishWorkerPit.cs:56`). При отказе `Place()` зверь попадёт в мир вне пула (`PoolRecord = -1`, `PoolOrder = int.MaxValue`) и не отцепится при смерти. |
| `Source.RuntimeReference` (`Id`) и `RawRecordHex` | `Id = _nextEconomyId++` (`>= 0x1000000`), `RawRecordHex == ""`. | `Id` = смещение в пуле, `RawRecordHex` непустой. | Совместимо: `ObjectVoice` читает `PoolRecord >= 0` (`SkirmishFauna.cs:62`), `Breed` ищет `seed` по `!string.IsNullOrEmpty(RawRecordHex)` (`SkirmishWilds.cs:84`). |
| `Route` и `Occupancy` | `child.Route.Attach(_routes, r)`; `Occupancy.WriteFootprint(..., child.Id)` на плоскости `1`. | `animal.Route.Attach(...)`; `Occupancy` из `InitializeOccupancy`. | Совпадает. |

---

## 2. Проверка клетки рождения, видимости, жил и особых карт

- **Клетка рождения (`SkirmishWilds.cs:67-80`):**
  - `InForestCell(c)` (`SkirmishEconomy.cs:79`) проверяет `Inside(c)` и класс местности `1` (строго лес — никогда не вода `2/3` и не равнина `0`).
  - `CanStand(parent, c)` (`Skirmish.cs:836-850`) проверяет проходимость `DAT[58+1] = 6`, отсутствие огня (`FireStops`) и допуск `7C63`.
  - `Empty(c)` (`SkirmishWilds.cs:67`) проверяет все три плоскости `Occupancy.Cells` (`0, 1, 2`) — клетка гарантированно не занята зданием/ямой (`0`), другим юнитом или следом шага `43B7` (`1`), либо птицей (`2`).
- **Что видит и слышит игрок:**
  - **Голос (`ObjectVoice`, `SkirmishFauna.cs:56-67`):** работает по `PoolRecord >= 0` — рождённые звери подают голос штатно (вдвое чаще при удвоенной популяции).
  - **Туман (`SkirmishFog.cs:25-30`, `Skirmish.cs:783`):** звери не открывают туман игрока, скрыты в лесу и исключены из выбора `At`/`Pick`.
  - **Миникарта (`SkirmishFog.cs:63-71`, `remake/SettingsPages.cs:91-99`):** `MinimapSource` скрывает последний слот (`7`, на к.5 — `8`), `DrawDots` пропускает, так как нет флага войны `AtWar`.
  - **Статистика и журнал (`remake/Statistics.cs:95-102`):** рождение не пишется в `LedgerKind.Made` (и для `ARMY__05` таблица `Units` зверей не учитывает), но убийство рождённого зверя засчитывается в `LedgerKind.Slain` (`Living(child) == true`), увеличивает счётчик убийств бойца, приносит ветеранские имена и записи достижений в журнал.
- **Медвежьи жилы (`BearFell`, `SkirmishFauna.cs:71-78`):** `BearFell` проверяет `IsAnimal(bear) && bear.Source.TemplateIndex == 3 && bear.Record[0x19] == 0` и ищет ближайшего бойца (на к.5 `own = 8 < Diplomacy.Count = 9`). У рождённого медведя все эти поля верны — **при смерти ровно на `0 HP` рождённый медведь открывает «Находку медвежьих жил»** (`event 200, kind 3`).
- **Карта 5 (звери в слоте 8):** `IsFaunaSlot` (`SkirmishFauna.cs:14`) включает `_lastSlot = 8`, `SkirmishObjectPool.Owners = 9` вмещает слот `8`, `_beastCap[8 * 8 + 2] = 38`, `_beastCap[8 * 8 + 3] = 8` — работает корректно.
- **Карты без зверей (10, 21, 22):** `_fauna` пуст, `TakeWildBeasts()` ставит `WildBeasts = true` с нулевым `_beastCap`, `StepWilds()` ничего не создаёт.
- **Ручные волки отшельника (шаблон 4, слот 6):** `Breeds(a)` (`SkirmishWilds.cs:35`) допускает только `TemplateIndex is 2 or 3`, поэтому шаблон `4` не удваивается, не размножается и не попадает в выбор `seed`.

---

## 3. Список ошибок (все — Ремейк; чистый Порт не затронут)

### B01. На карте 1 все рождённые медведи получают `30 HP` (выше `MaxHealth = 20`), копируя запись первого медведя сценария (Средняя — Ремейк)
- **Где в коде:** `scripts/SkirmishWilds.cs:84-87` (`_fauna.FirstOrDefault(a => a.Source.TemplateIndex == template && !string.IsNullOrEmpty(a.Source.RawRecordHex))` копирует байты `+14..+30`, включая `+19` и `+1A`), `assets/imported/scenario.json` (слот 7: медведи `#0..#3` имеют `+19 = +1A = 30`, медведи `#4..#6` — `20`).
- **Сцена для игрока:** На карте 1 игрок встречает в северном или западном лесу рождённого потомка обычного 20-HP медведя (`#4..#6`). Вместо положенных шаблоном `DAT[45] = 20` хитов этот медведь рождается с `30 HP` (`Health = 30 > MaxHealth = 20`), выдерживая на 50 % больше ударов. (Если бы `Breed` брал `+19`/`+1A` из `parent.Template.InitialCondition` или из `parent.Source.RawRecordHex`, когда родитель — зверь карты, расхождения бы не было.)

### B02. `Breed` не синхронизирует теневой пул (`ObjectPool.Store`) и не проверяет отказ `ObjectPool.Place` (`PoolRecord < 0`) (Средняя — Ремейк)
- **Где в коде:** `scripts/SkirmishWilds.cs:82-92`, `scripts/SkirmishEconomy.cs:133` (`ObjectPool.Place` вызывается до копирования `seed[0x0f]` и `seed[0x14..]`), сравнить с `scripts/SkirmishWorkerPit.cs:56, 60` (`if (pit.PoolRecord < 0) return null;` и `ObjectPool.Store(...)`).
- **Сцена для игрока:**
  1. Сразу после рождения зверя в `ObjectPool._m.Pool[child.PoolRecord]` остаются `+0F = 0x00`, `+19 = 20` (при `30` в `child.Record` на к.1) и `+2E = 0x0000` вплоть до следующего случайного вызова `SyncObjectPool()` (сохранение, мятеж, конец исследования и т. п.). Любой код, читающий теневой пул без предварительного `SyncObjectPool`, увидит неинициализированные байты.
  2. Если цепочка слота зверей переполнится (`ObjectPool.Place` вернёт `-1`), `Breed` всё равно добавит зверя в `Actors`, `_fauna` и `Occupancy` с `PoolRecord = -1`; такой зверь окажется в конце обхода `WalkPool`, не будет отцеплен в `DetachFromPool` при смерти и его голос будет считаться по `child.Id`, а не по адресу пула.

### B03. Пропуск цикла размножения, если выбранный родитель стоит вне леса, и рождение в разведанном лесу вплотную к рабочим (Низкая — Ремейк)
- **Где в коде:** `scripts/SkirmishWilds.cs:60-64, 71-80`.
- **Сцена для игрока:**
  1. Раз в `2048` обновлений (~2 мин) `StepWilds` выбирает **одного** родителя `living[_bred % living.Count]` и вызывает `Breed(parent)`. Если этот зверь в момент проверки выбежал на поляну (>3 клеток от леса) или окружён препятствиями, `Breed` возвращает `null`, и весь 2-минутный цикл для этого вида пропадает впустую без перебора остальных живых зверей.
  2. `Breed` не проверяет, разведана ли клетка игроком и есть ли рядом его рабочие/отряды: при загрузке старого сохранения (`TakeWildBeasts`) или на очередном тике зверь может появиться прямо в 1 клетке от лесорубов на разведанной кромке леса.
- *(Примечание: десинхронизация таймера `UpdatesRun / BreedUpdates <= _bred` при повторе журнала `Replay` на скоростях `×2`/`×4` разобрана в [remake-switches-1228.md](remake-switches-1228.md) как `W01`.)*
