# G9. Все писатели смещения `+28..+2B` (курсор маршрута и объединение полей)

Отчёт сгенерирован автоматически инструментом [record28_writers.py](../tools/record28_writers.py) по распечаткам дизассемблера `NORWIND.LE1.asm` и `ARMY__00..05.WRK.asm` из ветки `game-files` и реестру [annotations.json](../data/reverse_engineering/annotations.json).

## 1. Сводка сканирования

- Всего найдено инструкций записи по `[reg + 0x28..0x2B]` (без локальных переменных `[esp+…]`/`[ebp+…]`) и групповых записей OBE (`rep stosb`/`rep movsb`): **71**.
  - `LE:1`: **54** записей (52 прямых + 2 групповых `A81E`/`D28D`).
  - `ARMY__00..02, 04, 05.WRK`: **0** записей.
  - `ARMY__03.WRK`: **17** записей (только неподвижные декорации, яма и битовые маски рукописей у отшельников).
- Классификация по структуре базового указателя:
  - **Мобильные юниты / жизненный цикл OBE:** **11** записей.
  - **Здания / неподвижные декорации / рукописи OBE (не используют пул маршрутов):** **25** записей.
  - **Другие структуры (НЕ OBE — таблица участников `097A`, заголовок сохранения `1F45`, виджеты `LE:3`, блоки ИИ):** **35** записей.

## 2. Разбор шести ранее неразобранных кандидатов `LE:1`

Ни один из шести кандидатов, указанных в [continuation.md](continuation.md) (`A914`, `A948`, `CCF9`, `26C3`, `FB13`, `18CDD`), **не пишет в `+28` мобильного юнита**:

- **`A914` (`A90F`), `A93C` и `A948` (`A934`):** байтовый счётчик интервала производства в **здании-производителе** (казарма, завод, церковь).
- **`CCF9` (`CCCB`, `FS:81`):** байтовый индекс выбранного исследования из `[1F45 + idx*16 + 1]` в **лаборатории** (здание).
- **`26C3` (`2646`):** `esi = 0x97A + p*0xF5` — **таблица участников**, поле `+28` = счётчик населения `[1F35]` (как и `D479`/`D4BE` в `D453`), не OBE.
- **`FB13` (`FAB4`):** `edx = 0x1F45` — **буфер заголовка сохранения**, поле `+28` = координата камеры Y `[1912]`, не OBE.
- **`18CDD` (`18C7F`):** `edi = 0xAE1E` — **запись виджета/экрана кампании** в `LE:3` (как и вся серия `18EE6..1CBDB`), не OBE.

## 3. Писатели `+28..+2B` в мобильных юнитах и при создании/передаче OBE

