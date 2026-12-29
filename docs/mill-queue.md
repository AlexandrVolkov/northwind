# Очередь у лесопилки и новые рабочие (G188)

Аудит правил ремейка для очереди у лесопилки (`WatchMills`, `Detour`, `Alerts`) и новых рабочих (`Foreman`, `RallyPoints`, переход карт, передача юнитов) по коду [`scripts/SkirmishMillQueue.cs`](../scripts/SkirmishMillQueue.cs), [`remake/Alerts.cs`](../remake/Alerts.cs), [`remake/Foreman.cs`](../remake/Foreman.cs), [`remake/RallyPoints.cs`](../remake/RallyPoints.cs), [`scripts/SkirmishEconomy.cs`](../scripts/SkirmishEconomy.cs), [`scripts/SkirmishMining.cs`](../scripts/SkirmishMining.cs), [`scripts/SkirmishCaptives.cs`](../scripts/SkirmishCaptives.cs), [`scripts/SkirmishBribe.cs`](../scripts/SkirmishBribe.cs), [`scripts/SkirmishMessages.cs`](../scripts/SkirmishMessages.cs), [`scripts/SkirmishCampaign.cs`](../scripts/SkirmishCampaign.cs).

- **Порт:** `MillDetours = false`, а `Foreman`, `RallyPoints` и `Alerts` живут только в `remake/` — чистый порт не затронут.
- **Решено пользователем (ошибкой не считается):** новый рабочий без прежней работы ждёт приказа.

## Сводка случаев: очередь у лесопилки (`WatchMills`, `Detour`, `Alerts`)

