# Лишняя работа ремейка в каждом кадре

Разбор по коду всех вычислений, проходов по спискам, аллокаций и перерисовок, которые `remake/` выполняет в `_Process`, `_Draw` и вызываемых из них `Tick()`. Все перечисленные места относятся **только к ремейку**: при запуске порта через `res://scenes/menus.tscn` классы из `remake/` не загружаются.

> [!IMPORTANT]
> **Общий множитель двухчасовой партии:** в [`Skirmish`](../scripts/Skirmish.cs) погибшие бойцы и разрушенные здания **не удаляются** из `Battle.Actors` (`Alive = false`, `Removed = true`; удаляются только кувшины, пленники, обвалы, ямы и предметы на земле). Поэтому после двух часов игры при 300 живых бойцах длина `Battle.Actors` (`A`) исчисляется тысячами записей, и любой проход по `b.Actors` или `game.DrawnObjects` (`Battle.Actors.Where(...)`) растёт с длительностью партии, а не только с текущим числом живых.
>
> **Общий множитель частоты:** все пять экранных узлов ремейка ([`RemakeOverlay`](../remake/RemakeOverlay.cs), [`RemakePanel`](../remake/RemakePanel.cs), [`Shades`](../remake/Shades.cs), [`Pointer`](../remake/Pointer.cs), [`LeftBoard`](../remake/LeftPlaces.cs)) вызывают `QueueRedraw()` безусловно в каждом `_Process` (60+ Гц), включая паузу и открытые модальные окна.

Оценки времени в миллисекундах без замера не даются (замеры ведутся отдельно в C153); рейтинг построен по асимптотике и объёму повторяющейся работы при **300 живых бойцах (`N`)**, **тысячах накопленных записей в `Actors` (`A`)** и **2 часах игры (длинный журнал `J`, десятки зданий `B`)**.

---

## Топ-10 самых тяжёлых мест

### 1. `Shades._Process` / `Shades._Draw` / `Shades.Hidden()` — вложенный `O(U × W × 5)` с `Image.GetPixel` в каждом кадре

- **Где:** [`Shades.cs`](../remake/Shades.cs) (`_Process`, `_Draw`, `Hidden`, `Solid`).
- **Частота:** каждый кадр (`_Process` безусловно вызывает `QueueRedraw()`, даже на паузе и при выключенной настройке `"shades"`).
- **От чего растёт:** `A` (`game.DrawnObjects` обходит весь `Battle.Actors`), видимые живые бойцы `U` (до 300), видимые здания и декорации выше 24 px `W` в `view.Grow(160)` — вложенный цикл `O(U × W × 5)` с нативными вызовами `Image.GetPixel` (до 5 точек тела на каждую пару `(боец, перекрытие)`), два `ToList()` и повторные вызовы `game.PictureOf(a)`.
- **Предложение:** при выключенном `"shades"` или на паузе без движения камеры не вызывать `QueueRedraw()`; пересчитывать `Hidden()` не чаще раза в игровой тик (`UpdatesRun`) или при сдвиге камеры; перед чтением пикселей отсекать по AABB (`Rect2`) и хранить 1-битную альфа-маску атласа в управляемом `byte[]` вместо обращений к Godot `Image.GetPixel`.
- **Что изменится, если делать реже:** появление/исчезновение контура за зданием сдвинется не более чем на 1 игровой тик (1/18 с), при этом смещение спрайта между тиками в `_Draw` всё равно продолжает идти через `Motion.Of(a)`.

### 2. `RemakePanel._Process` / `_Draw` и `RemakePanel.Covers()` — каскад повторных сканов `b.Actors`, `ToList()` и измерений текста 60 раз/с

