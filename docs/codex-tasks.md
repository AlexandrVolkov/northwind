# Очередь задач для Codex

Ведёт Claude. Порядок — приоритет. Правила работы — [codex.md](codex.md), отчёты — [codex-log.md](codex-log.md).

Статусы: **открыта** → **в работе (Codex)** → **готово, ждёт проверки** → **принято в main** / **принято частично** / **отклонено** (решения пишет Claude).

## Заняты Claude (не трогать)

Сцены и код интерфейса: `scripts/OriginalHud.cs`, `scripts/OriginalInterface.cs`, `scripts/SkirmishMain.cs`, `scripts/OriginalMenus.cs`, `scripts/DisplaySettings.cs`, `scripts/GameSession.cs`, `scenes/`, `tests/MenuChecks.cs`, `tests/DisplayChecks.cs`, `tools/interface_source.py`, `scripts/OriginalCatapultRules.cs`, `tools/verify_catapult.py`, `scripts/OriginalFireRules.cs`, `tools/verify_fire.py`, `scripts/OriginalBurnRules.cs`, `tools/verify_burn.py`, `assets/imported/interface/`, `docs/interface.md`, `tests/SkirmishChecks.cs`, код ИИ (`scripts/OriginalAi*.cs`, `scripts/SkirmishAi.cs`, `scripts/SkirmishProduction.cs`, `tests/OriginalAi*Checks.cs`, `tools/verify_ai_*.py`, `docs/ai.md`), а также `project.godot`, `AGENTS.md`, `docs/continuation.md`. С 12–13.12 также: `scripts/OriginalVictoryText.cs`, `tools/verify_victory_text.py`, `tests/OriginalVictoryTextChecks.cs`, `tests/FadeSceneChecks.cs`, `scripts/CampaignMapWindow.cs`, `scripts/CampaignMapFlags.cs`, `scripts/CampaignState.cs`, `scripts/SkirmishCampaign.cs`, `docs/campaign-audio.md`, `docs/c33-screens.md`, `docs/participant-capacity.md`.

С 28–29.11 Claude ведёт замену адаптеров схватки перенесённым кодом и закрывает мелкие дыры в LE:1 до `12AE1`. Не трогать: `scripts/OriginalUnitActions.cs`, `tests/OriginalUnitActionChecks.cs`, `tools/verify_unit_actions.py`, `tests/fixtures/unit-actions.json`, `docs/unit-actions.md`, `docs/unit-motion.md`, `scripts/Skirmish*.cs`, `scripts/OriginalUnitMotion.cs`, `scripts/OriginalUnitWalk.cs`, `scripts/OriginalUnitMove.cs`, `tests/WalkOracleChecks.cs`, `tests/FightOracleChecks.cs`, `tests/OriginalUnit*Checks.cs`, `docs/assembly-progress.md`. В `data/reverse_engineering/annotations.json` дописывай свои записи **в конец с id вида `cx-…`**; конфликт при переносе в `main` решает Claude.

## Принятые работы (кратко)

Подробности — в [codex-log.md](codex-log.md) и истории Git.

- H1–H7 и C1–C5 (до 19.11) приняты в `main`. Исключение — запись 358 из C5: она исключена в журнале.
- C32–C37, C8, C9 и C27 (часть) приняты целиком 12.12 (PR 783, кончик `9e09c59`).
- C7, C11, C12, C28 и C38–C40 приняты 12–13.12. На 13.12 в `codex-work` нет коммитов вне `main`.
- Claude выполнил и снял: C13, C14, C15, C16–C26 (генератор), C29, C30 и C31.
- Claude подключил в схватку и кампанию результаты C33, C38, C39 и C40. Это экраны поражения и победы, проверка имени, 16 участников, итоги и затемнения.

## Задачи

Ниже только открытые задачи. Порядок — приоритет.

Состояние LE:1 на 13.12:
- `ported` — 144 797 Б (98,58 %);
- `ported` + `partial` — 145 179 Б (98,84 %);
- осталось 1703 Б в 39 дырах;
- в 42 участках есть адаптеры (`partial`).