| Случай | Сцена | Код | Вердикт |
|---|---|---|---|
| Лесопилка строится | Рабочий с бревном стоит у двери строящейся лесопилки (`ConstructionRemaining > 0`) | [`SkirmishMillQueue.cs:37`](../scripts/SkirmishMillQueue.cs#L37) | **верно** (отфильтрована из `mills`; кроме случая, когда рядом в зоне `9×9` двери стоит другая готовая лесопилка) |
| Лесопилка улучшается | Лесопилка игрока в процессе `GradeLeft > 0`, рабочий ждёт 35 с | [`SkirmishGrades.cs:5, 49-53`](../scripts/SkirmishGrades.cs#L49-L53), [`OriginalBuildingScripts.cs:282-305`](../scripts/OriginalBuildingScripts.cs#L282-L305) | **верно** (при улучшении лесопилка продолжает принимать брёвна, затор настоящий) |
| Лесопилка в авторемонте | Повреждённая лесопилка (`+19 > DAT[46]`) чинится флагом `Repairing = true` | [`SkirmishEconomy.cs:198, 202-225`](../scripts/SkirmishEconomy.cs#L198-L225) | **верно** (авторемонт не останавливает приём дерева) |
| Лесопилка в ручном ремонте (`ScriptOrders`) | Игрок нажал «Ремонт» (`Record[0x14]` переходит в состояние `1`, `+0F = 1`), дерево не принимается | [`SkirmishEconomy.cs:193-196`](../scripts/SkirmishEconomy.cs#L193-L196), [`SkirmishMillQueue.cs:37`](../scripts/SkirmishMillQueue.cs#L37) | **ошибка (`Q02`)**: `mills` не проверяет состояние `0`, лесопилка остаётся в списке и может стать целью `Detour` |
| Лесопилка горит / сильно повреждена | Пожар опустил здоровье до `+19 <= DAT[46]`, приём дерева остановлен | [`OriginalBuildingScripts.cs:286`](../scripts/OriginalBuildingScripts.cs#L286), [`SkirmishMillQueue.cs:37`](../scripts/SkirmishMillQueue.cs#L37) | **ошибка (`Q02`)**: `mills` не проверяет ни пожар, ни `+19 > DAT[46]`, и даже может отправить рабочего к горящей/нерабочей лесопилке |
| Рабочий несёт руду (`+31 = 1` или `2`) | Рудокоп с золотом/металлом остановился в зоне `9×9` вокруг двери лесопилки на 35 с | [`SkirmishMillQueue.cs:42`](../scripts/SkirmishMillQueue.cs#L42) | **ошибка (`Q01`)**: проверяется `Record[0x31] != 0` вместо `== 3`; рудокопа уводит к другой лесопилке и даёт ложное оповещение |
| Рабочий с грузом в отряде / на «Стоять» / в цепочке приказов / у точки сбора | Рабочий с бревном/рудой оставлен в зоне `9×9` двери лесопилки по приказу «Стоять», в отряде (`+1B != 0`), в `OrderChain`/`AttackMove` или у точки сбора | [`SkirmishMillQueue.cs:40-47`](../scripts/SkirmishMillQueue.cs#L40-L47) | **ошибка (`Q03`)**: не проверяется ни состояние сдачи `(+14 & 7) == 4`, ни `+1B`, ни «Стоять»/цепочка — через 35 с приказ игрока срывается |
| Другая лесопилка недостроенная | Единственная вторая лесопилка ещё строится (`ConstructionRemaining > 0`) | [`SkirmishMillQueue.cs:37`](../scripts/SkirmishMillQueue.cs#L37) | **верно** (не попадает в `mills`) |
| Другая лесопилка дальняя или у врага на виду | Вторая лесопилка на другом конце карты или рядом с вражеским войском/башнями | [`SkirmishMillQueue.cs:46`](../scripts/SkirmishMillQueue.cs#L46) | **ошибка (`Q04`)**: нет ни предела дальности, ни проверки врагов, ни проверки затора на второй лесопилке |
| Ближайшая другая лесопилка за водой (непроходима), но есть третья достижимая | `mills` находит ближайшую по Чебышёву за рекой, `OrderMove` отказывает | [`SkirmishMillQueue.cs:46-47`](../scripts/SkirmishMillQueue.cs#L46-L47), [`Alerts.cs:56`](../remake/Alerts.cs#L56) | **ошибка (`Q04`)**: берётся только `FirstOrDefault()`, третья лесопилка не пробуется, а `Alerts` ложно пишет «другой лесопилки нет» |
| В пути у рабочего отняли груз, он погиб или цель разрушена (`DetourMill != 0`) | Рабочий погиб (`!Alive`), сбросил груз (`+31 == 0`) или целевая лесопилка сгорела | [`SkirmishMillQueue.cs:33`](../scripts/SkirmishMillQueue.cs#L33) | **верно** (`DetourMill` сбрасывается в `0`, лишнего `WriteOrder` нет) |
| Игрок вручную перенаправил рабочего в пути (`DetourMill != 0`) | Игрок дал `Move`/`Stop`/`Hold`/`Retreat` рабочему, пока он шёл в обход | [`Skirmish.cs:1038-1076, 1148-1154`](../scripts/Skirmish.cs#L1038-L1076), [`SkirmishMillQueue.cs:34-35`](../scripts/SkirmishMillQueue.cs#L34-L35) | **ошибка (`Q05`)**: приказы игрока не очищают `DetourMill`; как только рабочий остановится, `WatchMills` насильно выполнит `WriteOrder(w, 0x60)` |
| Оповещение в `Alerts` при загрузке или смене карты | Загрузка сохранения или возврат на карту с `MillJams > 0` | [`Alerts.cs:30, 56`](../remake/Alerts.cs#L56) | **верно** (`if (!first && b.MillJams > _jams)` синхронизирует `_jams` без ложного показа) |

## Сводка случаев: `Foreman` и новые рабочие

| Случай | Сцена | Код | Вердикт |
|---|---|---|---|
| Новый рабочий без точки сбора | Замок выпустил рабочего, точка сбора не задана | [`Foreman.cs:39`](../remake/Foreman.cs#L39) | **верно** (нет в `_jobs` и `CanFell == true` — ждёт приказа) |
| Новый рабочий с точкой сбора на дереве | Точка сбора замка поставлена на клетку леса (`Fellable == true`) | [`RemakeOverlay.cs:289`](../remake/RemakeOverlay.cs#L289), [`RallyPoints.cs:50`](../remake/RallyPoints.cs#L50), [`Foreman.cs:54`](../remake/Foreman.cs#L54) | **верно** (`Rally.Tick` идёт раньше `Foreman.Tick`, вызывает `GatherTimber` → попадает в `_jobs`, рабочий идёт рубить сразу и далее подхватывается `Foreman`) |
| Новый рабочий с точкой сбора на кусте/вырубленном дереве | Точка сбора стояла на одиночном кусте или дереве, которое успели срубить до выхода рабочего | [`RallyPoints.cs:50-52`](../remake/RallyPoints.cs#L50-L52), [`Foreman.cs:39`](../remake/Foreman.cs#L39) | **верно / оговорка**: `Fellable` становится `false`, рабочий идёт простым `Move` к клетке и ждёт приказа без авторубки |
| Новый рабочий с точкой сбора на готовой шахте | Точка сбора замка на готовой шахте игрока с рудой | [`RallyPoints.cs:49`](../remake/RallyPoints.cs#L49), [`Foreman.cs:54`](../remake/Foreman.cs#L54) | **верно** (`WorkMine` пишется в журнал → попадает в `_jobs`, рабочий идёт на шахту и при истощении переводится `Foreman`) |
| Новый рабочий с точкой сбора на строящейся шахте | Точка сбора поставлена на шахту, пока `ConstructionRemaining > 0` | [`RallyPoints.cs:49`](../remake/RallyPoints.cs#L49), [`Foreman.cs:63-68`](../remake/Foreman.cs#L63-L68) | **ошибка (`Q06`)**: `RallyPoints` не проверяет `ConstructionRemaining <= 0`, отдаёт `WorkMine` (попадает в `_jobs`), рабочий упирается в стройку, становится `Idle`, и через 10 с `Foreman` угоняет его в лес или другую шахту |
| Рабочий, освобождённый из плена | Разрушение «Закованного воина» (к.2) или «Тюрьмы» (к.6) | [`SkirmishCaptives.cs:5-6, 15-16`](../scripts/SkirmishCaptives.cs#L15-L16) | **верно** (сюжетные пленники освобождают только воина `ARMY__01 #19`, пленных рабочих в игре нет) |
| Переманенный рабочий (подкуп) | Попытка подкупить армию соседа | [`SkirmishBribe.cs:37`](../scripts/SkirmishBribe.cs#L37) | **верно** (`Bribable` требует `Worker: false`, рабочих подкупить нельзя) |
| Рабочий перешедшего поселения (капитуляция `Surrender → HandOver`) | Сосед сдался игроку, его рабочие (пустые и с грузом) получили `Team = 0` | [`SkirmishMessages.cs:143-148`](../scripts/SkirmishMessages.cs#L143-L148), [`Foreman.cs:39, 62`](../remake/Foreman.cs#L39) | **верно** (пустой не в `_jobs` → ждёт приказа; с грузом `CanFell == false` → `CarryLoad` относит груз, после чего пустой ждёт приказа) |
| Рабочий, вернувшийся с другой карты (`ReceiveFromMap`) | Рабочий ушёл за край карты и вернулся с предводителем (`FirstArrival` / `ComeBack`) | [`SkirmishCampaign.cs:365`](../scripts/SkirmishCampaign.cs#L365), [`Foreman.cs:39`](../remake/Foreman.cs#L39), [`RallyPoints.cs:32-36`](../remake/RallyPoints.cs#L32-L36) | **ошибка (`Q07`)** в `RallyPoints`: новый `Id` не в `_known`, и если в пределах 3 клеток (`96 px`) от точки прибытия стоит производитель с точкой сбора, `RallyPoints` угоняет прибывшего рабочего как новобранца; в `Foreman` из-за нового `Id` он не находится в `_jobs` и ждёт приказа (верно) |

---

## Подробный разбор ошибок (`Q01`–`Q07`)

### Q01. `WatchMills` путает рудокопов (`+31 = 1, 2`) с дровосеками (`+31 = 3`)
- **Код:** [`scripts/SkirmishMillQueue.cs:42`](../scripts/SkirmishMillQueue.cs#L42).
- **Причина:** проверяется `w.Record[0x31] == 0 ? null : ...`, хотя `0x31 = 1` — золото, `2` — металл, и только `3` — дерево ([`OriginalBuildingScripts.cs:298`](../scripts/OriginalBuildingScripts.cs#L298), [`SkirmishMining.cs:14, 90`](../scripts/SkirmishMining.cs#L14)).
- **Сцена:** лесопилка стоит неподалёку от замка или на пути от шахты. Рудокоп с мешком золота (`+31 = 1`) остановился в квадрате `9×9` вокруг двери лесопилки (`DoorRoom = 2` → `5×5`, плюс `Grow(2)` → `9×9`) на 35 с. `WatchMills` отправляет его в обход к **другой лесопилке**, выводит оповещение «Очередь у лесопилки», а по приходе туда вызывает `WriteOrder(w, 0x60)`, после чего рудокоп всё равно разворачивается обратно к замку.

### Q02. `WatchMills` включает в `mills` горящие / повреждённые (`+19 <= DAT[46]`) и ремонтируемые вручную лесопилки
- **Код:** [`scripts/SkirmishMillQueue.cs:37`](../scripts/SkirmishMillQueue.cs#L37), [`scripts/SkirmishEconomy.cs:193-196`](../scripts/SkirmishEconomy.cs#L193-L196), [`scripts/OriginalBuildingScripts.cs:286`](../scripts/OriginalBuildingScripts.cs#L286).
- **Причина:** фильтр `mills` проверяет только `Alive && Structure && !Demolished && !OldRecord && ConstructionRemaining <= 0`, не проверяя:
  1. `(sbyte)a.Record[0x19] > (sbyte)a.Parameters[0x46]` — порог работоспособности (при падении здоровья от пожара/боя `OriginalBuildingScripts.cs:286` перестаёт принимать брёвна, и `OriginalWorkerDelivery.FindReceiver` игнорирует такую лесопилку);
  2. `(a.Record[0x14] & 7) == 0` — при ручном ремонте (`ScriptOrders`) лесопилка переходит в состояние `1` и не принимает брёвна.
- **Сцена:** одна лесопилка горит (здоровье упало `<= DAT[46]`) или чинится вручную. Она остаётся в `mills`: если вторая лесопилка перегружена, `WatchMills` может отправить рабочих именно к нерабочей лесопилке, а при прибытии `WriteOrder(w, 0x60)` (`FindReceiver`) отправит их обратно.

### Q03. Перехват рабочих, стоящих по приказу игрока («Стоять», в отряде, в `OrderChain`, у точки сбора)
- **Код:** [`scripts/SkirmishMillQueue.cs:40-47`](../scripts/SkirmishMillQueue.cs#L40-L47).
- **Причина:** `WatchMills` не проверяет, что рабочий находится в состоянии доставки груза (`(w.Record[0x14] & 7) == 4`), а также не проверяет `w.Record[0x1b] == 0` (отряд) и не знает о состоянии `OrderChain` / `Holding` / `Foreman._told`. Зона захвата при этом очень широкая — `9×9` клеток вокруг двери лесопилки (`DoorGround.Grow(2)`).
- **Сцена:** игрок приказал рабочему с бревном (или в составе отряда) «Стоять» в 4 клетках от двери лесопилки (или его держит шаг `OrderChain`). Через `35` с `WatchMills` срывает приказ, шлёт рабочего `OrderMove` к другой лесопилке и `WriteOrder(w, 0x60)` на сдачу груза.

### Q04. Выбор запасной лесопилки: нет перебора при непроходимости, нет проверки дальности, врагов и затора, ложный текст в `Alerts`
- **Код:** [`scripts/SkirmishMillQueue.cs:34-35, 46-50`](../scripts/SkirmishMillQueue.cs#L46-L50), [`remake/Alerts.cs:56`](../remake/Alerts.cs#L56).
- **Причина:**
  1. `FirstOrDefault()` пробует только **одну** ближайшую по Чебышёву лесопилку `other`. Если она стоит за водой и `Detour(w, other)` возвращает `false` (`OrderMove` не находит путь), цикл не проверяет третью (достижимую) лесопилку, оставляет `MillJamDetoured = false`, и `Alerts.cs:56` выводит ложное **«Очередь у лесопилки: рабочие ждут, другой лесопилки нет»**.
  2. Нет ограничения по расстоянию (рабочий идёт через всю карту), нет проверки врагов у запасной лесопилки и на маршруте, нет проверки, что на второй лесопилке тоже затор (при двух забитых лесопилках рабочие каждые 35 с гоняются между ними).
  3. Если в пути рабочий потерял маршрут далеко от `aim` (`Apart > 4`, `!w.Stepping && w.Goal == null`), строки `34-35` всё равно вызывают `WriteOrder(w, 0x60)` — возвращая рабочего на ближайшую (чаще всего прежнюю) лесопилку.

### Q05. Ручные приказы игрока не сбрасывают `DetourMill`
- **Код:** [`scripts/Skirmish.cs:1038-1076, 1148-1154`](../scripts/Skirmish.cs#L1038-L1076), [`scripts/SkirmishExtraRules.cs:61`](../scripts/SkirmishExtraRules.cs#L61), [`scripts/SkirmishRetreat.cs:30`](../scripts/SkirmishRetreat.cs#L30), [`scripts/SkirmishMillQueue.cs:31-36`](../scripts/SkirmishMillQueue.cs#L31-L36).
- **Сцена:** `WatchMills` отправил рабочего к дальней лесопилке (`w.DetourMill = other.Id`). По дороге игрок заметил врагов и отдал рабочему `Move` в тыл или `Stop`. Ни один приказ игрока не очищает `w.DetourMill`. Как только рабочий останавливается (`!w.Stepping && w.Goal == null`), на следующей проверке (раз в `128` обновлений) `SkirmishMillQueue.cs:34-35` видит `DetourMill != 0` и насильно выполняет `WriteOrder(w, 0x60)`, отправляя рабочего обратно к лесопилке вопреки приказу игрока.

### Q06. `RallyPoints` отправляет нового рабочего на недостроенную шахту, после чего `Foreman` угоняет его в лес
- **Код:** [`remake/RallyPoints.cs:49`](../remake/RallyPoints.cs#L49), [`remake/Foreman.cs:54, 63-68`](../remake/Foreman.cs#L63-L68).
- **Сцена:** игрок заложил шахту (`ConstructionRemaining > 0`) и сразу поставил на неё точку сбора замка. Вышедший рабочий получает `b.WorkMine([unit.Id], mine.Id)` (что записывает шахту в `Foreman._jobs`), подходит к стройке, не может войти и встаёт в `Idle`. Через 10 с `Foreman` (который проверяет `ConstructionRemaining <= 0`) не находит эту шахту среди готовых и переводит рабочего в лес или на другую шахту вместо ожидания достройки.

### Q07. `RallyPoints` перехватывает рабочего, прибывшего с другой карты рядом с производителем
- **Код:** [`scripts/SkirmishCampaign.cs:365`](../scripts/SkirmishCampaign.cs#L365), [`remake/RallyPoints.cs:32-36`](../remake/RallyPoints.cs#L32-L36).
- **Сцена:** рабочий возвращается с соседней карты (`ReceiveFromMap`), получая новый `Id = _nextEconomyId++`. Поскольку `RallyPoints._known` не знает этого `Id`, а точка прибытия оказалась в пределах 3 клеток (`96 px`) от здания с заданной точкой сбора, `RallyPoints.Tick()` принимает вернувшегося рабочего за новобранца и уводит его в точку сбора.