- **Где:** [`RemakePanel.cs`](../remake/RemakePanel.cs) (`_Process`, `_Draw`, `DrawWood`, `DrawMap`, `DrawGroups`, `DrawSelected`, `DrawCard`, `Covers`, `Tabs`, `Selected`, `TextWidth`, `Fit`), [`WorkStrip.cs`](../remake/WorkStrip.cs) (`Works`, `DrawWorks`), [`HousesPage.cs`](../remake/HousesPage.cs) (`LowHouses`, `Houses`, `DrawHouses`), [`Gates.cs`](../remake/Gates.cs) (`All`, `AllShut`), [`InfoPages.cs`](../remake/InfoPages.cs) (`TipLines`, `DrawTip`), [`SettingsPages.cs`](../remake/SettingsPages.cs) (`DrawDots`), [`RemakeCommands.cs`](../remake/RemakeCommands.cs) (`Card`, `OwnLetters`).
- **Частота:** каждый кадр (безусловный `QueueRedraw()` в `RemakePanel._Process`), а `Covers(mouse)` — **многократно за один кадр** (из `SignAt`, `DrawTip`, `DrawSite`, `Reaches`, `_HasPoint`, а также внутри циклов `DrawLost` и `DrawPlans` — по разу на каждое разрушенное/запланированное здание).
- **Что повторяется в каждом кадре:**
  - `DrawMap` вызывает `IdleWorkers()` (`b.Actors.Where(...).ToList()`), `HasWorkers` (`b.Actors.Any`), `HasGates` (`Gates.All()` → `b.Actors.Where(...).ToList()`), `DrawGates` (`AllShut` → повторно `Gates.All()`), `DrawTurncoats` (`b.Turncoats`), `DrawDots` (при `ColorBlind` — полный обход `DrawnObjects`);
  - `DrawWorks` вызывает `Works()`: два прохода по `b.Actors` с сортировкой `OrderBy().ThenBy()`, выделением массивов, строк и до 3 вызовов `ResearchTree` на лабораторию;
  - `DrawHouses` каждый кадр считает `LowHouses().Count()` (полный скан `A`) даже при закрытом окне; при открытом — ещё 3 раза `LowHouses().Count(...)`, `NextAutoGrade()` (сортировка) и `Houses()` (сортировка по 4 ключам + `ToList()`);
  - `DrawGroups` вызывает `Tabs()` (`9 × Groups.Members` → 9 `ToList()`), а затем повторно `Members()` + `ToHashSet()` для каждой непустой вкладки;
  - `DrawCard` каждый кадр строит `Commands.Card()` (`Soldiers()`×2, `Own()`, `Turncoats()`, `OwnLetters` с `card.Take(k).ToList()` в цикле) и для каждой кнопки с «держать запас» вызывает `Producers.Have()` (`b.Actors.Where(...).ToList()`);
  - `DrawSelected` при выделении 300 бойцов сортирует их каждый кадр, пересчитывает `UnitRects(300)` и рисует 300 портретов, полосок, шевронов и счётчиков убийств (`TextWidth` + `DrawStringOutline`);
  - `DrawWood` каждый кадр заново аллоцирует точки, UV, цвета, 5 полилиний тени и синусоиду `wave` (~300 точек), хотя геометрия меняется только в `Arrange()`;
  - `Covers` при наведении на карту вызывает `Unrest()` (скан `_aiBlocks` и сборка строк), `WorkAt` → `Works()`, и в хвосте всегда `Tabs()` (`9 × ToList()`);
  - десятки вызовов `TextWidth`/`Fit` на кадр каждый раз гоняют `Spelled()` (`Replace`×2) и `Font.GetStringSize(..., 64)`.
- **От чего растёт:** `A` (все акторы за 2 часа), число зданий `B`, размер выделения `S` (до 300), число меток разрушенных зданий и планов `L`.
- **Предложение:** кэшировать геометрию `DrawWood` в `Arrange()`; вычислять `Panel.Covers(mouse)` один раз на кадр; собрать единый снимок панели (`IdleWorkers`, `Gates`, `Works`, `LowHouses`, `Tabs`, `Card`, `Have`) на смену `UpdatesRun`/выделения/ресурсов; кэшировать ширины повторяющихся строк; вызывать `QueueRedraw()` по грязевому флагу (смена тика, ввода, окна или активного мигания).
- **Что изменится, если делать реже:** числа и списки на панели обновятся с частотой симуляции (18 Гц) и мгновенно при вводе вместо 60 Гц — для игрока разница невидима.

### 3. `Motion.Tick()` — пересборка `Dictionary` по всем мёртвым и живым не-зданиям 18–72 раза/с

- **Где:** [`Motion.cs`](../remake/Motion.cs) (`Tick`, `Of`).
- **Частота:** каждый игровой тик (`UpdatesRun`: 18 раз/с при `×1`, до 72 раз/с при `×4`).
- **От чего растёт:** `A` (число **всех** когда-либо созданных не-зданий за 2 часа, так как `foreach (var a in b.Actors) if (!a.Structure)` **не проверяет `a.Alive` / `!a.Removed`**) плюс длина `Stones`, `Dust`, `Fragments`. Каждый тик создаётся новый `Dictionary<object, (Vector2, Vector2)>` на тысячи записей.
- **Предложение:** пропускать мёртвых (`if (!a.Structure && (a.Alive || a.Dying))`), не обновлять при `!RemakeSettings.Smooth`, переиспользовать два словаря с `Clear()` вместо `new Dictionary` каждый тик.
- **Что изменится, если делать реже:** обновлять по-прежнему нужно на тике мира, но пропуск мёртвых и переиспользование словаря визуально не меняют ничего.

