# Реестр открытых долгов и адаптеров (G143)

Собран автоматически по пометкам `ADAPTER`/`DEBT` в `scripts/*.cs` и открытым разделам долгов [continuation.md](continuation.md) («Следующий срез» и «Правило 100 % и список долга адаптеров», без зачёркнутых записей и истории `<details>`).

- **Инструмент:** [`tools/debt_register_audit.py`](../tools/debt_register_audit.py) (`--write` / `--check` / `--verify-symbols`).
- **Пояснения для игрока:** [`data/debt_player_notes.json`](../data/debt_player_notes.json) (вручную, дата актуализации: **2026-12-26**).
- **Всего символов в реестре:** 76 — **открыто, видно игроку:** 29; **открыто, внутренние:** 44; **закрыто (символ удалён из `scripts/`):** 3.
- **Правило статуса:** инструмент ищет символ в коде `scripts/*.cs` без комментариев и строк; если символа больше нет, запись автоматически уходит в раздел «Закрыто».
- **Стабильность теста:** [`tests/test_debt_register.py`](../tests/test_debt_register.py) проверяет существование/отсутствие символов в `scripts/*.cs`, полноту JSON-пояснений и отсутствие константных столбцов, но **не** требует пословного совпадения с `docs/continuation.md`.

## 1. Открыто, видно игроку