| Модуль | Адрес | Инструкция | Функция | Вызывающие (`LE:1`) | Что пишется | Вызов `8120` до записи | Перевод (`annotations.json`) |
|---|---|---|---|---|---|---|---|
| `LE:1` | `0x70EF` | `mov dword ptr [esi + 0x28], 0xffffffff` | `70B0` | `939D (9354)` | 0xFFFFFFFF (состояние +24&7 == 0) | нет (прямая перезапись на входе в шаг) | `scripts/OriginalUnitWalk.cs` (ported) |
| `LE:1` | `0x8071` | `mov dword ptr [esi + 0x28], eax` | `802C (из 7FA7)` | — | (offset_in_6B6) * 2 (ниббл-курсор блока владельца) | да (7FA7 вызывает 8120 на 7FCC/7FF0 до пересборки 802C) | `scripts/OriginalRoutePool.cs` (ported) |
| `LE:1` | `0x811A` | `inc dword ptr [esi + 0x28]` | `809D (хвост 7FA7)` | `7FFC (7FA7)`, `805A (802C)` | inc dword [esi+28] (следующий ниббл) | нет (продвижение активного блока) | `scripts/Skirmish.cs, scripts/OriginalRouteContact.cs` (ported) |
| `LE:1` | `0x8136` | `mov dword ptr [esi + 0x28], 0xffffffff` | `8120` | `72D3 (71F5)`, `7FCC (7FA7)`, `7FF0 (7FA7)`, `80A5 (809D)`, `8B2D (8B0F)`, `8CB1 (8CA1)`, `9B07 (9A8E)`, `12BE8 (12BD8)` | 0xFFFFFFFF после записи 0xFF в заголовок блока пула | да (это сама 8120) | `scripts/OriginalRoutePool.cs` (ported) |
| `LE:1` | `0x93C6` | `mov word ptr [esi + 0x28], ax` | `93AD` | `92A3 (9210)` | word(cell_x * 32 + 16) в +28 | НЕТ (перетирает +28 без освобождения блока) | `scripts/OriginalWorkerAnimation.cs` (partial) |
| `LE:1` | `0x93D5` | `mov word ptr [esi + 0x2a], ax` | `93AD` | `92A3 (9210)` | word(cell_y * 32 + 16) в +2A | НЕТ (перетирает +2A без освобождения блока) | `scripts/OriginalWorkerAnimation.cs` (partial) |
| `LE:1` | `0x93F3` | `mov word ptr [esi + 0x28], ax` | `93DF (из 93AD)` | `93B9 (93AD)` | word([target+4]) в +28 (в порте = 0 при null!) | НЕТ (перетирает +28 без освобождения блока) | `scripts/OriginalCombatRules.cs, scripts/OriginalWorkerAnimation.cs, scripts/Skirmish.cs` (ported) |
| `LE:1` | `0x93FA` | `mov word ptr [esi + 0x2a], ax` | `93DF (из 93AD)` | `93B9 (93AD)` | word([target+8]) в +2A (в порте = 0 при null!) | НЕТ (перетирает +2A без освобождения блока) | `scripts/OriginalCombatRules.cs, scripts/OriginalWorkerAnimation.cs, scripts/Skirmish.cs` (ported) |
| `LE:1` | `0xA81E` | `rep stosb byte ptr es:[edi], al` | `A758 (FS:45)` | `895B (8917)`, `A9C7 (A9A4)`, `B163 (B083)`, `C24E (C0F6)`, `107EF (103EC)`, `109A2 (103EC)`, `11761 (116BA)`, `119BE (1192B)`, `… (+6)` | 0x00 во всю запись DAT[0] (+28 = 0x00000000!) | нет (свежая запись, 8120 не должна вызываться до 70B0) | `scripts/OriginalBuildingLifecycle.cs, scripts/OriginalPoolAllocator.cs, scripts/OriginalObjectAllocator.cs` (ported) |
| `LE:1` | `0xD28D` | `rep movsb byte ptr es:[edi], byte ptr [esi]` | `D1BA (FS:193)` | `89EA (8917)`, `B384 (B319)`, `CC19 (CB77)`, `F234 (F154)`, `1186B (117C5)`, `11CB6 (11C1A)` | копия всей записи старого владельца новому | частично: D1C9→9A8E→8120 ТОЛЬКО если (+2D&0xF)==2 и !(DAT[40]&148008h) | `scripts/OriginalObjectAllocator.cs` (ported) |
| `LE:1` | `0x12958` | `mov dword ptr [esi + 0x28], 0xffffffff` | `12930` | `94A9 (945C)` | 0xFFFFFFFF (состояние +24&7 != 1) | нет (прямая перезапись на входе в шаг) | `scripts/OriginalUnitMove.cs` (ported) |

## 4. Пути, пишущие в `+28` OBE НЕ курсор, и поведение `70B0` / `7FA7` / `8120`

### 4.1. Все не-курсорные записи в `+28..+2B` записей OBE