### 4. `AttackMove.Tick()` и `Nearest()` — `O(M × F log F)` при марше большой армии

- **Где:** [`AttackMove.cs`](../remake/AttackMove.cs) (`Tick`, `Nearest`, `IsFoe`, `ReadOrders`).
- **Частота:** раз в 6 игровых тиков (`3` раза/с при `×1`, до `12` раз/с при `×4`); `ReadOrders` — каждый `_Process`.
- **От чего растёт:** `A` (`foes = b.Actors.Where(IsFoe).ToList()`), число идущих с боем `M` (до 300) × число видимых врагов `F` (до 150–300). Внутри цикла по `_marches.ToList()` для каждого бойца делается линейный `foes.Find(...)` и полная сортировка `foes.Where(...).OrderBy(...).ThenBy(...).ThenBy(...).ThenBy(...).FirstOrDefault()` с аллокациями итераторов и буфера сортировки.
- **Предложение:** заменить `OrderBy().FirstOrDefault()` на один цикл поиска лучшей цели без аллокаций; хранить `foes` в словаре по `Id` и разложить по грубой клеточной сетке (шаг `Sight = 8`), чтобы каждый боец просматривал только соседние ячейки; распределить `M` по фазам тика.
- **Что изменится, если делать реже:** при распределении по фазам реакция отдельного бойца на нового врага задержится в пределах того же окна `Period = 6` тиков (~0,33 с), но исчезнут пиковые кадры.

### 5. `Foreman.Tick()` / `ReadOrders()` / `Employ()` / `Hands()` / `Tree()` — `O(W × M × A)` + спираль на 9409 клеток + чтение всего журнала `J`

- **Где:** [`Foreman.cs`](../remake/Foreman.cs) (`Forget`, `Tick`, `ReadOrders`, `Employ`, `Hands`, `Tree`, `Stranded`).
- **Частота:** `ReadOrders` в каждом `_Process`; `Tick` раз в 9 тиков (`2` раза/с при `×1`, до `8` раз/с при `×4`); `Employ` раз в `Patience = 10` с на каждого безработного.
- **От чего растёт:**
  - **Длина журнала `J`:** в `Forget()` стоит `_read = 0` (в отличие от `AttackMove`/`Plans`/`Alarm`), поэтому при создании/смене битвы без `Restore` (или при вызове `Keep()` до `Restore`) `ReadOrders` прогоняет весь двухчасовой журнал `J`, а для каждой записи `SquadMove`/`SquadAttack`/`SquadTimber`/`SquadMine`/`SquadCapture` вызывает `AttackMove.Ordered` → `b.SquadMembers(...)` (скан цепочки игрока).
  - **Акторы `A` и шахты `M`:** каждые 0,5 с `b.Actors.Where(Team==0 && Worker).ToList()` сканирует всех `A`; внутри `Employ` на каждого безработного рабочего `W` снова сканируется `A` для `mines`, `A` для лесопилки и для **каждой** шахты вызывается `Hands(b, m)` (ещё один полный скан `A` — итого `O(W × M × A)`).
  - **Клетки карты:** `Tree(b, from)` проверяет квадрат `±48` клеток (**9409 клеток**). После 2 часов, когда лес вырублен, каждый простаивающий рабочий каждые 10 с обходит все 9409 клеток.
- **Предложение:** в `Tick()` заранее за один проход по живым рабочим построить словарь `hands[mineId]` и флаг наличия лесопилки; кэшировать отсутствие леса по карте/сектору на несколько секунд; не сканировать старый хвост журнала при инициализации без нужды.
- **Что изменится, если делать реже:** при увеличении шага проверки (например, раз в 18–36 тиков) рабочий при `Patience = 10` с уйдёт на работу на 1–2 с позже — для игрока незаметно.

### 6. `RemakeOverlay._Draw()` — три прохода по `DrawnObjects`, `Reach.Border` `O(T² × 180)` и `DrawChains` `O(S²)` каждый кадр

