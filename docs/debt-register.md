# Реестр открытых долгов (G130)

Инструмент: [`tools/debt_register_audit.py`](../tools/debt_register_audit.py) (`--write`/`--check`).

- **Открыто, видно игроку:** 180
- **Открыто, не видно:** 127
- **Закрыто, пометку убрать:** 54

## 1. Открыто, видно игроку

| Место | Суть | Код жив? |
| --- | --- | --- |
| `docs/continuation.md:15` | - **Сделано по 7FA7 (29.11, #436 и далее):** удар при контакте (код 3), перестроение маршрута при FFh с допуском `[1C61]` (docs/unit-motion. | да |
| `docs/continuation.md:16` | - **BorderEvents/DeathCheck (подключено 22.12, B08).** Состояние покоя `92CA` автомата проверяет край карты для каждого юнита игрока: `D12C` | да |
| `docs/continuation.md:17` | - **Уточнение плана 7FA7/809D (29.11).** Разбор кода показал: маршрут схватки уже лежит в пуле оригинала в формате полубайтов (`SkirmishRout | да |
| `docs/continuation.md:19` | - **Мозг юнитов: сводка режимов (29.11, поздний вечер).** С `ORIGINAL_BRAIN=1` чисты: `simulation` 4452, `original-combat` 437, `original-ro | да |
| `docs/continuation.md:21` | - **Мозг юнитов ведёт только стандартные скрипты (29.11, ночь).** `Skirmish.BrainHandlers`: мозг применяется к юнитам со скриптами ARMY__01/ | да |
| `docs/continuation.md:23` | - **Блуждание зверей убрано (30.11).** Адаптер `TickFauna` (случайные шаги по лесу и охота «видит всех в 12 клетках леса») удалён: в перенес | да |
| `docs/continuation.md:27` | - **`MageSeek` удалён (30.11).** Цель воюющего мага/фантома выбирает только идловый поиск шага юнита (D895 в 82C3). Адаптер `TickFauna` (блу | да |
| `docs/continuation.md:28` | - **Адаптеры боя удалены (30.11).** Из `UpdateUnit` убраны ветка без мозга (адаптерный поиск врага каждые 8 обновлений, `EngageDelay`, `With | да |
| `docs/continuation.md:29` | - **Птицы и рабочие ARMY__02: таблицы (30.11).** Птица (ARMY__05 0): таблица `[1Bh → jmp FS:[177], 21h → FS:[15F], 27h → FS:[173], пусто…]`  | да |
| `docs/continuation.md:30` | - **Заговорённый под мозгом (30.11).** ARMY__01 19 (WRK DEF): таблица `[27h → ED = 82C3, 21h → E9 = 8273, 2Dh → F1 = 839F, пусто…]` — та же, | да |
| `docs/continuation.md:36` | - **Голос зверей по A444 (30.11).** Периодический адаптер `TickFauna` (звук 2 случайного зверя раз в 6–14 с) удалён. Теперь `FaunaView.Wound | да |
| `docs/continuation.md:37` | - **Птицы летят по оригинальным службам (30.11, `BIRD_BRAIN=0` возвращает адаптер `TickBirds`).** Запрос 4 автомата движения исполнен: `Skir | да |
| `docs/continuation.md:38` | - **Приказ движения рабочего под мозгом (30.11).** Рабочий 7F5 размером 1×1 без груза, не на шахте и не на доставке, с `Goal` от `Move()` ид | да |
| `docs/continuation.md:39` | - **Опись ходьбы по адаптеру `CanEnter` (30.11, замер `WalksByAdapter` по `simulation`, `skirmish-ai`, `skirmish`, `economy`, `mine`).** Иду | да |
| `docs/continuation.md:42` | - **Носильщики древесины под мозгом включены по умолчанию (30.11, `CARRIER_BRAIN=0` возвращает `TickDelivery`).** Причины остановки найдены  | да |
| `docs/continuation.md:44` | - **Носильщик под мозгом: первый подход (30.11, `CARRIER_BRAIN=1`, по умолчанию выключен).** Есть `CarrierHandlers = [псевдо 986, 8273, 839F | да |
| `docs/continuation.md:46` | - **Дровосеки под мозгом включены по умолчанию (30.11, `WORKER_BRAIN=0` возвращает `TickWorker`).** Рабочий ARMY__02 7F5 без груза и не на ш | да |
| `docs/continuation.md:48` | - **Осадные под мозгом включены (30.11).** Катапульта (ARMY__02 F86), балиста (1462) и непобедимый (154E) идут `F8227` с таблицей `CavalryUn | да |
| `docs/continuation.md:56` | - **Осадные: стрельба есть, мозг пока нет (30.11).** Правка к замеру ниже: катапульта и балиста в схватке стреляют (адаптерная ветка: камень | да |
| `docs/continuation.md:58` | - **Опись: кто ещё ходит через адаптеры (30.11).** Не под мозгом (ветка `UpdateUnit` с `AttackStep`/`PlanAttack`, `CanEnter`-ходьба): **рабо | да |
| `docs/continuation.md:62` | - **Разряд Руфина: настоящая причина (30.11).** Замер ветвей `FindEnemy` для Руфина: рабочие — кандидаты (`candidate`), но целью не выбраны: | да |
| `docs/continuation.md:64` | - **Разряд Руфина под `MAGE_BRAIN=1 FAUNA_BRAIN=1`: причина найдена (30.11).** `FindEnemy` (D895) берёт кандидатов из плоскостей занятости ( | да |
| `docs/continuation.md:66` | - **Руфин и разряд при `FAUNA_BRAIN=1`: разбор (30.11).** Руфин берёт целью рабочего (114,107) в 6 клетках, но весь прогон качается между кл | да |
| `docs/continuation.md:67` | - **Приказ атаки: следующее состояние 2 (30.11).** +14 = (+14 & 7) / 50h: биты 3..5 — запрошенное следующее состояние (2 = 839F, «у юнита ес | да |
| `docs/continuation.md:68` | - **Звери под мозгом: заготовка за флагом (30.11).** `Skirmish.FaunaBrain` (env `FAUNA_BRAIN=1`, по умолчанию выключен): волк и медведь (ARM | да |
| `docs/continuation.md:70` | - **Предводитель ведёт мозг (30.11).** Скрипт героя (ARMY__02 10F1) использует стандартную таблицу обработчиков; мост D182 знает шахту (ARMY | да |
| `docs/continuation.md:71` | - **Приказ атаки игрока под мозгом и «телепорт» в тестах (30.11).** `Skirmish.Attack` ставил только `actor.Target`, а `OriginalBrainUpdate`  | да |
| `docs/continuation.md:72` | - **Предводитель под мозгом: разбор проверки «wolf and hero fight» (30.11).** Замер `FindEnemy` героя после объявления войны Руфину: `hostil | да |
| `docs/continuation.md:74` | - **Мозг юнитов включён по умолчанию (30.11).** `Skirmish.OriginalBrain` теперь `true`; `ORIGINAL_BRAIN=0` возвращает адаптеры схватки (Atta | да |
| `docs/continuation.md:75` | - **Мозг юнитов: `skirmish-ai` зелёный (30.11).** Остановка «No valid route cursor» была устаревшим `SkirmishRoute.Count`: ходьба оригинала  | да |
| `docs/continuation.md:76` | - **7A36: AL при отказе сохраняется (30.11).** Адаптер `Probe` ставил AL = FFh при занятой клетке; в оригинале 7C58 делает `or al,0FFh` и за | да |
| `docs/continuation.md:77` | - **D895 подключён (30.11).** `SkirmishActionWorld.Call` отображает 0xD895 на `OriginalTargetRules.FindEnemy` (AL ≠ 0 — радиус движущегося;  | да |
| `docs/continuation.md:78` | - **Мозг юнитов и прямой вызов D895 (29.11, ночь).** Режим `economy` с `ORIGINAL_BRAIN=1` останавливается на «call D895 (not mapped)»: поиск | да |
| `docs/continuation.md:79` | - **Бисект падающих режимов (29.11): причина найдена.** Режим `economy` проходит на `192c18c` (22.11) и падает с коммита `b17d355` («Flow: r | да |
| `docs/continuation.md:80` | - **Переключатель `Skirmish.FlowAdapters` (29.11, C30 сделана Claude).** Адаптеры Flow (docs/flow.md) выключаются свойством `FlowAdapters` ( | да |
| `docs/continuation.md:83` | - **Мозг юнитов: службы и миграция тестов (29.11).** Мост дополнен: 43B0 (занятость юнита), 7A36 (проба свободной клетки: ZF, ECX — указател | да |
| `docs/continuation.md:84` | - **Перевод по дизассемблированию (29.11, PR #433).** 84,3 % LE:1 (123 819 байт) переведено генератором `tools/xlate_x86.py` и проверено в U | да |
| `docs/continuation.md:95` | - **Состояние на 1.12 (после PR #552).** Перенесено 123 819 из 146 882 байт LE:1 (84,3 %); новые PR этого дня заменяли адаптеры перенесённым | да |
| `docs/continuation.md:100` | - **Пауза (`codex-work`)** — игровой ввод и камера замораживаются вместе с симуляцией, Esc продолжает игру. Это адаптер по описанию игрока;  | да |
| `docs/continuation.md:109` | - **Переход между картами (#568, #569, #571, #572):** читаемые `OriginalCampaignTransfer.Send` (LE:1 `103EC..10798`) и `OriginalCampaignArri | да |
| `docs/continuation.md:129` | - **B11: предметы сюжета (22.12).** Камни 12 и 20, посох 8, молнии 31..33, болезнь 19 и перенос инвентаря подключены: docs/campaign-items.md | да |
| `docs/continuation.md:130` | - **Туман войны, B15 (22.12, `scripts/SkirmishFog.cs`).** Включён с начала: шейдер совпал с `9F38` попиксельно, миникарта `A24E`, указатель  | да |
| `docs/continuation.md:131` | - **Карта кампании в миссии, B16 (22.12, `scripts/SkirmishCampaignMap.cs`).** Tab: снимок `10CA0` с настоящими предводителями, запись таблиц | да |
| `docs/continuation.md:133` | - **B14, сообщения и окна дипломатии (22.12).** `OriginalMessageWindow` (совпадает с машинным кодом, режим `message-window`) и `SkirmishMain | да |
| `docs/continuation.md:135` | - **Приказы игрока под мозгом (22.12).** «Идти», «Атаковать», «Стоять» пишут +14/+22/+1C, как кнопки оригинала (`WriteOrder`, docs/unit-acti | да |
| `docs/continuation.md:136` | - **B02/B18: возврат на покинутую карту (21.12, `scripts/SkirmishRevisit.cs`).** Уход: `Depart` = 103EC и её конец (клетки героя свободны, з | да |
| `docs/continuation.md:140` | - **Тормоза от запертого юнита (21.12).** Временная подсказка пути (`SearchPath`, АДАПТЕР поверх 7FF0) для юнита, запертого зданиями, каждое | да |
| `docs/continuation.md:204` | - **Следующий срез (по порядку):** (1) подключить `OriginalUnitMotion`/`Walk`/`Move` как драйвер юнитов схватки вместо адаптеров `MoveTick`/ | да |
| `docs/continuation.md:206` | > **26.11:** `MoveTick` теперь ведёт перенесённый шаг ходьбы 70B0 (`OriginalUnitWalk` над `SkirmishWalkWorld`); остаются адаптеры 7FA7 (клет | да |
| `docs/continuation.md:216` | 4. **Служебные адаптеры схватки:** `ProvisionalGuidance`, `ExecuteAiCommands` (остальное), осадные машины ИИ (16, 26) не ходят с армией камп | да |
| `docs/continuation.md:217` | 5. **Службы скриптов зданий** (`ScriptWorld`, бывший `CastleScriptWorld`): с 13.12 FS:12D = CCC4 (перенесённый `FCCC4`, состояние 5 «Разруши | да |
| `docs/continuation.md:220` | 7. **Руфин/мироны:** `FS:18B` (регионы кампании) с 19.12 в кампании — перенесённый 11CC9 над таблицей регионов `CampaignState` (`OriginalFre | да |
| `docs/continuation.md:231` | 0. **29.11 (ещё позже):** замах и поворот атаки тоже идут через автомат 9210 (`Skirmish.MotionSwing`, `OriginalWorkerAnimation` больше не вы | да |
| `docs/continuation.md:233` | 0. **29.11:** ходьба юнитов схватки теперь идёт через перенесённый автомат 9210 (`SkirmishMotionWorld`, docs/unit-motion.md); остальные сост | да |
| `docs/continuation.md:251` | При неоднозначном выборе следующего шага берётся самый важный срез для критерия 100 % (замена адаптеров схватки перенесённым кодом), даже ес | да |
| `docs/continuation.md:259` | Опыт: `ProvisionalGuidance = false` → simulation проходит, но skirmish-ai не видит марша красных за 50 минут. Состояние отрядов красного ИИ  | да |
| `docs/continuation.md:263` | `SkirmishPits` теперь вызывает перенесённый `OriginalUnitActions.FD2D1` через `PitActionWorld` над плоскостями занятости схватки (ссылка = I | да |
| `docs/continuation.md:271` | **Срезы 27–28.11 (PR #399..#408), все сверены в Unicorn функция за функцией и проверены sabotage:** окно ответов и кнопки сообщений (E9F0, E | да |
| `docs/continuation.md:272` | **Срезы 28–29.11 (PR #409..#415):** виджеты списка и прокрутка (12676, 12712, 12729, 127AD, 127E9, 125CE, 12814, 12880), передача имущества  | да |
| `docs/continuation.md:283` | - 3.12 (#578): окно карты похода (M): `CampaignMapFlags`/`CampaignMapWindow` по `CampaignState.Regions`, фон и флажки из assets/imported; до | да |
| `docs/continuation.md:284` | - 3.12 (#579): окно поселения 1AA12 в окне карты похода (Place 1B0D9, Click, окно 50/51, портрет, население/постройки); импорт HISTORY 50. Д | да |
| `docs/continuation.md:285` | - 3.12 (#581): карта похода по 1A3E3..1A69B: одна область (LastRegion), известные игроку армии, метка военачальника, линии к врагам; HISTORY | да |
| `docs/continuation.md:296` | - 3.12 (#593): импорт карт 3..10, 21, 22 (13 МБ) и обход всех 12 в сцене; смягчены допущения карты 1 в InitializePopulation/InitializeAi/Obj | да |
| `docs/continuation.md:297` | - 3.12 (#594): D12C перенесён в CheckBorderCrossing (класс клетки предводителя 1 запрещает выход, тест на клетке класса 1). Адаптеров у выхо | да |
| `docs/continuation.md:300` | - 3.12 (#597): поражение по 44C0 вместо мгновенного адаптера: отметка смерти предводителя, затем исход при [19EA]&0xFF = 0 (до 256 обновлени | да |
| `docs/continuation.md:314` | - 5.12 (#612): тень пула объектов оригинала (`SkirmishObjectPool`, `Skirmish.ObjectPool`, `SkirmishActor.PoolRecord`): цепочки по владельцам | да |
| `docs/continuation.md:315` | - 5.12 (#613): `Skirmish.SyncObjectPool()` кладёт байты записей актёров в их места тени пула (`SkirmishObjectPool.Store`; актёры сценария на | да |
| `docs/continuation.md:316` | - 5.12 (#614): запись состояния 0x11 собирается из порта: `OriginalSkirmishImage` (образ DS: заголовок с местом и размерами карты, пул — тен | да |
| `docs/continuation.md:317` | - 5.12 (#615): поправка к #612: записи сценария в пуле лежат как в файле — блок владельца начинается на 1 байт дальше начала 64-КиБ сегмента | да |
| `docs/continuation.md:319` | - 5.12 (#617): F5 (`SkirmishSave.Write(path, data, battle)`) после записей порта (0x99, 0x7001) дописывает запись состояния 0x11 оригинала и | да |
| `docs/continuation.md:330` | - 6.12 (#628): мелкие пропуски LE:1 через `xlate_chunks.py` (скан по списку дыр ≥60 Б: часть даёт входы без засева): `1535` (18 Б), `15D0/15 | да |
| `docs/continuation.md:338` | - 6.12 (#636): `LE:1 2481..26F5` (628 Б, два входа `2481` и `2646`, `OriginalBlockG2481`) — очистка памяти мира перед картой: маршруты `[6B6 | да |
| `docs/continuation.md:339` | - 6.12 (актуальный остаток адаптеров схватки, без кода; сверка с `Skirmish.WalksByAdapter` и `BrainHandlers`): под мозгом уже идут солдаты,  | да |
| `docs/continuation.md:340` | - 6.12 (замер ходьбы по адаптеру `CanEnter`, временная проба `WalksByAdapter` по `simulation`, `skirmish-ai`, `skirmish`, `economy`, `mine`; | да |
| `docs/continuation.md:341` | - 6.12 (причина адаптерной ходьбы носильщика 8FE, замер второй пробой `skirmish` и `economy`; проба откатана): ходит адаптером груженый (`+3 | да |
| `docs/continuation.md:342` | - 6.12 (проба: носильщик 8FE под мозгом и при недостроенной лесопилке): в `SkirmishActionWorld.CarrierLed` убрано `mill.ConstructionRemainin | да |
| `docs/continuation.md:343` | - 6.12 (дизассемблер `ARMY__02.WRK 95F..9ED`, носильщик 8FE): скрипт состояния 0 (`986`): при `+17 & 1` — возврат рабочему (`9B2`: `+0E = 0A | да |
| `docs/continuation.md:344` | - 6.12 (трассировка носильщика 8FE под мозгом при занятом входе лесопилки; `CarrierLed` без `ConstructionRemaining <= 0`, диагностика в `Eco | да |
| `docs/continuation.md:348` | `Skirmish.Tick` раньше прогонял оба шага пула (96CD), кратеры (11B4E) и ветер (9BF9), а затем население (D3E5, стояло до объектов), предметы | да |
| `docs/continuation.md:358` | ### Маги вне войны не ходят адаптером (6.12, разбор кода, без правок) | да |
| `docs/continuation.md:360` | Устарело 24.12: мирный отшельник больше не стоит по правилу порта, его ведёт `StepMage`. Остаток адаптерной ходьбы из этого замера — носильщ | да |
| `docs/continuation.md:368` | Запись выше (#648) неверна в причине. `D182 (AL = 1, AH = 5)` у носильщика — вызов скрипта **здания** (лесопилка, `BuildingScriptWorld`, про | да |
| `docs/continuation.md:376` | `CarrierLed` больше не требует `ConstructionRemaining <= 0`: груженого носильщика с целью-лесопилкой ведёт `F8227` и до достройки приёмщика, | да |
| `docs/continuation.md:380` | Счётчик вызовов `TickDelivery` (временная печать, откатана): `economy` — 108 (107 при `+1C = 0`: груженый рабочий без приёмщика выбирает его | да |
| `docs/continuation.md:388` | Груженый носильщик 8FE теперь целиком ведётся мозгом: `CarrierLed` не требует найденного приёмщика (потерянная цель и `+1C = 0` — те же шаги | да |
| `docs/continuation.md:390` | - **6.12 (#660): C439 над настоящим пулом владельца.** Мост `SkirmishActionWorld` (case 0xc439) больше не строит синтетическую цепочку актор | да |
| `docs/continuation.md:394` | - **6.12 (#662): записи пула без актёра — мёртвые для C439.** Перед обходом мост хоронит (`SkirmishObjectPool.Bury`, +19h = 0) записи цепочк | да |
| `docs/continuation.md:407` | - Находка эксперимента: убрать адаптер `WorkFlags` производителей ИИ в `SkirmishAi.ExecuteAiCommands` нельзя — `skirmish-ai` падает; нужен п | да |
| `docs/continuation.md:412` | - Уточнение (после чтения `OriginalBuildingScripts.Handler`): состояние 0 (`Idle`) бит 24h **не** ставит — только `/= 2` (диспетчер) и `/= 0 | да |
| `docs/continuation.md:422` | - `SkirmishBuildingScripts.cs` (`ScriptWorld`): `FS:3D` — настоящий `StepMaintenance`, звук/перерисовка/эффекты (FS:1D, 19, 19F, 197, 49, 51 | да |
| `docs/continuation.md:429` | - Адаптеры «ход ИИ без приближения к цели 20 с / юнит стоит 10 с — ход закончен» (`SkirmishAi.NoProgress`, поля `LastPosition`/`StillSince`) | да |
| `docs/continuation.md:433` | - Адаптер `AiPlacementWorld.PlacementAllowed` (проверка места постройки порта `EnemyPlacement`) заменён перенесённым AF07 (`OriginalBuildChe | да |
| `docs/continuation.md:437` | ### 7.12 (срез #672): проверки старта замка; адаптеры выхода рекрута ИИ — не мёртвые | да |
| `docs/continuation.md:440` | - Эксперимент «отключи и проверь» (7.12): без `EnemyRecruitLeaves` и `EnemyClearExit` (выход рекрута ИИ) `skirmish-ai` формально зелёный (17 | да |
| `docs/continuation.md:442` | - 7.12 (носильщик 986 сверен с x86): `OriginalCarrierRules.Step` (ARMY__02.WRK `986..9A5`, состояние 0 носильщика древесины 8FE и руды 9ED ч | да |
| `docs/continuation.md:448` | - 7.12 («отключи и проверь», рабочие): из `WalksByAdapter` удалено условие рабочих (`Worker && !WorkerLed && !CarrierLed && !OreLed`) — все  | да |
| `docs/continuation.md:450` | - 7.12 («отключи и проверь», маги и звери): из `WalksByAdapter` удалены условия магов и зверей — все режимы и `skirmish-ai` (177) зелёные. О | да |
| `docs/continuation.md:452` | - 7.12 («отключи и проверь», ARMY__03): `WalksByAdapter` удалён целиком (рабочие #676, маги и звери #677, юниты ARMY__03 здесь) — все режимы | да |
| `docs/continuation.md:453` | - 7.12 (разведка не-«мозговой» ветки Plan): до неё доходят только рабочие — ARMY__02 шаблон 10 (крестьянин: economy 24, mine 314, simulation | да |
| `docs/continuation.md:454` | - 7.12 (службы скрипта замка опознаны, проба «бросай при вызове»): при старте замка (бит 80h в +14) скрипт ARMY__02.WRK 0FE (вид 9) вызывает | да |
| `docs/continuation.md:460` | - 7.12 («отключи и проверь», EnemyBuild): удалены пропуски шаблонов без правил порта (`Rules.Units`) и «Замок» — все режимы и `skirmish-ai`  | да |
| `docs/continuation.md:472` | - 7.12 (туман 8197, адаптер `Reveal` Руфина): `OriginalVisibilityRules.Clear` — перенос 8197 (сброс бита участника в прямоугольнике карты [1 | да |
| `docs/continuation.md:488` | - 7.12 ([1EC5]): `Global1EC5` в мире предметов — номер сыгранной карты: оригинал кладёт `[1EC5] = DS:1E2B[место]` (3164/3321, таблица мест ` | да |
| `docs/continuation.md:492` | - 8.12 (878D мага): `OriginalVanishAction.Step` (FS:105, состояние 3 мага и фантома) больше не пересказ — это `OriginalUnitActions.F878D`, с | да |
| `docs/continuation.md:499` | - 8.12 (Admit поиска маршрута, 7D4C): колбэк `Admit` в `Skirmish.SearchPath` допускает коды 0..3 и отказывает только на FFh, как 7D4C: он во | да |
| `docs/continuation.md:504` | В `skirmish-ai` 211 команд 48h (все — порожний рабочий, не шахта), цели повторяются для нескольких рабочих из разных клеток (напр. (68,77) и | да |
| `docs/continuation.md:510` | `MiningWorld.StepAside` под мозгом (86B6 вызван из `SkirmishActionWorld`) исполняет перенесённый `OriginalUnitActions.F8B0F` (A38A: случайно | да |
| `docs/continuation.md:519` | Остаётся (долг): на картах кампании не загружаются и не исполняются объекты с перенесёнными скриптами — дракон (27, `Dragon`, карта 10), ген | да |
| `docs/continuation.md:561` | Теперь `TickAi` ведёт счётчик +1 и перепись для всех прочих участников. Мульти-ямы слота 6 карты 4 получают маску войны участника 6 (8 через | да |
| `docs/continuation.md:584` | Кадры ARMY__03.EFF 32Bh..33Eh, 3A3h..3BCh, 2ADh..2BBh, 33Fh..3A2h (размеры из таблицы эффектов ARMY__03.DAT) добавлены в атлас и видны на сн | да |
| `docs/continuation.md:611` | - **Рисование.** 1D227 пропускает объект с +17 бит 80h (применено к дракону). Кадр стоит центром на точке записи, как в сверенном `OriginalS | да |
| `docs/continuation.md:612` | - **Адаптер.** Запись дракона в пуле — 2Bh байт, но проверка входа 7C63 соседнего ходока читает его +24/+25/+2D (в оригинале это байты следу | да |
| `docs/continuation.md:723` | - **Хвост `EnemyWorkerCommand` при оригинальном ИИ.** Замер 21.12: команды с битом 40h до `switch` не доходят, их перехватывают `AiFellerLed | да |
| `docs/continuation.md:725` | - **Долг руды орды.** Выдача руды шахтой рабочему орды (`MineExtract` → `OriginalOreRules.Grant` знает только шаблоны ARMY__02, а у орды выд | да |
| `docs/continuation.md:807` | История попытки: Шаг 48h рабочих ИИ без адаптера (не слит): вести и 48h/состояние 1 рабочих ИИ записью (`AiRecordLed`) без адаптера. В `skir | да |
| `docs/continuation.md:818` | - рабочих ARMY__01 через адаптер не проходит; | да |
| `docs/continuation.md:819` | - 48h почти всегда приходит к рабочему, которого мозг ещё не ведёт: адаптер ставит цель, и дальше ведёт мозг; | да |
| `docs/continuation.md:822` | Первый шаг: при оригинальном ИИ (`ImprovedAi = false`) рабочий ИИ ARMY__02 со скриптом 7F5, без груза и задания порта, с запросом 58h или в  | да |
| `docs/continuation.md:826` | Остаётся (долг адаптера): 48h (цель порта для рабочего вне мозга), 60h пустого рабочего (шахта: состояние 4 = 86B6 ведёт `TickOreWorker`, не | да |
| `docs/continuation.md:841` | Ограничение: на карте 3 при загрузке нет противника слота 4 рядом с ними, поэтому бой магов орды настоящими ударами не проверен. | да |
| `docs/continuation.md:885` | - 8.12 (пул эффектов в схватке): `SkirmishEffects` (`Skirmish.Fx`, создаётся при первом запросе) ведёт настоящий пул 9727/96CD (`OriginalEff | да |
| `docs/continuation.md:900` | Уточнение 11.12: поиск 73F5 у рабочих — настоящий перенесённый контурный поиск с 7C63; Rebuild (7FA7) по оригиналу ограничен бюджетом [1C61] | да |
| `docs/continuation.md:904` | Состав, роли, порядок работы и промпты запуска долгоживущей команды (реверс-инженер, переносчик, контролёр) и накопленные находки по рабочим | да |
| `docs/continuation.md:908` | `SkirmishEffects` теперь запускает и скрипты армии 0 типов 4 и 5 (`6FE` и `735`, искры на 8 кадров по 2 обновления): `Kind(0, type)` даёт `S | да |
| `docs/continuation.md:972` | `TickRockfalls` больше не решает за оригинал: ловушка шагает перенесённым `OriginalObjectScripts.Rockfall` (сверен с x86: obj-rockfall.json) | да |
| `docs/continuation.md:976` | `RockfallWorld` теперь обслуживает и сам камень (запись эффекта 22h: вид 18h, армия 0, `Skirmish.Rocks` — записи, а не кортежи). Разбор вызо | да |
| `docs/continuation.md:978` | Остаётся адаптером: пыль первого приземления (`Dust`, вид 16h), запись камня не в общем пуле `Stones`/`SkirmishEffects.Kind` (срез 2), кадр  | да |
| `docs/continuation.md:986` | Скрипты пула эффектов (`SkirmishEffects.Update`: искры, пыль груза, ворота) и камни обвала (`Fx1012`) шагают теперь дважды за обновление объ | да |
| `docs/continuation.md:990` | Сломанный кувшин (`OriginalContainer.Step`, `Effect(army 3, type 7, …)`) больше не теряет эффект: `ContainerServices` кладёт запись (вид 7,  | да |
| `docs/continuation.md:1024` | `TickStones` (два отдельных прохода по `Stones` перед обновлением объектов) заменён шагом каждой записи внутри `SkirmishEffects.Update`: зап | да |
| `docs/continuation.md:1032` | Инструментирование `RequestEffect` (временная печать, откатана) по режимам simulation, skirmish, economy, skirmish-ai, mine, production, pop | да |
| `docs/continuation.md:1036` | Порядок: цикл мира `11087` вызывает по порядку 42BB (хвост обновления объектов), **96CD** (пул эффектов), D3E5, 1E7EA, 9BF9 (запись 5.12 #62 | да |
| `docs/continuation.md:1044` | Разбор кадра (`31A4..321C`) и 9BF9: `[19E8]` растёт при каждом вызове 9BF9, а 9E7D (ветер) вызывается из 9BF9 в **каждом шаге мира** (`[1C4E | да |
| `docs/continuation.md:1052` | D3E5 (кадр `31BD`, гейт `[1C4E]`) идёт каждый шаг мира: при `[19E9] & 1Fh = 0` — пересчёт D453 (раз в 32 шага = 16 обновлений), затем для ка | да |
| `docs/continuation.md:1068` | **Причина застоя найдена (замер в `StepShadowWorld`, вызов 73F5):** на 37-й минуте четыре рабочих красных (например id 1048595 (71,64)→(70,6 | да |
| `docs/continuation.md:1072` | ### 8.12 · итог: 11B4E влит, пауза поиска у рабочих ИИ (адаптер), проверка соперника по событию | да |
| `docs/continuation.md:1076` | - 8.12 (1A24E, загрузка окна карты похода): `OriginalCampaignMapInit.Load` перенесён и сверен с x86 (300 случаев, `tools/verify_campaign_map | да |
| `docs/continuation.md:1078` | - 8.12 (1A7AC, расталкивание флажков карты): `OriginalCampaignFlagFit` перенесён и сверен с x86 (300 случаев, `tools/verify_campaign_flagfit | да |
| `docs/continuation.md:1088` | «Пыль шага» в списке долга на самом деле **следы**: `OriginalUnitWalk.Stride` в конце шага зовёт 9727 с типом `DAT[A2]` (армия 1 и 2: `0x90` | да |
| `docs/continuation.md:1091` | - 10.12 (завершение постройки производителя): обработчик состояния 1 скриптов Казармы, Конюшни, Завода и Шатра (`OriginalBuildingScripts` (1 | да |
| `docs/continuation.md:1095` | LE:1 0xD17..0x1167 (1104 Б) переведён `tools/xlate_x86.py --seed fmt --skipseg` и сверен в Unicorn на 24 входах (преобразования d i u x X o  | да |
| `docs/continuation.md:1099` | 227 Б переведены `xlate_x86.py --skipseg` и сверены в Unicorn на 24 входах; игра не вызывает (C-runtime), долг адаптеров не меняется. Осталь | да |
| `docs/continuation.md:1103` | Переведены `xlate_x86.py --skipseg` (102+163+102 Б), 24 входа в Unicorn, повтор в C#. Игра их не вызывает; долг адаптеров не меняется. Прочи | да |
| `docs/continuation.md:1146` | **Стройка по WRK-скриптам (13.12).** `TickBuildingScripts` шагает скрипт каждого строящегося здания с известным видом (`OriginalBuildingScri | да |
| `docs/continuation.md:1153` | - **Долг.** Смешанный отряд и подбор предметов — каждому юниту (`Each`, `SquadIdle`); правая кнопка по шахте сама даёт «Стоять»; Shift и Ctr | да |
| `docs/continuation.md:1158` | - **Долг.** RNG после прибытия не равен нативному; `CampaignState.Advance` ждёт C126; предводитель уходит после шага, а не посреди обхода. | да |
| `docs/continuation.md:1172` | - Чужой юнит на клетке леса не рисуется никогда, свой виден треугольником с цветом по здоровью (`1DD88`); цвета `FDh..FFh` ведёт перенесённы | да |
| `docs/continuation.md:1190` | - **Найдено долгими пробами карт 1, 2 и 7.** Через 15–20 минут орда (а на карте 1 и её противник) переставала ходить. Конец ходьбы `72D3 → 8 | да |
| `docs/continuation.md:1197` | - **Убран адаптер `InitializeHorde`.** Порт объявлял войну Теймура всем поселениям с первого такта. В оригинале маска войны берётся из SCN + | да |
| `docs/continuation.md:1212` | - **АДАПТЕР, остался: AStar у юнитов игрока.** Помощь движению по просьбе пользователя (22.11); в оригинале её нет. План замены: выключить ` | да |
| `docs/continuation.md:1213` | - **Описания адаптеров, которых нет в этом файле:** [adapters-undocumented.md](adapters-undocumented.md) (G76); путеводитель по картам для и | да |
| `docs/continuation.md:1219` | - **Сделано 25.12: загрузка карты без скриптов** ([arrival-random.md](arrival-random.md), режим `arrival-world`, фикстура `tools/make_arriva | да |
| `docs/continuation.md:1230` | - **Сделано 25.12: щелчки по кнопкам выделенных, чужая шахта и захват правой кнопкой** ([player-clicks.md](player-clicks.md), режим `player- | да |
| `docs/continuation.md:1232` | - **Сделано 25.12: «Вырыть яму».** Кнопка рабочего ведёт весь путь оригинала: 51AC → 520B → 877F → C0F6, яма — скрипт 1078 и DC91 (`scripts/ | да |
| `docs/continuation.md:1242` | - **Не проверено:** долгая война игрока на картах, куда герой приходит переходом (прогон начинает карту без перехода); ходит ли орда на игро | да |
| `scripts/Skirmish.cs:278` | /// <summary>ADAPTER (until the user has seen the original's paths on his own units, docs/campaign-soak.md). The port-only AStar guidance fo | да |
| `scripts/Skirmish.cs:1233` | /// <summary>7FF0 -> 8120, 73F5, 802C: the route is released and searched again from the current cell toward the goal of the order. 0 = the  | да |
| `scripts/Skirmish.cs:1254` | // Every unit walks by the route step of the original (7FA7 with its waits and rebuilds); the CanEnter adapter is gone (7.12). | да |
| `scripts/Skirmish.cs:1661` | /// and the demolished buildings, not on the worn and decayed ones (with it there the red AI loses the soldiers of its march, SkirmishRivalC | да |
| `scripts/SkirmishActionWorld.cs:235` | // A new point does not take the old route away: 8CA1 gives it back (8120) at the unit's next action. ADAPTER: with the path help the port d | да |
| `scripts/SkirmishAi.cs:312` | // A building under construction carries 81h; its WRK script clears the bit 80h on its first update (StepConstructionScript; the buildings w | да |
| `scripts/SkirmishAi.cs:316` | // StepBuildingScript, AiScriptProducer). The former adapter (state 4 for the producers outside AiScriptProducer, the unit-like scripts k ≥  | да |
| `scripts/SkirmishAi.cs:510` | /// <summary>The builder's world in the skirmish: AD5F on the occupancy, A758 as a new actor under construction (adapter for | да |
| `scripts/SkirmishAi.cs:575` | /// <summary>A new enemy building under construction at the cell (the castle's 58h and 23551's A758, adapter).</summary> | да |
| `scripts/SkirmishAi.cs:690` | /// <summary>Adapter: siege engines (16, 26) do not march with the campaign's army yet (they stay idle at home and the army never reports re | да |
| `scripts/SkirmishBirds.cs:7` | /// fly (plane 2) and wander; they belong to a peaceful slot so that nobody attacks them and they attack nobody. Adapter: the WRK services o | да |
| `scripts/SkirmishBuildingScripts.cs:87` | /// <summary>The kind of the WRK script that leads the construction of the building, -1 when the construction adapter of <see cref="StepCons | да |
| `scripts/SkirmishCampaign.cs:265` | /// the buildings, the items and the switch: none). The fences and bridges (FS:1D, FS:55) and scripts outside the table are counted in <see  | да |
| `scripts/SkirmishCampaignMap.cs:10` | /// <summary>9D87 returns at once while another window holds L3[0]. ADAPTER: the port asks its own windows; the codes 28h, 2Eh, 32h and 33h  | да |
| `scripts/SkirmishEconomy.cs:207` | // and the building collapses (the skirmish's collapse, see ObjectUpdated). Setting +14 = 5 stands in for the order handlers of the panel (a | да |
| `scripts/SkirmishEconomy.cs:305` | /// ADAPTER: the start loop (StartBuildingScripts, itself an adapter for the updates while the level loads) keeps the frames and gives the Z | да |
| `scripts/SkirmishEconomy.cs:333` | /// <summary>ADAPTER: the construction of the buildings no WRK script leads (C80D, C8C9 without the script).</summary> | да |
| `scripts/SkirmishHorde.cs:21` | /// flag 8 of +40 is a building (no damage), 300h a worker, a ranged soldier has the range of the archer (adapter value).</summary> | да |
| `scripts/SkirmishInventory.cs:77` | /// <summary>677F and E28F: the black field of the map window and the parts of the scroll clipped to it (WORK.SPR 388..399, the table +10 =  | да |
| `scripts/SkirmishMain.cs:646` | /// <summary>Pending targeting: 2 move, 3 attack, 4 forestry, 8 mine; UI adapter to the supported world commands.</summary> | да |
| `scripts/SkirmishMain.cs:821` | if (Battle.MessageTime >> 12 != time >> 12) RecordMission(); // 9D39, the end of the loop; ADAPTER: after the updates of the frame, and [1CA | да |
| `scripts/SkirmishMain.cs:844` | /// <summary>ADAPTER of the right button: 1F653 sends only idle workers (206D5: +14 = 1, or +14 = +15 = 0), so a squad that is felling would | да |
| `scripts/SkirmishMainSquads.cs:52` | /// <summary>ADAPTER: Shift of the port adds to the selection (or takes away the one clicked); the result is a squad of its own.</summary> | да |
| `scripts/SkirmishMessages.cs:35` | // ADAPTER: a map without any leader of the player is run by the checks only (campaign-soak); the original loses it at once ([1974] = 0, 453 | да |
| `scripts/SkirmishProduction.cs:100` | /// <summary>Adapter: the original's queue (62EF..635C) only appends; the production starts with «Построить» (slot 4). The skirmish presses  | да |

## 2. Открыто, не видно

| Место | Суть | Код жив? |
| --- | --- | --- |
| `docs/continuation.md:69` | - **План: звери под мозгом (30.11, разбор, не начато).** Волки и медведь — скрипты ARMY__05.WRK (волк EA..13A с обработчиком состояния 0 13F | да |
| `docs/continuation.md:73` | - **Опыт: мозг ведёт предводителя (30.11, не внесён).** Таблица обработчиков скрипта героя (ARMY__02 10F1) — стандартная (`StandardUnitHandl | да |
| `docs/continuation.md:99` | - **Клавиши команд (`codex-work`)** — доступные команды вызываются по scan code из DAT: C/B/F, у рабочего H/J. Используется физическая клави | да |
| `docs/continuation.md:208` | ## Правило 100 % и список долга адаптеров (обновлён 10.12; исторические записи 23–29.11 ниже в разделах по датам) | да |
| `docs/continuation.md:229` | Критерий успеха (AGENTS.md): 100 % перенесённой логики оригинала и 100 % идентичный результат. Пока в схватке стоят адаптеры, это не выполне | да |
| `docs/continuation.md:236` | 3. Службы ям-ловушек `FS:14B` (11DDE) и `FS:157` (D2D1, перенесён: OriginalUnitActions.FD2D1, схватка его не вызывает) и `FS:14B` (11DDE, пе | да |
| `docs/continuation.md:237` | 4. `FS:105` (878D, исчезновение мага) — адаптер; `FS:18B` (11CC9, перенесён: OriginalUnitActions.FS18B, схватка его не вызывает, там 0); пер | да |
| `docs/continuation.md:265` | **Дополнение (26.11):** поиск ям — тоже перенесённый `FS14B` (11DDE); его вызовы 21A00 (обрезка прямоугольника по карте), D7B1, 68BD, C344,  | да |
| `docs/continuation.md:287` | - 3.12 (#584): слот 0x99 (FEC6/FF3A..10004) перенесён и сверен с x86 (700 случаев), CampaignState пишет регионы и место настоящей записью 0x | да |
| `docs/continuation.md:290` | - 3.12 (#587): docs/campaign-loop.md дополнен таблицей «кто ставит [1EC6]» (2 — 44C0 с задержкой до 256 обновлений, 4 — ротация участников 9 | да |
| `docs/continuation.md:291` | - 3.12 (#588): GAME.EPI импортирован (tools/campaign_episode.py, assets/imported/campaign/game_epi.json, docs/campaign-episode.md); сетка ка | да |
| `docs/continuation.md:298` | - 3.12 (#595): найдено (docs/ai.md «Какие участники получают ИИ»): оригинал запускает цикл ИИ 1E7F7 для всех [6C6] участников (1E4F0: [6C8]  | да |
| `docs/continuation.md:303` | - 3.12 (#600): поля нового объекта A758 вынесены в OriginalObjectAllocator.Fill (сверен с x86 через фикстуру выделения) и используются схват | да |
| `docs/continuation.md:335` | - 6.12 (обзор дыр LE:1 после #632, без кода): остатки не берутся оракулом без поддержки инструкций или не являются игровой логикой. По причи | да |
| `docs/continuation.md:378` | ### Адаптер `TickDelivery` ещё достижим (6.12, замер после #651; код не менялся) | да |
| `docs/continuation.md:386` | ### Адаптер доставки `TickDelivery` удалён (6.12, код) | да |
| `docs/continuation.md:409` | ### 7.12 (разведка адаптера WorkFlags ИИ, без кода) | да |
| `docs/continuation.md:423` | - Убраны адаптеры `24h` замка игрока (`StartTweaks`) и замка ИИ (`SkirmishAi`). Остаётся адаптер «простой производитель ИИ → 24h» (`ExecuteA | да |
| `docs/continuation.md:427` | ### 7.12 (срез #670): адаптер NoProgress ИИ удалён как мёртвый | да |
| `docs/continuation.md:434` | - Проверено и НЕ мёртвые адаптеры ИИ (7.12): `WorkFlags` производителя ИИ (без него падают 9 проверок); фильтр осадных машин 16/26 в `ArmyFi | да |
| `docs/continuation.md:444` | - 7.12 (возврат носильщика 9B2 сверен с x86): `OriginalCarrierRules.Return` (ARMY__02.WRK `9B2..9EC`: `+0E = 0A`, инициализация 7F5 с BL = ` | да |
| `docs/continuation.md:446` | - 7.12 (7F5 в ReturnToWorker): инициализация рабочего при возврате носильщика идёт через сверенный `OriginalUnitScript.Worker2(AH = 0)` (`+2 | да |
| `docs/continuation.md:456` | - 7.12 (возврат рудного носильщика A9B сверен с x86): `OriginalCarrierRules.Return(..., ore: true)` (ARMY__02.WRK `A9B..ACD`: как 9B2, но `+ | да |
| `docs/continuation.md:462` | - 7.12 (статистика лесопилки врага): лесопилка не-игрока теперь пишет статистику `+1A10` (по десять за груз, WRK `3E4..412`) в блок ИИ владе | да |
| `docs/continuation.md:464` | - 7.12 (статистика руды замка врага): замок не-игрока пишет статистику металла `+1A0C` и золота `+1A08` (по 100, дизассемблер 11EB0/11ECB: ` | да |
| `docs/continuation.md:474` | - 7.12 (адаптеры AC63 у Руфина): `FindSpot` (9064 рядом с магом) и `FreeSpot` (FS:… 10AD2) проверяли «клетка пуста в слое»; теперь это перен | да |
| `docs/continuation.md:478` | - 7.12 (счётчики предметов): в мире предметов `Tick19E9` = такты (`inc [19E9]` в 9C08, каждый такт при [1C4E] ≠ 0), `Tick19EA` = каждый втор | да |
| `docs/continuation.md:480` | - 7.12 (ворота): `SkirmishGates` гоняет `OriginalGateMotion` (D5B1/D61D/D689, сверены 1500 случаями) вместо собственных GateStep/GateAutomat | да |
| `docs/continuation.md:482` | - 7.12 (Руфин Sweep 11C73): `SkirmishRufinWorld.Sweep` больше не лог: объекты участника `p` (флаг 8 в `+40` шаблона) в зоне мага передаются  | да |
| `docs/continuation.md:490` | - 7.12 (зона Sweep): `SkirmishRufinWorld.Sweep` берёт зону как 11C73: углы территории участника мага из его блока статистики `[+63..+66]` (1 | да |
| `docs/continuation.md:494` | - 8.12 (кувшин с фантомом): мир предметов схватки (`SkirmishContainers`) делает `Create` (A758) для армии 3, шаблона 3 через `SpawnPhantom`  | да |
| `docs/continuation.md:498` | - 8.12 (адаптер команд ИИ для юнитов вне мозга): метод «отключи и проверь» (замер `CMDP`, вывод в цикле перед ним) показал, что цикл `Actors | да |
| `docs/continuation.md:556` | Не сделано: оригинальный загрузчик сценария 2EA0 не вызывает скриптов (AH = 0), а порт вызывает AH = 0 для ловушек в `InitializeRockfalls`;  | да |
| `docs/continuation.md:634` | ### 21.12 · пролог AH = 1 носильщика 8FE вместо адаптера `TickWorker` | да |
| `docs/continuation.md:636` | - **Что было.** ARMY__02.WRK 938..95F: AH = 1 носильщика древесины 8FE каждое обновление перед FS:DD/FS:E1 проверяет +19 ≤ 0 или +31 = 0 и т | да |
| `docs/continuation.md:735` | - **Пролог AH = 1.** Пролог AH = 1 носильщиков орды (без груза → BE9/CB0) стоит перед ведением в `UpdateUnit`; у `ARMY__02` то же делает ада | да |
| `docs/continuation.md:738` | - **`EnemyWorkerCommand` и гружёный носильщик.** Адаптер `EnemyWorkerCommand` переписывал +14 гружёного носильщика ИИ из заданий порта (4 →  | да |
| `docs/continuation.md:740` | - **Адаптер потока улучшенного ИИ.** BE9 сохраняет +14 = 4, и пустой A77 продолжает в 86B6. В улучшенном ИИ задание порта вместе с этим увод | да |
| `docs/continuation.md:744` | **Долг:** | да |
| `docs/continuation.md:759` | - **Долг:** +6/+7 приказа 6Ah (23C7B) — младшее слово линейного адреса шаблона `[6CA + 56h·армия + 4] + ABh·шаблон` (куча DOS/4GW), а ветвь  | да |
| `docs/continuation.md:813` | ### 20.12 · команда 58h рабочих ИИ идёт в 8227 (без адаптера) | да |
| `docs/continuation.md:816` | Зонд по режимам `skirmish-ai`, `economy`, `mine`, `production`, `skirmish` (подсчёт ветвей адаптера): | да |
| `docs/continuation.md:889` | ### 8.12 · движковый слой: груженый носильщик ИИ без адаптера поиска приёмника | да |
| `docs/continuation.md:982` | Записи камней (вид 18h, армия 0) теперь занимают слоты `Skirmish.Stones` (963 слота, как 9727: низший свободный слот, при полном пуле эффект | да |
| `docs/continuation.md:1004` | Вскрылись два пробела мира действий (раньше птицы возле края карты не охотились на цель): `SkirmishActionWorld` не писал `[1C49]` (указатель | да |
| `docs/continuation.md:1016` | Птицы больше не получают подменного владельца `BirdOwner = 5`: стартовые птицы остаются в слоте 7 (запись сценария), а птица, созданная гене | да |
| `docs/continuation.md:1142` | - 12.12 (кампания, срез 2, роли участников): разбор оригинала — docs/campaign-plan.md «Роли участников карты». Подключено: число участников  | да |
| `docs/continuation.md:1143` | - 12.12 (кампания, срез 3): победа схватки (адаптер порта: у оригинала только кампанейская победа 110C8) требует врага, который когда-либо с | да |
| `docs/continuation.md:1144` | - 12.12 (кампания, срез 4): звери — последний участник сценария (n−1, характер 6): на карте 5 они в слоте 8 (слот 7 — маг Кевин). `IsFaunaSl | да |
| `docs/continuation.md:1199` | - **Игрок.** С первой минуты орда больше не враг игроку. Она нападёт, если встретит его и выберет целью. В пробах карт 1 и 7 (до 25 минут, и | да |
| `docs/continuation.md:1204` | ## 23.12 (долгий прогон карт) | да |
| `docs/continuation.md:1206` | - **Режим `campaign-soak`** ([campaign-soak.md](campaign-soak.md)): 12 карт без приказов игрока, по умолчанию 2000 обновлений с каждым из дв | да |
| `docs/continuation.md:1221` | - **Не сверено: бой мага после первого попадания.** Инструмент сверки не ведёт снаряды и вспышки (9727 — заглушка), поэтому дальше здоровье  | да |
| `docs/continuation.md:1224` | - **Долг CC0C с +1C = 0:** если байт из начала пула, прочитанный как владелец, равен 8 или больше, оригинал читает за таблицей участников; п | да |
| `docs/continuation.md:1225` | - **АДАПТЕР: новая точка у юнитов игрока и «улучшенного» ИИ** (`FlowHelps` в `SkirmishActionWorld`, `Skirmish`): порт бросает старый маршрут | да |
| `docs/continuation.md:1226` | - **АДАПТЕР: карта без героя игрока** (только в прогонах `campaign-soak`): поражение по 4531 не объявляется (`CheckLeader`). | да |
| `docs/continuation.md:1238` | - **Сделано 25.12: земля отшельников** ([hermit-land.md](hermit-land.md), режим `hermit-land`, 40 расстановок на x86). Адаптер `Territory()` | да |
| `scripts/Skirmish.cs:10` | /// <see cref="RivalShiftX"/> cells and at war with it from the start (adapter, not a scenario of the original).</summary> | да |
| `scripts/Skirmish.cs:91` | /// <summary>Closest the actor has come to its goal and when (adapter: an AI move that makes no progress ends, see | да |
| `scripts/Skirmish.cs:94` | /// <summary>ADAPTER (until Target, the mirror of +1C, is gone). +1C at the end of the last update of the original brain. While <see cref="T | да |
| `scripts/Skirmish.cs:155` | /// <summary>The effects the original scripts ask for through FS:19 (9727) and the skirmish does not draw yet: (army, type, x, y) in the ord | да |
| `scripts/Skirmish.cs:213` | /// in the skirmish (Kill); the decorations and birds are not struck (as in the rockfall, adapter).</summary> | да |
| `scripts/Skirmish.cs:849` | /// ADAPTER: the player's own objects are left out (the original strikes them too).</summary> | да |
| `scripts/Skirmish.cs:1152` | // The adapter that planned a route to the goal of such a unit (Plan, ReplanTimer) never ran in any test mode (8.12: every unit that got her | да |
| `scripts/Skirmish.cs:1176` | /// <summary>When true the walk goes through the ported motion machine 9210 (state 2 calls 70B0), else 70B0 is called directly (the previous | да |
| `scripts/Skirmish.cs:1178` | /// <summary>True: the walk ends one update after the last step as in the original (7FA7 answers «none» on the next update); false: the adap | да |
| `scripts/Skirmish.cs:1252` | // ADAPTER (BrainLed): a unit the port still leads (the player's worker with a job of the port) does not ask there, because MoveTick takes t | да |
| `scripts/Skirmish.cs:1286` | // Adapter: the original ends the walk one update after the last step (7FA7 answers «none» on the next update); the tuned engagement timing  | да |
| `scripts/Skirmish.cs:1292` | EndStep(actor); actor.Route.Clear(); actor.Goal = null; actor.Target = 0; // ADAPTER: the original would stand here for ever; 9A8E gives up  | да |
| `scripts/Skirmish.cs:1534` | // reference; 0 is no object, any other value points beside the objects, and what lies there cannot be repeated. ADAPTER: the port finds not | да |
| `scripts/SkirmishActionWorld.cs:116` | /// <summary>The birds fly by the original services 12B29/12AE1 (on by default; the pixel flight is the motion state 4 = 12930 over MoveStep | да |
| `scripts/SkirmishActionWorld.cs:143` | /// <summary>The wolves and the bear are led by the brain too (OriginalFauna.Hunt as the state 0 handler); on by default, FAUNA_BRAIN=0 retu | да |
| `scripts/SkirmishActionWorld.cs:238` | else if (actor.Team == 0 && (actor.Record[0x14] & 0x47) == 0) actor.Goal = null; // ADAPTER: Goal is a mirror of the port (the mark on the m | да |
| `scripts/SkirmishAi.cs:96` | // Adapter: the enemy of the first map is the team 1; a map without team 1 objects takes the first object that is not the player's (then any | да |
| `scripts/SkirmishAi.cs:122` | // The observed rival of the first map mirrors the enemy (adapter): character and starting resources of the enemy's slot; a rival of the sce | да |
| `scripts/SkirmishAi.cs:221` | /// <summary>1E7EA runs in every world step, twice per object update: the second pass is the original's turn only (the port's own additions  | да |
| `scripts/SkirmishAi.cs:236` | // and the neutral ones (their strength +19F1 gates the multi-pit wrapper 2B74 and FS:1B7 readers). The rest of their turn (1ED26..23C11) is | да |
| `scripts/SkirmishAi.cs:296` | // goes into +6/+7 of the order 6Ah, a debt in docs/continuation.md); the tree and the chain reach only EBP's upper word (+A/+B, not read by | да |
| `scripts/SkirmishAi.cs:303` | /// <summary>Carries out the commands the AI wrote into OBE +14 of the enemy's units (adapter, see the class summary). A | да |
| `scripts/SkirmishAi.cs:320` | // the units of the AI (workers, soldiers, riders, mages, beasts, siege engines) read the commands in +14 themselves: the original brain (82 | да |
| `scripts/SkirmishBirds.cs:61` | /// <summary>ADAPTER of BIRD_BRAIN=0 only (diagnosis): with the brain the bird flies by 12B29 (state 0: rest, turn from a wall, the walk req | да |
| `scripts/SkirmishBorder.cs:11` | /// <summary>The leader has come to rest on the border and the neighbouring place exists. ADAPTER: 103EC sends him inside the update and the | да |
| `scripts/SkirmishBorder.cs:39` | /// <summary>The record of the port with the development tree of the player on the map he has left. ADAPTER of the storage: the original rea | да |
| `scripts/SkirmishBridge.cs:33` | /// <summary>The second point snaps to the axis of the longer side (adapter: the line step 69FE is verified for axis lines).</summary> | да |
| `scripts/SkirmishBuildingScripts.cs:10` | /// script (<see cref="StepLineScript"/>); the unit-like and effect scripts (20..28) keep the construction adapter of <see cref="StepConstru | да |
| `scripts/SkirmishBuildingScripts.cs:13` | /// <summary>The start of the game gives the scripts of the castles the updates they need before the first order (adapter: the original runs | да |
| `scripts/SkirmishCampaign.cs:329` | /// <summary>The arrival: <see cref="OriginalCampaignArrive.Arrive"/> reads the record (place, 0x22) of the save file for the place of this  | да |
| `scripts/SkirmishCampaignMap.cs:33` | /// the end of the campaign (110C8) and the mages (FS:18B) read the table. ADAPTER: of the autosave only this part is made, the file is not  | да |
| `scripts/SkirmishCaptives.cs:59` | /// <summary>E69: struck down while +32 is set, the bewitched one stands up anew near the place, the old body falls. ADAPTER: the blow of th | да |
| `scripts/SkirmishContainers.cs:150` | /// ground) the ported A758 with the item's script (<see cref="Skirmish.SpawnGroundItem"/>). Other objects are not made (ADAPTER).</summary> | да |
| `scripts/SkirmishEffects.cs:8` | /// skirmish. ADAPTER: a request for a type that is not run here (the volcano of ARMY__04, some stones the skirmish makes itself) is refused | да |
| `scripts/SkirmishFauna.cs:13` | /// <summary>The beasts are the last participant of the scenario (n − 1, character 6: docs/campaign-plan.md); map 5 has nine participants, s | да |
| `scripts/SkirmishFog.cs:24` | /// ADAPTER: the object is the one of the port's hit test (<see cref="Skirmish.At"/>), not of the planes.</summary> | да |
| `scripts/SkirmishMain.cs:205` | /// <summary>The state 3 of the campaign ([1EC6], 32AA): the record 66h is written into the file of the campaign and the victory is announce | да |
| `scripts/SkirmishMain.cs:608` | /// the loading, so A10B lets the step through; after the five steps of an arrival [1C4F] is 2. ADAPTER: how far [19E4] went during the load | да |
| `scripts/SkirmishMain.cs:841` | /// <summary>50F4 / 53D3: a squad of workers gets the state 9 (1F62B) or 10 (1F71A). ADAPTER: a squad with other units too: only its workers | да |
| `scripts/SkirmishMain.cs:856` | /// <summary>ADAPTER: an order the port gives to every selected unit by itself (items, the workers of a mixed squad).</summary> | да |
| `scripts/SkirmishMain.cs:865` | // ADAPTER: a mixed squad sends its workers into a mine of the player's own (the original has no common button for it). | да |
| `scripts/SkirmishMainSquads.cs:59` | /// <summary>The squad of a new battle: nothing is selected; ADAPTER: after a load the flags are raised again over the squads the journal ha | да |
| `scripts/SkirmishMessages.cs:53` | if (type == 5 && owner == me && other == 6 && Rules.Fauna) _diplomacyRules.Send(Diplomacy, 5, 7, me, 7, 0); // ADAPTER, as in DeclareWarByOr | да |
| `scripts/SkirmishMessages.cs:92` | /// <summary>ADAPTER: the purse of the player lies in the port outside his record: +18 metal, +1C wood, +20 gold, +24 free people go into it | да |
| `scripts/SkirmishMessages.cs:118` | /// ADAPTER: the state of the machine is not reproduced, the port writes that outcome.</summary> | да |
| `scripts/SkirmishMessages.cs:126` | /// Otherwise the offer only waits in the queue for the answer (types 1 and 2). ADAPTER: written over the actors of the battle by the instru | да |
| `scripts/SkirmishObjectPool.cs:8` | /// two that the skirmish plays) and gives every object that the skirmish creates the address that the original would give it. Debt: the rec | да |
| `scripts/SkirmishObjectPool.cs:116` | /// <summary>The record of an object that is gone (the actor was removed, or the record of the scenario that the skirmish does not play) has | да |
| `scripts/SkirmishPlayerSquads.cs:41` | /// <summary>ADAPTER: a squad of the given units (Ctrl+A and Shift of the port, the original has only the box and the key Enter): the same m | да |
| `scripts/SkirmishPlayerSquads.cs:105` | /// <summary>ADAPTER: 1F3E9 before an order the port still gives to every member by itself (items, the workers of a mixed squad), so that th | да |
| `scripts/SkirmishPlayerSquads.cs:114` | /// ADAPTER: a worker forgets the job he would take up again (<see cref="SkirmishActor.LastJob"/>); the units no table of the original leads | да |
| `scripts/SkirmishProduction.cs:72` | // Adapter: the original only appends the template here (62EF..635C, the group «Выбор»); the production starts with the button «Построить» ( | да |
| `scripts/SkirmishProduction.cs:88` | /// <summary>The template is a line of the producer's WRK table (the legacy QueueMilitia puts the militia, which the castle's table lacks, i | да |
| `scripts/SkirmishProduction.cs:93` | /// <summary>The script leads the queue: a script producer whose queued templates are all lines of its table (a legacy castle militia in the | да |
| `scripts/SkirmishProduction.cs:130` | /// <summary>ADAPTER: the queue of a producer whose script does not lead it (<see cref="ScriptQueue"/>).</summary> | да |
| `scripts/SkirmishProduction.cs:136` | /// <summary>Adapter: the skirmish fields an AI's template only when it has rules for it (a worker; a fighter with damage). | да |
| `scripts/SkirmishProduction.cs:237` | /// which the brain's idle step 8B37 answers by stepping aside, 8B0F); the terrain bears it not → 1. For the player the skirmish's ClearExit | да |
| `scripts/SkirmishProduction.cs:272` | // A head that is not in the table (empty queue, or the legacy castle militia of the adapter) is not a case of the original's interface: Tic | да |
| `scripts/SkirmishRevisit.cs:14` | /// (335B..336F → 10E19) and only then receives the leader (3184 → 10802). ADAPTER of the storage: the port keeps the world itself — the obj | да |
| `scripts/SkirmishRevisit.cs:99` | /// <summary>1E740(player, 1): the settlement of the player is led by the character 1 while the time passes, and 338E (1E6C2) takes it back. | да |
| `scripts/SkirmishRival.cs:5` | /// <summary>Observation adapter (not a scenario of the original): a second AI settlement in slot <see cref="SkirmishRules.RivalSlot"/>, | да |
| `scripts/SkirmishRockfall.cs:87` | /// (<see cref="OriginalUnitActions.FS14B"/>) over the actors with the trap's mask +22, FS:19 puts the stone into <see cref="Rocks"/> (adapt | да |
| `scripts/SkirmishRoute.cs:5` | /// <summary>Prototype adapter: native search prefixes in the original shared route pool.</summary> | да |
| `scripts/SkirmishRufin.cs:308` | // the last participant ([6C6] - 1). Before the first census the corners are zero: the area is the cell (0, 0), as in the original (19.12; b | да |
| `scripts/SkirmishScenery.cs:36` | if (obj.TemplateFile == "ARMY__03.DAT" && obj.TemplateIndex == 27 && record.Length < 0x50) Array.Resize(ref record, 0x50); // ADAPTER: the d | да |
| `scripts/SkirmishStepShadow.cs:6` | /// <see cref="Skirmish.StepAdmission"/>, and its answer (AH: 0 none, 2 wait, 20h go; AL: the heading) is compared with the answer of the ad | да |
| `scripts/SkirmishWalkWorld.cs:4` | /// <summary>The services of the walk step (<see cref="OriginalUnitWalk"/>, LE:1 70B0) over the skirmish's occupancy plane for ONE unit: the | да |
| `scripts/SkirmishWalkWorld.cs:16` | /// <summary>The 7C63 code of the step (0 free, 2 wait, 3 contact, FFh blocked), when the owner supplies it: 2 and 3 are the answer AH = 2 o | да |
| `scripts/SkirmishWalkWorld.cs:26` | /// <summary>The route step of the original (7FA7 over the skirmish, <see cref="Skirmish"/>): answers (heading, code) for the next cell once | да |
| `scripts/SkirmishWalkWorld.cs:90` | /// <summary>ADAPTER (until the port's planner Skirmish.Plan is gone). 70EF: a walk that starts from the state 0 writes +28 = FFFFFFFFh over | да |

## 3. Закрыто, пометку убрать

| Место | Суть | Код жив? |
| --- | --- | --- |
| `docs/continuation.md:13` | - **План среза «маршруты 7FA7/809D» (29.11, после #433).** Все службы уже перенесены по отдельности: допуск 7C63 (`OriginalMovementAdmission | да |
| `docs/continuation.md:20` | - **Регрессия «разряд Руфина по группе рабочих» исправлена (30.11).** Проверка `skirmish-ai` «One discharge hurts the units standing togethe | да |
| `docs/continuation.md:24` | - **C31 закрыта (30.11).** Причина — подсказка дальнего маршрута (`SearchPath`, AStar по сетке `CanStand`) вела к клетке цели приказа: у при | да |
| `docs/continuation.md:35` | - **`813E` и `C439`: оценка долга (30.11).** (1) Туман `813E` в шагах движения/ходьбы (`IMoveWorld.RevealFog`, `IWalkWorld.RevealFog` пусты) | да |
| `docs/continuation.md:49` | - **Катапульта под мозгом: настоящая причина цикла (30.11).** Цель приказа (`actor.Target`) умерла (в проверке врага у замка игрока убивают  | да |
| `docs/continuation.md:59` | - **Звери под мозгом включены по умолчанию (30.11).** `Skirmish.FaunaBrain = true` (`FAUNA_BRAIN=0` возвращает охоту и блуждание `SkirmishFa | да |
| `docs/continuation.md:82` | - **Мозг юнитов: опись режимов под `ORIGINAL_BRAIN=1` (29.11, вечер).** Чисто: `simulation` (4452), `original-combat` (437), `original-route | да |
| `docs/continuation.md:132` | - **Окно рукописи, B09 и B13 (22.12).** Рукопись открывается щелчком в инвентаре (`SkirmishMain.OpenManuscript`, docs/campaign-items.md «Окн | да |
| `docs/continuation.md:134` | - **B14, эффекты гибели и ударов (22.12, `scripts/SkirmishDeathEffects.cs`).** Трупы, кровь, останки, бури и послания отшельников, стены Фар | да |
| `docs/continuation.md:138` | - **Сюжетные объекты карт 2, 4, 5, 6 и 22 (21.12, B07 закрыт, `scripts/SkirmishCaptives.cs`).** `InitializeStoryObjects` грузит из слотов зв | да |
| `docs/continuation.md:139` | - **Поселения карт и новобранцы (21.12, B04–B06 закрыты).** (1) Копии вражеского поселения на карте 1 в игре больше нет (`SkirmishMain.Campa | да |
| `docs/continuation.md:210` | Критерий успеха (AGENTS.md): 100 % перенесённой логики оригинала и 100 % идентичный результат. Пока в схватке стоят адаптеры, это не выполне | да |
| `docs/continuation.md:213` | 2. **Строительство ИИ.** Команда 58h замка, `EnemyConstruct`/`EnemyPlacement`/`TickBuildings` вместо скриптов зданий; с 13.12 стройку зданий | да |
| `docs/continuation.md:215` | 4а. **Второе поселение ИИ (20.12).** Раньше на каждой карте кампании создавалась копия вражеского поселения со сдвигом вправо (`CreateRival` | да |
| `docs/continuation.md:218` | 5а. **Производство** (14.12): весь шаг A879 (FS:49) перенесён и сверен (`OriginalProductionStep.Step`, `production-step.json`), и с 14.12 за | да |
| `docs/continuation.md:232` | 0. **29.11 (позже):** адаптер окончания ходьбы на такт раньше снят (`Skirmish.OriginalWalkEnd`); из списка адаптеров остаются службы 7FA7/80 | да |
| `docs/continuation.md:234` | 1. Драйвер движения юнитов. **Сделано 29.11:** ходьба (состояние 2), замах и поворот (состояния 1 и 3) юнитов схватки и рабочих идут через п | да |
| `docs/continuation.md:281` | > **27.11:** службы 21A00, C344, D157 адаптера ям (`SkirmishPits`) вызывают перенесённые `F21A00`, `FC344`, `FD157`; в `FD157/FD12C` исправл | да |
| `docs/continuation.md:294` | - 3.12 (#591): поправка к #590: Send читает SCENA_NN.SCN (шаблон DS:190), в нём имя файла объектов участника MAP_n_NN.OBE; оба набора (12 +  | да |
| `docs/continuation.md:295` | - 3.12 (#592): выход предводителя через край — по оригиналу (92F1..9344 + 10799): направление по клетке (N, W, S, E), сосед по таблице DS:19 | да |
| `docs/continuation.md:325` | - 5.12 (#623): таблицы армий `[6CA + 56h·армия]` образа 0x11 — шаблоны файлов ARMY__00..03 (`Skirmish.ArmyTemplateTable`, по 0ABh байт, запи | да |
| `docs/continuation.md:352` | Временное снятие `ConstructionRemaining <= 0` из `CarrierLed` + `BRAIN_CALLS=1 BRAIN_CALLS_WORKERS=1` на `economy`: первая падающая проверка | да |
| `docs/continuation.md:364` | Проба (CarrierLed без `ConstructionRemaining <= 0`; печать записей носильщика и героя-«заслона» каждые 3 такта в `economy`, правка откатана) | да |
| `docs/continuation.md:400` | - **7.12 (#665): сверка 7A36 (Probe) по x86 — найдена и исправлена ошибка переноса.** `tools/verify_probe.py` (Unicorn: 43B0 с AL = 0 снимае | да |
| `docs/continuation.md:425` | - Исправление к #668: замок схватки — это **ARMY__02.WRK 0FE = вид 9** порта (ARMY__01.WRK 0FE — вид 0; в шаге AH=1 ARMY__02 вызывает ещё `F | да |
| `docs/continuation.md:476` | - 7.12 (Кочет TakeOver, Dim4/Dim0): `SkirmishRufinWorld.TakeOver` (FS:193 = D1BA) больше не лог: боец получает владельца (`+3`), команду схв | да |
| `docs/continuation.md:486` | - 7.12 (учёт ворот): аннотация `le1-gate-d5b1` (ворота схватки) переведена в `ported` — схватка гоняет `OriginalGateMotion` (#692), прежние  | да |
| `docs/continuation.md:496` | - 8.12 (D3E5 и D453): `OriginalParticipantStats` (D3E5, campaign-only) и `OriginalPopulationRules` (D453/D40C, их держит схватка) — два пере | да |
| `docs/continuation.md:501` | Замер в 73F5 (skirmish-ai): все провалы поиска у рабочих ИИ — у рабочих под мозгом (WorkerLed 396, OreLed 349, CarrierLed 0), не у адаптерны | да |
| `docs/continuation.md:507` | `EnemyWorkerCommand`, ветка 0x48, больше не вызывает `OrderMove`: цель = (+22,+23) без поиска свободной клетки (B765 пишет всем членам отряд | да |
| `docs/continuation.md:511` | **Пауза `ReplanTimer` у 73F5 остаётся адаптером.** Снятие паузы при уже перенесённом F8B0F всё ещё ломает поход красных (SkirmishRivalChecks | да |
| `docs/continuation.md:514` | Замер до правки (`skirmish-ai`, 12948 выборок раз в 16 тактов): простаивающих рабочих ИИ (+14 = 0, нет работы, цели, груза) от 1 до 10, у вх | да |
| `docs/continuation.md:746` | - ~~пролог AH = 1 носильщиков `ARMY__02` остаётся в адаптере `TickWorker`~~ — закрыто 21.12 (ниже). | да |
| `docs/continuation.md:780` | Приказ «Обслуживать шахту» в оригинале — режим 8 кнопки рабочего (слот 4, `data/original_order_buttons.json`, [order-buttons.md](order-butto | да |
| `docs/continuation.md:805` | После этого 48h рабочих ИИ (и возврат в состояние 1) ведёт запись: `AiFellerLed` принимает `+14 & 78h` = 58h или 48h и `+14 & 47h` = 3 или 1 | да |
| `docs/continuation.md:880` | Ограничение `IdleLed` «только рабочие ИИ» (адаптер 8.12) снято: простаивающий рабочий игрока (скрипт 7F5, 1×1, без работы, цели, груза, +14  | да |
| `docs/continuation.md:887` | - 8.12 (птицы, находки): адаптерный полёт `TickBirds` (`BIRD_BRAIN=0`) не срабатывает ни в одном режиме, но `BirdBrain` входит в `Switches`  | да |
| `docs/continuation.md:895` | Скрипт замка (`0FE` своей армии: `ARMY__02.WRK`, у Теймура `ARMY__01.WRK`, исправлено 22.12; шаг AH=1) теперь выполняется на каждом обновлен | да |
| `docs/continuation.md:898` | Замер в 73F5 (skirmish-ai): все провалы поиска у рабочих ИИ — у рабочих под мозгом (WorkerLed 396, OreLed 349, CarrierLed 0), не у адаптерны | да |
| `docs/continuation.md:912` | `Skirmish.Sparks` больше не отдельный список-адаптер: `ChopHit` и `ResolveImpact` кладут готовую запись искры (кадр и счётчики уже посчитаны | да |
| `docs/continuation.md:948` | Долг прошлого среза («1DF08/1DF3C берут счётчики из заглушки 3EEA») закрыт: 3EEA уже перенесена и сохраняет EAX/ECX/EDX, поэтому `--seed bli | да |
| `docs/continuation.md:994` | `tools/prepare_skirmish_frames.py` теперь вырезает кадр 11Bh ARMY__03.EFF вида 7 (32×32, страница 2) — `battle_frames.json` и `battle_frames | да |
| `docs/continuation.md:1008` | Допущение «оба шага пула видят одно значение такта» (запись #730) снято. По 5.12 (#620) и циклу `11087` (42BB, 96CD, D3E5, 1E7EA, **9BF9**)  | да |
| `docs/continuation.md:1048` | Дизассемблер кадра (`31D6 call 1E7EA`, начало `1E7EA: cmp [1C4E],0`): ИИ ходит в **каждом** шаге мира, а не раз за обновление объектов (его  | да |
| `docs/continuation.md:1074` | 11B4E (`Skirmish.HealStep`, `ViewCorner` из камеры) идёт в проходе пула дважды за обновление; расходует потоки 9E41/9E55, как оригинал. Побо | да |
| `docs/continuation.md:1090` | - 10.12 (адаптер «простой производитель ИИ → 24h» сужен): `SkirmishAi.ExecuteAiCommands` больше не пишет `+0F` производителям каждый такт. О | да |
| `docs/continuation.md:1141` | - 12.12 (кампания, срез 1): расталкивание флажков карты похода 1A7AC подключено к `CampaignMapFlags.Build` (адаптер «без расталкивания» снят | да |
| `docs/continuation.md:1208` | - **Утечка блока пути исправлена.** `SkirmishWalkWorld.GiveBackEarlyRoute` перед 70B0 — адаптер, пока путь рабочему прокладывает `Skirmish.P | да |
| `docs/continuation.md:1223` | - **Долг D1BA закрыт 25.12** ([handover-pass.md](handover-pass.md)): старая запись переданного объекта отсчитывает свои шесть ходов до 98DB. | да |
| `docs/continuation.md:1233` | - **Сделано 25.12: прохождение кампании ботом** ([campaign-tour.md](campaign-tour.md), режим `campaign-tour`): стройка, наём, война, переход | да |
| `docs/continuation.md:1234` | - **Сделано 25.12: быстрая загрузка** ([port-saves.md](port-saves.md), «Версия 9»): в сохранении лежит образ мира (`WorldImage`), журнал ост | да |
| `docs/continuation.md:1236` | - **Сделано 25.12: старая запись после D1BA** ([handover-pass.md](handover-pass.md), режим `handover-pass`, 50 случаев на x86). Исправлено:  | да |
| `docs/continuation.md:1237` | - **Сделано 25.12: первый ход убитого** ([handover-pass.md](handover-pass.md), режим `first-turn`, 89 случаев на x86). Исправлено: убитый но | да |
| `docs/continuation.md:1241` | - **ИИ по умолчанию — оригинальный** (решение пользователя 23.12, [ai-modes.md](ai-modes.md)); «улучшенный» — выбор в настройках. Пункт «Тес | да |

## Что сделать Claude

1. Пройти список **«Закрыто, пометку убрать»** и вычистить устаревшие упоминания `ADAPTER`/`долг`/`снято` в `docs/continuation.md` и комментариях `scripts/Skirmish*.cs`.
2. Из списка **«Открыто, видно игроку»** брать следующие срезы кампании (в приоритете `G121` `CatchUpWorld.System`, `G125` `SkirmishMessages.cs:53`, `G115` 3 счётчика эффектов).
