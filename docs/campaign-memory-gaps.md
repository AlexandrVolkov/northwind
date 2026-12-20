# G27. Начальная память кампании: происхождение и порядок подключения 22 областей

Продолжение G16 ([campaign-initial-memory.md](campaign-initial-memory.md)). Инструмент: [`tools/campaign_memory_gaps_audit.py`](../tools/campaign_memory_gaps_audit.py), фикстура: [`tests/fixtures/campaign-memory-gaps.json`](../tests/fixtures/campaign-memory-gaps.json), тест: [`tests/test_campaign_memory_gaps.py`](../tests/test_campaign_memory_gaps.py).

## Главный вывод

- Из **22** несовпадающих (**15**) и частичных (**7**) областей G16 ровно **11** являются **статическими данными образа `NORWIND.EXE` (`LE:2`/`LE:3`)**: ни одна процедура `LE:1` их не заполняет — DOS/4GW загружает их в память до вызова `main` (`0x0078`).
- Остальные **11** областей имеют начальные нули/значения из образа `LE:2`/`LE:3` и/или заполняются штатными процедурами запуска (`26F8 → 285E → 307F → 3396 → 2D9E → 2480/2481 → 9E7D`).
- **Все 12 ключевых процедур цепочки запуска и заполнения (`0x10`, `26F8`, `285E`, `3AAB`, `3C08`, `18741`, `307F`, `3396`, `2DF8`, `14771`, `2480/2481`, `9E7D`) уже перенесены в C# (`status: ported`)!** Единственное, почему загрузчик кампании (`SeedFullScenario`) ещё работает на синтетике, — `SeedFullScenario` заполняет `LE:2`/`LE:3` паттернами `(i*37+11)`/`(i*13+seed*31)` вместо загрузки реального образа/таблиц и не вызывает `OriginalBlockG26F8.F26F8` → `OriginalBlockH285E.F285E`.

## Проверенная цепочка запуска оригинала (`NORWIND.EXE LE:1`)

| Вызов | Цель | Назначение | Пометка | Статус | Файл C# |
|---|---|---|---|---|---|
| `0x000C4` | `0x00010` | main 0x78 -> startup 0x10 | `cx-c42-10` | `ported` | `scripts/OriginalRuntimeEntries.cs` |
| `0x00024` | `0x026F8` | startup 0x10 -> alloc buffers 26F8 | `le1-block-g26f8-26f8` | `ported` | `scripts/OriginalBlockG26F8.cs`, `scripts/X86Runtime.cs` |
| `0x0002D` | `0x0285E` | startup 0x10 -> init FS 285E | `le1-block-h285e-285e` | `ported` | `scripts/OriginalBlockH285E.cs`, `scripts/X86Runtime.cs` |
| `0x0003F` | `0x03AAB` | startup 0x10 -> load work.spr/fx 3AAB | `le1-block-g3aab-3aab` | `ported` | `scripts/OriginalBlockG3AAB.cs`, `scripts/X86Runtime.cs` |
| `0x00048` | `0x03C08` | startup 0x10 -> audio init 3C08 | `le1-block-k37cc-3c08` | `ported` | `scripts/OriginalBlockK37CC.cs`, `scripts/X86Runtime.cs` |
| `0x00111` | `0x18741` | main 0x78 -> menu 18741 | `le1-block-pixel-18741` | `ported` | `scripts/OriginalBlockPixel.cs`, `scripts/X86Runtime.cs` |
| `0x0011A` | `0x0307F` | main 0x78 -> load episode/scenario 307F | `le1-block-load-307f` | `ported` | `scripts/OriginalBlockLoad.cs`, `scripts/X86Runtime.cs` |
| `0x030A9` | `0x03396` | 307F -> LoadEpisode 3396 | `cx-c101-episode-army-load` | `ported` | `scripts/OriginalScenarioLoad.cs`, `scripts/OriginalBlockLoad.cs`, `scripts/OriginalScenarioObjects.cs` |
| `0x030D0` | `0x02D9E` | 307F -> LoadScenario 2D9E | `cx-c101-full-map-load` | `partial` | `scripts/OriginalScenarioLoad.cs`, `scripts/OriginalScenarioObjects.cs`, `scripts/OriginalScenarioInitialize.cs` |
| `0x02DAA` | `0x02DF8` | 2D9E -> read SCN 2DF8 | `le1-block-g2df8-2df8` | `ported` | `scripts/OriginalBlockG2DF8.cs`, `scripts/X86Runtime.cs` |
| `0x02DBF` | `0x14771` | 2D9E -> ambient MAP_1.FX 14771 | `cx-c101-ambient-file` | `ported` | `scripts/OriginalScenarioAmbient.cs`, `scripts/OriginalBlockPixel.cs`, `scripts/OriginalBlockG14ADE.cs`, `scripts/OriginalBlockG15450.cs` |
| `0x02DF0` | `0x02480` | 2D9E -> clear world memory 2480/2481 | `cx-c42-2480` | `ported` | `scripts/OriginalEntryFragments.cs` |