1. **Взмах `93AD` (`93C6`/`93D5`) и `93DF` (`93F3`/`93FA`) — единственный путь, пишущий не-курсор в `+28..+2B` мобильного юнита:**
   - При `+22 != FFh` (`93AD`): пишет пиксельные координаты клетки цели `word [esi+28] = cell_x*32 + 16`, `word [esi+2A] = cell_y*32 + 16`.
   - При `+22 == FFh` (`93DF`): берёт объект-цель из `[esi+1C] + [6AA]` и пишет `word [esi+28] = [edi+4]`, `word [esi+2A] = [edi+8]`.
   - **Критично:** ни `93AD`, ни `93DF` не вызывают `8120` перед перезаписью `+28..+2B` (потом координаты читает удар `945C` по `9478`/`947C`).
2. **Создание объекта `A758` (`0xA81E: rep stosb`, `al=0`):** обнуляет всю запись, оставляя **`+28 = 0x00000000`**, а НЕ `0xFFFFFFFF`.
3. **Передача владельцу `D1BA` (`0xD28D: rep movsb`):** для мобильных юнитов вызывает `9A8E` (`D1C9`), но `9A8E` вызывает `8120` (`9B07`) **только при `(+2D & 0xF) == 2`** (ходьба). Если юнит был в другом подсостоянии `+2D`, `+28` копируется новому владельцу без изменений.
4. **Здания и декорации (не ходят и не вызывают `70B0`/`7FA7`/`8120`):** `500D` (`+29`/`+2B` область), `22F76` (`+29`/`+2B` точка постройки ИИ), `A90F`/`A934` (`+28` тик найма), `CCCB` (`+28` ID исследования), `ARMY__03.WRK` (`2B9`/`3F8`/`522`/`7F0` счётчики кадров, `8EC`/`DBF`/`1297` `bts` маски посетителей).

### 4.2. Как `70B0` / `7FA7` / `8120` читают `+28` после не-курсорной записи

- **Нормальный путь оригинала (инвариант `+24 & 7 == 0`):** при завершении взмаха (`9446 → 9275`) или переключении режима `9289` обнуляет `byte [esi+0x24] = 0`. Когда юнит снова входит в шаг ходьбы `70B0`, проверка `70C7..70DE` (`+24 & 7`) видит `0` и попадает на **`70EF: mov dword ptr [esi+28], 0xFFFFFFFF`** (БЕЗ вызова `8120`!), затем `70F6` увеличивает `+24` до `1`, и только потом `7106` вызывает `7FA7`. Благодаря этому ни нулевой `+28` из `A758`, ни пиксельные координаты из `93AD`/`93DF` в оригинале не попадают в `7FA7` и `8120`.
- **Аварийный путь при нарушении инварианта (`+28 != 0xFFFFFFFF` попадает в `7FA7` или `8120`):**
  - **`7FA7` (`7FA7..7FBF`):** проверяет только `cmp ebx, -1`. Любое другое значение (включая `0x00000000` или `(Y << 16) | X`) интерпретируется как ниббл-курсор: `addr = [6B6] + (ebx >> 1)`. Для `ebx = 0` читается байт `0` пула маршрутов (блок 0 участника 0), для пиксельных координат — случайный адрес за пределами области владельца.
  - **`8120` (`8120..8136`):** проверяет только `cmp eax, -1` и **не проверяет владельца `+3`**! Записывает `0xFF` в `[6B6] + ((eax >> 1) & ~0x3F)`. **При `eax = 0` `8120` безусловно освобождает блок 0 участника 0 (`Pool[0] = 0xFF`)!**

### 4.3. Гипотеза причины падения ополченца игрока `295` (`+28 = 1, Count = 3`) в `SkirmishRoute.Peek`

Сопоставление оригинала с чтением C#-порта ([OriginalUnitMotion.cs](../scripts/OriginalUnitMotion.cs), [SkirmishRoute.cs](../scripts/SkirmishRoute.cs), [SkirmishWalkWorld.cs](../scripts/SkirmishWalkWorld.cs)) даёт прямой механизм, объясняющий **обе** трассы из [continuation.md](continuation.md) (сначала рабочего орды `+3=4`, затем запись владельца `0` после `#926`):