Правила прежние ([codex.md](codex.md)):
- сверка функция за функцией в Unicorn (`tools/verify_*.py`, фикстуры `tests/fixtures/`, повтор на C# в `tests/`);
- намеренные поломки (sabotage) обязательны;
- живую игру не запускать.

### C41. Перевести участки `partial` в `ported` — готово, ждёт проверки
Список — регионы `status: partial` модуля `LE:1` в `data/reverse_engineering/annotations.json`. Первыми идут службы рисования и разбора, которые не трогают файлы Claude:
- `0D1E..1167` — общий форматтер printf (символ, строка, десятичные);
- `05AA..05F5` — выбор обратных вызовов инициализации;
- `169BF..16A8E` — подготовка Smacker;
- `176BE..177C3` — запись в четыре плоскости и счётчики строк;
- `E559..E571` — цикл обратных вызовов панели;
- `18EC5..18ED4` — цикл обратных вызовов меню;
- `3593..35C2` и `433A..434C` — заголовок DAT и вызовы WRK.

Для каждого участка сделайте следующее:
1. Найдите, что именно в нём заменено адаптером (заметка региона и код порта).
2. Перенесите недостающую часть.
3. Сверьте в Unicorn.
4. Поменяйте статус на `ported`.

Участки движения, рабочих и экономики (`73F5..`, `7FA7..`, `8227..`, `8F70..`, `A758..`, `C4CD..`, `D2D1..`, `D40C..D5B1`) пока не трогать: это `Skirmish*.cs` Claude. По ним достаточно написать в `docs/` план, чего не хватает.

### C42. Последние 1703 Б LE:1 без переноса — в работе (Codex)
Самые крупные дыры (начало..конец, байт):
- `194B2..195C4` 274;
- `1C3F6..1C4B5` 191;
- `40EE..418A` 156;
- `01CE..0246` 120;
- `1D6E3..1D74D` 106;
- `7B20..7B79` 89;
- `14223..14279` 86;
- `AFDB..B030` 85;
- `1E048..1E098` 80;
- `0000..0050` 80;
- `41C6..420D` 71;
- `13849..13886` 61.

Остальные дыры меньше 40 Б. Для каждой дыры:
1. Определите, что это: код, данные или выравнивание. Выравнивание и данные помечаются как `verified` с доказательством.
2. Код перенесите генератором `tools/xlate_x86.py` или вручную со сверкой.

Цель — 100 % покрытия LE:1.

### C43. Отчёт `assembly_database.py report` — открыта
`python3 tools/assembly_database.py report` падает с ошибкой «Annotation ledger changed; regenerate coverage before publishing progress»: хэш `annotations.json` в сводке устарел.

Нужно:
1. Сделать команду (`build` или `sync`), которая пересчитывает `docs/assembly-coverage.json` по текущему реестру.
2. Добавить тест на Python, проверяющий, что отчёт строится из чистой копии.
3. Описать порядок в `docs/` и обновить сводку.

Это служебная задача, логику игры она не меняет.

### C44. Службы экрана победы 1CCA6 и 18E05 — открыта
В `docs/campaign-audio.md` они указаны как «не перенесено». Нужно:
1. Выяснить, что делают 1CCA6 (вызывается из 1CE9A перед прокруткой) и 18E05.
2. Перенести их в отдельный файл (например, `scripts/OriginalVictoryServices.cs`) со сверкой в Unicorn.
3. Отдельно описать чтение 19h + 200h байт записи 99h в DS:1CC5: какие поля и откуда.

`OriginalMenus.cs` и `SkirmishMain.cs` не трогать: подключит Claude.

### C45. Какая кнопка мыши ставит `[193A]` — открыта
Экран поражения ждёт клавишу `[1C35]` или щелчок `[193A]`. Порт принимает любую кнопку. Нужно:
1. Найти обработчик мыши (114E8 и его вызывающие), который пишет `[193A]`.
2. Выяснить, какие кнопки и в каком порядке состояний его ставят и сбрасывают.
3. Записать доказательства в `docs/campaign-audio.md` (раздел про поражение можно дополнить) и, если надо, перенести функцию со сверкой.

### C46. Состояние кампании 4 и экраны между картами — открыта
`[1EC6]` = 4 пока не разобрано. Нужно найти в 18780/19C6E и соседях:
- какой экран, палитру и звук показывает состояние 4;
- куда оно ведёт.

Так же разобрать состояние 5 и FF. Результат: таблица «состояние → функции → экран → палитра → звук → следующее состояние» в `docs/campaign-loop.md`, переносы со сверкой.

### C47. Экран игроков с тремя полями (C33) — данные — открыта
Таблицы виджетов `B1C4`/`B3C9` и тексты `DC69`/`DC81` экрана выбора игроков нужно сделать читаемыми данными:
- JSON через `tools/interface_source.py` (или отдельный конвертер) с проверкой по EXE;
- Unicorn-фикстура функции, которая их обходит.

Подключение к меню делает Claude.

### C48. Метки предводителей армий 3..7 на карте похода — открыта
HISTORY.SPR с кадра 35 и далее. Нужно:
1. Найти, как 1A60A/1A553 выбирают кадр метки для армий 3..7.
2. Определить, что делается с кадрами, которых нет.
3. Импортировать нужные кадры в `assets/imported/` (только для карты 1 и кампании, без ISO в Git) и сверить выбор кадра в Unicorn.

### C49. Ресурсы остальных карт кампании — открыта
Пользователь разрешил импорт остальных карт малыми срезами (решение 2.12). Нужно:
1. Подготовить в `tools/` один шаг импорта следующей карты (SCN, тайлы, палитра, спрайты армий) — так, чтобы набор карты 1 в `assets/imported` не менялся.
2. Описать в `docs/campaign-map.md`, какие файлы нужны каждой карте.

Начать с карты 2.

### C5. Ширина крупных записей WORK.SPR — запись 358 открыта
Записи 227–230, 315–357 и 388–399 приняты. Запись 358 исключена: нужно найти вызов вывода и откуда берутся её ширина и высота.

### C6. Туман войны — отрисовка — открыта
Открытие тумана 813E перенесено (docs/fog-of-war.md). Остаётся отрисовка на поле и миникарте. Это читатели `[18DA]` в LE:1: `5B1E`, `67EA`, `A24E`, `AFBD`, `FBAC`, `FE02`, `121D1`. Нужно перенести их со сверкой в Unicorn. `OriginalHud.cs` не трогать: результат — функция в отдельном файле и фикстура.

### C10. Сохранения — ведёт Claude
Формат — `docs/save-format.md`. Codex может проверить побайтово формат записи 99h и слотов на сгенерированных состояниях (Unicorn, 10CA0/FEC6) и добавить фикстуры. Код записи в порте не трогать.

## Идеи (брать, когда очередь пуста)

- Список названий эпизодов и сценариев (`SCENA_xx.SCN`, `GAME.EPI`, `DEMO*.EPI`, `DEMO1.DEM`). Проверить, все ли варианты читает `CampaignEpisode`.
- Демо-режим `DEMO1.DEM`: формат записи и где его проигрывает LE:1.