## Все 22 области по порядку зависимостей (Tier 1 → Tier 4)

### Tier 1: Базовый образ LE:2/LE:3 (статические таблицы и нули) (15 областей)

| Адрес | G16 | Происхождение и источник | Процедура / путь вызова | Статус / C# | 1-е чтение |
|---|---|---|---|---|---|
| `LE:2 0x0168..0x02C7` (352 Б) | частично (основные имена заданы; формат `save\game_00 .sav` упрощён до `save`) | NORWIND.EXE LE:2 (шаблоны имён файлов); цифры номера карты/слота правятся в 2DF8 (0x0196) и 307F (0x02C2) | `0x02DF8` (DOS/4GW LE loader → LE:2; 0x0078 → 307F (3099) → 2D9E → 2DF8 (2E10)) | `ported` (le1-block-g2df8-2df8): `scripts/OriginalBlockG2DF8.cs`, `scripts/X86Runtime.cs` | `3396 / 2D9E` |
| `LE:2 0x272D..0x279B` (111 Б) | нет (необнулённое состояние поиска пути!) | NORWIND.EXE LE:2 (нули, кроме 0x2730=0xFF, 0x2735=0xFF); рабочие ячейки 273F..279B пишутся в 42BB/72FE | `0x04333` (DOS/4GW LE loader → LE:2; обновление на каждом такте: A10B → 42BB → 4333/72FE) | `ported` (update-traversal): `scripts/Skirmish.cs`, `scripts/OriginalObjectCycle.cs`, `scripts/OriginalCombatRules.cs` | `42BB` |
| `LE:2 0x287E..0x297D` (256 Б) | нет (синтетика; экспорт уже готов) | NORWIND.EXE LE:2 (экспорт data/original_ai.json → ArctangentHex, 256 Б) | `LE image (static)` (DOS/4GW LE loader → LE:2 (до 0x0078); читается 6996 (69D5/69F1)) | `static_data` (LE image): статические данные EXE | `42BB` |
| `LE:2 0x297E..0x2A7D` (256 Б) | нет (синтетика ломает все случайные броски `2D9E` и `42BB`!) | NORWIND.EXE LE:2 (256 Б, сверена в tests/fixtures/rng-sequence.json) | `LE image (static)` (DOS/4GW LE loader → LE:2 (до 0x0078); читается 9E41/9E55/9E69 уже внутри 2D9E → 2481 → 9E7D) | `static_data` (LE image): статические данные EXE | `2D9E` |
| `LE:2 0x2A7E..0x2ABF` (66 Б) | нет (синтетика; экспорт уже готов) | NORWIND.EXE LE:2 (экспорт data/original_ai.json → SineHex 64 Б + 2 Б 0x0000) | `LE image (static)` (DOS/4GW LE loader → LE:2 (до 0x0078); читается 10290/102A4 и 1DAF7/1DB0B) | `static_data` (LE image): статические данные EXE | `42BB` |
| `LE:3 0x018C..0x01D0` (69 Б) | нет (неверный mode `0x07` ≠ `0x64` и синтетика 60 Б) | NORWIND.EXE LE:3 (69 Б: size=60, cb=0xE65A, mode=0x64, 2 виджета 0x11150/0xEBD8) | `LE image (static)` (DOS/4GW LE loader → LE:3 (до 0x0078); копируется в 2D9E → 2DF0 → 2481 → DEE4(0x18C)) | `static_data` (LE image): статические данные EXE | `2D9E` |
| `LE:3 0x3D55..0x3E2C` (216 Б) | нет (синтетика; экспорт уже готов) | NORWIND.EXE LE:3 (экспорт data/original_ai.json → Formations) | `LE image (static)` (DOS/4GW LE loader → LE:3 (до 0x0078); читается 1EF26 (построения отрядов)) | `static_data` (LE image): статические данные EXE | `42BB (ИИ)` |
| `LE:3 0x4168..0x4169` (2 Б) | нет (при ненулевом `4169` процедура `A10B` выходит сразу) | NORWIND.EXE LE:3 (оба 0x00); 4168 меняется 19294/1C9ED (демо), 4169 меняется 11460 (пауза) | `0x11460` (DOS/4GW LE loader → LE:3 (0, 0); меню/пауза: 0x0078 → 18741 → 19294 / 11460) | `ported` (le1-block-rest-11460): `scripts/OriginalBlockRest.cs`, `scripts/X86Runtime.cs` | `A10B` |
| `LE:3 0x6BC6..0x6BCE` (9 Б) | частично (регистр букв; DOS-хост нормализует) | NORWIND.EXE LE:3 (строка "MAP_1.FX\0"); читается 2D9E → 14771 (147D4) | `0x14771` (DOS/4GW LE loader → LE:3; 0x0078 → 307F → 2D9E → 14771) | `ported` (cx-c101-ambient-file): `scripts/OriginalScenarioAmbient.cs`, `scripts/OriginalBlockPixel.cs`, `scripts/OriginalBlockG14ADE.cs`, `scripts/OriginalBlockG15450.cs` | `2D9E` |
| `LE:3 0x908E` (1 Б) | нет (синтетика влияет на частоту тиков в `A10B`) | NORWIND.EXE LE:3 (константа 0xFD = шаг 2 тика в A10B); сброс в 11150 (0xFD), ползунок 1131E | `0x11150` (DOS/4GW LE loader → LE:3 (0xFD); в игре меняется горячими клавишами A10B (A134/A14D) и меню 11150/1131E) | `ported` (le1-menu-buttons-11150): `scripts/OriginalUnitActions.cs` | `A10B` |
| `LE:3 0x9099..0x90AB` (19 Б) | нет (синтетика попадает в заголовок `.sav`) | NORWIND.EXE LE:3 (19 байт 0xFF внутри буфера config.); ни одна процедура LE:1 туда не пишет | `LE image (static)` (DOS/4GW LE loader → LE:3 (19×0xFF); единственное чтение: FAB4 (0x0FAC1) при записи .sav) | `static_data` (LE image): статические данные EXE | `FAB4` |
| `LE:3 0xED43..0xF02D` (747 Б) | нет (синтетика; экспорт уже готов) | NORWIND.EXE LE:3 (экспорт data/original_ai.json → OriginalAiData.Table) | `LE image (static)` (DOS/4GW LE loader → LE:3 (до 0x0078); читается 2D9E (1E4F0 → 1E53A)) | `static_data` (LE image): статические данные EXE | `2D9E` |
| `LE:3 0xF02E..0xF069` (60 Б) | нет (синтетика; экспорт уже готов) | NORWIND.EXE LE:3 (экспорт data/original_ai.json → SquadMessagesHex) | `LE image (static)` (DOS/4GW LE loader → LE:3 (до 0x0078); читается ИИ отрядов (1F078/20800+)) | `static_data` (LE image): статические данные EXE | `42BB (ИИ)` |
| `LE:3 0xF0E6..0xF0EA` (5 Б) | нет (синтетика; экспорт уже готов) | NORWIND.EXE LE:3 (экспорт data/original_ai.json → ArmyClassesHex) | `LE image (static)` (DOS/4GW LE loader → LE:3 (до 0x0078); читается 22480+ (военный запрос 7)) | `static_data` (LE image): статические данные EXE | `42BB (ИИ)` |
| `LE:3 0xF0F8..0xF148` (81 Б) | нет (синтетика; экспорт уже готов) | NORWIND.EXE LE:3 (экспорт data/original_ai.json → Fortifications) | `LE image (static)` (DOS/4GW LE loader → LE:3 (до 0x0078); читается 22B53 (режим 7 списка +34F)) | `static_data` (LE image): статические данные EXE | `42BB (ИИ)` |

