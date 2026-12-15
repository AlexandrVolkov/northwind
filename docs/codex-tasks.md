# Очередь задач для Codex

Ведёт Claude. Порядок — приоритет. Правила работы — [codex.md](codex.md), отчёты — [codex-log.md](codex-log.md).

Статусы: **открыта** → **в работе (Codex)** → **готово, ждёт проверки** → **принято в main** / **принято частично** / **отклонено** (решения пишет Claude).

## Заняты Claude (не трогать)

Сцены и код интерфейса: `scripts/OriginalInventoryWindow.cs`, `tools/make_inventory_window_oracle.py`, `scripts/OriginalHud.cs`, `scripts/OriginalInterface.cs`, `scripts/SkirmishMain.cs`, `scripts/OriginalMenus.cs`, `scripts/DisplaySettings.cs`, `scripts/GameSession.cs`, `scenes/`, `tests/MenuChecks.cs`, `tests/DisplayChecks.cs`, `tools/interface_source.py`, `scripts/OriginalCatapultRules.cs`, `tools/verify_catapult.py`, `scripts/OriginalFireRules.cs`, `tools/verify_fire.py`, `scripts/OriginalBurnRules.cs`, `tools/verify_burn.py`, `assets/imported/interface/`, `docs/interface.md`, `tests/SkirmishChecks.cs`, код ИИ (`scripts/OriginalAi*.cs`, `scripts/SkirmishAi.cs`, `scripts/SkirmishProduction.cs`, `tests/OriginalAi*Checks.cs`, `tools/verify_ai_*.py`, `docs/ai.md`), а также `project.godot`, `AGENTS.md`, `docs/continuation.md`. С 12–13.12 также: `scripts/OriginalVictoryText.cs`, `tools/verify_victory_text.py`, `tests/OriginalVictoryTextChecks.cs`, `tests/FadeSceneChecks.cs`, `scripts/CampaignMapWindow.cs`, `scripts/CampaignMapFlags.cs`, `scripts/CampaignState.cs`, `scripts/SkirmishCampaign.cs`, `docs/campaign-audio.md`, `docs/c33-screens.md`, `docs/participant-capacity.md`. С 14.12 также: `scripts/OriginalGroupPanel.cs`, `tests/OriginalGroupPanelChecks.cs`, `tools/verify_group_panel.py`, `scripts/OriginalLabDialog.cs`, `scripts/SkirmishLab.cs`, `tests/OriginalLabScreenChecks.cs`.

С 28–29.11 Claude ведёт замену адаптеров схватки перенесённым кодом и закрывает мелкие дыры в LE:1 до `12AE1`. Не трогать: `scripts/OriginalUnitActions.cs`, `tests/OriginalUnitActionChecks.cs`, `tools/verify_unit_actions.py`, `tests/fixtures/unit-actions.json`, `docs/unit-actions.md`, `docs/unit-motion.md`, `scripts/Skirmish*.cs`, `scripts/OriginalUnitMotion.cs`, `scripts/OriginalUnitWalk.cs`, `scripts/OriginalUnitMove.cs`, `tests/WalkOracleChecks.cs`, `tests/FightOracleChecks.cs`, `tests/OriginalUnit*Checks.cs`, `docs/assembly-progress.md`. В `data/reverse_engineering/annotations.json` дописывай свои записи **в конец с id вида `cx-…`**; конфликт при переносе в `main` решает Claude.

## Принятые работы (кратко)

Подробности — в [codex-log.md](codex-log.md) и истории Git.

