# Очередь задач для Codex

Ведёт Claude. Порядок — приоритет. Правила работы — [codex.md](codex.md), отчёты — [codex-log.md](codex-log.md).

Статусы: **открыта** → **в работе (Codex)** → **готово, ждёт проверки** → **принято в main** / **принято частично** / **отклонено** (решения пишет Claude).

## Заняты Claude (не трогать)

Сцены и код интерфейса: `scripts/OriginalHud.cs`, `scripts/OriginalInterface.cs`, `scripts/SkirmishMain.cs`, `scripts/OriginalMenus.cs`, `scripts/DisplaySettings.cs`, `scripts/GameSession.cs`, `scenes/`, `tests/MenuChecks.cs`, `tests/DisplayChecks.cs`, `tools/interface_source.py`, `scripts/OriginalCatapultRules.cs`, `tools/verify_catapult.py`, `scripts/OriginalFireRules.cs`, `tools/verify_fire.py`, `scripts/OriginalBurnRules.cs`, `tools/verify_burn.py`, `assets/imported/interface/`, `docs/interface.md`, `tests/SkirmishChecks.cs`, код ИИ (`scripts/OriginalAi*.cs`, `scripts/SkirmishAi.cs`, `scripts/SkirmishProduction.cs`, `tests/OriginalAi*Checks.cs`, `tools/verify_ai_*.py`, `docs/ai.md`), а также `project.godot`, `AGENTS.md`, `docs/continuation.md`. С 12–13.12 также: `scripts/OriginalVictoryText.cs`, `tools/verify_victory_text.py`, `tests/OriginalVictoryTextChecks.cs`, `tests/FadeSceneChecks.cs`, `scripts/CampaignMapWindow.cs`, `scripts/CampaignMapFlags.cs`, `scripts/CampaignState.cs`, `scripts/SkirmishCampaign.cs`, `docs/campaign-audio.md`, `docs/c33-screens.md`, `docs/participant-capacity.md`. С 14.12 также: `scripts/OriginalGroupPanel.cs`, `tests/OriginalGroupPanelChecks.cs`, `tools/verify_group_panel.py`, `scripts/OriginalLabDialog.cs`, `scripts/SkirmishLab.cs`, `tests/OriginalLabScreenChecks.cs`.

С 28–29.11 Claude ведёт замену адаптеров схватки перенесённым кодом и закрывает мелкие дыры в LE:1 до `12AE1`. Не трогать: `scripts/OriginalUnitActions.cs`, `tests/OriginalUnitActionChecks.cs`, `tools/verify_unit_actions.py`, `tests/fixtures/unit-actions.json`, `docs/unit-actions.md`, `docs/unit-motion.md`, `scripts/Skirmish*.cs`, `scripts/OriginalUnitMotion.cs`, `scripts/OriginalUnitWalk.cs`, `scripts/OriginalUnitMove.cs`, `tests/WalkOracleChecks.cs`, `tests/FightOracleChecks.cs`, `tests/OriginalUnit*Checks.cs`, `docs/assembly-progress.md`. В `data/reverse_engineering/annotations.json` дописывай свои записи **в конец с id вида `cx-…`**; конфликт при переносе в `main` решает Claude.

## Принятые работы (кратко)

Подробности — в [codex-log.md](codex-log.md) и истории Git.

- H1–H7 и C1–C5 (до 19.11) приняты в `main`. Исключение — запись 358 из C5: она исключена в журнале.
- C32–C37, C8, C9 и C27 (часть) приняты целиком 12.12 (PR 783, кончик `9e09c59`).
- C7, C11, C12, C28 и C38–C40 приняты 12–13.12. На 13.12 в `codex-work` нет коммитов вне `main`.
- 14.12 принято целиком (PR 845, слияние `a1428e2`): чтение GAME/DEMO/DEMO2.EPI с режимом `episode-files` (`363b894`) и инструмент `tools/verify_work_358.py` к C5 (`51cfc0c`).
- C41–C49, C6, дополнительная проверка C10, записи DEMO1 и инструменты C5 приняты в `main` 13–14.12 (PR 811, 814 и следующие; на 14.12 в `codex-work` нет коммитов вне `main`).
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

### C50. Службы скриптов зданий: звук, перерисовка, эффекты — готово, ждёт проверки
В скриптах зданий схватки (`ScriptWorld` в `scripts/SkirmishBuildingScripts.cs`) службы FS:1D, FS:19, FS:19F, FS:197, FS:51 пусты (адаптер, docs/continuation.md «Службы скриптов зданий»). Нужно для каждой:
1. Найти обработчик по таблице FS (`tools/analyze_executable.fs_initializers`, LE:1 28A9..2CD7) и выяснить, что он делает (звук 1416B/EAD8, перерисовка, эффект A4A9 и т. п.).
2. Перенести в отдельный файл (например, `scripts/OriginalBuildingServices.cs`) со сверкой в Unicorn (`tools/verify_building_services.py`, фикстура, C#-повтор, диверсии).
3. Записать в `docs/object-scripts.md`, какие поля мира каждая служба читает и пишет.

`Skirmish*.cs` не трогать: подключит Claude.

### C51. Использование предметов — окно инвентаря и режим цели — готово, ждёт проверки
Предметы лежат в `data/original_items.json` (docs/campaign-items.md), взятие из кувшинов и сундуков перенесено, а использование — нет (docs/continuation.md, пункт 6). Нужно:
1. Найти в LE:1 окно инвентаря объекта (виджеты, обработчики 123B6/12462/12542 по таблице 4195 + 19h × код, docs/indirect-jumps.md) и режим выбора цели.
2. Перенести логику применения предмета (что меняется в объекте-цели и у владельца, 9A8E при передаче D1BA) в отдельный файл со сверкой в Unicorn.
3. Таблицы виджетов окна — данными (JSON) с проверкой по EXE.

`SkirmishContainers.cs`, `OriginalHud.cs` и `SkirmishMain.cs` не трогать: подключит Claude.

### C52. Следы шагов и пыль DAT[A2] — готово, ждёт проверки
В схватке следы шагов не рисуются: якорь кадра не сверен (docs/continuation.md, пункт 8). Нужно:
1. Найти код, который ставит след или пыль шага по полю шаблона DAT +A2, и как выбирается кадр, точка привязки и время жизни.
2. Перенести в отдельный файл со сверкой в Unicorn на сгенерированных объектах (направления, кадры движения, границы карты).
3. Описать в `docs/` формат и якорь кадра.

### C53. Запись сохранения целиком — готово, ждёт проверки
`tools/verify_slot_snapshot.py` сверяет снимок FEC6 → FAB4 → 10CA0 и останавливается после снимка (FAB9). Нужно продолжить:
1. Пройти остальную запись 11h и весь файл слота до закрытия (int 21h в памяти, как в C10).
2. Сравнить побайтово с файлом, который пишет порт (`OriginalBlockSave`, `OriginalSaveContainer`, `docs/save-format.md`), на тех же сгенерированных состояниях; расхождения записать в `docs/save-format.md`.

Код записи в порте не трогать: расхождения исправит Claude.

### C5. Ширина крупных записей WORK.SPR — запись 358 открыта
Записи 227–230, 315–357 и 388–399 приняты. Запись 358 исключена: нужно найти вызов вывода и откуда берутся её ширина и высота.

### C10. Сохранения — ведёт Claude
Формат — `docs/save-format.md`. Сверка снимка 99h принята; продолжение — C53. Код записи в порте не трогать.

## Идеи (брать, когда очередь пуста)

- Демо-режим `DEMO1.DEM`: формат записи и где его проигрывает LE:1.