### Tier 2: Аллокация базовых буферов и инициализация FS (26F8 → 285E) (1 областей)

| Адрес | G16 | Происхождение и источник | Процедура / путь вызова | Статус / C# | 1-е чтение |
|---|---|---|---|---|---|
| `LE:2 0x064C, 0x0696, 0x069E` (12 Б) | частично (`0x69E` нужно задать для вызова `F285E`, см. G15) | DPMI 0501h внутри LE:1 26F8 (0x02736 → 696, 0x027AA → 69E, 0x027DA → 64C) | `0x026F8` (0x0078 (main) → 0x0010 (startup) → 0x026F8 (до 0x0285E)) | `ported` (le1-block-g26f8-26f8): `scripts/OriginalBlockG26F8.cs`, `scripts/X86Runtime.cs` | `285E / 3396 / 2D9E` |

### Tier 3: Загрузка эпизода и сценария (307F → 3396 → 2D9E → 2480/2481) (4 областей)

| Адрес | G16 | Происхождение и источник | Процедура / путь вызова | Статус / C# | 1-е чтение |
|---|---|---|---|---|---|
| `LE:2 0x097A..0x18C9` (3920 Б) | частично (неактивные слоты 8..15 остаются синтетикой) | NORWIND.EXE LE:2 (3920 нулей для неактивных слотов 8..15); активные слоты читаются 2D9E → 2DF8 из SCENA_XX.SCN | `0x02DF8` (DOS/4GW LE loader (нули) + 0x0078 → 307F → 2D9E → 2DF8) | `ported` (le1-block-g2df8-2df8): `scripts/OriginalBlockG2DF8.cs`, `scripts/X86Runtime.cs` | `2D9E` |
| `LE:2 0x19E8..0x19EC` (5 Б) | частично (`19E9/19EB/19EC` синтетика) | NORWIND.EXE LE:2 (нули); 19EB/19EC/19ED явно обнуляются 2481 (0x02559/255E/2563); 19E8..19EA тикают в 42BB | `0x02481` (0x0078 → 307F → 2D9E → 2DF0 → 2480 → 2481 (0x02559..2563)) | `ported` (le1-block-g2481-2481): `scripts/OriginalBlockG2481.cs`, `scripts/X86Runtime.cs` | `2D9E (9E7D) / 42BB` |
| `LE:2 0x1C97..0x1C9E` (8 Б) | нет (синтетика) | NORWIND.EXE LE:2 (8 нулей); заполняются 2481 → 9E7D (OriginalWindRules: 0x09F1C, 0x09F32) на базе ГПСЧ 9E41 | `0x09E7D` (0x0078 → 307F → 2D9E → 2DF0 → 2480 → 2481 → 9E7D (0x09F1C/9F32)) | `ported` (wind): `scripts/OriginalWindRules.cs` | `2D9E (9E7D) / FAB4` |
| `LE:3 0x3CDA..0x3CDD` (4 Б) | нет (синтетика) | NORWIND.EXE LE:3 (0x00000000); явно обнуляется 2481 (0x02572), восстанавливается FC63 (0x0FCFC), обновляется F629 (0x0F77B) | `0x02481` (0x0078 → 307F → 2D9E → 2DF0 → 2480 → 2481 (0x02572)) | `ported` (le1-block-g2481-2481): `scripts/OriginalBlockG2481.cs`, `scripts/X86Runtime.cs` | `FAB4 / F668` |