- H1–H7 и C1–C5 (до 19.11) приняты в `main`. Исключение — запись 358 из C5: она исключена в журнале.
- C32–C37, C8, C9 и C27 (часть) приняты целиком 12.12 (PR 783, кончик `9e09c59`).
- C7, C11, C12, C28 и C38–C40 приняты 12–13.12. На 13.12 в `codex-work` нет коммитов вне `main`.
- 14.12 Claude подключил к схватке C55 (флаги), C56 (FS:19F) и места вызова FS:1D, FS:129, FS:51 (PR 855–862).
- 14.12 принято целиком (PR 845, слияние `a1428e2`): чтение GAME/DEMO/DEMO2.EPI с режимом `episode-files` (`363b894`) и инструмент `tools/verify_work_358.py` к C5 (`51cfc0c`).
- C41–C49, C6, дополнительная проверка C10, записи DEMO1 и инструменты C5 приняты в `main` 13–14.12 (PR 811, 814 и следующие; на 14.12 в `codex-work` нет коммитов вне `main`).
- C50–C53 приняты целиком 14.12 (PR 849, кончик `43c8625`): службы зданий `OriginalBuildingServices`, инвентарь `OriginalInventory`, следы `OriginalFootsteps` (подключены к отрисовке схватки 14.12), сверка записи слота `CompleteSaveChecks`.
- C54–C56 приняты целиком 14.12 (кончик `e53a988` + слияние с `main`): предметы на земле `OriginalGroundItems`, службы эффектов зданий `OriginalBuildingEffectServices`, места вызова FS:19F/FS:1D (`docs/object-scripts.md`). Подключение C54 к схватке ведёт Claude.
- Claude выполнил и снял: C13, C14, C15, C16–C26 (генератор), C29, C30 и C31.
- Claude подключил в схватку и кампанию результаты C33, C38, C39 и C40. Это экраны поражения и победы, проверка имени, 16 участников, итоги и затемнения.

## Задачи

Ниже только открытые задачи. Порядок — приоритет.

Состояние LE:1 на 13.12 (C41/C42 приняты):
- `ported` — 144 797 Б (98,58 %);
- `ported` + `partial` — 145 179 Б (98,84 %);
- осталось 1703 Б в 39 дырах;
- в 42 участках есть адаптеры (`partial`).