| Символ | Источник | Кто зовёт из игры | Последний PR | Что видит игрок |
| --- | --- | --- | --- | --- |
| `AiSquadWorld.ArmyFill` | `continuation.md` (Список долга адаптеров) | `OriginalAiSquads.cs` | `#131` (`1ddd1d9c`) | ИИ не включает катапульты и баллисты в походную армию, чтобы отряд поддержки не вставал в тупик. |
| `CampaignMapWindow.Sprite` | `scripts/CampaignMapWindow.cs` | `SummaryDisplay.Emit` | `#977` (`55513df6`) | На карте похода для армий 3–7 рисуется аккуратная точка вместо мусорного спрайта оригинала. |
| `CampaignState.Advance` | `continuation.md` (Следующий срез) | `SkirmishMain.cs` | `#1003` (`9d440b7d`) | Порт периодически растит регионы и может объявить лишнюю победу «по регионам», которой нет в оригинале. |
| `CatchUpWorld.System` | `continuation.md` (Следующий срез); `scripts/SkirmishRevisit.cs` | `OriginalCampaignRegions.cs` | `#1020` (`82296a5b`) | Пока герой на другой карте, поселение игрока на покинутой карте ничего не строит и не чинит. |
| `DiplomacyState.Dead` | `continuation.md` (Следующий срез) | `SkirmishContainers.cs` | `#975` (`ed7047a1`) | Признак отшельников и зверей не заполняется, поэтому война с отшельником штрафует репутацию и поднимает соседей. |
| `FogLayer` | `scripts/SkirmishFog.cs` | `SkirmishMain.cs` | `#986` (`f9c972e3`) | Цветные пометки порта под туманом войны подбирают ближайший цвет палитры оригинала. |
| `OriginalHud.DrawManuscript` | `scripts/SkirmishInventory.cs` | `OriginalHud.cs` | `#979` (`b17e1547`) | Свиток рукописи центрируется на широком экране вместо фиксированной ширины 448 пикселей. |
| `Skirmish.AiSlots` | `continuation.md` (Список долга адаптеров) | `SkirmishMessages.cs` | `#1003` (`9d440b7d`) | ИИ ведёт только врага, соперника и орду; Кевин на карте 5 и прочие малые слоты без отдельного ИИ. |
| `Skirmish.Attackable` | `scripts/Skirmish.cs` | `SkirmishMain.cs`, `SkirmishPlayerSquads.cs` | `#1012` (`600db8bf`) | Щелчок по своим юнитам и зданиям не отдаёт приказ атаковать (в оригинале бить своих можно). |
| `Skirmish.ClearExit` | `continuation.md` (Список долга адаптеров) | `SkirmishProduction.cs` | `#880` (`7652873c`) | У игрока при занятом выходе производителя порт помогает отвести рабочего, не ведомого мозгом оригинала. |
| `Skirmish.CollapseDebris` | `continuation.md` (Список долга адаптеров) | `Skirmish.Remove` | `#898` (`80112b47`) | Разлетающиеся обломки здания (дополнение порта) появляются только при сносе или добивании, не при износе. |
| `Skirmish.DeclareWarByOrder` | `continuation.md` (Следующий срез) | `SkirmishPlayerSquads.cs` | `#977` (`55513df6`) | На карте 5 жёсткий слот 7 при атаке Магуса объявляет войну Кевину вместо зверей в слоте 8. |
| `Skirmish.EffectRequests` | `scripts/Skirmish.cs` | `SkirmishDeathEffects.cs` | `#976` (`222c0ab9`) | Некоторые редкие эффекты (например, вулкан ARMY__04) пока не рисуются, а лишь фиксируются в списке. |
| `Skirmish.FlowAdapters` | `continuation.md` (Список долга адаптеров) | `SkirmishProduction.cs` | `#1003` (`9d440b7d`) | Переключатель вспомогательных потоков движения и обхода для улучшенного ИИ. |
| `Skirmish.FormSquad` | `scripts/SkirmishPlayerSquads.cs` | `SkirmishMain.cs`, `SkirmishMainSquads.cs`, `SkirmishReplay.cs` | `#977` (`55513df6`) | Позволяет собирать отряд игрока клавишами Ctrl+A и Shift (в оригинале только рамка и Enter). |
| `Skirmish.GoesRound` | `scripts/Skirmish.cs` | `Skirmish.SearchPath` | `#1022` (`3e83c6fb`) | Подстраховка порта (по просьбе игрока): юнит не ходит бесконечно кругами между двумя тупиками. |
| `Skirmish.MoveTick` | `scripts/Skirmish.cs` | `Skirmish.UpdateUnit` | `#1003` (`9d440b7d`) | Снимает зависший шаг и приказ юнита в тупике, где в оригинале он стоял бы на клетке бесконечно. |
| `Skirmish.ProvisionalGuidance` | `continuation.md` (Список долга адаптеров); `scripts/Skirmish.cs` | `Skirmish.SearchPath` | `#561` (`12805d35`) | Включает дальний поиск пути A* для юнитов игрока, когда родной короткий поиск застревает. |
| `Skirmish.QueueRecruit` | `continuation.md` (Список долга адаптеров) | `SkirmishReplay.cs` | `#560` (`bb99853e`) | Выбор юнита в меню здания сразу запускает найм одним щелчком (в оригинале нужно ещё нажать «Построить»). |
| `Skirmish.SendMessage` | `continuation.md` (Следующий срез); `scripts/SkirmishMessages.cs` | `SkirmishMessageWindow.cs`, `SkirmishReplay.cs` | `#976` (`222c0ab9`) | На карте 5 жёсткий слот 7 при войне с Магусом задевает Кевина вместо зверей в слоте 8. |
| `Skirmish.StandingGrid` | `scripts/Skirmish.cs` | `Skirmish.SearchPath` | `#1022` (`3e83c6fb`) | Запасная сетка поиска пути без учёта юнитов, чтобы боец не вставал перед узким проходом с войском. |
| `SkirmishEffects` | `scripts/SkirmishEffects.cs` | `Skirmish.cs`, `SkirmishDeathEffects.cs` | `#976` (`222c0ab9`) | Эффекты неподдержанных типов (вулкан ARMY__04 и часть камней) пропускаются пулом и не рисуются. |
| `SkirmishMain.Each` | `scripts/SkirmishMain.cs` | `SkirmishMain.OrderTimber`, `SkirmishMain.OrderMine` | `#1000` (`25f6dece`) | Позволяет отдавать общие приказы смешанному отряду (подбор предметов, отправка рабочих из группы). |
| `SkirmishMain.IssueOrder` | `scripts/SkirmishMain.cs` | `SkirmishMain._UnhandledInput` | `5a0677cf` | Щелчок смешанным отрядом по своей шахте отправляет в неё только рабочих этого отряда. |
| `SkirmishMain.Messages` | `scripts/SkirmishMessageWindow.cs` | `OriginalTexts.cs`, `SkirmishMain.cs` | `#984` (`2d5fb31d`) | После загрузки сохранения не восстанавливаются старые всплывшие сообщения (приходят только новые). |
| `SkirmishMain.OrderTimber` | `scripts/SkirmishMain.cs` | `SkirmishMain.ApplyPanelOrder`, `SkirmishMain.IssueOrder` | `#983` (`65d28e67`) | Приказ рубить лес для смешанного отряда посылает на рубку только его рабочих. |
| `SkirmishMain.ResetSquads` | `scripts/SkirmishMainSquads.cs` | `SkirmishMain.cs` | `#977` (`55513df6`) | После загрузки сохранения заново поднимает флаги над восстановленными отрядами игрока. |
| `SkirmishMain.SelectAlso` | `scripts/SkirmishMainSquads.cs` | `SkirmishMain.cs` | `#977` (`55513df6`) | Клавиша Shift добавляет или убирает юнитов из текущего выделения (удобство порта). |
| `SkirmishMain.StopAndMine` | `scripts/SkirmishMain.cs` | `SkirmishMain.IssueOrder` | `#983` (`65d28e67`) | Правый клик по шахте сначала останавливает рубящих рабочих, чтобы они сразу переключились на руду. |