### Tier 4: Опциональные флаги хоста (аудио и отладочный вывод памяти) (2 областей)

| Адрес | G16 | Происхождение и источник | Процедура / путь вызова | Статус / C# | 1-е чтение |
|---|---|---|---|---|---|
| `LE:2 0x1CAD..0x1CB0` (4 Б) | частично (намеренное отключение `36A2` в порте) | NORWIND.EXE LE:2 (0xFFFFFFFF = таймер хода выкл.; -1 также включает вывод памяти 36A2 → DPMI 0500h); сбрасывается 18741 (0x1882A) и 1C1B0 (0x1C335) | `0x18741` (DOS/4GW LE loader (-1); 0x0078 → 18741 (0x1882A = 0) / 44C0 (0x451E = 0x12C) / FF3A (0xFF78)) | `ported` (le1-block-pixel-18741): `scripts/OriginalBlockPixel.cs`, `scripts/X86Runtime.cs` | `2D9E (36A2)` |
| `LE:3 0x908D` (1 Б) | частично (задаётся 0 без звуковой карты) | NORWIND.EXE LE:3 (0x01); переключается 0/1 при загрузке сохранения FF3A (0xFF43/0xFFFD) и 1509A/14771 | `0x0FF3A` (DOS/4GW LE loader (0x01; 0 в headless без звуковой карты); 307F → FC63 → FF3A) | `ported` (le1-block-save-fc63): `scripts/OriginalBlockSave.cs`, `scripts/X86Runtime.cs` | `2D9E (14771)` |

