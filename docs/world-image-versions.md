# Версионность образа мира (`WorldImage.cs`, G104)

Анализ [`scripts/WorldImage.cs`](../scripts/WorldImage.cs) и [`scripts/SkirmishReplay.cs`](../scripts/SkirmishReplay.cs) (`#1009`, версия сохранения 9): почему образ сейчас привязан к одной сборке и как сделать его переживающим обновления игры без потери надёжности.

## 1. Как `WorldImage` работает сейчас

- Заголовок (`WorldImage.Write`, строки 78–82):
  1. `Build` = `"{ModuleVersionId:N}/{Environment.Version}/1"` (смена **любого** коммита или версии .NET полностью отключает чтение образа).
  2. `Tables(templates)` = SHA-256 JSON-сериализации `TemplatesData`.
  3. SHA-256 тела образа.
- Типы и методы записываются по **`MetadataToken`** (`TypeName`, строка 144; `Head.Delegate`, строка 165). Любое добавление/переупорядочивание типа или метода сдвигает токены.
- Поля каждого типа читаются **подряд по `OrderBy(f => f.MetadataToken)`** без имён и без длин (`Fields`, строка 41).
- На случай несовпадения `Build` / `Tables` сохранение **молча откатывается на повтор журнала** (`SkirmishReplay.cs`), поэтому сохранения игрока не ломаются — они просто медленно грузятся один раз после обновления.

## 2. Опись изменений полей за последние PR (`Skirmish*.cs`)

По `git log -n 30 -- "scripts/Skirmish*.cs"`:

- **`#1006` (`3b195cb1`, `campaign-tour`):** добавлены поля/флаги совместимости (`LateFootprints`, воронки экрана `HealKept` в `Skirmish.cs`, правки `SkirmishCampaign.cs`, `SkirmishProduction.cs`, `SkirmishReplay.cs`, `SkirmishRevisit.cs`). **Меняет порядок и число полей `Skirmish`!**
- **`#1004` (`eb173dc0`, `SkirmishWorkerPit.cs`):** добавлен новый файл/тип и поля для рытья ям рабочим (`Skirmish.cs` / `SkirmishWorkerPit.cs`).
- **`#1003` (`9d440b7d`, рабочие улучшенного ИИ):** **удалены** поля/свойства заданий порта (`OreLed`, `AiMinerLed`, `CarrierLed`, `MineJob`, `TickWorker`, `TickOreWorker` — `Skirmish.cs`, `SkirmishEconomy.cs`, `SkirmishAi.cs`, `SkirmishActionWorld.cs`).
- **`#1001` (`cc21aa75`, приказы рабочему игрока):** изменены поля хранения приказов в `Skirmish.cs` / `SkirmishEconomy.cs`.
- **`#1000` (`25f6dece`, подбор предметов `902F`):** изменены поля/очереди `SkirmishContainers.cs`, `SkirmishGroundItems.cs`, `SkirmishActionWorld.cs`.
- **`#998` (`e90cde28`, маги/фантомы в `42BB`):** изменены `SkirmishRufin.cs` и поля обхода пула.
- **`#997` (`c9137969`, объекты без картинки в `42BB`):** добавлена таблица `_scripts` (`Dictionary<byte[], ...>` со ссылочным сравнением) в `Skirmish.cs`, `SkirmishPits.cs`, `SkirmishRockfall.cs`.

## 3. Что сломалось бы при чтении по именам

1. **Переименования и удаления полей** (`MineJob`, `GatherTree`, `PreferredMill` → удалены в `#1003`): при чтении старого образа по имени неизвестные поля нужно безопасно пропускать, но потеря состояния «что делал рабочий» сломает воспроизводимость относительно журнала.
2. **Смена типа поля** (например `bool` → `enum` или `int` → `uint` или `Dictionary<uint, X>` → `Dictionary<byte[], X>`): чтение по имени без версии схемы вызовет несовпадение типов.
3. **Замыкания и лямбды (нельзя назвать устойчивым именем!):**
   - В `scripts/SkirmishRockfall.cs` (`AddTrap`, строка 40): `Script(record, offset, () => RunRockfall(new RockfallWorld(this, record), record, 1), shown)` — **компилятор генерирует `<>c__DisplayClass…` и метод `<AddTrap>b__0`**, чьи имена меняются от любой соседней лямбды!
   - В `scripts/SkirmishPits.cs` (`StepPit`, строка 26): `Script(record, offset, () => StepPit(record))` — аналогично.
   - В `scripts/SkirmishWalkWorld.cs` (строка 11): `Func<int> RouteCount = () => 0; Func<Vector2I> RoutePeek = () => default; Action RouteDequeue = () => { };`.
   - В `scripts/SkirmishMining.cs` (строки 44, 51), `SkirmishPlayerSquads.cs` (строки 36–38), `SkirmishMain.cs` (строка 425): анонимные замыкания в полях/обёртках.
   - В `Skirmish.cs` поле `_scripts` хранит объекты с такими делегатами (`Head.Delegate` с `MetadataToken`).

## 4. Предлагаемый формат (v2 — «устойчивый к правкам, но честный»)

1. **Сохранять `WorldImage` как кэш ускорения, а журнал — как источник истины** (не менять главное решение `#1009`).
2. **Вместо `MetadataToken`:**
   - Таблица типов: полное имя (`Type.FullName`) + версия схемы типа.
   - Поля внутри `Head.Plain`: `(имя поля, код типа, длина в байтах, значение)` — чтобы неизвестные старые поля можно было пропустить, а новые оставить по умолчанию (только для **доказанно совместимых** правок, например добавление необязательного кэша или UI-счётчика).
3. **Убрать лямбды из сериализуемого графа `_scripts`:** заменить `Action step` на `enum ScriptKind { Rockfall, Pit, ... } + byte[] record` (обычная запись-данные вместо `<>c__DisplayClass`), а также заменить `Func`/`Action` в `SkirmishWalkWorld` на интерфейс `IRouteSource`.
4. **Двойная защита:** хранить `Build` (текущий быстрый путь) + `SchemaHash` (хэш имён и типов только сериализуемых полей `Skirmish*`, **не** зависящий от номеров строк, комментариев и правок UI/тестов!). Тогда правки в `SkirmishMain.cs` (рисование), `OriginalMenus.cs` и тестах **перестанут инвалидировать образы сохранений**!

## 5. Риски

- Ложное совпадение схемы при изменении **смысла** поля с тем же именем и типом (например, «тик» → «пол-тик») — тихое расхождение мира с журналом. Защита: ручное увеличение `SchemaEpoch` при семантических правках (плюс проверка `WorldImageChecks` в CI).
- Увеличение размера образа из-за имён полей в заголовке схемы — решается тем, что имена пишутся **один раз** в таблице типов, а не на каждый объект.

## Что сделать Claude

1. **Минимальный шаг с максимальной пользой:** заменить `Own.ModuleVersionId` в `WorldImage.Build` на **`SchemaHash`** (хэш `(FullName, FieldName, FieldType)` по достижимым типам `Skirmish*` + `SchemaEpoch`) — тогда правки UI/меню/тестов перестанут сбрасывать быструю загрузку сохранений.
2. По желанию: заменить лямбды `_scripts` (`AddTrap`, `StepPit`) на `enum ScriptKind`, чтобы граф мира вообще не содержал сгенерированных компилятором `<>c__DisplayClass`.