## 2. Открыто, не видно игроку

| Символ | Источник | Кто зовёт из игры | Последний PR | Суть долга |
| --- | --- | --- | --- | --- |
| `OriginalOnis` | `scripts/OriginalOnis.cs` | `SkirmishRufin.cs` | `#201` (`ec3925c8`) | Без стены 0 точка раскрытия карты берётся как (0, 0), чтобы не читать свободную память за списком. |
| `OriginalRufin` | `scripts/OriginalRufin.cs` | `OriginalEfil.cs`, `OriginalGarik.cs`, `OriginalIrvil.cs` (+6) | `#215` (`97bfac9c`) | Вспомогательный адаптер служб скрипта Руфина (FS:167 и стандартный шаг юнита мира). |
| `OriginalUnitActions.F486D` | `continuation.md` (Следующий срез) | `OriginalInventoryWindow.cs` | `#851` (`f25bb87c`) | Комментарий называет основное окно мини-картой; проверка войны при ударе по сундуку отшельника требует сверки. |
| `ScriptWorld.AfterHandler` | `continuation.md` (Список долга адаптеров) | `OriginalBuildingScripts.cs`, `SkirmishCaptives.cs` | `#972` (`05aa7458`) | Передаёт в скрипт здания флаг ZF хвоста кадров для производителей и флаг обработчика для прочих зданий. |
| `Skirmish.ArrivalsWithoutInit` | `continuation.md` (Список долга адаптеров) | `Skirmish.ArrivalInit` | `#879` (`8a3af7f3`) | Счётчик прибывших заборов и мостов, чей стартовый скрипт AH=0 при загрузке ещё не подключён. |
| `Skirmish.BindWalk` | `scripts/Skirmish.cs` | `SkirmishActionWorld.cs`, `SkirmishStepShadow.cs` | `#1020` (`82296a5b`) | Не обращается к маршрутному пулу для юнита, которого ещё ведёт старый планировщик порта. |
| `Skirmish.CheckLeader` | `scripts/SkirmishMessages.cs` | `Skirmish.cs` | `#975` (`ed7047a1`) | Разрешает запуск тестовых прогонов на карте без предводителя игрока без немедленного поражения. |
| `Skirmish.ChopHit` | `scripts/Skirmish.cs` | `SkirmishActionWorld.cs` | `#1003` (`9d440b7d`) | Защита от невалидной ссылки цели при рубке леса, не воспроизводящейся вне памяти оригинала. |
| `Skirmish.CreateRival` | `continuation.md` (Список долга адаптеров) | `Skirmish.cs` | `#117` (`b204b9bb`) | Создаёт искусственную копию поселения соперника только в проверочных режимах ИИ, не в кампании. |
| `Skirmish.Demolish` | `continuation.md` (Список долга адаптеров) | `SkirmishMain.cs`, `SkirmishReplay.cs` | `#898` (`80112b47`) | Команда «Разрушить» пишет состояние 5 напрямую в запись здания вместо обработчика панели 25D. |
| `Skirmish.EnemyConstruct` | `continuation.md` (Список долга адаптеров) | `SkirmishHorde.cs` | `#144` (`832e3ea8`) | Внутренний конструктор зданий ИИ, оставшийся рядом со строительством через WRK-скрипты. |
| `Skirmish.EnemyFields` | `continuation.md` (Список долга адаптеров) | `Skirmish.InTable`, `Skirmish.TickProduction` | `#835` (`3e86723a`) | Отсеивает из очереди ИИ шаблоны без правил схватки до оплаты заказа. |
| `Skirmish.EnemyPlacement` | `continuation.md` (Список долга адаптеров) | `SkirmishRival.cs` | `#671` (`cbdc985b`) | Старая проверка площадки для ИИ, частично заменённая перенесённым OriginalBuilder. |
| `Skirmish.ExecuteAiCommands` | `continuation.md` (Список долга адаптеров) | `Skirmish.TurnOf` | `#862` (`e42d3a5a`) | Служебная прослойка команд ИИ после переноса постройки 58h и найма 60h в скрипты зданий. |
| `Skirmish.FrameTail` | `scripts/SkirmishEconomy.cs` | `SkirmishBuildingScripts.cs`, `SkirmishOldRecords.cs` | `#1016` (`2f898b4c`) | В стартовом цикле загрузки карты пропускает сам хвост кадров и возвращает лишь ожидаемый ZF. |
| `Skirmish.InitializeScenery` | `scripts/SkirmishScenery.cs` | `Skirmish.cs` | `#172` (`bd44d300`) | Дополняет запись дракона до 0x50 нулями вместо чтения соседней записи в пуле оригинала. |
| `Skirmish.LeaderExit` | `scripts/SkirmishBorder.cs` | `Skirmish.cs`, `SkirmishRevisit.cs` | `#1009` (`ed85f1c1`) | Завершает текущее обновление мира до выхода героя с карты (в оригинале уход прерывает цикл сразу). |
| `Skirmish.NearbyExitCell` | `continuation.md` (Список долга адаптеров) | `Skirmish.ReleaseRecruit` | `#882` (`fa6d6989`) | Подбирает соседнюю свободную клетку у выхода производителя игрока при включённом FlowAdapters. |
| `Skirmish.OriginalBrainUpdate` | `scripts/SkirmishActionWorld.cs` | `Skirmish.cs`, `SkirmishRufin.cs` | `#1003` (`9d440b7d`) | Сбрасывает старый маршрут и зеркало Goal сразу при новом приказе под подсказкой пути порта. |
| `Skirmish.PlayerPurse` | `scripts/SkirmishMessages.cs` | `SkirmishAi.cs` | `#975` (`ed7047a1`) | Копирует казну и свободных людей игрока в запись участника и обратно вокруг шага скриптов. |
| `Skirmish.QueueMilitia` | `continuation.md` (Список долга адаптеров) | нет прямых вызовов в `scripts/` | `#833` (`c3e3c4e3`) | Устаревший заказ ополченца из замка через старую очередь производства (в оригинале его делает казарма). |
| `Skirmish.Return` | `scripts/SkirmishRevisit.cs` | `SkirmishActionWorld.cs`, `SkirmishMain.cs` | `#1020` (`82296a5b`) | Хранит покинутую карту как живой объект схватки и журнал в сохранении вместо образа (место, 0x11). |
| `Skirmish.ReviveBewitched` | `scripts/SkirmishCaptives.cs` | `Skirmish.cs` | `#972` (`05aa7458`) | Очищает клетки убитого «Заговорённого» до поиска места для его возрождения. |
| `Skirmish.SquadIdle` | `scripts/SkirmishPlayerSquads.cs` | `SkirmishMain.cs`, `SkirmishReplay.cs` | `#977` (`55513df6`) | Снимает отрядный приказ перед индивидуальными приказами порта (предметы, рабочие смешанного отряда). |
| `Skirmish.StartBuildingScripts` | `continuation.md` (Список долга адаптеров) | `Skirmish.cs` | `#892` (`c37beae0`) | Прогрев скриптов зданий при загрузке уровня вместо неопределённого числа кадров загрузки DOS. |
| `Skirmish.StartTribute` | `scripts/SkirmishMessages.cs` | `OriginalQuest.cs` | `#975` (`ed7047a1`) | Записывает результат начала дани напрямую вместо воспроизведения внутренней машины F0B6. |
| `Skirmish.StepAdapterBird` | `scripts/SkirmishBirds.cs` | `Skirmish.cs` | `#997` (`c9137969`) | Диагностический адаптер полёта птиц, работающий только при флаге BIRD_BRAIN=0. |
| `Skirmish.StepConstruction` | `scripts/SkirmishEconomy.cs` | `SkirmishBuildingScripts.cs` | `#996` (`f24e55e6`) | Строительный адаптер для объектов без WRK-скрипта стройки (у игрока — только «Яма-Ловушка»). |
| `Skirmish.Surrender` | `scripts/SkirmishMessages.cs` | `OriginalQuest.cs` | `#975` (`ed7047a1`) | Передаёт имущество при капитуляции над объектами схватки по правилам F154. |
| `Skirmish.TickPlayerSquads` | `scripts/SkirmishPlayerSquads.cs` | `SkirmishAi.cs` | `#977` (`55513df6`) | Сбрасывает прошлую работу рабочего и доводит приказы для юнитов вне таблиц оригинала. |
| `Skirmish.TickProduction` | `continuation.md` (Список долга адаптеров) | `Skirmish.TickProductionOf` | `#996` (`f24e55e6`) | Обходит устаревшие очереди производства, не ведущиеся WRK-скриптами (например, старый заказ ополченца). |
| `Skirmish.TickProductionOf` | `scripts/SkirmishProduction.cs` | `SkirmishBuildingScripts.cs` | `#996` (`f24e55e6`) | Ведёт очередь отдельного производителя, чьё производство не переведено на скрипт. |
| `Skirmish.TypeTree` | `scripts/SkirmishBorder.cs` | `Skirmish.WriteTree`, `Skirmish.TakeTree` | `#978` (`98485086`) | Сохраняет дерево технологий покинутой карты в отдельной записи контейнера 0x7003. |
| `SkirmishActor.MirroredTarget` | `scripts/Skirmish.cs` | `SkirmishActionWorld.cs` | `#991` (`f85a77b5`) | Зеркало поля цели +1C для согласования приказов порта и мозга оригинала. |
| `SkirmishActor.ReplanTimer` | `continuation.md` (Список долга адаптеров) | `SkirmishAi.cs`, `SkirmishImprovedAi.cs` | `#1003` (`9d440b7d`) | Таймер повторного планирования рабочего в режиме улучшенного ИИ. |
| `SkirmishItemWorld.Create` | `scripts/SkirmishContainers.cs` | `OriginalItems.cs` | `#1020` (`82296a5b`) | Мир предметов создаёт через A758 только предметы на земле, а не произвольные объекты пула. |
| `SkirmishMain.Pick` | `scripts/SkirmishFog.cs` | `SkirmishMain.cs` | `#981` (`898e84fa`) | Определяет объект под курсором через сетку схватки, а не по графическим плоскостям оригинала. |
| `SkirmishMain.ProcessBody` | `scripts/SkirmishMain.cs` | `SkirmishMain._Process` | `#157` (`192c18c2`) | Снимает периодический снимок миссии после обновлений кадра, при этом [1CA9] стартует с 0 на новой карте. |
| `SkirmishMain.RecordMission` | `scripts/SkirmishCampaignMap.cs` | `SkirmishMain.cs` | `#980` (`a69d4936`) | Выполняет снимок состояния региона для магов и карты, но не пишет отдельный файл автосохранения оригинала. |
| `SkirmishMain.StartClock` | `scripts/SkirmishMain.cs` | `SkirmishMain.CheckBorderCrossing`, `SkirmishMain.Restart` | `#1011` (`801b55e0`) | Инициализирует таймер загрузки карты фиксированным отступом, не зависящим от скорости ПК. |
| `SkirmishMain.WindowOverMap` | `scripts/SkirmishCampaignMap.cs` | `SkirmishMain.cs` | `#980` (`a69d4936`) | Проверяет открытые модальные окна порта вместо ячейки L3[0] оригинала перед открытием карты по Tab. |
| `SkirmishRufinWorld` | `scripts/SkirmishRufin.cs` | `Skirmish._rufinWorld`, `Skirmish.MageSweep` (+2) | `#1017` (`970e23cf`) | Адаптер мира Руфина для открытия карты тумана войны и создания переключателя FS:45. |
| `SkirmishRules.RivalShiftX` | `continuation.md` (Список долга адаптеров) | `SkirmishRival.cs` | `#117` (`b204b9bb`) | Сдвиг по X для тестовой копии второго поселения ИИ в проверочных режимах. |
| `SkirmishWalkWorld.GiveBackEarlyRoute` | `scripts/SkirmishWalkWorld.cs` | `Skirmish.cs` | `#991` (`f85a77b5`) | Возвращает ранний маршрут порта при сбросе шага, пока не удалён планировщик Skirmish.Plan. |