## Что сделать Claude

Подключать строго в порядке зависимостей (Tier 1 → Tier 4), чтобы дойти до первого кадра (`A10B → 42BB → 96CD`) на реальной памяти:

1. **Tier 1 — реальная статическая база `LE:2`/`LE:3` (в [`scripts/OriginalScenarioLoad.cs`](../scripts/OriginalScenarioLoad.cs) или новом хелпере `OriginalCampaignMemory.SeedReal`, и тест в [`tests/ScenarioFullLoadChecks.cs`](../tests/ScenarioFullLoadChecks.cs)):**
   - Убрать заполнение `(i*37+11)` и `(i*13+seed*31)` — инициализировать `LE:2` (`0..0x3E00`) и `LE:3` (`0x10000..0x1F189`) нулями.
   - Скопировать из уже готового `OriginalAiData` (`data/original_ai.json`): `Table()` → `LE:3 0xED43` (747 Б), `SquadMessagesHex` → `LE:3 0xF02E` (60 Б), `ArmyClassesHex` → `LE:3 0xF0E6` (5 Б), `Fortifications` → `LE:3 0xF0F8` (81 Б), `Formations` → `LE:3 0x3D55` (216 Б), `ArctangentHex` → `LE:2 0x287E` (256 Б), `SineHex` → `LE:2 0x2A7E` (64 Б).
   - Скопировать 256-байтовую таблицу ГПСЧ (`OriginalRandom` / `tests/fixtures/rng-sequence.json`) в `LE:2 0x297E`.
   - Записать подлинный 69-байтовый шаблон окна `LE:3 0x018C..0x01D0` (`size=60`, `cb=0xE65A`, `mode=0x64`, виджеты `0x11150`/`0xEBD8`), `LE:2 0x2730 = 0x2735 = 0xFF`, `LE:3 0x9099..0x90AB = 0xFF`, `LE:3 0x908E = 0xFD`, `LE:3 0x4168 = 0x4169 = 0`, `LE:3 0x6BC6 = "MAP_1.FX\0"` и полные шаблоны имён `LE:2 0x0168..0x02C7` (включая `game    .epi`, `save\game_00 .sav`).
2. **Tier 2 — реальная аллокация буферов и FS (перед `OriginalScenarioLoad.LoadEpisode`):**
   - Вызвать уже портированный [`OriginalBlockG26F8.F26F8`](../scripts/OriginalBlockG26F8.cs) (выделяет `[0x696]`, `[0x69E]`, `[0x64C]`, буферы экрана/палитры), затем [`OriginalBlockH285E.F285E`](../scripts/OriginalBlockH285E.cs) (инициализирует 107 служб `FS` по `[0x69E]`, контракт сверен в G8/G15).
3. **Tier 3 — загрузка эпизода и карты (`307F → 3396 → 2D9E → 2480/2481`):**
   - Выполнить [`OriginalScenarioLoad.LoadEpisode`](../scripts/OriginalScenarioLoad.cs) (`3396`) и `Load` (`2D9E`), которые через уже портированные `OriginalBlockG2DF8`, `OriginalScenarioAmbient` (`14771`), `OriginalBlockG2481.F2481` (`2481`) и `OriginalWindRules` (`9E7D`) сами заполняют `097A..18C9`, обнуляют `3CDA`/`19EB`/`19EC` и инициализируют ветер `1C97..1C9E` и виджеты `DEE4(0x18C)`.
4. **Tier 4 — флаги хоста (`908D`, `1CAD`):**
   - Задать `LE:3 0x908D = 0` (headless без звуковой карты) и `LE:2 0x1CAD = 0` (или `0xFFFFFFFF`, если DPMI `0500h` в `36A2` обслуживается хостом).
5. **Чем проверить:**
   - Python-аудит G27 + G16: `NORTHWIND_GAME="$NORTHWIND_GAME" python3 tools/campaign_memory_gaps_audit.py --game "$NORTHWIND_GAME" --check && NORTHWIND_GAME="$NORTHWIND_GAME" python3 -m unittest tests/test_campaign_memory_gaps.py tests/test_campaign_initial_memory.py`.
   - C#-проверка после подключения: `godot --headless --path . tests/TestRunner.tscn -- scenario-full-load` и новый сквозной прогон `26F8 → 285E → 3396 → 2D9E → A10B → 42BB` со сверкой SHA-256 против `tests/fixtures/campaign-initial-memory.json` (`145dd4323d69…`).