1. **Источник нулей в `+28` при живом зеркале маршрута — [OriginalUnitMotion.cs](../scripts/OriginalUnitMotion.cs) строки 118–119 (`StartSwing` = `93DF`):**
   - Когда цель `+1C` уже исчезла из `Actors`, `world.Resolve(reference)` возвращает `null`, и строка 118 подставляет `new byte[0x40]` (с `X = 0, Y = 0`).
   - Строка 119 записывает `word 0` в `+28` и `word 0` в `+2A`, т.е. **`dword +28 = 0x00000000`** — **не очищая и не забывая зеркало `actor.Route` (`Count > 0 || AtTerminator`)**!
2. **Почему `#926` отсёк рабочего орды (`+3 = 4`), но оставил падение на владельце `0`:**
   - В [SkirmishRoute.cs](../scripts/SkirmishRoute.cs) (строка 66) проверка `cursor / 2 / OriginalRoutePool.OwnerBytes == _record[3]` при `cursor == 0` даёт `0 / 2 / 8192 == 0`.
   - Для владельца `4` (`0 != 4`) `#926` запретил освобождение блока `0`. Но для **любой записи владельца `0`**, у которой `+28` стал `0` (через `StartSwing` с пропавшей целью или обнулённую запись) при живом `Route.Count > 0 || AtTerminator`, условие `0 == 0` **проходит**!
   - `SkirmishRoute.Clear()` вызывает `_pool.Release(_record)` → пишет `0xFF` в `Pool[0]` (блок 0 игрока) → активный ополченец игрока `295` с `+28 = 1, Count = 3` читает старший ниббл `0xFF >> 4 = 15` и падает в `Deltas[15]` (`IndexOutOfRangeException`) в `SkirmishRoute.Peek()`!
3. **Дополнительный разрыв синхронизации зеркала:** в [SkirmishWalkWorld.cs](../scripts/SkirmishWalkWorld.cs) `ReleaseRoute` был пуст (не сбрасывал `SkirmishRoute` при `72D3 → 8120`); исправлено 23.12: без освобождения блок терялся навсегда, и у поселения кончались 128 блоков (docs/unit-motion.md). При входе в `StartSwing` (`93AD`/`93DF`) зеркало `SkirmishRoute` не уведомляется, что `+28` перестало быть курсором маршрута.

## 5. Полный реестр остальных писателей `+28..+2B`

### 5.1. Здания и декорации OBE (не используют пул маршрутов)