Правила прежние ([codex.md](codex.md)):
- сверка функция за функцией в Unicorn (`tools/verify_*.py`, фикстуры `tests/fixtures/`, повтор на C# в `tests/`);
- намеренные поломки (sabotage) обязательны;
- живую игру не запускать.

### C57. Окно рукописи 475B — готово, ждёт проверки
Применение рукописи (11EFF) передаёт +15 в окно 475B; в порте окна нет (применение пишется в журнал `Skirmish.ApplyItem`). Нужно:
1. Разобрать 475B и его обратные вызовы: виджеты (блоки LE:3, как `data/inventory_widgets.json`), текст (откуда берётся по +15), выход.
2. Перенести в отдельный файл `scripts/OriginalManuscriptWindow.cs` со сверкой в Unicorn по образцу `tools/make_inventory_window_oracle.py` (несколько проходов главного цикла, намеренные поломки).

`Skirmish*.cs`, `OriginalHud.cs`, `OriginalInventoryWindow.cs` не трогать: подключит Claude.

### C58. Туман 9F38 — готово, ждёт проверки
Туман в схватке рисуется своим флагом `_showFog`; 9F38 не перенесён. Нужно: разобрать 9F38 (что читает из [18DA] и плоскостей, что пишет), перенести в отдельный файл со сверкой в Unicorn на синтетических картах; описать в `docs/` порядок вызова в кадре (docs/continuation.md, «Порядок кадра»). Сцену не трогать.

### C59. Дыры LE:1 (229 Б в 9 участках) — готово, ждёт проверки
По объединению `ported` в `annotations.json` в LE:1 остались 9 дыр: `0x1CE..0x246` (120 Б), `0x14AB..0x14D0`, `0x1547..0x156C`, `0x3..0x10`, `0x2473..0x2480`, `0x658..0x65E` и однобайтовые `0x1CB`, `0x5A9`, `0x11BDF`. По каждой нужно:
- разобрать её (код, данные таблиц, выравнивание);
- код перенести в отдельный файл со сверкой в Unicorn;
- данные или выравнивание разметить как `ported`, указав доказательство (по образцу `docs/c42.md`).

Записи — `cx-…` в конце `annotations.json`.

### C60. ARMY__03.WRK: 580 Б неразобранных участков — готово, ждёт проверки
Дыры (по `annotations.json`): `0x61..0x79`, `0xC6..0xE4`, `0x6ED..0x71A`, `0xD19..0xD3D`, `0xDA7..0xDBF`, а также ряд одинаковых 18h-байтовых участков (`0x11FD`, `0x127F`, `0x1636`, `0x16B0`, `0x1A08`, `0x1A56`, `0x1CD8`, `0x1D5A`, `0x1ED3`, `0x1F21`, `0x2077`, `0x20F9`, `0x2433`, `0x2481`, `0x2676` и далее — полный список выдаёт расчёт дыр по `annotations.json`). Нужно:
1. Определить, что это: таблицы, заголовки, общий хвост или код.
2. Код перенести и сверить в Unicorn по образцу `tools/verify_mage_cloak.py`.
3. Данные разметить с доказательством.

### C61. ARMY__04.WRK `0xA0..0x19B` (251 Б) — готово, ждёт проверки
Единственный неразобранный участок ARMY__04 (вулкан). Нужно: разобрать (скрипт вулкана: состояния, службы FS), перенести в отдельный файл `scripts/OriginalVolcanoScript.cs` со сверкой в Unicorn и поломками; в схватку не подключать.

### C62. ARMY__01.WRK `0x77F..0x79A` и ARMY__02.WRK `0xD64..0xD7F` — готово, ждёт проверки
По 27 Б в обоих файлах (оба рядом со скриптом ворот: ARMY__01 `0x7A0`, ARMY__02 `0xD85`). Разобрать, перенести или разметить, сверить.

### C63. ARMY__02.WRK: частичные участки до `ported` — готово, ждёт проверки
Ограничения записей перечислены в `annotations.json`:
- `mine-event-dispatch` 524..542 (ветви AH);
- `mine-deposit-initialization` 5D6..61E (внешние вызовы и цикл);
- `farm-event-and-counter` 756..783 и `farm-counter-decrement` 79D..7BD;
- `worker-wrk-grant` 851..8E9 (остальные грузы);
- `worker-wrk-return` 9B2..9D2 (непустой груз, эффект, смерть);
- `ore-worker-dispatch` 9ED..A9B.

По каждой записи: дописать недостающие ветви в отдельном файле (`scripts/OriginalWrkWorker.cs` или подобном), сверить в Unicorn, обновить `limitations` и статус. `Skirmish*.cs` не трогать.

### C64. ARMY__00.WRK `strike-spark-effects` 6FE..762 — готово, ждёт проверки
Перенесено только создание (AH=0). Нужно: перенести обновление кадров (AH=1 и др.) в `scripts/OriginalEffect*.cs`-подобный отдельный файл, сверка в Unicorn.

### C65. Чтение рукописи: 11EFF AH=3 (E5E6, DEE4) — готово, ждёт проверки
`items-handler-manuscript` перенесён только для AH=2. Нужно: разобрать AH=3 и вызываемые E5E6/DEE4, перенести в отдельный файл, сверить в Unicorn. Связано с C57 (окно 475B); можно делать вместе.

### C66. D2D1, ветка CL ≠ 0 (повреждение чужих объектов) — готово, ждёт проверки
Сейчас `occupancy-conditional` и `fs-157-claim-crush-d2d1` покрывают только CL = 0. Нужно: перенести ветку CL ≠ 0 со сверкой в Unicorn. Прямоугольник задаёт 4409. Код — отдельный файл или новый метод в новом классе (не в `OriginalUnitActions.cs`).

### C67. A758: универсальный аллокатор пула — готово, ждёт проверки
Сейчас `castle-create-outer` перенесён только для новой пустой цепочки и 49-байтового замка. Нужно:
- перенести поиск дыр в цепочке (first-fit), размер по DAT[0] и ошибки выделения;
- сверить в Unicorn на синтетических цепочках с дырами и без них;
- добавить поломки.

Отдельный файл `scripts/OriginalPoolAllocator.cs`. Подключит Claude.

### C68. C4CD: общий обход периметра здания — готово, ждёт проверки
Сейчас `worker-waiting-lookup` перенесён только для фиксированного входа (DAT[53]/[54], C591). Нужно: перенести общий обход периметра, сверить в Unicorn на синтетических картах занятости.

### C69. D40C/D453: перепись участника целиком — готово, ждёт проверки
Сейчас `owner-population-growth` и `owner-population-recount` перенесены только для одного участника. Нужно: перенести обход всех участников и цепочек, сверить в Unicorn на синтетическом пуле с несколькими участниками.

### C70. 123D3 и 1243A: остальные грузы и слоты +CD — готово, ждёт проверки
- `worker-grant-timber`: другие грузы, непустой груз, WRK-получатели.
- `goods-credit-dispatch`: слоты +CD, а также звук и интерфейс локального игрока (5593/A4A9).

Перенести в отдельном файле, сверить в Unicorn.

### C71. Рабочие: 8585, 8F70, 90E9, 9210, 93AD, 945C — готово, ждёт проверки
У частичных участков рабочего (`forestry-work`, `worker-approach`, `worker-common-update`, `worker-animation-dispatch`, `worker-strike-init`, `worker-strike-effect-args`) не хватает ветвей, перечисленных в `limitations`. Нужно: дописать их в отдельном классе (не в `OriginalUnitActions.cs`), сверить в Unicorn, обновить записи `annotations.json` своими `cx-…`.

### C72. CD72..D101: CFAC для других AX — готово, ждёт проверки
`forestry-patch` сверен для AX = 201h, 101h и 300h. Нужно: найти все значения AX, с которыми CFAC вызывают в LE:1 и WRK, и сверить остальные.

### C73. Маршруты: 7FA7 и 809D целиком — готово, ждёт проверки
У `route-consumer-contact` и `route-contact-action` не хватает ветвей: поиск при исчерпании, бюджет, статусы AH, ожидание, разрушение контакта, повторный поиск, резервирование. Нужно: перенести их в отдельный файл `scripts/OriginalRouteContact.cs` со сверкой в Unicorn по образцу `original-route-search`. `OriginalUnitMove.cs` не трогать.

### C74. 42BB/42E7: обход цепочек по участникам — готово, ждёт проверки
Сейчас `timing-42bb` и `update-traversal` в схватке заменены адаптерами (юниты обходятся по владельцу). Нужно: перенести порядок обхода цепочек пула (здания и юниты) в отдельный файл со сверкой порядка в Unicorn на синтетическом пуле.

### C75. Косвенные переходы LE:1 (64 неразрешённых) — в работе (Codex)
По `docs/assembly-progress.md` в LE:1 64 неразрешённых косвенных перехода. Нужно: разрешить их (таблицы переходов, цели), занести в `docs/indirect-jumps.md` и в `annotations.json` (`cx-…`).

Делать по образцу уже разрешённых. Кода в `scripts/` не нужно.

### C76. Косвенные переходы WRK — в работе (Codex)
Неразрешённые косвенные переходы: ARMY__01 — 7, ARMY__02 — 6, ARMY__03 — 1, ARMY__05 — 2. Сделать то же, что в C75.

### C77. LE:3: разметка данных интерфейса
LE:3 — 61 833 Б, из них разобрано 747. Нужно размечать таблицы, которые уже читает порт: виджеты, строки, палитры, координаты кнопок. Для каждой записи указать доказательство (адрес чтения в LE:1) и экспорт, если порт его использует.

Малые PR: одна группа таблиц за раз. Кода интерфейса не трогать.

### C78. LE:2: назначение объекта
LE:2 — 15 872 Б, ничего не разобрано. Нужно: определить, что это (стек, BSS или данные), по ссылкам из LE:1, и разметить с доказательством.

### C79. Демо-режим DEMO1.DEM
Бывшая идея. Нужно:
1. Разобрать формат записи и найти, где LE:1 её проигрывает.
2. Сделать чтение в `scripts/OriginalDemoFile.cs` со сверкой по данным.
3. Описать формат в `docs/`.

Подключение к меню ведёт Claude.

### C80. Звуки событий: таблица FX и вызовы 5593/A4A9
Найти все места вызова звука в LE:1 (5593, A4A9 и другие) и составить таблицу «событие → банк и номер звука → условие». Описать в `docs/sound-events.md` с адресами. Где это чистая функция, перенести её в отдельный файл со сверкой.

### C5. Ширина крупных записей WORK.SPR — запись 358 открыта
Записи 227–230, 315–357 и 388–399 приняты. Запись 358 исключена: нужно найти вызов вывода и откуда берутся её ширина и высота.

### C10. Сохранения — ведёт Claude
Формат — `docs/save-format.md`. Сверка снимка 99h и записи слота целиком (C53) приняты. Код записи в порте не трогать.

## Идеи (брать, когда очередь пуста)

- Перенос оставшихся `partial`-участков LE:1 из `docs/assembly-progress.md`, не названных выше.