## 3. Закрыто (символ удалён из `scripts/`)

Упомянуты как открытый долг в [continuation.md](continuation.md), но в коде `scripts/*.cs` уже отсутствуют — пометки можно убрать.

| Символ | Последний PR (удаление) | Что было долгом |
| --- | --- | --- |
| `TickBuildings` | `#996` (`f24e55e6`) | Старый цикл стройки зданий без WRK-скриптов — удалён при переходе на общий проход 42BB; пометку в continuation.md можно снять. |
| `TickSwitches` | `#997` (`c9137969`) | Отдельный шаг переключателей отшельников — удалён из scripts/; пометку в continuation.md можно снять. |
| `_showFog` | `#981` (`898e84fa`) | Старое поле флага тумана войны — заменено на SkirmishFog.ShowFog; пометку «туман не перенесён» в continuation.md можно снять. |

## Как обновлять реестр

1. При добавлении новой пометки `ADAPTER`/`DEBT` в `scripts/` добавить одну фразу для игрока в [`data/debt_player_notes.json`](../data/debt_player_notes.json) и обновить поле `updated`.
2. Пересобрать документ: `python3 tools/debt_register_audit.py --write`.
3. Для проверки символов без привязки к правкам текста `continuation.md`: `python3 tools/debt_register_audit.py --verify-symbols`.