| Модуль | Адрес | Инструкция | Функция | Вызывающие (`LE:1`) | Что пишется | Вызов `8120` | Перевод (`annotations.json`) |
|---|---|---|---|---|---|---|---|
| `LE:1` | `0x5099` | `mov word ptr [esi + 0x29], ax` | `500D` | `5580 (5580)` | word([0x4F0]) в +29 (участок замка/здания) | нет (здание, не юнит) | `scripts/OriginalUnitActions.cs` (ported) |
| `LE:1` | `0x50A2` | `mov word ptr [esi + 0x2b], ax` | `500D` | `5580 (5580)` | word([0x4F4]) в +2B (участок замка/здания) | нет (здание, не юнит) | `scripts/OriginalUnitActions.cs` (ported) |
| `LE:1` | `0xA914` | `mov byte ptr [esi + 0x28], al` | `A90F` | — | 0 (сброс при старте оплаченного найма) | нет (здание: казарма/завод/церковь) | `scripts/OriginalProductionRules.cs` (ported) |
| `LE:1` | `0xA93C` | `inc byte ptr [esi + 0x28]` | `A934` | — | inc byte [esi+28] | нет (здание) | `scripts/OriginalProductionRules.cs` (ported) |
| `LE:1` | `0xA948` | `mov byte ptr [esi + 0x28], 0` | `A934` | — | 0 (сброс по достижении интервала) | нет (здание) | `scripts/OriginalProductionRules.cs` (ported) |
| `LE:1` | `0xCCF9` | `mov byte ptr [esi + 0x28], al` | `CCCB (FS:81)` | — | byte([1F45 + idx*16 + 1]) | нет (лаборатория — здание) | `scripts/OriginalLabResearch.cs, scripts/SkirmishAi.cs` (ported) |
| `LE:1` | `0x22FB2` | `mov word ptr [esi + 0x29], bp` | `22F76` | `2289F (227C7)`, `228E8 (227C7)` | bp (координата X участка постройки) | нет (здание-строитель) | `scripts/OriginalAiSquads.cs` (ported) |
| `LE:1` | `0x22FD3` | `mov word ptr [esi + 0x2b], bp` | `22F76` | `2289F (227C7)`, `228E8 (227C7)` | bp (координата Y участка постройки) | нет (здание-строитель) | `scripts/OriginalAiSquads.cs` (ported) |
| `ARMY__03.WRK` | `0x372` | `mov byte ptr [esi + 0x2a], 0` | `2B9 (Каменное лицо)` | — | mov byte ptr [esi + 0x2a], 0 | нет (неподвижная декорация) | `scripts/OriginalObjectScripts.cs, scripts/SkirmishRockfall.cs` (ported) |
| `ARMY__03.WRK` | `0x38F` | `inc byte ptr [esi + 0x2a]` | `2B9 (Каменное лицо)` | — | inc byte ptr [esi + 0x2a] | нет (неподвижная декорация) | `scripts/OriginalObjectScripts.cs, scripts/SkirmishRockfall.cs` (ported) |
| `ARMY__03.WRK` | `0x3AD` | `mov byte ptr [esi + 0x2a], 0xb` | `2B9 (Каменное лицо)` | — | mov byte ptr [esi + 0x2a], 0xb | нет (неподвижная декорация) | `scripts/OriginalObjectScripts.cs, scripts/SkirmishRockfall.cs` (ported) |
| `ARMY__03.WRK` | `0x3C1` | `dec byte ptr [esi + 0x2a]` | `2B9 (Каменное лицо)` | — | dec byte ptr [esi + 0x2a] | нет (неподвижная декорация) | `scripts/OriginalObjectScripts.cs, scripts/SkirmishRockfall.cs` (ported) |
| `ARMY__03.WRK` | `0x424` | `mov byte ptr [edi + 0x2a], 0xa` | `3F8 (Каменная стена)` | — | mov byte ptr [edi + 0x2a], 0xa | нет (неподвижная декорация) | `scripts/OriginalObjectScripts.cs, scripts/SkirmishRockfall.cs` (ported) |
| `ARMY__03.WRK` | `0x45A` | `inc byte ptr [esi + 0x2a]` | `3F8 (Каменная стена)` | — | inc byte ptr [esi + 0x2a] | нет (неподвижная декорация) | `scripts/OriginalObjectScripts.cs, scripts/SkirmishRockfall.cs` (ported) |
| `ARMY__03.WRK` | `0x485` | `dec byte ptr [esi + 0x2a]` | `3F8 (Каменная стена)` | — | dec byte ptr [esi + 0x2a] | нет (неподвижная декорация) | `scripts/OriginalObjectScripts.cs, scripts/SkirmishRockfall.cs` (ported) |
| `ARMY__03.WRK` | `0x4D4` | `dec byte ptr [esi + 0x2a]` | `3F8 (Каменная стена)` | — | dec byte ptr [esi + 0x2a] | нет (неподвижная декорация) | `scripts/OriginalObjectScripts.cs, scripts/SkirmishRockfall.cs` (ported) |
| `ARMY__03.WRK` | `0x5A7` | `mov byte ptr [esi + 0x28], al` | `522 (Голова рыцаря)` | — | mov byte ptr [esi + 0x28], al | нет (неподвижная декорация) | `scripts/OriginalObjectScripts.cs` (ported) |
| `ARMY__03.WRK` | `0x5DD` | `mov byte ptr [esi + 0x28], 0` | `522 (Голова рыцаря)` | — | mov byte ptr [esi + 0x28], 0 | нет (неподвижная декорация) | `scripts/OriginalObjectScripts.cs` (ported) |
| `ARMY__03.WRK` | `0x606` | `inc byte ptr [esi + 0x28]` | `522 (Голова рыцаря)` | — | inc byte ptr [esi + 0x28] | нет (неподвижная декорация) | `scripts/OriginalObjectScripts.cs` (ported) |
| `ARMY__03.WRK` | `0x807` | `mov byte ptr [edi + 0x2a], 0` | `7F0 (Яма-ловушка)` | — | mov byte ptr [edi + 0x2a], 0 | нет (неподвижная ловушка) | `scripts/OriginalPit.cs` (ported) |
| `ARMY__03.WRK` | `0x87B` | `inc byte ptr [esi + 0x2a]` | `7F0 (Яма-ловушка)` | — | inc byte ptr [esi + 0x2a] | нет (неподвижная ловушка) | `scripts/OriginalPit.cs` (ported) |
| `ARMY__03.WRK` | `0x8CA` | `dec byte ptr [esi + 0x2a]` | `7F0 (Яма-ловушка)` | — | dec byte ptr [esi + 0x2a] | нет (неподвижная ловушка) | `scripts/OriginalPit.cs` (ported) |
| `ARMY__03.WRK` | `0xACF` | `bts dword ptr [edi + 0x28], edx` | `8EC (Руфин)` | — | bts dword [edi+28], edx | нет (отшельник пишет в маску рукописи) | `scripts/OriginalRufin.cs, scripts/SkirmishRufin.cs` (ported) |
| `ARMY__03.WRK` | `0xFA2` | `bts dword ptr [edi + 0x28], edx` | `DBF (Онис)` | — | bts dword [edi+28], edx | нет (отшельник пишет в маску рукописи) | `scripts/OriginalOnis.cs` (ported) |
| `ARMY__03.WRK` | `0x147A` | `bts dword ptr [edi + 0x28], edx` | `1297 (Ирвил)` | — | bts dword [edi+28], edx | нет (отшельник пишет в маску рукописи) | `scripts/OriginalIrvil.cs` (ported) |