- **Где:** [`RemakeOverlay.cs`](../remake/RemakeOverlay.cs) (`_Process`, `_Draw`, `DrawGrades`, `DrawChains`, `DrawReach`, `DrawPlans`, `DrawLost`), [`SkillPanel.cs`](../remake/SkillPanel.cs) (`DrawSkillMarks`), [`BribePage.cs`](../remake/BribePage.cs) (`DrawMasks`), [`Reach.cs`](../remake/Reach.cs) (`Border`).
- **Частота:** каждый кадр (`_Process` безусловно вызывает `QueueRedraw()`).
- **От чего растёт:**
  - `A`: в одном `_Draw()` ленивый `game.DrawnObjects` (`Battle.Actors.Where(...)`) перебирается **трижды** (`DrawSkillMarks`, `DrawGrades`, цикл полосок здоровья), плюс `DrawMasks` обходит `b.Turncoats` (четвёртый скан `Actors`);
  - `S` (выделенные бойцы, до 300): в `DrawChains` для каждого `id` в `Selection` ищется цепочка и вложенно выполняется `game.Selection.Where(...)` (`O(S²)` при 300 бойцах в разных цепочках);
  - `T` (выделенные башни): `Reach.Border` каждый кадр генерирует `180` точек через `Rotated` на каждую башню и проверяет `all.TrueForAll(o => DistanceTo >= Radius)` (`O(T² × 180)` + аллокации массивов);
  - `L` (планы и потерянные здания): `DrawPlans` каждый кадр вызывает `Plans.Waits(plan)` → `b.WantsClearing(...)` (проверка всех клеток отпечатка здания), а `DrawLost` и `DrawPlans` вызывают `Panel.Covers(mouse)` на каждой итерации цикла.
- **Предложение:** собрать видимых живых акторов за один проход; кэшировать полилинии `Reach.Border` до смены выделения/уровня/клетки под мышью; вынести `Panel.Covers(mouse)` из циклов `DrawLost`/`DrawPlans` и кэшировать `Plans.Waits` на тик; в `DrawChains` группировать по цепочкам за `O(S)`.
- **Что изменится, если делать реже:** контуры дальности, цепочки и подписи планов между тиками и кликами вообще не меняются — картинка останется идентичной.

### 7. `Alerts.Tick()` — двойной скан `b.Actors` и пересоздание коллекций каждый игровой тик

- **Где:** [`Alerts.cs`](../remake/Alerts.cs) (`Tick`, `Forged`, `Taught`).
- **Частота:** каждый игровой тик (`UpdatesRun`: 18 раз/с при `×1`, до 72 раз/с при `×4`).
- **От чего растёт:** `A` (все акторы за 2 часа). На каждом тике: `b.Actors.Where(Team==0 && Surprise>0).Select(Id).ToHashSet()` (полный скан `A` + аллокация `HashSet`), затем полный `foreach (var a in b.Actors)` с новым `present = new HashSet<uint>()`, зачистка словарей `_last`/`_grades`/`_ore` через `.Where(...).ToList()`, а также ежетиковые копии массивов `b.SmithyState()` и `b.SkillState()`.
- **Предложение:** запускать `Alerts.Tick()` с периодом 4–6 тиков (~3–4 Гц), объединить сбор `Surprise` с основным циклом и переиспользовать `present` и буферы состояний через `Clear()`.
- **Что изменится, если делать реже:** уведомления о нападении/постройке и автосброс скорости `×4 → ×1` сработают максимум на 0,2–0,3 с позже.

### 8. `MapMarks.Look()` и `Exits()` — скан `b.Actors` и проба занятости `CanStand` по периметру карты

- **Где:** [`MapMarks.cs`](../remake/MapMarks.cs) (`Look`, `Exits`).
- **Частота:** раз в 9 тиков (`2` раза/с при `×1`, до `8` раз/с при `×4`), вызывается из `RemakePanel._Draw()` → `DrawMarks()`.
- **От чего растёт:** `A` (полный обход `b.Actors` с `Explored` и `HiddenFrom`) и **периметр карты** (`2W + 2H`, до 512 краевых клеток): для каждой открытой стороны и каждой клетки края вызывается `b.CanStand(b.Hero, c)` → `StepAdmission` → `OriginalMovementAdmission.ProbeArea` (полная проверка сетки занятости и маски врагов).
- **Предложение:** обновлять метки раз в 36–54 тика (~2–3 с); выходы `Exits()` кэшировать по числу разведанных клеток на каждом краю (рельеф не меняется, пересчёт нужен только когда открылась новая краевая клетка).
- **Что изменится, если делать реже:** новая или исчезнувшая метка сундука/выхода обновится на миникарте с задержкой 1–2 с.

