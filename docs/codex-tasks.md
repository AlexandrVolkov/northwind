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

### C57. Окно рукописи 475B
Применение рукописи (11EFF) передаёт +15 в окно 475B; в порте окна нет (применение пишется в журнал `Skirmish.ApplyItem`). Нужно:
1. Разобрать 475B и его обратные вызовы: виджеты (блоки LE:3, как `data/inventory_widgets.json`), текст (откуда берётся по +15), выход.
2. Перенести в отдельный файл `scripts/OriginalManuscriptWindow.cs` со сверкой в Unicorn по образцу `tools/make_inventory_window_oracle.py` (несколько проходов главного цикла, намеренные поломки).

`Skirmish*.cs`, `OriginalHud.cs`, `OriginalInventoryWindow.cs` не трогать: подключит Claude.

### C58. Туман 9F38
Туман в схватке рисуется своим флагом `_showFog`; 9F38 не перенесён. Нужно: разобрать 9F38 (что читает из [18DA] и плоскостей, что пишет), перенести в отдельный файл со сверкой в Unicorn на синтетических картах; описать в `docs/` порядок вызова в кадре (docs/continuation.md, «Порядок кадра»). Сцену не трогать.

### C5. Ширина крупных записей WORK.SPR — запись 358 открыта
Записи 227–230, 315–357 и 388–399 приняты. Запись 358 исключена: нужно найти вызов вывода и откуда берутся её ширина и высота.

### C10. Сохранения — ведёт Claude
Формат — `docs/save-format.md`. Сверка снимка 99h и записи слота целиком (C53) приняты. Код записи в порте не трогать.

## Идеи (брать, когда очередь пуста)

- Демо-режим `DEMO1.DEM`: формат записи и где его проигрывает LE:1.