### 5.2. Другие структуры (НЕ OBE)

| Модуль | Адрес | Инструкция | Функция | Структура | Что пишется | Перевод (`annotations.json`) |
|---|---|---|---|---|---|---|
| `LE:1` | `0x26C3` | `mov dword ptr [esi + 0x28], ebx` | `2646` | Таблица участников (LE:2 097A + p*F5h) | НЕ OBE: счётчик населения [1F35] (dword +28) | `scripts/OriginalBlockG2646.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0xD479` | `mov dword ptr [esi + 0x28], eax` | `D453` | Таблица участников (LE:2 097A + p*F5h) | НЕ OBE: обнуление занятого населения (dword +28) | `scripts/OriginalPopulationRules.cs, scripts/OriginalPopulationPool.cs, scripts/OriginalParticipantStats.cs` (ported) |
| `LE:1` | `0xD4BE` | `add dword ptr [esi + 0x28], eax` | `D453` | Таблица участников (LE:2 097A + p*F5h) | НЕ OBE: суммирование населения (dword +28) | `scripts/OriginalPopulationRules.cs, scripts/OriginalPopulationPool.cs, scripts/OriginalParticipantStats.cs` (ported) |
| `LE:1` | `0xFB13` | `mov dword ptr [edx + 0x28], eax` | `FAB4` | Заголовок сохранения (LE:2 1F45) | НЕ OBE: координата камеры Y [1912] (dword +28) | `scripts/OriginalStateWriter.cs` (ported) |
| `LE:1` | `0x18CDD` | `mov dword ptr [edi + 0x28], eax` | `18C7F` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x18EE6` | `inc dword ptr [edi + 0x28]` | `18ED4` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockG18CE5.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x18EEE` | `mov dword ptr [edi + 0x28], ecx` | `18ED4` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockG18CE5.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x18F07` | `dec dword ptr [edi + 0x28]` | `18EF5` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockG18EF5.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x18F0F` | `mov dword ptr [edi + 0x28], ecx` | `18EF5` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockG18EF5.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x18F78` | `mov dword ptr [edi + 0x28], eax` | `18F16` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x190C5` | `mov dword ptr [edi + 0x28], eax` | `1905B` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1914F` | `mov dword ptr [edi + 0x28], eax` | `1905B` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x191E7` | `mov dword ptr [edi + 0x28], eax` | `1905B` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x19210` | `mov dword ptr [edi + 0x28], eax` | `1905B` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x19407` | `mov dword ptr [edi + 0x28], eax` | `19294` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x19444` | `mov dword ptr [edi + 0x28], eax` | `19436` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1C62D` | `mov dword ptr [edi + 0x28], eax` | `1C5D0` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1C74A` | `mov dword ptr [edi + 0x28], eax` | `1C6EF` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1C765` | `mov dword ptr [edi + 0x28], 0x124` | `1C6EF` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1C794` | `mov dword ptr [edi + 0x28], 0x125` | `1C6EF` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1C7BF` | `mov dword ptr [edi + 0x28], 0x125` | `1C6EF` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1C7D4` | `mov dword ptr [edi + 0x28], 0x126` | `1C6EF` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1C85F` | `mov dword ptr [edi + 0x28], eax` | `1C6EF` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1C87A` | `mov dword ptr [edi + 0x28], 0x121` | `1C6EF` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1C8A9` | `mov dword ptr [edi + 0x28], 0x122` | `1C6EF` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1C8D4` | `mov dword ptr [edi + 0x28], 0x122` | `1C6EF` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1C8E9` | `mov dword ptr [edi + 0x28], 0x123` | `1C6EF` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1C924` | `mov dword ptr [edi + 0x28], eax` | `1C6EF` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockPixel.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1C9E3` | `mov dword ptr [edi + 0x28], eax` | `1C93F` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockG1C93F.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1CA32` | `mov dword ptr [edi + 0x28], eax` | `1C9ED` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockG1C9ED.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1CB02` | `mov dword ptr [edi + 0x28], eax` | `1CA3A` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockG1CA3A.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1CBDB` | `mov dword ptr [edi + 0x28], eax` | `1CB69` | Виджет / экран интерфейса (LE:3, регистр EDI) | НЕ OBE: поле виджета/экрана (dword +28) | `scripts/OriginalBlockG1CB69.cs, scripts/X86Runtime.cs` (ported) |
| `LE:1` | `0x1E66D` | `mov byte ptr [esi + 0x29], al` | `1E53A` | Блок ИИ участника (LE:3 3E8B) | НЕ OBE: поле инициализации блока ИИ (byte +29) | `scripts/OriginalAiRules.cs` (ported) |
| `LE:1` | `0x2063D` | `mov dword ptr [edi + 0x2a], ecx` | `205FB` | Запись отряда ИИ | НЕ OBE: поле переписи отряда ИИ (dword +2A) | `scripts/OriginalAiSquads.cs` (ported) |
| `LE:1` | `0x21C27` | `mov dword ptr [edi + 0x2a], eax` | `21BA4` | Временный список 52h-записей (LE:2 1F45) | НЕ OBE: поле записи списка 1F45 (dword +2A) | `scripts/OriginalBlockG21BA4.cs, scripts/X86Runtime.cs` (ported) |

## 6. Команды воспроизведения

```sh
mkdir -p /tmp/disasm && git archive origin/game-files disasm | tar -x -C /tmp
python3 tools/record28_writers.py --disasm /tmp/disasm --write
NORTHWIND_DISASM=/tmp/disasm python3 -m unittest tests/test_record28_writers.py -v
```