### 9. `Producers.Tick()` / `FillStocks()` / `Have()`, `RallyPoints.Tick()` и `OrderChain.Tick()` — вложенные сканы `b.Actors` и дублирующее чтение `Journal`

- **Где:** [`Producers.cs`](../remake/Producers.cs) (`Tick`, `FillStocks`, `Have`, `ReadOrders`), [`RallyPoints.cs`](../remake/RallyPoints.cs) (`Tick`), [`OrderChain.cs`](../remake/OrderChain.cs) (`ReadOrders`, `Tick`).
- **Частота:** `Producers.Tick()` (повторы) и `OrderChain.Tick()` — каждый `_Process` (60 Гц, без привязки к `UpdatesRun`); `RallyPoints.Tick()` — каждый игровой тик (`18–72` раз/с); `FillStocks()` — раз в 9 тиков (`2–8` раз/с).
- **От чего растёт:**
  - `FillStocks()` для **каждой** записи `(здание, вид)` в `_wanted` вызывает `Have(p, kind)` → `b.Actors.Where(Team==0 && Alive).ToList()` (полный скан `A` + аллокация `List` + обход очередей всех производителей). При `K` видах в автоподдержании — `K` полных проходов по `A` каждые 0,5 с;
  - `RallyPoints.Tick()` каждый тик делает `b.Actors.Where(a => _known.Add(a.Id)).ToList()` (полный скан `A` 18–72 раза/с) и при выходе каждого нового бойца повторно обходит `b.Actors`;
  - `OrderChain.Tick()` на каждом кадре копирует `_chains.ToList()` и `Own(chain.Units)` (аллокации 60 раз/с), а `OrderChain.Forget()` ставит `_read = 0` и перечитывает весь журнал `J` при смене битвы (вместе с остальными 6 читателями `Journal` в `TickOrders()`).
- **Предложение:** в `FillStocks()` подсчитать живых бойцов и очереди по видам за **один** проход; в `RallyPoints` отслеживать новых акторов по хвостовому индексу `_seenActors .. b.Actors.Count` (как `_actorsIndexed` в `Skirmish.Find`); перевести `OrderChain.Tick()` и `Producers.Tick()` на смену `UpdatesRun`; сделать единый диспетчер новых записей `Journal` в `RemakeOverlay`.
- **Что изменится, если делать реже:** переключение шага цепочки и дозаказ юнитов по `UpdatesRun` (18 Гц вместо 60 Гц) вообще не меняют игровую логику, поскольку сама симуляция шагает с частотой `UpdatesRun`.

### 10. `Statistics.Tick()` / `Now()` / `Sum()` и `Chronicle.Tick()` / `NameOf()` — работа, растущая от длительности партии и открытого окна журнала

- **Где:** [`Statistics.cs`](../remake/Statistics.cs) (`Tick`, `Of`, `NameVeterans`, `Now`, `Sum`), [`CountPages.cs`](../remake/CountPages.cs) (`DrawCounts`), [`Chronicle.cs`](../remake/Chronicle.cs) (`Tick`, `NameOf`, `Knows`, `Reword`), [`JournalPages.cs`](../remake/JournalPages.cs) (`DrawEntries`, `Wrap`).
- **Частота:** `Statistics.Tick(delta)` — каждый `_Process` (60 Гц); `Chronicle.Tick()` — каждый игровой тик (`18–72` раз/с); `NameVeterans()` — раз в 18 тиков (`1` раз/с); `DrawCounts` и `DrawEntries` — каждый кадр (60 Гц) при открытом окне журнала.
- **От чего растёт:**
  - `Statistics.Tick` на каждом кадре (и на каждой записи `Write(LedgerLine)` за 2 часа) ищет `Tally` линейным `Counts.Tallies.Find(...)` (до ~80 записей по всем картам кампании); `NameVeterans` каждую секунду сканирует всех `A` акторов;
  - при открытой вкладке «Статистика» (`DrawCounts`, когда мир на паузе!) каждый кадр 60 раз/с вызываются `Statistics.Now(who)` (`b.Actors.Where(...).ToList()` + `GroupBy().ToDictionary()`), `Statistics.Sum(who, all)` (пересчёт всех карт кампании), `Union`/`OrderByDescending`/`ToList()` и десятки `TextWidth`/`Fit`;
  - `Chronicle.Tick()` каждый тик (`18–72` раз/с) аллоцирует новый двумерный массив `[count, 8]` и `_wars`, а в двойном цикле `p < q` вызывает `Knows(7)` → `NameOf(7)`, который каждый раз вызывает `Encoding.RegisterProvider(...)`, копирует 20 байт в массив и декодирует CP866;
  - при открытом журнале (`DrawEntries`) каждый кадр вызываются `Entries.Reverse()` и пословный `Wrap()` с `TextWidth` (до 400 записей).
- **Предложение:** кэшировать текущий `Tally` игрока и имена народов `NameOf(p)` на карту; вызывать `RegisterProvider` один раз в статическом конструкторе; в `Chronicle.Tick()` сравнивать `d.Queue` на месте без `new[count, 8]`; в `CountPages` и `JournalPages` кэшировать итоги `Sum`/`Now` и разбиение `Wrap` до смены вкладки/скролла (пока открыто окно, мир всё равно остановлен).
- **Что изменится, если делать реже:** для открытых модальных окон (`CountPages`, `JournalPages`) мир стоит на паузе — не изменится ничего; для `NameVeterans` присвоение имени ветерану сдвинется максимум на 1–2 с.

---

## Прочие заметные места в `_Process` и `_Draw`

Для полноты перечня — места с меньшим или ситуативным вкладом, также видимые в коде:

| Место | Частота | От чего растёт | Замечание и предложение |
| :--- | :--- | :--- | :--- |
| [`CarefulHero.Tick`](../remake/CarefulHero.cs) | Каждый `_Process` (60 Гц), пока герой ≤ 1/3 HP и отход не стартовал | `A` + вложенный `O(U_own × (F + U_own))` в `Refuge` | Привязывать к `UpdatesRun` (с шагом ≥ 6 тиков) и считать соседей через клеточную сетку, если `Retreat` отказал. |
| [`RemakeOverlay._Process`](../remake/RemakeOverlay.cs) (строка 378) | Каждый `_Process` (60 Гц) | Постоянно | Вызывает 10 сеттеров `SetCheats`/`SetSlowMood`/`SetRoundShots`/… на каждом кадре (все выходят по ранней проверке равенства, кроме `RemakeSettings.Absence`/`AutoGrade` чтения и повторной проверки флагов); достаточно вызывать при старте/смене битвы и при изменении настроек. |
| [`Adviser.Reason`](../remake/Adviser.cs) | Раз в 9 тиков (`2–8` раз/с) | `A` + `Foreman.Hands` для каждой шахты при дефиците ресурса | Аллоцирует `own = b.Actors.Where(...).ToList()`, затем `mines` и вызывает `Hands(b, m)` (полный скан `A`). Объединить с кэшем `Foreman` и считать раз в 36–54 тика (~2–3 с; `Lasting = 6` с). |
| [`Rebuild.Tick`](../remake/Rebuild.cs) | Раз в 9 тиков (`2–8` раз/с) + `Journal` каждый `_Process` | `A` и число потерянных зданий | Каждый 9-й тик создаёт `new HashSet<uint>()` и обходит весь `b.Actors`; можно подписаться на `LedgerKind.Lost`/`Demolished`/`Passed` вместо опроса. |
| [`Plans.Tick`](../remake/Plans.cs) | Раз в 9 тиков при непустом `Places` + `Journal` каждый `_Process` | Число планов (≤ 12) и `A` (поиск рабочих в `Clear`) | При пустом `Places` не тратит почти ничего; при активных планах выносить `Panel.Covers` из `DrawPlans` (см. п. 6). |
| [`HermitLand.Tick`](../remake/HermitLand.cs) / `Lands()` | Раз в 9 тиков (`2–8` раз/с) | `A` (поиск отшельников + в `Tick` проход по игровым бойцам) | Отшельников на карте единицы; их список можно собрать один раз при старте карты и обновлять только статус `Alive`/войны. |
| [`Pointer._Process`](../remake/Pointer.cs) и [`LeftBoard._Process`](../remake/LeftPlaces.cs) | Каждый `_Process` (60 Гц) | Постоянно | Безусловный `QueueRedraw()`: `Pointer` можно перерисовывать только при движении мыши или анимации топора (`OriginalOrderCursor.Timber`), а `LeftBoard` — только при открытой карте кампании и смене окна. |
| [`RemakeSettings.Good`/`Warn`/`Bad`](../remake/RemakeSettings.cs) | Сотни раз за кадр (полоски здоровья, точки миникарты, контуры) | Число рисуемых объектов | Каждый вызов геттера парсит hex-строку через `new Color("...")`; достаточно заменить на две тройки `static readonly Color`. |
